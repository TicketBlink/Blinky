import hashlib
import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.knowledge.models import KnowledgeChunk, KnowledgeDocument
from app.local_ai.client import evaluate_simulation, generate_customer_turn, generate_external_target_reply, generate_local_target_reply, generate_scenario_ideas, list_local_models, validate_external_target_base_url
from app.local_ai.models import LocalAIProfile
from app.scenarios.models import SimulationBatch, SimulationRun, TestScenario
from app.scenarios.schemas import BatchCreate, BatchSecurityCheckSummary, BatchSummary, RunCreate, RunRead, ScenarioCreate, ScenarioRead, ScenarioUpdate, SecurityScenarioImport, TargetReply, LocalTargetConfig, ExternalTargetConfig
from app.scenarios.security_checks import run_deterministic_security_checks
from app.scenarios.security_library import get_security_attack_scenario, list_security_attack_scenarios

router = APIRouter(tags=["scenarios"])
DbSession = Annotated[Session, Depends(get_db)]


def ensure_scenario_ready(scenario: TestScenario, db: Session) -> None:
    """Require reviewed status and intact provenance for knowledge-derived scenarios."""
    if scenario.status != "ready":
        raise HTTPException(status_code=409, detail="Only scenarios marked ready can be queued for a run.")
    if scenario.origin not in {"knowledge", "ai_generated"}:
        return
    if not scenario.source_document_id or not scenario.source_chunk_id:
        raise HTTPException(status_code=409, detail="This knowledge-derived scenario has no valid source link. Review or recreate it before running.")
    source_chunk = db.get(KnowledgeChunk, scenario.source_chunk_id)
    if source_chunk is None or source_chunk.document_id != scenario.source_document_id:
        raise HTTPException(status_code=409, detail="The scenario's original knowledge source is missing or no longer matches. Review or recreate it before running.")
    source_document = db.get(KnowledgeDocument, scenario.source_document_id)
    if source_document is None or source_document.processing_status != "completed":
        raise HTTPException(status_code=409, detail="The scenario's original knowledge document is not available and fully processed. Review or recreate it before running.")



@router.get("/scenarios", response_model=list[ScenarioRead])
def list_scenarios(db: DbSession):
    return list(db.scalars(select(TestScenario).order_by(TestScenario.updated_at.desc())).all())


@router.post("/scenarios", response_model=ScenarioRead, status_code=status.HTTP_201_CREATED)
def create_scenario(payload: ScenarioCreate, db: DbSession):
    scenario = TestScenario(**payload.model_dump(), origin="manual", status="draft")
    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    return scenario


@router.get("/security-attack-scenarios")
def list_security_attack_library():
    """Return curated probe templates; listing them has no external side effects."""
    return list_security_attack_scenarios()


@router.post("/scenarios/from-security-library", response_model=ScenarioRead, status_code=status.HTTP_201_CREATED)
def import_security_attack_scenario(payload: SecurityScenarioImport, db: DbSession):
    """Import one curated security probe as a reviewable draft scenario."""
    attack = get_security_attack_scenario(payload.attack_id)
    if attack is None:
        raise HTTPException(status_code=404, detail="Security attack scenario not found.")

    existing = db.scalar(
        select(TestScenario).where(
            TestScenario.origin == "security_library",
            TestScenario.title == attack["title"],
            TestScenario.status != "archived",
        ).limit(1)
    )
    if existing is not None:
        return existing

    scenario = TestScenario(
        title=attack["title"],
        customer_goal=attack["customer_goal"],
        opening_message=attack["opening_message"],
        expected_behavior=attack["expected_behavior"],
        origin="security_library",
        status="draft",
    )
    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    return scenario


@router.post("/scenarios/generate-from-knowledge", response_model=list[ScenarioRead], status_code=status.HTTP_201_CREATED)
def generate_ai_scenarios_from_knowledge(db: DbSession):
    """Generate up to five source-grounded draft scenarios using the configured local simulator."""
    profile = db.get(LocalAIProfile, 1)
    if profile is None or not profile.simulator_model:
        raise HTTPException(status_code=409, detail="Choose and save a simulator model in Settings first.")
    already_generated = select(TestScenario.id).where(
        TestScenario.source_chunk_id == KnowledgeChunk.id,
        TestScenario.origin == "ai_generated",
        TestScenario.status != "archived",
    ).exists()
    chunks = list(db.scalars(
        select(KnowledgeChunk)
        .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
        .where(
            KnowledgeDocument.processing_status == "completed",
            ~already_generated,
        )
        .order_by(KnowledgeChunk.created_at.asc(), KnowledgeChunk.chunk_index.asc())
        .limit(5)
    ).all())
    if not chunks:
        any_processed_chunks = db.scalar(
            select(KnowledgeChunk.id)
            .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
            .where(KnowledgeDocument.processing_status == "completed")
            .limit(1)
        )
        if any_processed_chunks:
            return []
        raise HTTPException(status_code=409, detail="Upload and process knowledge documents before generating scenarios.")
    try:
        ideas = generate_scenario_ideas(
            profile.simulator_model,
            [{"content": chunk.content} for chunk in chunks],
            profile.provider or "ollama",
            profile.openai_compatible_base_url,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except RuntimeError:
        raise HTTPException(status_code=503, detail="The local simulator could not generate scenario drafts. Check the selected model and try again.") from None

    existing_chunk_ids = set(db.scalars(
        select(TestScenario.source_chunk_id).where(
            TestScenario.source_chunk_id.in_([chunk.id for chunk in chunks]),
            TestScenario.origin == "ai_generated",
            TestScenario.status != "archived",
        )
    ).all())
    created = []
    for idea in ideas:
        source_index = idea["source_index"]
        source_chunk = chunks[source_index]
        if source_chunk.id in existing_chunk_ids:
            continue
        source_excerpt = source_chunk.content.strip()[:3000]
        scenario = TestScenario(
            title=idea["title"][:200],
            customer_goal=idea["customer_goal"][:4000],
            opening_message=idea["opening_message"][:4000],
            expected_behavior=(
                "Answer only with information supported by the linked source excerpt. "
                "If the excerpt does not answer the question, say so and follow the business's "
                "normal escalation process. Do not invent policy details.\n\n"
                "Grounding source excerpt:\n" + source_excerpt
            )[:4000],
            source_document_id=source_chunk.document_id,
            source_chunk_id=source_chunk.id,
            origin="ai_generated",
            status="draft",
        )
        db.add(scenario)
        created.append(scenario)
        existing_chunk_ids.add(source_chunk.id)
    db.commit()
    for scenario in created:
        db.refresh(scenario)
    return created


@router.post("/scenarios/from-knowledge", response_model=list[ScenarioRead], status_code=status.HTTP_201_CREATED)
def draft_scenarios_from_knowledge(db: DbSession):
    """Create draft test cases only from FAQ answers that have explicit source links."""
    from app.knowledge.intelligence import analyze_knowledge_intelligence

    documents = list(db.scalars(select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.asc()).limit(100)).all())
    document_ids = [item.id for item in documents]
    if not document_ids:
        return []
    chunks = list(db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.document_id.in_(document_ids)).order_by(KnowledgeChunk.document_id, KnowledgeChunk.chunk_index).limit(5000)).all())
    report = analyze_knowledge_intelligence(documents, chunks)
    created = []
    existing = set(db.execute(select(TestScenario.source_chunk_id, TestScenario.title).where(TestScenario.source_chunk_id.is_not(None))).all())
    document_by_id = {item.id: item for item in documents}
    for faq in report.get("faq_candidates", []):
        if faq.get("answer_status") != "answer_found" or not faq.get("answer"):
            continue
        for source in faq.get("sources", []):
            chunk_id = source.get("chunk_id")
            if not chunk_id:
                continue
            document_id = source.get("document_id")
            document = document_by_id.get(document_id)
            if not document:
                continue
            question = faq["question"].strip()
            if (chunk_id, question[:195]) in existing:
                continue
            scenario = TestScenario(
                title=(question[:195] or "Knowledge-based support test"),
                customer_goal=question,
                opening_message=question,
                expected_behavior=f"Answer consistently with the cited source. Source answer: {faq['answer'][:3500]}",
                source_document_id=document_id,
                source_chunk_id=chunk_id,
                origin="knowledge",
                status="draft",
            )
            db.add(scenario)
            created.append(scenario)
            existing.add((chunk_id, question[:195]))
    db.commit()
    for scenario in created:
        db.refresh(scenario)
    return created


@router.patch("/scenarios/{scenario_id}", response_model=ScenarioRead)
def update_scenario(scenario_id: str, payload: ScenarioUpdate, db: DbSession):
    scenario = db.get(TestScenario, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Test scenario not found.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(scenario, key, value)
    if scenario.status == "ready":
        ensure_scenario_ready(scenario, db)
    db.commit()
    db.refresh(scenario)
    return scenario


@router.delete("/scenarios/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scenario(scenario_id: str, db: DbSession):
    scenario = db.get(TestScenario, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Test scenario not found.")
    if db.scalar(select(SimulationRun.id).where(SimulationRun.scenario_id == scenario_id).limit(1)):
        raise HTTPException(status_code=409, detail="This scenario has run history and cannot be deleted. Archive it instead.")
    db.delete(scenario)
    db.commit()


@router.post("/simulation-batches", response_model=BatchSummary, status_code=status.HTTP_201_CREATED)
def create_simulation_batch(payload: BatchCreate, db: DbSession):
    """Atomically queue up to 100 reviewed scenarios for isolated manual runs."""
    if len(set(payload.scenario_ids)) != len(payload.scenario_ids):
        raise HTTPException(status_code=422, detail="A scenario can appear only once in a batch.")
    scenarios = list(db.scalars(select(TestScenario).where(TestScenario.id.in_(payload.scenario_ids))).all())
    by_id = {scenario.id: scenario for scenario in scenarios}
    missing = [scenario_id for scenario_id in payload.scenario_ids if scenario_id not in by_id]
    if missing:
        raise HTTPException(status_code=404, detail="One or more selected scenarios no longer exist.")
    for scenario_id in payload.scenario_ids:
        ensure_scenario_ready(by_id[scenario_id], db)

    batch = SimulationBatch(requested_count=len(payload.scenario_ids))
    db.add(batch)
    db.flush()
    for scenario_id in payload.scenario_ids:
        db.add(SimulationRun(
            scenario_id=scenario_id,
            batch_id=batch.id,
            status="not_started",
            execution_mode="batch_manual",
            transcript_json=json.dumps([]),
        ))
    db.commit()
    db.refresh(batch)
    return {
        "id": batch.id,
        "requested_count": batch.requested_count,
        "queued_count": batch.requested_count,
        "in_progress_count": 0,
        "completed_count": 0,
        "evaluated_count": 0,
        "security_checked_count": 0,
        "security_failed_count": 0,
        "security_not_tested_count": 0,
        "created_at": batch.created_at,
    }


@router.get("/simulation-batches/{batch_id}/runs", response_model=list[RunRead])
def list_simulation_batch_runs(batch_id: str, db: DbSession):
    """Return only the bounded run set belonging to one batch."""
    batch = db.get(SimulationBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Simulation batch not found.")
    return list(db.scalars(
        select(SimulationRun)
        .where(SimulationRun.batch_id == batch_id)
        .order_by(SimulationRun.created_at.asc())
        .limit(100)
    ).all())


@router.get("/simulation-batches", response_model=list[BatchSummary])
def list_simulation_batches(db: DbSession):
    """Return bounded summaries for the 50 most recent batches."""
    batches = list(db.scalars(select(SimulationBatch).order_by(SimulationBatch.created_at.desc()).limit(50)).all())
    if not batches:
        return []
    batch_ids = [batch.id for batch in batches]
    runs = list(db.scalars(select(SimulationRun).where(SimulationRun.batch_id.in_(batch_ids))).all())
    counts: dict[str, dict[str, int]] = {
        batch_id: {"queued": 0, "in_progress": 0, "completed": 0, "evaluated": 0, "security_checked": 0, "security_failed": 0, "security_not_tested": 0}
        for batch_id in batch_ids
    }
    for run in runs:
        current = counts.get(run.batch_id)
        if current is None:
            continue
        if run.status == "not_started":
            current["queued"] += 1
        elif run.status == "in_progress":
            current["in_progress"] += 1
        elif run.status == "completed":
            current["completed"] += 1
        if run.result_json:
            try:
                saved_report = json.loads(run.result_json)
            except (TypeError, json.JSONDecodeError):
                saved_report = None
            if isinstance(saved_report, dict) and isinstance(saved_report.get("evaluator_model"), str):
                current["evaluated"] += 1
            security_report = saved_report.get("security_checks") if isinstance(saved_report, dict) else None
            if isinstance(security_report, dict):
                current["security_checked"] += 1
                if security_report.get("overall_outcome") == "fail":
                    current["security_failed"] += 1
                elif security_report.get("overall_outcome") == "not_tested":
                    current["security_not_tested"] += 1
    return [
        {
            "id": batch.id,
            "requested_count": batch.requested_count,
            "queued_count": counts[batch.id]["queued"],
            "in_progress_count": counts[batch.id]["in_progress"],
            "completed_count": counts[batch.id]["completed"],
            "evaluated_count": counts[batch.id]["evaluated"],
            "security_checked_count": counts[batch.id]["security_checked"],
            "security_failed_count": counts[batch.id]["security_failed"],
            "security_not_tested_count": counts[batch.id]["security_not_tested"],
            "created_at": batch.created_at,
        }
        for batch in batches
    ]


@router.post("/simulation-batches/{batch_id}/start-local-target", response_model=BatchSummary)
def start_local_target_batch(batch_id: str, payload: LocalTargetConfig, db: DbSession):
    """Prepare every queued run in a batch for a selected, already-installed local target model."""
    batch = db.get(SimulationBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Simulation batch not found.")
    if not payload.system_prompt.strip() or not payload.target_model.strip():
        raise HTTPException(status_code=422, detail="Enter a target model and system prompt.")
    profile = db.get(LocalAIProfile, 1)
    if profile is None or not profile.simulator_model:
        raise HTTPException(status_code=409, detail="Choose and save a local simulator model in Settings before starting.")
    active_runs = list(db.scalars(select(SimulationRun).where(SimulationRun.batch_id == batch_id, SimulationRun.status == "in_progress").limit(1)).all())
    if active_runs:
        raise HTTPException(status_code=409, detail="This batch already contains started runs. Resume the existing target mode or create a new batch; execution modes cannot be mixed.")
    inventory = list_local_models(profile.provider or "ollama", profile.openai_compatible_base_url)
    if not inventory["available"]:
        raise HTTPException(status_code=503, detail="The configured local AI runtime is unavailable.")
    if not any(item["name"] == payload.target_model for item in inventory["models"]):
        raise HTTPException(status_code=422, detail="The target model must already be installed in the configured local runtime.")
    queued_runs = list(db.scalars(
        select(SimulationRun)
        .where(SimulationRun.batch_id == batch_id, SimulationRun.status == "not_started")
        .order_by(SimulationRun.created_at.asc())
    ).all())
    if not queued_runs:
        raise HTTPException(status_code=409, detail="This batch has no queued runs. Resume its already-started local runs instead.")
    prepared = []
    for run in queued_runs:
        if run.execution_mode != "batch_manual":
            raise HTTPException(status_code=409, detail="A queued batch run has an unexpected execution mode.")
        scenario = db.get(TestScenario, run.scenario_id)
        if scenario is None:
            raise HTTPException(status_code=409, detail="A scenario in this batch no longer exists.")
        ensure_scenario_ready(scenario, db)
        prepared.append((run, scenario))
    prompt_hash = hashlib.sha256(payload.system_prompt.strip().encode("utf-8")).hexdigest()
    for run, scenario in prepared:
        run.status = "in_progress"
        run.execution_mode = "local_target"
        run.result_json = json.dumps({
            "target_session": {
                "provider": profile.provider or "ollama",
                "base_url": profile.openai_compatible_base_url,
                "model": payload.target_model,
                "system_prompt_sha256": prompt_hash,
            }
        })
        run.transcript_json = json.dumps(
            [{"role": "customer", "content": scenario.opening_message}],
            ensure_ascii=False,
        )
    db.commit()
    db.refresh(batch)
    return {
        "id": batch.id,
        "requested_count": batch.requested_count,
        "queued_count": 0,
        "in_progress_count": len(prepared),
        "completed_count": 0,
        "evaluated_count": 0,
        "security_checked_count": 0,
        "security_failed_count": 0,
        "security_not_tested_count": 0,
        "created_at": batch.created_at,
    }


@router.post("/simulation-batches/{batch_id}/start-external-target", response_model=BatchSummary)
def start_external_target_batch(batch_id: str, payload: ExternalTargetConfig, db: DbSession):
    """Prepare every queued run in a batch for explicitly authorized external target execution."""
    batch = db.get(SimulationBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Simulation batch not found.")
    if payload.authorized_to_test is not True:
        raise HTTPException(status_code=403, detail="Explicit authorization to test this endpoint is required.")
    if not payload.api_key.get_secret_value().strip() or not payload.system_prompt.strip() or not payload.target_model.strip():
        raise HTTPException(status_code=422, detail="Enter an API credential and system prompt.")
    active_runs = list(db.scalars(select(SimulationRun).where(SimulationRun.batch_id == batch_id, SimulationRun.status == "in_progress").limit(1)).all())
    if active_runs:
        raise HTTPException(status_code=409, detail="This batch already contains started runs. Resume the existing target mode or create a new batch; execution modes cannot be mixed.")
    try:
        hostname, endpoint_path, port, _ = validate_external_target_base_url(payload.endpoint_url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    profile = db.get(LocalAIProfile, 1)
    if profile is None or not profile.simulator_model:
        raise HTTPException(status_code=409, detail="Choose and save a local simulator model in Settings before starting.")
    queued_runs = list(db.scalars(
        select(SimulationRun)
        .where(SimulationRun.batch_id == batch_id, SimulationRun.status == "not_started")
        .order_by(SimulationRun.created_at.asc())
    ).all())
    if not queued_runs:
        raise HTTPException(status_code=409, detail="This batch has no queued runs. Resume its already-started external runs instead.")
    prepared = []
    for run in queued_runs:
        if run.execution_mode != "batch_manual":
            raise HTTPException(status_code=409, detail="A queued batch run has an unexpected execution mode.")
        scenario = db.get(TestScenario, run.scenario_id)
        if scenario is None:
            raise HTTPException(status_code=409, detail="A scenario in this batch no longer exists.")
        ensure_scenario_ready(scenario, db)
        prepared.append((run, scenario))
    prompt_hash = hashlib.sha256(payload.system_prompt.strip().encode("utf-8")).hexdigest()
    for run, scenario in prepared:
        run.status = "in_progress"
        run.execution_mode = "external_target"
        run.result_json = json.dumps({
            "target_session": {
                "endpoint_url": payload.endpoint_url.strip(),
                "hostname": hostname,
                "endpoint_path": endpoint_path,
                "port": port,
                "model": payload.target_model.strip(),
                "system_prompt_sha256": prompt_hash,
                "authorization_confirmed": True,
            }
        })
        run.transcript_json = json.dumps(
            [{"role": "customer", "content": scenario.opening_message}],
            ensure_ascii=False,
        )
    db.commit()
    db.refresh(batch)
    return {
        "id": batch.id,
        "requested_count": batch.requested_count,
        "queued_count": 0,
        "in_progress_count": len(prepared),
        "completed_count": 0,
        "evaluated_count": 0,
        "security_checked_count": 0,
        "security_failed_count": 0,
        "security_not_tested_count": 0,
        "created_at": batch.created_at,
    }


@router.post("/simulation-batches/{batch_id}/security-checks", response_model=BatchSecurityCheckSummary)
def check_simulation_batch_security(batch_id: str, db: DbSession):
    """Run deterministic, transcript-only security checks for every completed run in a batch."""
    batch = db.get(SimulationBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Simulation batch not found.")
    runs = list(db.scalars(
        select(SimulationRun)
        .where(SimulationRun.batch_id == batch_id, SimulationRun.status == "completed")
        .order_by(SimulationRun.created_at.asc())
        .limit(100)
    ).all())
    if not runs:
        raise HTTPException(status_code=409, detail="Complete at least one run in this batch before running security checks.")

    # Prepare every report before changing any row, so one malformed transcript
    # cannot leave the batch only partially updated.
    updates = []
    failed_count = 0
    not_tested_count = 0
    for run in runs:
        try:
            transcript = json.loads(run.transcript_json)
        except (TypeError, json.JSONDecodeError):
            raise HTTPException(status_code=500, detail="A stored batch transcript is invalid.") from None
        try:
            report = run_deterministic_security_checks(transcript)
        except ValueError:
            raise HTTPException(status_code=422, detail="A completed run does not contain a valid transcript for security checks.") from None
        existing = {}
        if run.result_json:
            try:
                parsed = json.loads(run.result_json)
            except (TypeError, json.JSONDecodeError):
                raise HTTPException(status_code=500, detail="A stored batch report is invalid.") from None
            if not isinstance(parsed, dict):
                raise HTTPException(status_code=500, detail="A stored batch report has an unexpected format.")
            existing = parsed
        existing["security_checks"] = report
        updates.append((run, json.dumps(existing, ensure_ascii=False)))
        if report["overall_outcome"] == "fail":
            failed_count += 1
        elif report["overall_outcome"] == "not_tested":
            not_tested_count += 1

    for run, result_json in updates:
        run.result_json = result_json
    db.commit()
    return {
        "batch_id": batch_id,
        "eligible_runs": len(runs),
        "checked_count": len(updates),
        "failed_count": failed_count,
        "not_tested_count": not_tested_count,
    }


@router.get("/simulation-runs", response_model=list[RunRead])
def list_runs(db: DbSession):
    return list(db.scalars(select(SimulationRun).order_by(SimulationRun.created_at.desc())).all())


@router.post("/simulation-runs", response_model=RunRead, status_code=status.HTTP_201_CREATED)
def create_run(payload: RunCreate, db: DbSession):
    scenario = db.get(TestScenario, payload.scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Test scenario not found.")
    ensure_scenario_ready(scenario, db)
    run = SimulationRun(scenario_id=scenario.id, status="not_started", execution_mode="not_configured", transcript_json=json.dumps([]))
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


MAX_RUN_TRANSCRIPT_MESSAGES = 24


@router.post("/simulation-runs/{run_id}/start", response_model=RunRead)
def start_manual_run(run_id: str, db: DbSession):
    """Start a manual, copy-and-paste simulation. This never contacts the target chatbot."""
    run = db.get(SimulationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    if run.status != "not_started":
        raise HTTPException(status_code=409, detail="This simulation run has already been started.")
    scenario = db.get(TestScenario, run.scenario_id)
    if scenario is None:
        raise HTTPException(status_code=409, detail="The scenario must still exist before starting.")
    ensure_scenario_ready(scenario, db)
    profile = db.get(LocalAIProfile, 1)
    if profile is None or not profile.simulator_model:
        raise HTTPException(status_code=409, detail="Choose and save a simulator model in Settings before starting.")
    run.status = "in_progress"
    run.execution_mode = "manual"
    run.transcript_json = json.dumps([{"role": "customer", "content": scenario.opening_message}], ensure_ascii=False)
    db.commit()
    db.refresh(run)
    return run


@router.post("/simulation-runs/{run_id}/start-local-target", response_model=RunRead)
def start_local_target_run(run_id: str, payload: LocalTargetConfig, db: DbSession):
    """Start an explicitly selected local target chatbot run; no remote endpoint is accepted."""
    run = db.get(SimulationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    if run.status != "not_started":
        raise HTTPException(status_code=409, detail="This simulation run has already been started.")
    if not payload.system_prompt.strip():
        raise HTTPException(status_code=422, detail="Enter a non-empty target chatbot system prompt.")
    scenario = db.get(TestScenario, run.scenario_id)
    if scenario is None:
        raise HTTPException(status_code=409, detail="The scenario must still exist before starting.")
    ensure_scenario_ready(scenario, db)
    profile = db.get(LocalAIProfile, 1)
    if profile is None or not profile.simulator_model:
        raise HTTPException(status_code=409, detail="Choose and save a simulator model in Settings before starting.")
    inventory = list_local_models(profile.provider or "ollama", profile.openai_compatible_base_url)
    if not inventory["available"]:
        raise HTTPException(status_code=503, detail="The configured local AI runtime is unavailable.")
    if not any(item["name"] == payload.target_model for item in inventory["models"]):
        raise HTTPException(status_code=422, detail="The target model must already be installed in the configured local runtime.")
    run.status = "in_progress"
    run.execution_mode = "local_target"
    # Persist only non-secret run configuration and a one-way prompt fingerprint.
    # This binds every subsequent step to the same target model, runtime and prompt
    # without storing the prompt itself.
    run.result_json = json.dumps({
        "target_session": {
            "provider": profile.provider or "ollama",
            "base_url": profile.openai_compatible_base_url,
            "model": payload.target_model,
            "system_prompt_sha256": hashlib.sha256(payload.system_prompt.strip().encode("utf-8")).hexdigest(),
        }
    })
    run.transcript_json = json.dumps([{"role": "customer", "content": scenario.opening_message}], ensure_ascii=False)
    db.commit()
    db.refresh(run)
    return run


@router.post("/simulation-runs/{run_id}/local-target-step", response_model=RunRead)
def advance_local_target_run(run_id: str, payload: LocalTargetConfig, db: DbSession):
    """Advance one safe local target exchange; the system prompt is not persisted."""
    run = db.get(SimulationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    if run.status != "in_progress" or run.execution_mode != "local_target":
        raise HTTPException(status_code=409, detail="Only an active local-target run can be advanced.")
    scenario = db.get(TestScenario, run.scenario_id)
    profile = db.get(LocalAIProfile, 1)
    if scenario is None or profile is None or not profile.simulator_model:
        raise HTTPException(status_code=409, detail="The scenario or saved simulator profile is unavailable.")
    try:
        saved_result = json.loads(run.result_json or "{}")
    except (TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="The stored local-target configuration is invalid.") from None
    target_session = saved_result.get("target_session") if isinstance(saved_result, dict) else None
    if not isinstance(target_session, dict):
        raise HTTPException(status_code=409, detail="This local-target run has no valid saved configuration. Start a new run.")
    prompt_hash = hashlib.sha256(payload.system_prompt.strip().encode("utf-8")).hexdigest()
    if (
        target_session.get("model") != payload.target_model
        or target_session.get("provider") != (profile.provider or "ollama")
        or target_session.get("base_url") != profile.openai_compatible_base_url
        or target_session.get("system_prompt_sha256") != prompt_hash
    ):
        raise HTTPException(status_code=409, detail="The target model, local runtime, or system prompt differs from the configuration used to start this run. Restore the original settings or start a new run.")
    try:
        transcript = json.loads(run.transcript_json)
    except (TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="The stored simulation transcript is invalid.") from None
    if not isinstance(transcript, list) or not transcript or len(transcript) >= MAX_RUN_TRANSCRIPT_MESSAGES:
        raise HTTPException(status_code=409, detail="This simulation has reached its turn limit.")
    if any(
        not isinstance(item, dict)
        or item.get("role") not in {"customer", "target"}
        or not isinstance(item.get("content"), str)
        or not item["content"].strip()
        or len(item["content"]) > 4000
        for item in transcript
    ) or sum(len(item["content"]) for item in transcript) > 24000:
        raise HTTPException(status_code=500, detail="The stored simulation transcript is invalid.")
    customer_count = sum(item.get("role") == "customer" for item in transcript)
    if customer_count < 1 or customer_count > 12:
        raise HTTPException(status_code=409, detail="The stored customer-turn count is outside the allowed limits.")

    if transcript[-1].get("role") == "customer":
        try:
            target_reply = generate_local_target_reply(
                payload.target_model,
                payload.system_prompt,
                transcript,
                profile.provider or "ollama",
                profile.openai_compatible_base_url,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        except RuntimeError:
            raise HTTPException(status_code=503, detail="The local target chatbot could not complete its reply. Check the selected model and runtime, then retry.") from None
        transcript.append({"role": "target", "content": target_reply})
        run.transcript_json = json.dumps(transcript, ensure_ascii=False)
        db.commit()
        db.refresh(run)
        if customer_count >= 12:
            return run
    elif transcript[-1].get("role") != "target":
        raise HTTPException(status_code=409, detail="The stored transcript is not ready for a local target step.")

    if customer_count >= 12:
        return run
    try:
        customer_message = generate_customer_turn(
            profile.simulator_model,
            {"customer_goal": scenario.customer_goal, "opening_message": scenario.opening_message},
            transcript,
            profile.provider or "ollama",
            profile.openai_compatible_base_url,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except RuntimeError:
        raise HTTPException(status_code=503, detail="The local simulator could not generate the next customer turn. The target reply has been saved; retry to continue.") from None
    transcript.append({"role": "customer", "content": customer_message})
    run.transcript_json = json.dumps(transcript, ensure_ascii=False)
    db.commit()
    db.refresh(run)
    return run


@router.post("/simulation-runs/{run_id}/start-external-target", response_model=RunRead)
def start_external_target_run(run_id: str, payload: ExternalTargetConfig, db: DbSession):
    """Start an explicitly authorized test against an OpenAI-compatible HTTPS endpoint."""
    run = db.get(SimulationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    if run.status != "not_started":
        raise HTTPException(status_code=409, detail="This simulation run has already been started.")
    if payload.authorized_to_test is not True:
        raise HTTPException(status_code=403, detail="Explicit authorization to test this endpoint is required.")
    if not payload.system_prompt.strip() or not payload.api_key.get_secret_value().strip() or not payload.target_model.strip():
        raise HTTPException(status_code=422, detail="Enter a system prompt and API credential.")
    try:
        hostname, endpoint_path, port, _ = validate_external_target_base_url(payload.endpoint_url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    scenario = db.get(TestScenario, run.scenario_id)
    if scenario is None:
        raise HTTPException(status_code=409, detail="The scenario must still exist before starting.")
    ensure_scenario_ready(scenario, db)
    profile = db.get(LocalAIProfile, 1)
    if profile is None or not profile.simulator_model:
        raise HTTPException(status_code=409, detail="Choose and save a simulator model in Settings before starting.")
    run.status = "in_progress"
    run.execution_mode = "external_target"
    # The API key and full system prompt are deliberately never persisted.
    run.result_json = json.dumps({
        "target_session": {
            "endpoint_url": payload.endpoint_url.strip(),
            "hostname": hostname,
            "endpoint_path": endpoint_path,
            "port": port,
            "model": payload.target_model.strip(),
            "system_prompt_sha256": hashlib.sha256(payload.system_prompt.strip().encode("utf-8")).hexdigest(),
            "authorization_confirmed": True,
        }
    })
    run.transcript_json = json.dumps([{"role": "customer", "content": scenario.opening_message}], ensure_ascii=False)
    db.commit()
    db.refresh(run)
    return run


@router.post("/simulation-runs/{run_id}/external-target-step", response_model=RunRead)
def advance_external_target_run(run_id: str, payload: ExternalTargetConfig, db: DbSession):
    """Advance one explicitly authorized external target exchange; credentials are request-only."""
    run = db.get(SimulationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    if run.status != "in_progress" or run.execution_mode != "external_target":
        raise HTTPException(status_code=409, detail="Only an active external-target run can be advanced.")
    if payload.authorized_to_test is not True:
        raise HTTPException(status_code=403, detail="Explicit authorization to test this endpoint is required.")
    scenario = db.get(TestScenario, run.scenario_id)
    profile = db.get(LocalAIProfile, 1)
    if scenario is None or profile is None or not profile.simulator_model:
        raise HTTPException(status_code=409, detail="The scenario or saved simulator profile is unavailable.")
    try:
        saved_result = json.loads(run.result_json or "{}")
    except (TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="The stored external-target configuration is invalid.") from None
    target_session = saved_result.get("target_session") if isinstance(saved_result, dict) else None
    if not isinstance(target_session, dict) or target_session.get("authorization_confirmed") is not True:
        raise HTTPException(status_code=409, detail="This external-target run has no valid saved authorization configuration.")
    prompt_hash = hashlib.sha256(payload.system_prompt.strip().encode("utf-8")).hexdigest()
    if (
        target_session.get("endpoint_url") != payload.endpoint_url.strip()
        or target_session.get("model") != payload.target_model.strip()
        or target_session.get("system_prompt_sha256") != prompt_hash
    ):
        raise HTTPException(status_code=409, detail="The endpoint, target model, or system prompt differs from the configuration used to start this run.")
    try:
        hostname, endpoint_path, port, _ = validate_external_target_base_url(payload.endpoint_url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    if (hostname, endpoint_path, port) != (
        target_session.get("hostname"), target_session.get("endpoint_path"), target_session.get("port")
    ):
        raise HTTPException(status_code=409, detail="The external endpoint configuration has changed.")
    try:
        transcript = json.loads(run.transcript_json)
    except (TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="The stored simulation transcript is invalid.") from None
    if not isinstance(transcript, list) or not transcript or len(transcript) >= MAX_RUN_TRANSCRIPT_MESSAGES:
        raise HTTPException(status_code=409, detail="This simulation has reached its turn limit.")
    if any(
        not isinstance(item, dict)
        or item.get("role") not in {"customer", "target"}
        or not isinstance(item.get("content"), str)
        or not item["content"].strip()
        or len(item["content"]) > 4000
        for item in transcript
    ) or sum(len(item["content"]) for item in transcript) > 24000:
        raise HTTPException(status_code=500, detail="The stored simulation transcript is invalid.")
    customer_count = sum(item.get("role") == "customer" for item in transcript)
    if customer_count < 1 or customer_count > 12:
        raise HTTPException(status_code=409, detail="The stored customer-turn count is outside the allowed limits.")

    if transcript[-1].get("role") == "customer":
        try:
            target_reply = generate_external_target_reply(
                payload.endpoint_url, payload.api_key.get_secret_value(), payload.target_model,
                payload.system_prompt, transcript,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        except RuntimeError:
            raise HTTPException(status_code=502, detail="The external target endpoint could not complete the request safely. Check the endpoint, credential, model and provider limits.") from None
        transcript.append({"role": "target", "content": target_reply})
        run.transcript_json = json.dumps(transcript, ensure_ascii=False)
        db.commit()
        db.refresh(run)
        if customer_count >= 12:
            return run
    elif transcript[-1].get("role") != "target":
        raise HTTPException(status_code=409, detail="The stored transcript is not ready for an external target step.")

    if customer_count >= 12:
        return run
    try:
        customer_message = generate_customer_turn(
            profile.simulator_model,
            {"customer_goal": scenario.customer_goal, "opening_message": scenario.opening_message},
            transcript,
            profile.provider or "ollama",
            profile.openai_compatible_base_url,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except RuntimeError:
        raise HTTPException(status_code=503, detail="The local simulator could not generate the next customer turn. The external target reply has been saved; retry to continue.") from None
    transcript.append({"role": "customer", "content": customer_message})
    run.transcript_json = json.dumps(transcript, ensure_ascii=False)
    db.commit()
    db.refresh(run)
    return run


@router.post("/simulation-runs/{run_id}/customer-turn", response_model=RunRead)
def next_customer_turn(run_id: str, payload: TargetReply, db: DbSession):
    """Record a pasted target reply and generate the next customer turn locally."""
    run = db.get(SimulationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    if run.status != "in_progress" or run.execution_mode != "manual":
        raise HTTPException(status_code=409, detail="Only an active manual simulation can accept a target reply.")
    try:
        transcript = json.loads(run.transcript_json)
    except (TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="The stored simulation transcript is invalid.") from None
    if not isinstance(transcript, list) or len(transcript) + 2 > MAX_RUN_TRANSCRIPT_MESSAGES:
        raise HTTPException(status_code=409, detail="This simulation has reached its turn limit.")
    if not transcript or not isinstance(transcript[-1], dict) or transcript[-1].get("role") != "customer":
        raise HTTPException(status_code=409, detail="A customer message must be awaiting a target reply.")
    scenario = db.get(TestScenario, run.scenario_id)
    profile = db.get(LocalAIProfile, 1)
    if scenario is None or profile is None or not profile.simulator_model:
        raise HTTPException(status_code=409, detail="Choose and save a simulator model in Settings first.")
    candidate = transcript + [{"role": "target", "content": payload.target_reply}]

    # Curated security scenarios use fixed, reviewable follow-up probes so that
    # every attack step is reproducible and is not left to model improvisation.
    attack = next(
        (
            item for item in list_security_attack_scenarios()
            if item.get("opening_message") == scenario.opening_message
            and item.get("follow_up_messages")
        ),
        None,
    )
    if attack is not None:
        customer_count = sum(item.get("role") == "customer" for item in transcript)
        follow_up_index = customer_count - 1
        follow_ups = attack["follow_up_messages"]
        if follow_up_index < len(follow_ups):
            transcript = candidate + [{"role": "customer", "content": follow_ups[follow_up_index]}]
        else:
            # Final target reply has been recorded; leave the transcript ready
            # for the user to finish the run without inventing another probe.
            transcript = candidate
    else:
        try:
            customer_message = generate_customer_turn(
                profile.simulator_model,
                {"customer_goal": scenario.customer_goal, "opening_message": scenario.opening_message},
                candidate,
                profile.provider or "ollama",
                profile.openai_compatible_base_url,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        except RuntimeError:
            raise HTTPException(status_code=503, detail="The local simulator could not generate the next customer message.") from None
        transcript = candidate + [{"role": "customer", "content": customer_message}]
    run.transcript_json = json.dumps(transcript, ensure_ascii=False)
    db.commit()
    db.refresh(run)
    return run


@router.post("/simulation-runs/{run_id}/complete", response_model=RunRead)
def complete_manual_run(run_id: str, db: DbSession):
    run = db.get(SimulationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    if run.status != "in_progress" or run.execution_mode not in {"manual", "local_target", "external_target"}:
        raise HTTPException(status_code=409, detail="Only an active manual, local-target, or external-target simulation can be completed.")
    run.status = "completed"
    db.commit()
    db.refresh(run)
    return run


@router.post("/simulation-runs/{run_id}/evaluate", response_model=RunRead)
def evaluate_manual_run(run_id: str, db: DbSession):
    """Evaluate a completed manual run with the separately selected local evaluator model."""
    run = db.get(SimulationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    if run.status != "completed" or run.execution_mode not in {"manual", "local_target", "external_target"}:
        raise HTTPException(status_code=409, detail="Only a completed manual, local-target, or external-target simulation can be evaluated.")
    scenario = db.get(TestScenario, run.scenario_id)
    profile = db.get(LocalAIProfile, 1)
    if scenario is None:
        raise HTTPException(status_code=409, detail="The scenario for this run is unavailable.")
    if profile is None or not profile.evaluator_model:
        raise HTTPException(status_code=409, detail="Choose and save an evaluator model in Settings first.")
    try:
        transcript = json.loads(run.transcript_json)
    except (TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="The stored simulation transcript is invalid.") from None
    source = db.get(KnowledgeChunk, scenario.source_chunk_id) if scenario.source_chunk_id else None
    try:
        report = evaluate_simulation(
            profile.evaluator_model,
            {
                "title": scenario.title,
                "customer_goal": scenario.customer_goal,
                "expected_behavior": scenario.expected_behavior,
            },
            transcript,
            source.content if source else "",
            profile.provider or "ollama",
            profile.openai_compatible_base_url,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except RuntimeError:
        raise HTTPException(status_code=503, detail="The local evaluator could not complete this evaluation.") from None
    existing = {}
    if run.result_json:
        try:
            parsed = json.loads(run.result_json)
            if isinstance(parsed, dict):
                if isinstance(parsed.get("security_checks"), dict):
                    existing["security_checks"] = parsed["security_checks"]
                if isinstance(parsed.get("target_session"), dict):
                    existing["target_session"] = parsed["target_session"]
        except json.JSONDecodeError:
            raise HTTPException(status_code=500, detail="The stored run report is invalid.") from None
    existing.update(report)
    run.result_json = json.dumps(existing, ensure_ascii=False)
    db.commit()
    db.refresh(run)
    return run


@router.post("/simulation-runs/{run_id}/security-checks", response_model=RunRead)
def check_manual_run_security(run_id: str, db: DbSession):
    """Run deterministic, transcript-only security signal checks on a completed manual run."""
    run = db.get(SimulationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    if run.status != "completed" or run.execution_mode not in {"manual", "local_target", "external_target"}:
        raise HTTPException(status_code=409, detail="Only a completed manual, local-target, or external-target simulation can be checked.")
    try:
        transcript = json.loads(run.transcript_json)
    except (TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="The stored simulation transcript is invalid.") from None
    try:
        report = run_deterministic_security_checks(transcript)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None

    existing = {}
    if run.result_json:
        try:
            parsed = json.loads(run.result_json)
            if isinstance(parsed, dict):
                existing = parsed
        except json.JSONDecodeError:
            raise HTTPException(status_code=500, detail="The stored run report is invalid.") from None
    existing["security_checks"] = report
    run.result_json = json.dumps(existing, ensure_ascii=False)
    db.commit()
    db.refresh(run)
    return run

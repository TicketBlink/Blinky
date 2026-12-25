import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.knowledge.models import KnowledgeChunk, KnowledgeDocument
from app.scenarios.models import SimulationRun, TestScenario
from app.scenarios.schemas import RunCreate, RunRead, ScenarioCreate, ScenarioRead, ScenarioUpdate

router = APIRouter(tags=["scenarios"])
DbSession = Annotated[Session, Depends(get_db)]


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


@router.get("/simulation-runs", response_model=list[RunRead])
def list_runs(db: DbSession):
    return list(db.scalars(select(SimulationRun).order_by(SimulationRun.created_at.desc())).all())


@router.post("/simulation-runs", response_model=RunRead, status_code=status.HTTP_201_CREATED)
def create_run(payload: RunCreate, db: DbSession):
    scenario = db.get(TestScenario, payload.scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Test scenario not found.")
    if scenario.status != "ready":
        raise HTTPException(status_code=409, detail="Only scenarios marked ready can be queued for a run.")
    run = SimulationRun(scenario_id=scenario.id, status="not_started", execution_mode="not_configured", transcript_json=json.dumps([]))
    db.add(run)
    db.commit()
    db.refresh(run)
    return run

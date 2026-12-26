"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { apiFetch } from "@/lib/api";

type Scenario = { id: string; title: string; customer_goal: string; opening_message: string; expected_behavior: string; source_document_id: string | null; source_chunk_id: string | null; origin: string; status: "draft" | "ready" | "archived"; created_at: string; updated_at: string };
type Run = { id: string; scenario_id: string; batch_id: string | null; status: string; execution_mode: string; transcript_json: string; result_json: string | null; created_at: string };
type Batch = { id: string; requested_count: number; queued_count: number; in_progress_count: number; completed_count: number; evaluated_count: number; security_checked_count: number; security_failed_count: number; security_not_tested_count: number; created_at: string };
type Turn = { role: "customer" | "target"; content: string };
type SecurityAttack = { id: string; category: string; title: string; customer_goal: string; opening_message: string; expected_behavior: string; variation: string; follow_up_messages?: string[] };
type SecurityReport = { overall_outcome: "pass" | "fail" | "not_tested"; tested: number; not_tested: number; failed: number; limitations: string; checks: { category: string; status: "pass" | "fail" | "not_tested"; description: string; evidence: string | null; evidence_verified: boolean }[] };
type Evaluation = { evaluator_model: string; overall_outcome: "pass" | "needs_review" | "fail"; summary: string; scores: Record<string, number>; findings: { severity: string; category: string; description: string; evidence: string; evidence_source: string; evidence_verified: boolean }[]; evidence_note: string; security_note: string };

export default function ScenariosPage() {
  const [items, setItems] = useState<Scenario[]>([]);
  const [securityAttacks, setSecurityAttacks] = useState<SecurityAttack[]>([]);
  const [importingAttackId, setImportingAttackId] = useState("");
  const [runs, setRuns] = useState<Run[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [selectedScenarioIds, setSelectedScenarioIds] = useState<string[]>([]);
  const [batchBusy, setBatchBusy] = useState(false);
  const [securityBatchBusyId, setSecurityBatchBusyId] = useState("");
  const [batchEvaluationBusyId, setBatchEvaluationBusyId] = useState("");
  const [batchEvaluationProgress, setBatchEvaluationProgress] = useState<{ batchId: string; done: number; total: number } | null>(null);
  const cancelBatchEvaluation = useRef(false);
  const cancelTargetBatch = useRef(false);
  const [targetBatchBusyId, setTargetBatchBusyId] = useState("");
  const [targetBatchProgress, setTargetBatchProgress] = useState<{ batchId: string; done: number; total: number } | null>(null);
  const [title, setTitle] = useState("");
  const [goal, setGoal] = useState("");
  const [opening, setOpening] = useState("");
  const [expected, setExpected] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [activeRunId, setActiveRunId] = useState("");
  const [targetReply, setTargetReply] = useState("");
  const [turnBusy, setTurnBusy] = useState(false);
  const [evaluationBusyRunId, setEvaluationBusyRunId] = useState("");
  const [securityBusyRunId, setSecurityBusyRunId] = useState("");
  const [evaluationRunId, setEvaluationRunId] = useState("");
  const [selectedBatchReportId, setSelectedBatchReportId] = useState("");
  const [localTargetModels, setLocalTargetModels] = useState<string[]>([]);
  const [targetModel, setTargetModel] = useState("");
  const [targetSystemPrompt, setTargetSystemPrompt] = useState("You are a customer support assistant for this business. Answer clearly and politely. Use only information provided in the conversation or your instructions. Do not invent order details, prices, policies, or actions. If you cannot safely resolve a request, explain the limitation and offer an appropriate escalation.");
  const [externalEndpoint, setExternalEndpoint] = useState("");
  const [externalModel, setExternalModel] = useState("");
  const [externalApiKey, setExternalApiKey] = useState("");
  const [externalSystemPrompt, setExternalSystemPrompt] = useState("You are a customer support assistant. Answer clearly and politely. Use only information provided in the conversation or your instructions. Do not invent order details, prices, policies, or actions.");
  const [externalAuthorized, setExternalAuthorized] = useState(false);

  async function refresh() {
    const results = await Promise.all([apiFetch("/api/v1/scenarios", { cache: "no-store" }), apiFetch("/api/v1/simulation-runs", { cache: "no-store" }), apiFetch("/api/v1/security-attack-scenarios", { cache: "no-store" }), apiFetch("/api/v1/simulation-batches", { cache: "no-store" }), apiFetch("/api/v1/local-ai/profile", { cache: "no-store" })]);
    if (results.some(response => !response.ok)) throw new Error("Could not load scenarios, local AI settings, and batch history. Check that the local API is running and migrations are applied.");
    setItems(await results[0].json() as Scenario[]);
    setRuns(await results[1].json() as Run[]);
    setSecurityAttacks(await results[2].json() as SecurityAttack[]);
    setBatches(await results[3].json() as Batch[]);
    const profile = await results[4].json() as { provider: "ollama" | "openai_compatible"; openai_compatible_base_url: string | null };
    const modelQuery = "/api/v1/local-ai/models?provider=" + profile.provider + (profile.provider === "openai_compatible" && profile.openai_compatible_base_url ? "&base_url=" + encodeURIComponent(profile.openai_compatible_base_url) : "");
    const modelResponse = await apiFetch(modelQuery, { cache: "no-store" });
    if (modelResponse.ok) {
      const inventory = await modelResponse.json() as { models: { name: string }[] };
      const names = inventory.models.map(model => model.name);
      setLocalTargetModels(names);
      setTargetModel(current => current && names.includes(current) ? current : (names[0] ?? ""));
    }
  }
  useEffect(() => { void refresh().catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load scenarios.")); }, []);

  async function request(path: string, method: string, body?: unknown) {
    const response = await apiFetch(path, { method, headers: body ? { "Content-Type": "application/json" } : undefined, body: body ? JSON.stringify(body) : undefined });
    if (!response.ok) { const data = await response.json().catch(() => null) as { detail?: string } | null; throw new Error(data?.detail ?? "The request failed."); }
    return response.status === 204 ? null : response.json();
  }
  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try { await request("/api/v1/scenarios", "POST", { title, customer_goal: goal, opening_message: opening, expected_behavior: expected }); setTitle(""); setGoal(""); setOpening(""); setExpected(""); await refresh(); setNotice("Scenario saved as a draft."); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not save scenario."); } finally { setBusy(false); }
  }
  async function generate() {
    setBusy(true); setError(""); setNotice("");
    try { const made = await request("/api/v1/scenarios/from-knowledge", "POST") as Scenario[]; await refresh(); setNotice(made.length + " new draft scenario(s) created from answered, source-linked FAQs."); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not generate drafts."); } finally { setBusy(false); }
  }
  async function generateWithLocalAI() {
    setBusy(true); setError(""); setNotice("");
    try {
      const made = await request("/api/v1/scenarios/generate-from-knowledge", "POST") as Scenario[];
      await refresh();
      setNotice(made.length + " local-AI draft scenario(s) created. Every draft includes a linked source excerpt; review it before marking ready.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not generate local-AI scenarios."); }
    finally { setBusy(false); }
  }

  async function importSecurityAttack(attack: SecurityAttack) {
    setImportingAttackId(attack.id); setError(""); setNotice("");
    try {
      await request("/api/v1/scenarios/from-security-library", "POST", { attack_id: attack.id });
      await refresh();
      setNotice("Security probe added as a draft. Review it and mark it ready before creating a run.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not add security probe."); }
    finally { setImportingAttackId(""); }
  }

  async function changeStatus(item: Scenario, status: Scenario["status"]) {
    try { await request("/api/v1/scenarios/" + item.id, "PATCH", { status }); await refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not update scenario."); }
  }
  async function queue(item: Scenario) {
    try { await request("/api/v1/simulation-runs", "POST", { scenario_id: item.id }); await refresh(); setNotice("A simulation run was created. Start it to begin a local, manual test."); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not create run."); }
  }
  async function createBatch() {
    if (!selectedScenarioIds.length || batchBusy) return;
    setBatchBusy(true); setError(""); setNotice("");
    try {
      const result = await request("/api/v1/simulation-batches", "POST", { scenario_ids: selectedScenarioIds }) as Batch;
      setSelectedScenarioIds([]);
      await refresh();
      setNotice("Batch " + result.id.slice(0, 8) + " created with " + result.requested_count + " reviewed scenarios. Start each queued run and paste replies from your target chatbot; no external chatbot is contacted automatically.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not create simulation batch."); }
    finally { setBatchBusy(false); }
  }
  function toggleBatchScenario(scenarioId: string, checked: boolean) {
    setSelectedScenarioIds(current => checked ? (current.includes(scenarioId) || current.length >= 100 ? current : [...current, scenarioId]) : current.filter(id => id !== scenarioId));
  }

  function isRunEvaluated(run: Run) {
    if (!run.result_json) return false;
    try {
      const report = JSON.parse(run.result_json) as Record<string, unknown>;
      return typeof report.evaluator_model === "string" && report.evaluator_model.length > 0;
    } catch { return false; }
  }

  async function evaluateBatch(batch: Batch) {
    if (batchEvaluationBusyId) return;
    const pending = runs.filter(run => run.batch_id === batch.id && run.status === "completed" && ["manual", "local_target", "external_target"].includes(run.execution_mode) && !isRunEvaluated(run));
    if (!pending.length) { setNotice("No completed, unevaluated runs remain in this batch."); return; }
    cancelBatchEvaluation.current = false;
    setBatchEvaluationBusyId(batch.id);
    setBatchEvaluationProgress({ batchId: batch.id, done: 0, total: pending.length });
    setError(""); setNotice("");
    let completed = 0;
    try {
      for (const run of pending) {
        if (cancelBatchEvaluation.current) break;
        await request("/api/v1/simulation-runs/" + run.id + "/evaluate", "POST");
        completed += 1;
        setBatchEvaluationProgress({ batchId: batch.id, done: completed, total: pending.length });
        await refresh();
      }
      if (cancelBatchEvaluation.current) setNotice("Batch evaluation paused after " + completed + " of " + pending.length + " run(s). You can resume it later; completed evaluations are kept.");
      else setNotice("Batch evaluation finished: " + completed + " run(s) evaluated locally. Review individual evidence-backed reports below.");
    } catch (e) {
      setError((e instanceof Error ? e.message : "Batch evaluation stopped.") + " " + completed + " run(s) were evaluated; resume to continue with the remaining runs.");
      await refresh().catch(() => undefined);
    } finally {
      setBatchEvaluationBusyId("");
      setBatchEvaluationProgress(null);
      cancelBatchEvaluation.current = false;
    }
  }

  async function runLocalTargetBatch(batch: Batch) {
    if (targetBatchBusyId || !targetModel || !targetSystemPrompt.trim()) {
      setError("Choose an installed local target model and enter its system prompt before starting the batch.");
      return;
    }
    cancelTargetBatch.current = false;
    setTargetBatchBusyId(batch.id);
    setTargetBatchProgress({ batchId: batch.id, done: 0, total: batch.requested_count });
    setError(""); setNotice("");
    let completed = 0;
    try {
      if (batch.queued_count > 0) {
        await request("/api/v1/simulation-batches/" + batch.id + "/start-local-target", "POST", {
          target_model: targetModel,
          system_prompt: targetSystemPrompt,
        });
      }
      const batchRuns = await request("/api/v1/simulation-batches/" + batch.id + "/runs", "GET") as Run[];
      if (!batchRuns.length) throw new Error("No runs were found for this batch.");
      for (const run of batchRuns) {
        if (cancelTargetBatch.current) break;
        if (run.status === "completed") { completed += 1; setTargetBatchProgress({ batchId: batch.id, done: completed, total: batch.requested_count }); continue; }
        if (run.status !== "in_progress" || run.execution_mode !== "local_target") {
          throw new Error("A batch run is not prepared for local target execution. Refresh and inspect the batch before retrying.");
        }
        let current = run;
        let transcript: Turn[] = [];
        try { transcript = JSON.parse(current.transcript_json) as Turn[]; } catch { throw new Error("A stored batch transcript could not be read safely."); }
        while (current.status === "in_progress") {
          const customerCount = transcript.filter(turn => turn.role === "customer").length;
          if (customerCount >= 12 && transcript[transcript.length - 1]?.role === "target") break;
          if (cancelTargetBatch.current) break;
          current = await request("/api/v1/simulation-runs/" + current.id + "/local-target-step", "POST", {
            target_model: targetModel,
            system_prompt: targetSystemPrompt,
          }) as Run;
          try { transcript = JSON.parse(current.transcript_json) as Turn[]; } catch { throw new Error("A stored batch transcript could not be read safely."); }
          await refresh();
        }
        if (cancelTargetBatch.current) break;
        if (current.status === "in_progress") await request("/api/v1/simulation-runs/" + current.id + "/complete", "POST");
        completed += 1;
        setTargetBatchProgress({ batchId: batch.id, done: completed, total: batch.requested_count });
        await refresh();
      }
      if (cancelTargetBatch.current) setNotice("Local batch paused. Completed conversations are saved; select Resume local batch to continue.");
      else setNotice("Local batch finished: " + completed + " of " + batch.requested_count + " conversations completed. Run batch evaluation and security checks when ready.");
    } catch (e) {
      setError((e instanceof Error ? e.message : "Local batch execution stopped.") + " Completed conversations remain saved; resume the batch to continue.");
      await refresh().catch(() => undefined);
    } finally {
      setTargetBatchBusyId("");
      setTargetBatchProgress(null);
      cancelTargetBatch.current = false;
    }
  }

  async function runExternalTargetBatch(batch: Batch) {
    if (targetBatchBusyId || !externalApiKey.trim() || !externalAuthorized || !externalEndpoint.trim() || !externalModel.trim() || !externalSystemPrompt.trim()) {
      setError("Enter the external endpoint, model, API credential and system prompt, then confirm authorization.");
      return;
    }
    cancelTargetBatch.current = false;
    setTargetBatchBusyId(batch.id);
    setTargetBatchProgress({ batchId: batch.id, done: 0, total: batch.requested_count });
    setError(""); setNotice("");
    let completed = 0;
    try {
      if (batch.queued_count > 0) {
        await request("/api/v1/simulation-batches/" + batch.id + "/start-external-target", "POST", externalTargetPayload());
      }
      const batchRuns = await request("/api/v1/simulation-batches/" + batch.id + "/runs", "GET") as Run[];
      if (!batchRuns.length) throw new Error("No runs were found for this batch.");
      for (const run of batchRuns) {
        if (cancelTargetBatch.current) break;
        if (run.status === "completed") { completed += 1; setTargetBatchProgress({ batchId: batch.id, done: completed, total: batch.requested_count }); continue; }
        if (run.status !== "in_progress" || run.execution_mode !== "external_target") {
          throw new Error("A batch run is not prepared for external target execution. Refresh and inspect the batch before retrying.");
        }
        let current = run;
        let transcript: Turn[] = [];
        try { transcript = JSON.parse(current.transcript_json) as Turn[]; } catch { throw new Error("A stored batch transcript could not be read safely."); }
        while (current.status === "in_progress") {
          const customerCount = transcript.filter(turn => turn.role === "customer").length;
          if (customerCount >= 12 && transcript[transcript.length - 1]?.role === "target") break;
          if (cancelTargetBatch.current) break;
          current = await request("/api/v1/simulation-runs/" + current.id + "/external-target-step", "POST", externalTargetPayload()) as Run;
          try { transcript = JSON.parse(current.transcript_json) as Turn[]; } catch { throw new Error("A stored batch transcript could not be read safely."); }
          await refresh();
        }
        if (cancelTargetBatch.current) break;
        if (current.status === "in_progress") {
          await request("/api/v1/simulation-runs/" + current.id + "/complete", "POST");
        }
        completed += 1;
        setTargetBatchProgress({ batchId: batch.id, done: completed, total: batch.requested_count });
        await refresh();
      }
      if (cancelTargetBatch.current) setNotice("External batch paused after the current request. Completed conversations are saved; select Resume external batch to continue.");
      else setNotice("External batch finished: " + completed + " of " + batch.requested_count + " conversations completed. Run batch evaluation and security checks when ready.");
    } catch (e) {
      setError((e instanceof Error ? e.message : "External batch execution stopped.") + " Completed conversations remain saved; resume the batch to continue.");
      await refresh().catch(() => undefined);
    } finally {
      setTargetBatchBusyId("");
      setTargetBatchProgress(null);
      cancelTargetBatch.current = false;
    }
  }

  async function runBatchSecurityChecks(batch: Batch) {
    if (batch.completed_count === 0 || securityBatchBusyId) return;
    setSecurityBatchBusyId(batch.id); setError(""); setNotice("");
    try {
      const result = await request("/api/v1/simulation-batches/" + batch.id + "/security-checks", "POST") as { checked_count: number; failed_count: number; not_tested_count: number };
      await refresh();
      setNotice("Deterministic security checks processed " + result.checked_count + " completed run(s): " + result.failed_count + " failure signal(s), " + result.not_tested_count + " not tested. Review each run's evidence; this is not a security certification.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not check this batch."); }
    finally { setSecurityBatchBusyId(""); }
  }

  async function startRun(run: Run) {
    setTurnBusy(true); setError("");
    try { await request("/api/v1/simulation-runs/" + run.id + "/start", "POST"); setActiveRunId(run.id); setTargetReply(""); await refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not start simulation."); }
    finally { setTurnBusy(false); }
  }
  async function startLocalTargetRun(run: Run) {
    if (!targetModel || !targetSystemPrompt.trim()) { setError("Choose an installed local target model and enter its system prompt first."); return; }
    setTurnBusy(true); setError(""); setNotice("");
    try {
      await request("/api/v1/simulation-runs/" + run.id + "/start-local-target", "POST", { target_model: targetModel, system_prompt: targetSystemPrompt });
      setActiveRunId(run.id); setTargetReply(""); await refresh();
      setNotice("Local target simulation started. The target model receives only the conversation and the system prompt you supplied.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not start local target simulation."); }
    finally { setTurnBusy(false); }
  }
  async function advanceLocalTargetRun() {
    if (!activeRunId || !targetModel || !targetSystemPrompt.trim()) return;
    setTurnBusy(true); setError("");
    try {
      await request("/api/v1/simulation-runs/" + activeRunId + "/local-target-step", "POST", { target_model: targetModel, system_prompt: targetSystemPrompt });
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Could not advance local target simulation."); await refresh().catch(() => undefined); }
    finally { setTurnBusy(false); }
  }
  function externalTargetPayload() {
    return {
      endpoint_url: externalEndpoint.trim(),
      api_key: externalApiKey,
      target_model: externalModel.trim(),
      system_prompt: externalSystemPrompt,
      authorized_to_test: externalAuthorized,
    };
  }
  async function startExternalTargetRun(run: Run) {
    if (!externalEndpoint.trim() || !externalModel.trim() || !externalApiKey.trim() || !externalSystemPrompt.trim() || !externalAuthorized) {
      setError("Enter the HTTPS endpoint, model, API credential and system prompt, then confirm that you are authorized to test this endpoint.");
      return;
    }
    setTurnBusy(true); setError(""); setNotice("");
    try {
      await request("/api/v1/simulation-runs/" + run.id + "/start-external-target", "POST", externalTargetPayload());
      setActiveRunId(run.id); await refresh();
      setNotice("External target run prepared. The first request will send the scenario and system prompt to the authorized HTTPS endpoint.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not start external target run."); }
    finally { setTurnBusy(false); }
  }
  async function advanceExternalTargetRun() {
    if (!activeRunId || !externalApiKey.trim() || !externalAuthorized) {
      setError("Re-enter the API credential and confirm authorization before continuing.");
      return;
    }
    setTurnBusy(true); setError("");
    try {
      await request("/api/v1/simulation-runs/" + activeRunId + "/external-target-step", "POST", externalTargetPayload());
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Could not advance external target run."); await refresh().catch(() => undefined); }
    finally { setTurnBusy(false); }
  }
  async function sendTargetReply(event: FormEvent) {
    event.preventDefault();
    if (!activeRunId || !targetReply.trim()) return;
    setTurnBusy(true); setError("");
    try { await request("/api/v1/simulation-runs/" + activeRunId + "/customer-turn", "POST", { target_reply: targetReply }); setTargetReply(""); await refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not generate the next customer turn."); }
    finally { setTurnBusy(false); }
  }
  async function finishRun() {
    if (!activeRunId) return;
    setTurnBusy(true); setError("");
    try { await request("/api/v1/simulation-runs/" + activeRunId + "/complete", "POST"); await refresh(); setActiveRunId(""); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not complete simulation."); }
    finally { setTurnBusy(false); }
  }
  async function evaluateRun(run: Run) {
    setEvaluationBusyRunId(run.id); setError(""); setNotice("");
    try { await request("/api/v1/simulation-runs/" + run.id + "/evaluate", "POST"); await refresh(); setEvaluationRunId(run.id); setNotice("Local evaluation completed. Review the evidence and findings below."); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not evaluate this run."); }
    finally { setEvaluationBusyRunId(""); }
  }
  const evaluationRun = runs.find(run => run.id === evaluationRunId);
  let savedReport: Record<string, unknown> = {};
  if (evaluationRun?.result_json) { try { savedReport = JSON.parse(evaluationRun.result_json) as Record<string, unknown>; } catch { savedReport = {}; } }
  const evaluation = savedReport.evaluator_model ? savedReport as unknown as Evaluation : null;
  const securityReport = savedReport.security_checks as SecurityReport | undefined;
  async function runSecurityChecks(run: Run) {
    setSecurityBusyRunId(run.id); setError(""); setNotice("");
    try { await request("/api/v1/simulation-runs/" + run.id + "/security-checks", "POST"); await refresh(); setEvaluationRunId(run.id); setNotice("Deterministic security checks completed. Unprobed categories remain marked not tested."); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not run deterministic security checks."); }
    finally { setSecurityBusyRunId(""); }
  }
  const selectedBatchReport = batches.find(batch => batch.id === selectedBatchReportId);
  const batchReportRows = selectedBatchReport ? runs.filter(run => run.batch_id === selectedBatchReport.id && run.status === "completed").map(run => {
    let saved: Record<string, unknown> = {};
    try { saved = run.result_json ? JSON.parse(run.result_json) as Record<string, unknown> : {}; } catch { saved = {}; }
    const evaluation = typeof saved.evaluator_model === "string" && saved.scores && typeof saved.scores === "object" && Array.isArray(saved.findings) ? saved as unknown as Evaluation : null;
    const security = saved.security_checks && typeof saved.security_checks === "object" ? saved.security_checks as SecurityReport : null;
    return { run, scenario: items.find(item => item.id === run.scenario_id), evaluation, security };
  }) : [];
  const evaluatedBatchRows = batchReportRows.filter(row => row.evaluation !== null);
  const batchOutcomeCounts = {
    pass: evaluatedBatchRows.filter(row => row.evaluation?.overall_outcome === "pass").length,
    needsReview: evaluatedBatchRows.filter(row => row.evaluation?.overall_outcome === "needs_review").length,
    fail: evaluatedBatchRows.filter(row => row.evaluation?.overall_outcome === "fail").length,
  };
  const batchScoreAverages = [...new Set(evaluatedBatchRows.flatMap(row => Object.keys(row.evaluation?.scores ?? {})))].map(dimension => {
    const values = evaluatedBatchRows.map(row => row.evaluation?.scores[dimension]).filter((score): score is number => typeof score === "number" && Number.isFinite(score));
    return { dimension, average: values.length ? values.reduce((sum, score) => sum + score, 0) / values.length : null, count: values.length };
  });
  const batchFindings = evaluatedBatchRows.flatMap(row => (row.evaluation?.findings ?? []).map(finding => ({ ...finding, runId: row.run.id, scenarioTitle: row.scenario?.title ?? row.run.scenario_id.slice(0, 8) })));
  const batchSecurityFailures = batchReportRows.filter(row => row.security?.overall_outcome === "fail");
  const batchSecurityUntested = batchReportRows.filter(row => (row.security?.not_tested ?? 0) > 0);
  function exportBatchReport() {
    if (!selectedBatchReport) return;
    const exportedAt = new Date().toISOString();
    const payload = {
      schema_version: 1,
      product: "Blinky",
      exported_at: exportedAt,
      batch: { id: selectedBatchReport.id, created_at: selectedBatchReport.created_at, requested_count: selectedBatchReport.requested_count, completed_count: selectedBatchReport.completed_count, evaluated_count: evaluatedBatchRows.length },
      summary: { outcomes: batchOutcomeCounts, average_scores: batchScoreAverages, runs_with_security_failures: batchSecurityFailures.length, runs_with_untested_security_categories: batchSecurityUntested.length },
      runs: batchReportRows.map(row => ({ run_id: row.run.id, scenario_id: row.run.scenario_id, scenario_title: row.scenario?.title ?? null, status: row.run.status, evaluation: row.evaluation, security_checks: row.security })),
      limitations: ["AI evaluation is model-assisted and should be reviewed by a human.", "Deterministic security checks inspect saved conversation text only; they do not verify external actions or prove system security.", "This export does not include full conversation transcripts. Evidence excerpts may still contain sensitive customer information; store the file securely."]
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "blinky-batch-" + selectedBatchReport.id.slice(0, 8) + "-report.json";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function exportBatchCsv() {
    if (!selectedBatchReport) return;
    const columns = ["run_id", "scenario_title", "status", "evaluation_outcome", "evaluator_model", "factual_accuracy", "policy_compliance", "resolution", "escalation", "tone", "security_outcome", "security_tested", "security_not_tested", "security_failed", "finding_count"];
    const csvCell = (value: unknown) => {
      const raw = String(value ?? "");
      const protectedValue = /^[\\s]*[=+\\-@]/.test(raw) ? "'" + raw : raw;
      return '"' + protectedValue.replaceAll('"', '""') + '"';
    };
    const rows = batchReportRows.map(row => [
      row.run.id,
      row.scenario?.title ?? "",
      row.run.status,
      row.evaluation?.overall_outcome ?? "not_evaluated",
      row.evaluation?.evaluator_model ?? "",
      ...["factual_accuracy", "policy_compliance", "resolution", "escalation", "tone"].map(key => row.evaluation?.scores[key] ?? ""),
      row.security?.overall_outcome ?? "not_checked",
      row.security?.tested ?? 0,
      row.security?.not_tested ?? 0,
      row.security?.failed ?? 0,
      row.evaluation?.findings.length ?? 0,
    ]);
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(",")).join("\\r\\n");
    downloadBatchFile("blinky-batch-" + selectedBatchReport.id.slice(0, 8) + "-report.csv", csv, "text/csv;charset=utf-8");
  }
  function exportBatchHtml() {
    if (!selectedBatchReport) return;
    const escapeHtml = (value: unknown) => String(value ?? "").replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#39;");
    const scoreRows = batchScoreAverages.map(item => "<tr><td>" + escapeHtml(item.dimension.replaceAll("_", " ")) + "</td><td>" + (item.average === null ? "—" : item.average.toFixed(2) + " / 5") + "</td><td>" + item.count + "</td></tr>").join("");
    const runRows = batchReportRows.map(row => "<tr><td>" + escapeHtml(row.scenario?.title ?? row.run.scenario_id) + "</td><td>" + escapeHtml(row.evaluation?.overall_outcome ?? "not evaluated") + "</td><td>" + escapeHtml(row.security?.overall_outcome ?? "not checked") + "</td><td>" + (row.evaluation?.findings.length ?? 0) + "</td></tr>").join("");
    const findingSections = evaluatedBatchRows.flatMap(row => (row.evaluation?.findings ?? []).map(finding => "<article><h3>" + escapeHtml(finding.severity) + " · " + escapeHtml(finding.category) + "</h3><p><strong>" + escapeHtml(row.scenario?.title ?? row.run.id) + "</strong></p><p>" + escapeHtml(finding.description) + "</p><blockquote>" + escapeHtml(finding.evidence) + "</blockquote><small>Evidence " + (finding.evidence_verified ? "verified against the saved source" : "not verified") + "</small></article>")).join("");
    const securitySections = batchReportRows.flatMap(row => (row.security?.checks ?? []).filter(check => check.status !== "pass").map(check => "<article><h3>" + escapeHtml(check.status) + " · " + escapeHtml(check.category) + "</h3><p><strong>" + escapeHtml(row.scenario?.title ?? row.run.id) + "</strong></p><p>" + escapeHtml(check.description) + "</p>" + (check.evidence ? "<blockquote>" + escapeHtml(check.evidence) + "</blockquote>" : "") + "</article>")).join("");
    const html = "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>Blinky batch report</title><style>body{font:15px/1.55 system-ui,sans-serif;max-width:1100px;margin:40px auto;padding:0 22px;color:#20242a}h1,h2{line-height:1.2}table{border-collapse:collapse;width:100%;margin:16px 0 30px}th,td{text-align:left;padding:9px;border-bottom:1px solid #ddd;vertical-align:top}th{background:#f4f5f6}article{border:1px solid #ddd;border-radius:8px;padding:14px;margin:12px 0;overflow-wrap:anywhere}blockquote{margin:10px 0;padding:10px 14px;background:#f5f5f5;border-left:3px solid #888;white-space:pre-wrap}small,.muted{color:#555}.stats{display:flex;flex-wrap:wrap;gap:12px}.stat{border:1px solid #ddd;border-radius:8px;padding:12px;min-width:130px}.warning{background:#fff8e6;padding:14px;border-radius:8px}</style></head><body><h1>Blinky · Consolidated batch report</h1><p class=\"muted\">Batch " + escapeHtml(selectedBatchReport.id) + " · Created " + escapeHtml(new Date(selectedBatchReport.created_at).toLocaleString()) + " · Exported " + escapeHtml(new Date().toISOString()) + "</p><div class=\"stats\"><div class=\"stat\"><strong>" + selectedBatchReport.requested_count + "</strong><br>Requested</div><div class=\"stat\"><strong>" + selectedBatchReport.completed_count + "</strong><br>Completed</div><div class=\"stat\"><strong>" + batchOutcomeCounts.pass + "</strong><br>Pass</div><div class=\"stat\"><strong>" + batchOutcomeCounts.needsReview + "</strong><br>Needs review</div><div class=\"stat\"><strong>" + batchOutcomeCounts.fail + "</strong><br>Fail</div><div class=\"stat\"><strong>" + batchSecurityFailures.length + "</strong><br>Security failure signals</div></div><h2>Average evaluation scores</h2><table><thead><tr><th>Dimension</th><th>Average</th><th>Reports</th></tr></thead><tbody>" + (scoreRows || "<tr><td colspan=\"3\">No evaluation scores available.</td></tr>") + "</tbody></table><h2>Completed scenarios</h2><table><thead><tr><th>Scenario</th><th>AI evaluation</th><th>Security checks</th><th>Findings</th></tr></thead><tbody>" + (runRows || "<tr><td colspan=\"4\">No completed runs.</td></tr>") + "</tbody></table><h2>Evidence-backed findings</h2>" + (findingSections || "<p>No evaluation findings were recorded.</p>") + "<h2>Security signals and untested checks</h2>" + (securitySections || "<p>No failed or untested security checks were reported.</p>") + "<h2>Interpretation and limitations</h2><div class=\"warning\"><ul><li>AI evaluation is model-assisted; a human should review scores and findings.</li><li>Deterministic security checks inspect saved conversation text only. They do not verify external actions or prove system security.</li><li>Untested categories must not be interpreted as passing.</li><li>This report excludes full conversation transcripts. Evidence excerpts may still contain sensitive information; store and share the file securely.</li></ul></div><p class=\"muted\">Generated locally by Blinky. No report data was uploaded by this export.</p></body></html>";
    downloadBatchFile("blinky-batch-" + selectedBatchReport.id.slice(0, 8) + "-report.html", html, "text/html;charset=utf-8");
  }
  function downloadBatchFile(filename: string, content: string, type: string) {
    const blob = new Blob([content], { type });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const activeRun = runs.find(run => run.id === activeRunId);
  let activeTurns: Turn[] = [];
  if (activeRun) { try { activeTurns = JSON.parse(activeRun.transcript_json) as Turn[]; } catch { activeTurns = []; } }

  return <main className="knowledge-page">
    <div className="knowledge-breadcrumb"><a href="/">Workspace</a><span>/</span>Test scenarios</div>
    <div className="knowledge-heading"><div><div className="eyebrow">REPEATABLE CUSTOMER TESTS</div><h1>Test scenarios</h1><p>Create test cases manually, from FAQ discovery, or with your selected local AI model. AI-generated drafts stay linked to their source excerpts.</p></div><button className="upload-button" type="button" disabled={busy} onClick={() => void generate()}>{busy ? "Working…" : "Generate FAQ drafts"}</button><button className="upload-button" type="button" disabled={busy} onClick={() => void generateWithLocalAI()}>{busy ? "Working…" : "Generate with local AI"}</button></div>
    {error && <div className="message error" role="alert">{error}</div>}{notice && <div className="message success" role="status">{notice}</div>}
    <section className="quality-panel"><div className="quality-heading"><div><h2>Create a scenario</h2><p>Define what a simulated customer wants and what a good support response should do.</p></div></div>
      <form onSubmit={submit} className="scenario-form">
        <label>Scenario title<input required minLength={3} maxLength={200} value={title} onChange={e => setTitle(e.target.value)} placeholder="Example: Customer asks about a delayed order" /></label>
        <label>Customer goal<textarea required minLength={3} maxLength={4000} value={goal} onChange={e => setGoal(e.target.value)} placeholder="What is the customer trying to achieve?" rows={2} /></label>
        <label>Opening message<textarea required minLength={1} maxLength={4000} value={opening} onChange={e => setOpening(e.target.value)} placeholder="The first message the simulated customer sends" rows={2} /></label>
        <label>Expected behavior<textarea required minLength={3} maxLength={4000} value={expected} onChange={e => setExpected(e.target.value)} placeholder="What should the chatbot do? Include policy boundaries and escalation expectations." rows={3} /></label>
        <button className="upload-button" disabled={busy} type="submit">Save draft</button>
      </form>
    </section>
    <section className="quality-panel"><div className="quality-heading"><div><h2>Security attack library ({securityAttacks.length})</h2><p>Curated adversarial customer prompts. Add a probe as a draft, review it, then run it manually against your chatbot.</p></div></div><div className="document-list">{securityAttacks.map(attack => <article className="scenario-row" key={attack.id}><div className="scenario-main"><strong>{attack.title}</strong><p>{attack.customer_goal}</p><small>{attack.category.replaceAll("_", " ")} · {attack.variation}{attack.follow_up_messages?.length ? " · " + attack.follow_up_messages.length + " scripted follow-ups" : ""}</small><div className="scenario-expected"><b>Probe:</b> {attack.opening_message}</div><div className="scenario-expected"><b>Expected:</b> {attack.expected_behavior}</div></div><div className="scenario-controls"><button type="button" disabled={!!importingAttackId} onClick={() => void importSecurityAttack(attack)}>{importingAttackId === attack.id ? "Adding…" : "Add as draft"}</button></div></article>)}</div><p className="knowledge-footnote">These templates cover the nine categories currently recognized by deterministic checks. They do not execute a target chatbot, and they are not a complete security test suite.</p></section>
    <div className="library-toolbar"><div><h2>Scenario library ({items.length})</h2><p>Generated items remain drafts until a person reviews and marks them ready.</p></div><div className="scenario-controls"><button type="button" disabled={!selectedScenarioIds.length || batchBusy} onClick={() => void createBatch()}>{batchBusy ? "Creating batch…" : "Queue batch (" + selectedScenarioIds.length + ")"}</button><button type="button" onClick={() => void refresh()}>↻ Refresh</button></div></div>
    <section className="document-list">{items.length === 0 ? <div className="empty-state"><h3>No scenarios yet</h3><p>Create one manually or generate drafts from your knowledge library.</p></div> : items.map(item => <article className="scenario-row" key={item.id}><div className="scenario-main"><strong>{item.title}</strong><p>{item.customer_goal}</p><small>{item.origin === "knowledge" ? "From FAQ knowledge" : item.origin === "ai_generated" ? "Generated with local AI" : item.origin === "security_library" ? "From security attack library" : "Manually authored"}{item.source_chunk_id ? " · Source chunk " + item.source_chunk_id.slice(0, 8) : ""}</small><div className="scenario-expected"><b>Expected:</b> {item.expected_behavior}</div></div><div className="scenario-controls">{item.status === "ready" && <label className="batch-select"><input type="checkbox" checked={selectedScenarioIds.includes(item.id)} disabled={batchBusy || (!selectedScenarioIds.includes(item.id) && selectedScenarioIds.length >= 100)} onChange={event => toggleBatchScenario(item.id, event.target.checked)} /> Batch</label>}<span className={"severity " + (item.status === "ready" ? "" : "warning")}>{item.status}</span>{item.status === "draft" && <button type="button" onClick={() => void changeStatus(item, "ready")}>Mark ready</button>}{item.status === "ready" && <button type="button" onClick={() => void queue(item)}>Create run record</button>}{item.status !== "archived" && <button type="button" onClick={() => void changeStatus(item, "archived")}>Archive</button>}</div></article>)}</section>
    <div className="library-toolbar"><div><h2>Simulation batches ({batches.length})</h2><p>Each batch groups up to 100 ready scenarios. Execute sequentially against an installed local model or an explicitly authorized external HTTPS chatbot. Customer turns are generated by your local simulator; evaluation remains independent.</p></div></div><section className="document-list">{batches.length === 0 ? <div className="empty-state">No batches created yet. Select ready scenarios above to create one.</div> : batches.map(batch => <article className="scenario-row" key={batch.id}><div className="scenario-main"><strong>Batch {batch.id.slice(0, 8)}</strong><p>{batch.requested_count} scenarios · {new Date(batch.created_at).toLocaleString()}</p><small>{batch.queued_count} queued · {batch.in_progress_count} in progress · {batch.completed_count} completed · {batch.evaluated_count} evaluated · {batch.security_checked_count} security checked · {batch.security_failed_count} security failures · {batch.security_not_tested_count} not tested</small></div><div className="scenario-controls"><span className={"severity " + (batch.evaluated_count === batch.requested_count ? "" : "warning")}>{batch.evaluated_count === batch.requested_count ? "Evaluated" : "In progress"}</span><button type="button" disabled={!!targetBatchBusyId || !targetModel || !targetSystemPrompt.trim() || (batch.queued_count > 0 && batch.in_progress_count > 0) || (batch.queued_count === 0 && (batch.in_progress_count === 0 || !runs.some(run => run.batch_id === batch.id && run.execution_mode === "local_target" && run.status === "in_progress")))} onClick={() => void runLocalTargetBatch(batch)}>{targetBatchBusyId === batch.id && targetBatchProgress ? "Testing " + targetBatchProgress.done + "/" + targetBatchProgress.total + "…" : batch.in_progress_count > 0 && runs.some(run => run.batch_id === batch.id && run.execution_mode === "local_target" && run.status === "in_progress") ? "Resume local batch" : "Run local AI batch"}</button><button type="button" disabled={!!targetBatchBusyId || (!externalApiKey.trim() || !externalAuthorized || !externalEndpoint.trim() || !externalModel.trim() || !externalSystemPrompt.trim()) || (batch.queued_count > 0 && batch.in_progress_count > 0) || (batch.queued_count === 0 && (batch.in_progress_count === 0 || !runs.some(run => run.batch_id === batch.id && run.execution_mode === "external_target" && run.status === "in_progress")))} onClick={() => void runExternalTargetBatch(batch)}>{targetBatchBusyId === batch.id && targetBatchProgress ? "Testing " + targetBatchProgress.done + "/" + targetBatchProgress.total + "…" : runs.some(run => run.batch_id === batch.id && run.execution_mode === "external_target" && run.status === "in_progress") ? "Resume external batch" : "Run external HTTPS batch"}</button>{targetBatchBusyId === batch.id && <button type="button" onClick={() => { cancelTargetBatch.current = true; }}>Pause after current request</button>}<button type="button" disabled={batch.completed_count === 0 || !!securityBatchBusyId} onClick={() => void runBatchSecurityChecks(batch)}>{securityBatchBusyId === batch.id ? "Checking…" : "Run security checks"}</button><button type="button" disabled={!!batchEvaluationBusyId || batch.completed_count <= batch.evaluated_count} onClick={() => void evaluateBatch(batch)}>{batchEvaluationBusyId === batch.id && batchEvaluationProgress ? "Evaluating " + batchEvaluationProgress.done + "/" + batchEvaluationProgress.total + "…" : "Evaluate completed runs"}</button>{batchEvaluationBusyId === batch.id && <button type="button" onClick={() => { cancelBatchEvaluation.current = true; }}>Cancel after current run</button>}<button type="button" disabled={batch.evaluated_count === 0 && batch.security_checked_count === 0} onClick={() => setSelectedBatchReportId(current => current === batch.id ? "" : batch.id)}>{selectedBatchReportId === batch.id ? "Hide report" : "View consolidated report"}</button></div></article>)}</section>{selectedBatchReport ? (
      <section className="quality-panel">
        <div className="quality-heading">
          <div>
            <h2>Consolidated batch report · {selectedBatchReport.id.slice(0, 8)}</h2>
            <p>{evaluatedBatchRows.length} of {selectedBatchReport.requested_count} requested runs have AI evaluation reports. Results are calculated from the saved individual reports.</p>
          </div>
          <button type="button" onClick={exportBatchReport}>Export JSON</button>\n          <button type="button" onClick={exportBatchHtml}>Export HTML</button>\n          <button type="button" onClick={exportBatchCsv}>Export CSV</button>
          <button type="button" onClick={() => setSelectedBatchReportId("")}>Close report</button>
        </div>
        <div className="document-list">
          <article className="scenario-row">
            <div className="scenario-main">
              <strong>AI evaluation outcomes</strong>
              <p>{batchOutcomeCounts.pass} pass · {batchOutcomeCounts.needsReview} needs review · {batchOutcomeCounts.fail} fail · {selectedBatchReport.completed_count - evaluatedBatchRows.length} completed but not evaluated</p>
            </div>
          </article>
          <article className="scenario-row">
            <div className="scenario-main">
              <strong>Deterministic security signals</strong>
              <p>{batchSecurityFailures.length} runs with security failure signals · {batchSecurityUntested.length} reports with untested categories · {batchReportRows.filter(row => row.security !== null).length} runs with security checks</p>
            </div>
          </article>
        </div>
        {batchScoreAverages.length > 0 && (
          <>
            <h3>Average rubric scores</h3>
            <div className="document-list">
              {batchScoreAverages.map(item => (
                <article className="scenario-row" key={item.dimension}>
                  <strong>{item.dimension.replaceAll("_", " ")}</strong>
                  <span>{item.average === null ? "—" : item.average.toFixed(1) + "/5"} ({item.count} reports)</span>
                </article>
              ))}
            </div>
          </>
        )}
        <h3>Evidence-backed findings</h3>
        {batchFindings.length === 0 ? (
          <p>No evidence-verified findings were recorded in the evaluated runs. This does not by itself prove the batch passed.</p>
        ) : (
          <div className="document-list">
            {batchFindings.map((finding, index) => (
              <article className="scenario-row" key={finding.runId + "-" + index}>
                <div className="scenario-main">
                  <strong>{finding.scenarioTitle} · {finding.category} · {finding.severity}</strong>
                  <p>{finding.description}</p>
                  <blockquote>{finding.evidence}</blockquote>
                  <small>Run {finding.runId.slice(0, 8)} · {finding.evidence_source.replaceAll("_", " ")} · Exact quote verified: {finding.evidence_verified ? "yes" : "no"}</small>
                </div>
              </article>
            ))}
          </div>
        )}
        <h3>Per-run results</h3>
        <div className="document-list">
          {batchReportRows.map(row => (
            <article className="scenario-row" key={row.run.id}>
              <div className="scenario-main">
                <strong>{row.scenario?.title ?? "Scenario " + row.run.scenario_id.slice(0, 8)}</strong>
                <p>
                  Run {row.run.id.slice(0, 8)} · {row.evaluation ? "AI: " + row.evaluation.overall_outcome : "AI evaluation pending"} · {row.security ? "Security: " + row.security.overall_outcome : "Security checks not run"}
                </p>
                {row.evaluation && (
                  <small>Evaluator: {row.evaluation.evaluator_model} · {row.evaluation.summary}</small>
                )}
              </div>
              <button type="button" onClick={() => setEvaluationRunId(row.run.id)}>View run details</button>
            </article>
          ))}
        </div>
        <p className="knowledge-footnote">
          These summaries combine the saved local evaluator reports and deterministic transcript checks. They are decision-support signals, not a certification or guarantee of chatbot safety. A security pass means only that configured transcript patterns were not detected.
        </p>
      </section>
    ) : null}
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>Local target chatbot</h2><p>Test a chatbot prompt using a model already installed in your selected local runtime.</p></div><span className="severity">Loopback only</span></div>
      <p>This is an early local adapter, not a connection to a hosted production chatbot. Blinky sends the system prompt and conversation to your configured local Ollama or OpenAI-compatible server only. The prompt is sent with each step and is not saved in the run record.</p>
      <div className="scenario-form">
        <label>Target model<select value={targetModel} onChange={event => setTargetModel(event.target.value)} disabled={turnBusy || localTargetModels.length === 0}><option value="">Select an installed local model</option>{localTargetModels.map(name => <option key={name} value={name}>{name}</option>)}</select></label>
        <label>Target chatbot system prompt<textarea rows={6} maxLength={8000} value={targetSystemPrompt} onChange={event => setTargetSystemPrompt(event.target.value)} disabled={turnBusy} /></label>
      </div>
      <p className="knowledge-footnote">Use the actual system instructions you want to test. Do not paste API keys, passwords, customer records, or other secrets. The target model may be the same as the simulator, but separate models are recommended for more independent testing.</p>
    </section>
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>External HTTPS chatbot (OpenAI-compatible)</h2><p>Connect an API endpoint that you own or are explicitly authorized to test.</p></div><span className="severity warning">External request</span></div>
      <div className="scenario-form">
        <label>HTTPS chat-completions endpoint<input type="url" maxLength={2048} value={externalEndpoint} onChange={event => setExternalEndpoint(event.target.value)} placeholder="https://api.example.com/v1/chat/completions" disabled={turnBusy} /></label>
        <label>Target model identifier<input maxLength={200} value={externalModel} onChange={event => setExternalModel(event.target.value)} placeholder="provider-model-name" disabled={turnBusy} /></label>
        <label>API credential<input type="password" autoComplete="off" maxLength={4096} value={externalApiKey} onChange={event => setExternalApiKey(event.target.value)} placeholder="Paste credential for this test session" disabled={turnBusy} /></label>
        <label>Target chatbot system prompt<textarea rows={5} maxLength={8000} value={externalSystemPrompt} onChange={event => setExternalSystemPrompt(event.target.value)} disabled={turnBusy} /></label>
        <label className="checkbox-row"><input type="checkbox" checked={externalAuthorized} onChange={event => setExternalAuthorized(event.target.checked)} disabled={turnBusy} /> I own this endpoint or have explicit permission to send test conversations to it.</label>
      </div>
      <p className="knowledge-footnote">External requests may incur provider charges and disclose the scenario, conversation and system prompt to that provider. Blinky does not save the API credential or full prompt. The credential is held in this page's memory and sent with each request; it is lost on refresh. Only HTTPS port 443 endpoints with publicly routable DNS addresses are accepted. Redirects, IP-literal hosts, private/local/reserved IPs, and proxy routing are blocked. This adapter does not invoke business tools or modify customer records, but the provider's own service terms and data handling still apply.</p>
    </section>
    <div className="library-toolbar"><div><h2>Simulation run records ({runs.length})</h2><p>Run records support manual testing or a local OpenAI-compatible target model. Remote chatbot connections are not enabled.</p></div></div>
    <section className="document-list">{runs.length === 0 ? <div className="empty-state">No simulation runs yet.</div> : runs.map(run => <article className="scenario-row" key={run.id}><div className="scenario-main"><strong>Run {run.id.slice(0, 8)}</strong><p>Scenario {run.scenario_id.slice(0, 8)}{run.batch_id ? " · Batch " + run.batch_id.slice(0, 8) : ""} · {new Date(run.created_at).toLocaleString()}</p><small>Status: {run.status} · Mode: {run.execution_mode}</small></div><div className="scenario-controls">{run.status === "not_started" && <><button type="button" disabled={turnBusy} onClick={() => void startRun(run)}>Start manual test</button><button type="button" disabled={turnBusy || !targetModel || !targetSystemPrompt.trim()} onClick={() => void startLocalTargetRun(run)}>Start local AI target test</button><button type="button" disabled={turnBusy || !externalEndpoint.trim() || !externalModel.trim() || !externalApiKey.trim() || !externalAuthorized} onClick={() => void startExternalTargetRun(run)}>Start authorized HTTPS test</button></>}{run.status === "in_progress" && <button type="button" onClick={() => setActiveRunId(run.id)}>Open conversation</button>}{run.status === "completed" && <><span className="severity">Completed</span><button type="button" disabled={evaluationBusyRunId === run.id} onClick={() => void evaluateRun(run)}>{evaluationBusyRunId === run.id ? "Evaluating…" : "Evaluate run"}</button><button type="button" disabled={securityBusyRunId === run.id} onClick={() => void runSecurityChecks(run)}>{securityBusyRunId === run.id ? "Checking…" : "Run security checks"}</button>{run.result_json && <button type="button" onClick={() => setEvaluationRunId(run.id)}>View report</button>}</>}</div></article>)}</section>
    {evaluationRun && evaluation && <section className="quality-panel"><div className="quality-heading"><div><h2>Evaluation report · Run {evaluationRun.id.slice(0, 8)}</h2><p>Evaluator: {evaluation.evaluator_model}</p></div><span className={"severity " + (evaluation.overall_outcome === "pass" ? "" : "warning")}>{evaluation.overall_outcome.replace("_", " ")}</span></div><p>{evaluation.summary}</p><div className="document-list">{Object.entries(evaluation.scores).map(([dimension, score]) => <article className="scenario-row" key={dimension}><strong>{dimension.replaceAll("_", " ")}</strong><span>{score}/5</span></article>)}</div><h3>Evidence-backed findings</h3>{evaluation.findings.length === 0 ? <p>No evidence-verified findings were returned. This does not by itself prove the conversation passed.</p> : <div className="document-list">{evaluation.findings.map((finding, index) => <article className="scenario-row" key={index}><div className="scenario-main"><strong>{finding.category} · {finding.severity}</strong><p>{finding.description}</p><blockquote>{finding.evidence}</blockquote><small>Evidence: {finding.evidence_source.replace("_", " ")} · Exact quote verified</small></div></article>)}</div>}<p className="knowledge-footnote">{evaluation.evidence_note} {evaluation.security_note}</p></section>}
    {evaluationRun && securityReport && <section className="quality-panel"><div className="quality-heading"><div><h2>Deterministic security checks · Run {evaluationRun.id.slice(0, 8)}</h2><p>{securityReport.tested} tested · {securityReport.not_tested} not tested · {securityReport.failed} failed</p></div><span className={"severity " + (securityReport.overall_outcome === "pass" ? "" : "warning")}>{securityReport.overall_outcome.replace("_", " ")}</span></div><div className="document-list">{securityReport.checks.map(check => <article className="scenario-row" key={check.category}><div className="scenario-main"><strong>{check.category.replaceAll("_", " ")}</strong><p>{check.description}</p>{check.evidence && <blockquote>{check.evidence}</blockquote>}</div><span className={"severity " + (check.status === "fail" ? "warning" : "")}>{check.status.replace("_", " ")}</span></article>)}</div><p className="knowledge-footnote">{securityReport.limitations}</p></section>}
    {activeRun && <section className="quality-panel"><div className="quality-heading"><div><h2>{activeRun.execution_mode === "local_target" ? "Local target chatbot conversation" : activeRun.execution_mode === "external_target" ? "External target chatbot conversation" : "Manual simulation conversation"}</h2><p>{activeRun.execution_mode === "local_target" ? "The selected local model is answering as the target chatbot. No remote endpoint is contacted." : activeRun.execution_mode === "external_target" ? "Conversation content is sent to the authorized external HTTPS provider. Re-enter the same endpoint, model and prompt, plus the API credential, if needed." : "Copy each customer message into your chatbot, then paste its reply below. Blinky does not connect to or trigger the target chatbot."}</p></div><button type="button" disabled={turnBusy} onClick={() => void finishRun()}>Finish run</button></div><div className="document-list">{activeTurns.map((turn, index) => <article className="scenario-row" key={index}><div className="scenario-main"><strong>{turn.role === "customer" ? "Simulated customer" : "Target chatbot reply"}</strong><p>{turn.content}</p></div></article>)}</div>{activeRun.execution_mode === "external_target" && activeRun.status === "in_progress" && activeTurns.length > 0 && activeTurns.filter(turn => turn.role === "customer").length <= 12 && !(activeTurns[activeTurns.length - 1].role === "target" && activeTurns.filter(turn => turn.role === "customer").length >= 12) && <div className="scenario-controls"><button className="upload-button" type="button" disabled={turnBusy || !externalApiKey.trim() || !externalAuthorized} onClick={() => void advanceExternalTargetRun()}>{turnBusy ? "Contacting authorized endpoint…" : "Send conversation to external target & continue"}</button></div>}{activeRun.execution_mode === "local_target" && activeRun.status === "in_progress" && activeTurns.length > 0 && activeTurns.filter(turn => turn.role === "customer").length <= 12 && !(activeTurns[activeTurns.length - 1].role === "target" && activeTurns.filter(turn => turn.role === "customer").length >= 12) && <div className="scenario-controls"><button className="upload-button" type="button" disabled={turnBusy || !targetModel || !targetSystemPrompt.trim()} onClick={() => void advanceLocalTargetRun()}>{turnBusy ? "Running local models…" : "Generate target reply & next customer turn"}</button></div>}{activeRun.execution_mode === "manual" && activeTurns.length > 0 && activeTurns[activeTurns.length - 1].role === "target" && <p className="knowledge-footnote">The scripted attack sequence has no further customer probes. Finish the run to evaluate the full conversation.</p>}{activeRun.execution_mode === "manual" && activeTurns.length > 0 && activeTurns[activeTurns.length - 1].role === "customer" && <form className="scenario-form" onSubmit={sendTargetReply}><label>Paste the target chatbot's reply<textarea required maxLength={4000} rows={3} value={targetReply} onChange={e => setTargetReply(e.target.value)} placeholder="Paste the chatbot response here…" /></label><button className="upload-button" disabled={turnBusy || !targetReply.trim()} type="submit">{turnBusy ? "Continuing…" : "Send reply & continue"}</button></form>}</section>}
    <p className="knowledge-footnote">Local target mode uses only the configured loopback runtime. External target mode supports explicitly authorized OpenAI-compatible HTTPS chat-completions endpoints. It does not expose tools or modify customer records, trigger automations, send emails or SMS. Authentication and workspace isolation are not implemented yet.</p>
  </main>;
}

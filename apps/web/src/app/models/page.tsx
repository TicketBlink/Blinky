"use client";
import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

type Model = { name: string; size_bytes: number | null; modified_at: string | null; digest: string | null };
type Inventory = { available: boolean; models: Model[]; message: string };
type Profile = { simulator_model: string | null; evaluator_model: string | null };
type TestResult = { success: boolean; model: string; response: string; duration_ms: number; expected_text: string; matched: boolean };

function formatBytes(value: number | null) {
  if (value === null) return "Size unavailable";
  if (value < 1024 ** 3) return (value / 1024 ** 2).toFixed(0) + " MB";
  return (value / 1024 ** 3).toFixed(1) + " GB";
}

export default function ModelsPage() {
  const [inventory, setInventory] = useState<Inventory | null>(null);
  const [profile, setProfile] = useState<Profile>({ simulator_model: null, evaluator_model: null });
  const [simulator, setSimulator] = useState("");
  const [evaluator, setEvaluator] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [testResult, setTestResult] = useState<TestResult | null>(null);

  async function refresh() {
    setLoading(true); setError(""); setNotice("");
    try {
      const [modelsResponse, profileResponse] = await Promise.all([
        apiFetch("/api/v1/local-ai/models", { cache: "no-store" }),
        apiFetch("/api/v1/local-ai/profile", { cache: "no-store" }),
      ]);
      if (!modelsResponse.ok || !profileResponse.ok) throw new Error("Could not load installed models and role assignments.");
      const models = await modelsResponse.json() as Inventory;
      const roles = await profileResponse.json() as Profile;
      setInventory(models); setProfile(roles);
      setSimulator(roles.simulator_model ?? ""); setEvaluator(roles.evaluator_model ?? "");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not load model management."); }
    finally { setLoading(false); }
  }
  useEffect(() => { void refresh(); }, []);

  async function testModel(model: string) {
    setBusy("test:" + model); setError(""); setNotice(""); setTestResult(null);
    try {
      const response = await apiFetch("/api/v1/local-ai/test", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model }) });
      const data = await response.json() as TestResult & { detail?: string };
      if (!response.ok) throw new Error(data.detail ?? "Model test failed.");
      setTestResult(data);
      setNotice(data.matched ? "Model loaded and returned the expected test response." : "Model loaded successfully, but its response differed from the exact test phrase. Review the response before assigning it.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Model test failed."); }
    finally { setBusy(""); }
  }

  async function saveRoles() {
    if (!simulator || !evaluator) return;
    setBusy("save"); setError(""); setNotice("");
    try {
      const response = await apiFetch("/api/v1/local-ai/profile", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ simulator_model: simulator, evaluator_model: evaluator }) });
      const data = await response.json() as Profile & { detail?: string };
      if (!response.ok) throw new Error(data.detail ?? "Could not save model roles.");
      setProfile(data); setNotice("Both models were checked and the simulator/evaluator roles were saved.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not save model roles."); }
    finally { setBusy(""); }
  }

  async function removeModel(model: Model) {
    if (busy) return;
    const confirmed = window.confirm(`Remove ${model.name} from Ollama? This deletes the local model files and cannot be undone. Your Blinky documents and test results are not affected.`);
    if (!confirmed) return;
    setBusy("delete:" + model.name); setError(""); setNotice(""); setTestResult(null);
    try {
      const response = await apiFetch("/api/v1/local-ai/models", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model: model.name, confirm_delete: true }) });
      const data = await response.json() as { message?: string; detail?: string };
      if (!response.ok) throw new Error(data.detail ?? "Could not remove this model.");
      setNotice(data.message ?? "Model removed.");
      await refresh();
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not remove model."); }
    finally { setBusy(""); }
  }

  const models = inventory?.models ?? [];
  const installed = new Set(models.map(model => model.name));
  return <main className="knowledge-page">
    <div className="knowledge-breadcrumb"><a href="/">Workspace</a><span>/</span><a href="/settings">Settings</a><span>/</span>Model management</div>
    <div className="knowledge-heading"><div><div className="eyebrow">LOCAL AI RUNTIME</div><h1>Model management</h1><p>Inspect, test, assign and safely remove models stored by your local Ollama installation.</p></div><button className="upload-button" type="button" disabled={loading || Boolean(busy)} onClick={() => void refresh()}>{loading ? "Refreshing…" : "Refresh models"}</button></div>
    {error && <div className="message error" role="alert">{error}</div>}
    {notice && <div className="message success" role="status">{notice}</div>}
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>Runtime inventory</h2><p>{inventory?.message ?? (loading ? "Checking Ollama…" : "Runtime information unavailable.")}</p></div><span className={"severity " + (inventory?.available ? "" : "warning")}>{loading ? "Checking" : inventory?.available ? "Connected" : "Unavailable"}</span></div>
      <div className="scenario-expected"><b>Installed models:</b> {models.length}</div>
      {!loading && inventory?.available && models.length === 0 && <p>No models are installed. Visit <a href="/onboarding">first-launch setup</a> to choose a recommended model.</p>}
      {!loading && inventory && !inventory.available && <p>Start Ollama and refresh. Blinky does not fall back to a cloud model.</p>}
    </section>
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>Model roles</h2><p>Before saving, Blinky runs a local smoke test against each distinct selected model. A failed model-load check prevents the assignment.</p></div></div>
      <div className="scenario-form">
        <label>Customer simulator<select value={simulator} onChange={event => setSimulator(event.target.value)} disabled={!inventory?.available || Boolean(busy)}><option value="">Select an installed model</option>{models.map(model => <option key={model.name} value={model.name}>{model.name}</option>)}</select></label>
        <label>Response evaluator<select value={evaluator} onChange={event => setEvaluator(event.target.value)} disabled={!inventory?.available || Boolean(busy)}><option value="">Select an installed model</option>{models.map(model => <option key={model.name} value={model.name}>{model.name}</option>)}</select></label>
        <button className="upload-button" type="button" disabled={!simulator || !evaluator || Boolean(busy) || !inventory?.available} onClick={() => void saveRoles()}>{busy === "save" ? "Testing & saving…" : "Test & save roles"}</button>
      </div>
      {simulator && evaluator && simulator === evaluator && <p className="knowledge-footnote">Both roles use the same model. A separate evaluator can reduce self-evaluation bias.</p>}
      <p className="knowledge-footnote">Changing role assignments is required before removing a model currently in use. Blinky will never automatically delete an assigned model.</p>
    </section>
    <div className="library-toolbar"><div><h2>Installed models ({models.length})</h2><p>Storage sizes come from Ollama's local inventory.</p></div></div>
    <section className="document-list">
      {models.map(model => {
        const simulatorAssigned = profile.simulator_model === model.name;
        const evaluatorAssigned = profile.evaluator_model === model.name;
        const assigned = simulatorAssigned || evaluatorAssigned;
        return <article className="scenario-row" key={model.digest ?? model.name}>
          <div className="scenario-main"><strong>{model.name}</strong><p>{formatBytes(model.size_bytes)}</p><small>{model.modified_at ? "Updated " + new Date(model.modified_at).toLocaleString() : "Update date unavailable"}</small>
            <div className="scenario-expected">{simulatorAssigned ? "Customer simulator" : ""}{simulatorAssigned && evaluatorAssigned ? " · " : ""}{evaluatorAssigned ? "Response evaluator" : ""}{!assigned ? "Not assigned to a role" : ""}</div>
          </div>
          <div className="scenario-actions"><button className="upload-button" type="button" disabled={Boolean(busy)} onClick={() => void testModel(model.name)}>{busy === "test:" + model.name ? "Testing…" : "Test model"}</button><button className="upload-button" type="button" disabled={Boolean(busy) || assigned} title={assigned ? "Assign another model to both roles before removal" : "Remove local model files"} onClick={() => void removeModel(model)}>{busy === "delete:" + model.name ? "Removing…" : assigned ? "In use" : "Remove model"}</button></div>
        </article>;
      })}
    </section>
    {testResult && <section className="quality-panel"><div className="quality-heading"><div><h2>Smoke-test result</h2><p>{testResult.model} · {testResult.duration_ms} ms</p></div><span className={"severity " + (testResult.matched ? "" : "warning")}>{testResult.matched ? "Exact match" : "Model responded"}</span></div><p>{testResult.response || "The model returned an empty response."}</p><small>Expected phrase: {testResult.expected_text}</small></section>}
    <p className="knowledge-footnote">Model removal affects only Ollama's local model files. It does not delete Blinky's knowledge library, scenarios, transcripts, reports or backups. Removing a model may require downloading it again later.</p>
  </main>;
}

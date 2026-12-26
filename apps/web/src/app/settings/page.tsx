"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

type LocalModel = { name: string; size_bytes: number | null; modified_at: string | null; digest: string | null };
type RuntimeResult = { available: boolean; runtime: string; models: LocalModel[]; message: string };
type RuntimeDiagnostics = { status: string; executable_detected: boolean; server_reachable: boolean; version: string | null; model_count: number; message: string };
type ModelTest = { success: boolean; model: string; response: string; duration_ms: number; expected_text: string; matched: boolean };
type ModelProfile = { simulator_model: string | null; evaluator_model: string | null; provider: "ollama" | "openai_compatible"; openai_compatible_base_url: string | null };

function formatBytes(value: number | null) {
  if (value === null) return "Size unavailable";
  if (value < 1024 ** 3) return (value / 1024 ** 2).toFixed(0) + " MB";
  return (value / 1024 ** 3).toFixed(1) + " GB";
}

export default function SettingsPage() {
  const [result, setResult] = useState<RuntimeResult | null>(null);
  const [diagnostics, setDiagnostics] = useState<RuntimeDiagnostics | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [testing, setTesting] = useState("");
  const [testResult, setTestResult] = useState<ModelTest | null>(null);
  const [simulatorModel, setSimulatorModel] = useState("");
  const [evaluatorModel, setEvaluatorModel] = useState("");
  const [provider, setProvider] = useState<"ollama" | "openai_compatible">("ollama");
  const [compatibleBaseUrl, setCompatibleBaseUrl] = useState("http://localhost:1234/v1");
  const [savingRoles, setSavingRoles] = useState(false);
  const [roleNotice, setRoleNotice] = useState("");
  const [backupBusy, setBackupBusy] = useState(false);
  const [backupNotice, setBackupNotice] = useState("");
  const [restoreFile, setRestoreFile] = useState<File | null>(null);
  const [restoreBusy, setRestoreBusy] = useState(false);
  const [restoreNotice, setRestoreNotice] = useState("");

  async function refresh(useCurrentSelection = false) {
    setBusy(true); setError("");
    try {
      const [profileResponse, diagnosticsResponse] = await Promise.all([
        apiFetch("/api/v1/local-ai/profile", { cache: "no-store" }),
        apiFetch("/api/v1/local-ai/diagnostics", { cache: "no-store" }),
      ]);
      if (!profileResponse.ok || !diagnosticsResponse.ok) throw new Error("Could not load local AI settings. Make sure the latest database migrations are applied.");
      const profile = await profileResponse.json() as ModelProfile;
      const selectedProvider = useCurrentSelection ? provider : (profile.provider ?? "ollama");
      const selectedBaseUrl = useCurrentSelection ? compatibleBaseUrl : (profile.openai_compatible_base_url ?? "http://localhost:1234/v1");
      const modelsResponse = await apiFetch("/api/v1/local-ai/models?provider=" + selectedProvider + (selectedProvider === "openai_compatible" ? "&base_url=" + encodeURIComponent(selectedBaseUrl) : ""), { cache: "no-store" });
      if (!modelsResponse.ok) throw new Error("Could not discover models from the selected local runtime.");
      const models = await modelsResponse.json() as RuntimeResult;
      const runtimeDiagnostics = await diagnosticsResponse.json() as RuntimeDiagnostics;
      setDiagnostics(runtimeDiagnostics);
      const selectionChanged = (profile.provider ?? "ollama") !== selectedProvider
        || (profile.openai_compatible_base_url ?? null) !== (selectedProvider === "openai_compatible" ? selectedBaseUrl : null);
      setProvider(selectedProvider); setCompatibleBaseUrl(selectedBaseUrl);
      setResult(models);
      setSimulatorModel(selectionChanged ? "" : (profile.simulator_model ?? ""));
      setEvaluatorModel(selectionChanged ? "" : (profile.evaluator_model ?? ""));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not check the local AI runtime.");
    } finally { setBusy(false); }
  }
  useEffect(() => { void refresh(); }, []);

  async function saveRoles() {
    setSavingRoles(true); setError(""); setRoleNotice("");
    try {
      const response = await apiFetch("/api/v1/local-ai/profile", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ simulator_model: simulatorModel, evaluator_model: evaluatorModel, provider, openai_compatible_base_url: provider === "openai_compatible" ? compatibleBaseUrl : null }) });
      const data = await response.json() as ModelProfile | { detail?: string };
      if (!response.ok) throw new Error("detail" in data ? data.detail ?? "Could not save model roles." : "Could not save model roles.");
      setRoleNotice("Simulator and evaluator model roles saved locally.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not save model roles."); }
    finally { setSavingRoles(false); }
  }

  async function downloadBackup() {
    setBackupBusy(true); setError(""); setBackupNotice("");
    try {
      const response = await apiFetch("/api/v1/desktop/backup", { method: "GET", cache: "no-store" });
      if (!response.ok) {
        const data = await response.json().catch(() => null) as { detail?: string } | null;
        throw new Error(data?.detail ?? "Could not create a backup.");
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "blinky-backup.zip";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setBackupNotice("Backup created. Store the ZIP somewhere separate and secure.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not create a backup.");
    } finally {
      setBackupBusy(false);
    }
  }

  async function uploadRestore() {
    if (!restoreFile) return;
    setRestoreBusy(true); setError(""); setRestoreNotice("");
    try {
      const form = new FormData();
      form.append("file", restoreFile);
      const response = await apiFetch("/api/v1/desktop/restore", { method: "POST", body: form });
      const data = await response.json().catch(() => null) as { detail?: string; message?: string } | null;
      if (!response.ok) throw new Error(data?.detail ?? "Could not validate this backup.");
      setRestoreNotice(data?.message ?? "Backup validated. Close and reopen Blinky to apply it.");
      setRestoreFile(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not validate this backup.");
    } finally {
      setRestoreBusy(false);
    }
  }

  async function testModel(model: string) {
    setTesting(model); setError(""); setTestResult(null);
    try {
      const response = await apiFetch("/api/v1/local-ai/test", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model, provider, base_url: provider === "openai_compatible" ? compatibleBaseUrl : null }) });
      const data = await response.json() as ModelTest | { detail?: string };
      if (!response.ok) throw new Error("detail" in data ? data.detail ?? "The model test failed." : "The model test failed.");
      setTestResult(data as ModelTest);
    } catch (e) { setError(e instanceof Error ? e.message : "The model test failed."); }
    finally { setTesting(""); }
  }

  return <main className="knowledge-page">
    <div className="knowledge-breadcrumb"><a href="/">Workspace</a><span>/</span>Settings</div>
    <div className="knowledge-heading"><div><div className="eyebrow">LOCAL MODEL CONFIGURATION</div><h1>Settings</h1><p>Connect Blinky to an AI runtime running on infrastructure you control.</p><a href="/models">Ollama model downloads →</a></div><button className="upload-button" type="button" disabled={busy} onClick={() => void refresh()}>{busy ? "Checking…" : "Refresh runtime"}</button></div>
    {error && <div className="message error" role="alert">{error}</div>}
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>Data backup</h2><p>Export your local database, knowledge documents, scenarios, transcripts, and evaluation reports to a ZIP file.</p></div></div>
      <button className="upload-button" type="button" disabled={backupBusy} onClick={() => void downloadBackup()}>{backupBusy ? "Creating backup…" : "Download backup"}</button>
      {backupNotice && <p className="message success" role="status">{backupNotice}</p>}
      <div className="scenario-form">
        <label>Restore from a Blinky backup<input type="file" accept=".zip,application/zip" disabled={restoreBusy} onChange={event => setRestoreFile(event.target.files?.[0] ?? null)} /></label>
        <button className="upload-button" type="button" disabled={!restoreFile || restoreBusy} onClick={() => void uploadRestore()}>{restoreBusy ? "Validating backup…" : "Validate & prepare restore"}</button>
      </div>
      {restoreNotice && <p className="message success" role="status">{restoreNotice}</p>}
      <p className="knowledge-footnote">Backups contain sensitive business information. Restore first validates the archive and stages it locally; close and reopen Blinky to apply it. Before replacing existing data, Blinky attempts to keep a pre-restore backup in its local app-data folder. Keep your own separate backup too. Ollama model files are not included.</p>
    </section>
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>Local AI runtime</h2><p>Reuse models already installed in Ollama, LM Studio, Jan or another OpenAI-compatible local server.</p></div><span className={"severity " + (result?.available ? "" : "warning")}>{busy ? "Checking" : result?.available ? "Connected" : "Not responding"}</span></div>
      <p>{busy ? "Checking the selected local runtime…" : result?.message ?? "No runtime result."}</p><p>Already have a local model? Start its runtime, select the matching provider, enter its local server address if needed, and choose <b>Discover installed models</b>. Blinky reuses listed models; it does not reinstall or duplicate model files.</p>
      <div className="scenario-form">
        <label>Runtime provider<select value={provider} disabled={savingRoles || busy} onChange={event => { setProvider(event.target.value as "ollama" | "openai_compatible"); setResult(null); }}>
          <option value="ollama">Ollama</option>
          <option value="openai_compatible">OpenAI-compatible local server (LM Studio, Jan, llama.cpp)</option>
        </select></label>
        {provider === "openai_compatible" && <label>Local server address<input type="url" value={compatibleBaseUrl} maxLength={500} placeholder="http://localhost:1234/v1" onChange={event => setCompatibleBaseUrl(event.target.value)} /></label>}
        <button className="upload-button" type="button" disabled={busy || (provider === "openai_compatible" && !compatibleBaseUrl.trim())} onClick={() => void refresh(true)}>Discover installed models</button>
      </div>
      {provider === "openai_compatible" && <p className="knowledge-footnote">Common defaults: LM Studio http://localhost:1234/v1 · Jan http://localhost:1337/v1 · llama.cpp http://localhost:8080/v1. Start the server in its application and enable its local API server first. Blinky only connects to loopback addresses; remote URLs are rejected. API keys are not required or stored.</p>}
      {provider === "ollama" && <div className="scenario-expected"><b>Configured address:</b> http://localhost:11434</div>}
      {provider === "ollama" && <div className="scenario-expected"><b>Installation:</b> {diagnostics?.executable_detected ? "Ollama command detected on the API process PATH." : "Ollama command not found on the API process PATH (GUI-only installations may not be detected)."}</div>}
      {provider === "ollama" && <div className="scenario-expected"><b>Server version:</b> {diagnostics?.version ?? "Not available"} · <b>Installed models:</b> {diagnostics?.model_count ?? 0}</div>}{provider === "openai_compatible" && <div className="scenario-expected"><b>Models discovered:</b> {result?.models.length ?? 0}</div>}
      {provider === "ollama" && <p>If you do not have Ollama, you can get it from the <a href="https://ollama.com/download" target="_blank" rel="noreferrer">official website</a>. Blinky does not silently install software or download large model files.</p>}
      {provider === "ollama" && !busy && diagnostics?.server_reachable && diagnostics.model_count === 0 && <p className="message">Ollama is running, but no models are installed. Install a model through Ollama before selecting model roles.</p>}
    </section>
    <section className="quality-panel"><div className="quality-heading"><div><h2>Model roles</h2><p>Choose separate local models for customer simulation and independent evaluation.</p></div></div><p className="knowledge-footnote">Each distinct selected model is smoke-tested locally before the role assignment is saved.</p><div className="scenario-form"><label>Customer simulator<select value={simulatorModel} onChange={e => setSimulatorModel(e.target.value)} disabled={!result?.available || savingRoles}><option value="">Select an installed model</option>{result?.models.map(model => <option key={model.name} value={model.name}>{model.name}</option>)}</select></label><label>Response evaluator<select value={evaluatorModel} onChange={e => setEvaluatorModel(e.target.value)} disabled={!result?.available || savingRoles}><option value="">Select an installed model</option>{result?.models.map(model => <option key={model.name} value={model.name}>{model.name}</option>)}</select></label><button className="upload-button" type="button" disabled={!simulatorModel || !evaluatorModel || savingRoles || !result?.available} onClick={() => void saveRoles()}>{savingRoles ? "Testing & saving…" : "Test & save roles"}</button></div>{simulatorModel && evaluatorModel && simulatorModel === evaluatorModel && <p className="knowledge-footnote">Both roles currently use the same model. A different evaluator model is recommended to reduce self-evaluation bias.</p>}{roleNotice && <p className="message success" role="status">{roleNotice}</p>}</section>
    <div className="library-toolbar"><div><h2>Installed models ({result?.models.length ?? 0})</h2><p>Models already present in your selected local runtime.</p></div></div>
    <section className="document-list">
      {!busy && result?.models.length === 0 ? <div className="empty-state"><h3>No models detected</h3><p>Start the selected local runtime and load a model in that application. Blinky will reuse it; it does not install or download model weights.</p></div> : result?.models.map(model => <article className="scenario-row" key={model.digest ?? model.name}><div className="scenario-main"><strong>{model.name}</strong><p>{formatBytes(model.size_bytes)}</p><small>{model.modified_at ? "Updated " + new Date(model.modified_at).toLocaleString() : "Update date unavailable"}</small></div><button className="upload-button" type="button" disabled={testing !== ""} onClick={() => void testModel(model.name)}>{testing === model.name ? "Testing…" : "Test model"}</button></article>)}
    </section>
    {testResult && <section className="quality-panel"><div className="quality-heading"><div><h2>Model test result</h2><p>{testResult.model} · {testResult.duration_ms} ms</p></div><span className={"severity " + (testResult.matched ? "" : "warning")}>{testResult.matched ? "Passed" : "Response received"}</span></div><p>{testResult.response || "The model returned an empty response."}</p><small>Expected exact response: {testResult.expected_text}</small></section>}
    <p className="knowledge-footnote">The test sends one fixed, non-customer prompt to the selected installed model. It does not upload documents, invoke tools, or contact third-party AI services. Full simulation is a later milestone.</p>
  </main>;
}

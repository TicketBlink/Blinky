"use client";

import { useEffect, useState } from "react";

type LocalModel = { name: string; size_bytes: number | null; modified_at: string | null; digest: string | null };
type RuntimeResult = { available: boolean; runtime: string; models: LocalModel[]; message: string };\ntype ModelTest = { success: boolean; model: string; response: string; duration_ms: number; expected_text: string; matched: boolean };
const API = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

function formatBytes(value: number | null) {
  if (value === null) return "Size unavailable";
  if (value < 1024 ** 3) return (value / 1024 ** 2).toFixed(0) + " MB";
  return (value / 1024 ** 3).toFixed(1) + " GB";
}

export default function SettingsPage() {
  const [result, setResult] = useState<RuntimeResult | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");\n  const [testing, setTesting] = useState("");\n  const [testResult, setTestResult] = useState<ModelTest | null>(null);

  async function refresh() {
    setBusy(true); setError("");
    try {
      const response = await fetch(API + "/api/v1/local-ai/models", { cache: "no-store" });
      if (!response.ok) throw new Error("The local API could not check the AI runtime.");
      setResult(await response.json() as RuntimeResult);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not check the local AI runtime.");
    } finally { setBusy(false); }
  }
  useEffect(() => { void refresh(); }, []);\n\n  async function testModel(model: string) {\n    setTesting(model); setError(""); setTestResult(null);\n    try {\n      const response = await fetch(API + "/api/v1/local-ai/test", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model }) });\n      const data = await response.json() as ModelTest | { detail?: string };\n      if (!response.ok) throw new Error("detail" in data ? data.detail ?? "The model test failed." : "The model test failed.");\n      setTestResult(data as ModelTest);\n    } catch (e) { setError(e instanceof Error ? e.message : "The model test failed."); }\n    finally { setTesting(""); }\n  }

  return <main className="knowledge-page">
    <div className="knowledge-breadcrumb"><a href="/">Workspace</a><span>/</span>Settings</div>
    <div className="knowledge-heading"><div><div className="eyebrow">LOCAL MODEL CONFIGURATION</div><h1>Settings</h1><p>Connect Blinky to an AI runtime running on infrastructure you control.</p></div><button className="upload-button" type="button" disabled={busy} onClick={() => void refresh()}>{busy ? "Checking…" : "Refresh runtime"}</button></div>
    {error && <div className="message error" role="alert">{error}</div>}
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>Ollama runtime</h2><p>Local model discovery · no cloud API key required</p></div><span className={"severity " + (result?.available ? "" : "warning")}>{busy ? "Checking" : result?.available ? "Connected" : "Unavailable"}</span></div>
      <p>{result?.message ?? (busy ? "Checking the configured local Ollama address…" : "No runtime result.")}</p>
      <div className="scenario-expected"><b>Configured address:</b> http://localhost:11434 (or the approved local Docker hostname in your environment settings).</div>
    </section>
    <div className="library-toolbar"><div><h2>Installed models ({result?.models.length ?? 0})</h2><p>Models already present in your local Ollama installation.</p></div></div>
    <section className="document-list">
      {!busy && result?.models.length === 0 ? <div className="empty-state"><h3>No models detected</h3><p>Start Ollama and install a model locally. Blinky does not download models automatically.</p></div> : result?.models.map(model => <article className="scenario-row" key={model.digest ?? model.name}><div className="scenario-main"><strong>{model.name}</strong><p>{formatBytes(model.size_bytes)}</p><small>{model.modified_at ? "Updated " + new Date(model.modified_at).toLocaleString() : "Update date unavailable"}</small></div><button className="upload-button" type="button" disabled={testing !== ""} onClick={() => void testModel(model.name)}>{testing === model.name ? "Testing…" : "Test model"}</button></article>)}
    </section>
    {testResult && <section className="quality-panel"><div className="quality-heading"><div><h2>Model test result</h2><p>{testResult.model} · {testResult.duration_ms} ms</p></div><span className={"severity " + (testResult.matched ? "" : "warning")}>{testResult.matched ? "Passed" : "Response received"}</span></div><p>{testResult.response || "The model returned an empty response."}</p><small>Expected exact response: {testResult.expected_text}</small></section>}\n    <p className="knowledge-footnote">The test sends one fixed, non-customer prompt to the selected installed model. It does not upload documents, invoke tools, or contact third-party AI services. Full simulation is a later milestone.</p>
  </main>;
}

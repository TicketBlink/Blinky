"use client";

import { useEffect, useState } from "react";

type LocalModel = { name: string; size_bytes: number | null; modified_at: string | null; digest: string | null };
type RuntimeResult = { available: boolean; runtime: string; models: LocalModel[]; message: string };
const API = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

function formatBytes(value: number | null) {
  if (value === null) return "Size unavailable";
  if (value < 1024 ** 3) return (value / 1024 ** 2).toFixed(0) + " MB";
  return (value / 1024 ** 3).toFixed(1) + " GB";
}

export default function SettingsPage() {
  const [result, setResult] = useState<RuntimeResult | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");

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
  useEffect(() => { void refresh(); }, []);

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
      {!busy && result?.models.length === 0 ? <div className="empty-state"><h3>No models detected</h3><p>Start Ollama and install a model locally. Blinky does not download models automatically.</p></div> : result?.models.map(model => <article className="scenario-row" key={model.digest ?? model.name}><div className="scenario-main"><strong>{model.name}</strong><p>{formatBytes(model.size_bytes)}</p><small>{model.modified_at ? "Updated " + new Date(model.modified_at).toLocaleString() : "Update date unavailable"}</small></div><span className="severity">Installed</span></article>)}
    </section>
    <p className="knowledge-footnote">For safety, this stage only reads the local Ollama model list. It does not execute models, upload documents, or contact third-party AI services. Model selection and simulation are coming in a later milestone.</p>
  </main>;
}

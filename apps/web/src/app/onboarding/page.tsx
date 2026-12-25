"use client";
import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
type DeviceInfo = { operating_system: string; architecture: string; logical_cpu_count: number | null; system_memory_gb: number | null; memory_tier: string; recommendation: string; limitations: string };
type RuntimeInfo = { status: string; executable_detected: boolean; server_reachable: boolean; version: string | null; model_count: number; message: string };
type ModelRecommendations = { memory_tier: string; simulator_model: string; evaluator_model: string; models: { name: string; parameters: string; size_min_gb: number; size_max_gb: number; description: string; download_command: string; library_url: string }[]; estimated_combined_download_gb: number; recommended_free_space_gb: number; home_volume_free_gb: number | null; disk_status: string; disk_message: string; disk_check_limitation: string; recommendation_note: string; safety_note: string };
export default function OnboardingPage() {
  const [device, setDevice] = useState<DeviceInfo | null>(null);
  const [runtime, setRuntime] = useState<RuntimeInfo | null>(null);\n  const [recommendations, setRecommendations] = useState<ModelRecommendations | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  async function checkSetup() {
    setLoading(true); setError("");
    try {
      const [deviceResponse, runtimeResponse, recommendationsResponse] = await Promise.all([
        apiFetch("/api/v1/local-ai/device", { cache: "no-store" }),
        apiFetch("/api/v1/local-ai/diagnostics", { cache: "no-store" }),\n        apiFetch("/api/v1/local-ai/recommendations", { cache: "no-store" }),
      ]);
      if (!deviceResponse.ok || !runtimeResponse.ok || !recommendationsResponse.ok) throw new Error("Blinky could not read local setup information. Restart the app and try again.");
      setDevice(await deviceResponse.json() as DeviceInfo);
      setRuntime(await runtimeResponse.json() as RuntimeInfo);\n      setRecommendations(await recommendationsResponse.json() as ModelRecommendations);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not check this device."); }
    finally { setLoading(false); }
  }
  useEffect(() => { void checkSetup(); }, []);
  const ollamaReady = runtime?.server_reachable === true;
  const modelsReady = ollamaReady && (runtime?.model_count ?? 0) > 0;
  return <main className="knowledge-page">
    <div className="knowledge-breadcrumb"><a href="/">Workspace</a><span>/</span>First-launch setup</div>
    <div className="knowledge-heading"><div><div className="eyebrow">WELCOME TO BLINKY</div><h1>Let’s get your local setup ready.</h1><p>A guided check before you configure models and run your first test.</p></div><button className="upload-button" type="button" disabled={loading} onClick={() => void checkSetup()}>{loading ? "Checking…" : "Run checks again"}</button></div>
    {error && <div className="message error" role="alert">{error}</div>}
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>1. Your computer</h2><p>Detected locally. This information is not sent to a cloud service.</p></div><span className="severity">{loading ? "Checking" : device ? "Detected" : "Pending"}</span></div>
      {device ? <><div className="scenario-expected"><b>Operating system:</b> {device.operating_system}</div><div className="scenario-expected"><b>Architecture:</b> {device.architecture}</div><div className="scenario-expected"><b>Logical CPUs:</b> {device.logical_cpu_count ?? "Unavailable"}</div><div className="scenario-expected"><b>Installed system memory:</b> {device.system_memory_gb === null ? "Could not detect" : device.system_memory_gb + " GB"}</div><p>{device.recommendation}</p><p className="knowledge-footnote">{device.limitations}</p></> : <p>{loading ? "Reading device information…" : "Device information is unavailable."}</p>}
    </section>
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>2. Ollama local runtime</h2><p>Blinky uses your local Ollama installation. It does not fall back to cloud AI.</p></div><span className={"severity " + (ollamaReady ? "" : "warning")}>{loading ? "Checking" : ollamaReady ? "Connected" : "Not ready"}</span></div>
      <p>{runtime?.message ?? (loading ? "Checking the local Ollama server…" : "Runtime status unavailable.")}</p>
      {runtime && <><div className="scenario-expected"><b>Ollama executable:</b> {runtime.executable_detected ? "Detected on the API process PATH" : "Not detected (GUI-only installs may not appear on PATH)"}</div><div className="scenario-expected"><b>Version:</b> {runtime.version ?? "Unavailable"}</div><div className="scenario-expected"><b>Installed models:</b> {runtime.model_count}</div></>}
      <p><a href="https://ollama.com/download" target="_blank" rel="noreferrer">Get Ollama from its official download page</a>. Install and open it, then return and run the checks again. Blinky never installs software or downloads model weights without your action.</p>
    </section>
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>3. Recommended local models</h2><p>Suggestions based on detected system memory and a conservative model-size catalogue.</p></div><span className="severity">{recommendations?.memory_tier ?? "Checking"}</span></div>
      {recommendations ? <>
        <p>{recommendations.recommendation_note}</p>
        <div className="scenario-expected"><b>Simulator role:</b> {recommendations.simulator_model}</div>
        <div className="scenario-expected"><b>Evaluator role:</b> {recommendations.evaluator_model}</div>
        {recommendations.models.map(model => <article className="scenario-row" key={model.name}><div className="scenario-main"><strong>{model.name}</strong><p>{model.parameters} parameters · approximately {model.size_min_gb}–{model.size_max_gb} GB download</p><small>{model.description}</small><p><code>{model.download_command}</code></p><a href={model.library_url} target="_blank" rel="noreferrer">View official Ollama model page</a></div></article>)}
        <div className="scenario-expected"><b>Estimated downloads:</b> {recommendations.estimated_combined_download_gb} GB total · <b>Suggested free space:</b> {recommendations.recommended_free_space_gb} GB</div>
        <div className="scenario-expected"><b>Home-volume free space:</b> {recommendations.home_volume_free_gb === null ? "Unavailable" : recommendations.home_volume_free_gb + " GB"} · <b>Space check:</b> {recommendations.disk_status === "likely_enough" ? "Likely enough" : recommendations.disk_status === "low" ? "Potentially insufficient" : "Unknown"}</div>
        <p>{recommendations.disk_message}</p><p className="knowledge-footnote">{recommendations.disk_check_limitation}</p><p className="knowledge-footnote">{recommendations.safety_note}</p>
      </> : <p>{loading ? "Preparing model suggestions…" : "Model suggestions are unavailable."}</p>}
    </section>
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>4. Install and verify a model</h2><p>Choose a model that fits your hardware, then test it before using it.</p></div><span className={"severity " + (modelsReady ? "" : "warning")}>{modelsReady ? "Model inventory found" : "Waiting for model"}</span></div>
      <p>{modelsReady ? "At least one model is installed. Open Settings to run the bounded smoke test and assign separate simulator and evaluator roles." : "After Ollama is running, install a model through Ollama. Blinky will then detect it. The hardware estimate above is a starting point, not a compatibility guarantee."}</p><a className="primary-button" href="/settings">Open model settings <span>↗</span></a>
    </section>
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>5. Add knowledge and create a test</h2><p>Once the local runtime and models are ready, prepare your first simulation.</p></div></div>
      <div className="scenario-form"><a className="upload-button" href="/knowledge">Open knowledge library</a><a className="upload-button" href="/scenarios">Open scenario library</a></div>
      <p className="knowledge-footnote">For now, target chatbot replies are entered manually in the simulation lab. Blinky does not connect to a live customer chatbot or trigger real-world actions.</p>
    </section>
  </main>;
}

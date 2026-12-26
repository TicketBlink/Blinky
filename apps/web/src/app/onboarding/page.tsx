"use client";
import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
type DeviceInfo = { operating_system: string; architecture: string; logical_cpu_count: number | null; system_memory_gb: number | null; memory_tier: string; recommendation: string; limitations: string };
type RuntimeInfo = { status: string; executable_detected: boolean; server_reachable: boolean; version: string | null; model_count: number; message: string };
type LocalModelInventory = { available: boolean; models: { name: string; size_bytes: number | null }[]; message: string };
type DownloadPreflight = { model: string; estimated_download_gb: number; recommended_free_space_gb: number; home_volume_free_gb: number | null; disk_status: string; warning: string; limitation: string; already_installed: boolean };
type ModelDownloadJob = { id: string; model: string; status: string; message: string; progress_percent: number | null; completed_bytes: number; total_bytes: number | null; disk_preflight: DownloadPreflight };
type ModelRecommendations = { memory_tier: string; simulator_model: string; evaluator_model: string; models: { name: string; parameters: string; size_min_gb: number; size_max_gb: number; description: string; download_command: string; library_url: string }[]; estimated_combined_download_gb: number; recommended_free_space_gb: number; home_volume_free_gb: number | null; disk_status: string; disk_message: string; disk_check_limitation: string; recommendation_note: string; safety_note: string };
export default function OnboardingPage() {
  const [device, setDevice] = useState<DeviceInfo | null>(null);
  const [runtime, setRuntime] = useState<RuntimeInfo | null>(null);
  const [recommendations, setRecommendations] = useState<ModelRecommendations | null>(null);
  const [modelInventory, setModelInventory] = useState<LocalModelInventory | null>(null);
  const [preflight, setPreflight] = useState<DownloadPreflight | null>(null);
  const [downloadJob, setDownloadJob] = useState<ModelDownloadJob | null>(null);
  const [downloadBusy, setDownloadBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  async function checkSetup() {
    setLoading(true); setError("");
    try {
      const [deviceResponse, runtimeResponse, recommendationsResponse, modelsResponse] = await Promise.all([
        apiFetch("/api/v1/local-ai/device", { cache: "no-store" }),
        apiFetch("/api/v1/local-ai/diagnostics", { cache: "no-store" }),
        apiFetch("/api/v1/local-ai/recommendations", { cache: "no-store" }),
        apiFetch("/api/v1/local-ai/models", { cache: "no-store" }),
      ]);
      if (!deviceResponse.ok || !runtimeResponse.ok || !recommendationsResponse.ok || !modelsResponse.ok) throw new Error("Blinky could not read local setup information. Restart the app and try again.");
      setDevice(await deviceResponse.json() as DeviceInfo);
      setRuntime(await runtimeResponse.json() as RuntimeInfo);
      setRecommendations(await recommendationsResponse.json() as ModelRecommendations);
      setModelInventory(await modelsResponse.json() as LocalModelInventory);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not check this device."); }
    finally { setLoading(false); }
  }

  async function prepareModelDownload(modelName: string) {
    setDownloadBusy(true); setError(""); setPreflight(null);
    try {
      const response = await apiFetch("/api/v1/local-ai/downloads/preflight", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model: modelName }),
      });
      const result = await response.json() as DownloadPreflight & { detail?: string };
      if (!response.ok) throw new Error(result.detail ?? "Could not check model download requirements.");
      if (result.already_installed) {
        const inventoryResponse = await apiFetch("/api/v1/local-ai/models", { cache: "no-store" });
        if (inventoryResponse.ok) setModelInventory(await inventoryResponse.json() as LocalModelInventory);
        throw new Error("This model is already installed.");
      }
      setPreflight(result);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not prepare model download."); }
    finally { setDownloadBusy(false); }
  }
  async function beginModelDownload() {
    if (!preflight || downloadBusy) return;
    setDownloadBusy(true); setError("");
    try {
      const response = await apiFetch("/api/v1/local-ai/downloads", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model: preflight.model, confirm_download: true, acknowledge_disk_warning: preflight.disk_status !== "likely_enough" }),
      });
      const result = await response.json() as ModelDownloadJob & { detail?: string };
      if (!response.ok) throw new Error(result.detail ?? "Could not start the model download.");
      setDownloadJob(result); setPreflight(null);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not start model download."); }
    finally { setDownloadBusy(false); }
  }
  async function cancelModelDownload() {
    if (!downloadJob || downloadBusy) return;
    setDownloadBusy(true);
    try {
      const response = await apiFetch(`/api/v1/local-ai/downloads/${encodeURIComponent(downloadJob.id)}/cancel`, { method: "POST" });
      const result = await response.json() as ModelDownloadJob & { detail?: string };
      if (!response.ok) throw new Error(result.detail ?? "Could not cancel download.");
      setDownloadJob(result);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not cancel download."); }
    finally { setDownloadBusy(false); }
  }
  useEffect(() => {
    if (!downloadJob || ["completed", "cancelled", "failed"].includes(downloadJob.status)) {
      if (downloadJob?.status === "completed") {
        void apiFetch("/api/v1/local-ai/models", { cache: "no-store" }).then(async response => {
          if (response.ok) setModelInventory(await response.json() as LocalModelInventory);
        }).catch(() => undefined);
      }
      return;
    }
    let active = true;
    const poll = async () => {
      try {
        const response = await apiFetch(`/api/v1/local-ai/downloads/${encodeURIComponent(downloadJob.id)}`, { cache: "no-store" });
        if (response.ok && active) setDownloadJob(await response.json() as ModelDownloadJob);
        else if (response.status === 404 && active) setDownloadJob(current => current ? { ...current, status: "failed", message: "Download status was lost because the local Blinky API restarted. Check installed models and retry if needed." } : current);
      } catch { /* A later poll can recover from a temporary local connection issue. */ }
    };
    const timer = window.setInterval(() => { void poll(); }, 1200);
    void poll();
    return () => { active = false; window.clearInterval(timer); };
  }, [downloadJob?.id, downloadJob?.status]);

  useEffect(() => { void checkSetup(); }, []);
  const ollamaReady = runtime?.server_reachable === true;
  const modelsReady = ollamaReady && (runtime?.model_count ?? 0) > 0;
  return <main className="knowledge-page">
    <div className="knowledge-breadcrumb"><a href="/">Workspace</a><span>/</span>First-launch setup</div>
    <div className="knowledge-heading"><div><div className="eyebrow">WELCOME TO BLINKY</div><h1>Let’s get your local setup ready.</h1><p>Check what is already installed first. Blinky reuses compatible local models instead of downloading them again.</p></div><button className="upload-button" type="button" disabled={loading} onClick={() => void checkSetup()}>{loading ? "Checking…" : "Run checks again"}</button></div>
    {error && <div className="message error" role="alert">{error}</div>}
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>1. Your computer</h2><p>Detected locally. This information is not sent to a cloud service.</p></div><span className="severity">{loading ? "Checking" : device ? "Detected" : "Pending"}</span></div>
      {device ? <><div className="scenario-expected"><b>Operating system:</b> {device.operating_system}</div><div className="scenario-expected"><b>Architecture:</b> {device.architecture}</div><div className="scenario-expected"><b>Logical CPUs:</b> {device.logical_cpu_count ?? "Unavailable"}</div><div className="scenario-expected"><b>Installed system memory:</b> {device.system_memory_gb === null ? "Could not detect" : device.system_memory_gb + " GB"}</div><p>{device.recommendation}</p><p className="knowledge-footnote">{device.limitations}</p></> : <p>{loading ? "Reading device information…" : "Device information is unavailable."}</p>}
    </section>
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>2. Ollama local runtime</h2><p>Blinky uses your local Ollama installation. It does not fall back to cloud AI.</p></div><span className={"severity " + (ollamaReady ? "" : "warning")}>{loading ? "Checking" : ollamaReady ? "Connected" : "Not ready"}</span></div>
      <p>{runtime?.message ?? (loading ? "Checking the local Ollama server…" : "Runtime status unavailable.")}</p>
      {runtime && <><div className="scenario-expected"><b>Ollama executable:</b> {runtime.executable_detected ? "Detected on the API process PATH" : "Not detected (GUI-only installs may not appear on PATH)"}</div><div className="scenario-expected"><b>Version:</b> {runtime.version ?? "Unavailable"}</div><div className="scenario-expected"><b>Installed models:</b> {runtime.model_count}</div></>}
      <p>If Ollama is already installed, simply open it and refresh these checks. Blinky will list models already available in that Ollama installation; you do not need to download them again. If Ollama is not installed, you can get it from the <a href="https://ollama.com/download" target="_blank" rel="noreferrer">official download page</a>. Blinky never installs software or downloads model weights without your action.</p>
      <p>Already use LM Studio, Jan, or llama.cpp? You can skip Ollama entirely. Open <a href="/settings">Settings → Local AI runtime</a>, choose the OpenAI-compatible local server, enter its localhost address, and discover the models you already have.</p>
    </section>
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>3. Your installed models and recommendations</h2><p>Existing Ollama models appear below automatically. Recommendations are only suggestions if you need another model.</p></div><span className="severity">{recommendations?.memory_tier ?? "Checking"}</span></div>
      {recommendations ? <>
        {modelInventory?.available && modelInventory.models.length > 0 && <div className="scenario-expected"><b>Already installed — ready to reuse:</b>{modelInventory.models.map(model => <div key={model.name}>{model.name} · {model.size_bytes === null ? "size unavailable" : (model.size_bytes / (1024 ** 3)).toFixed(1) + " GB"}</div>)}<p>These models are already on your computer. Select them in <a href="/settings">Settings</a>; do not download them again.</p></div>}
        <p>{recommendations.recommendation_note}</p>
        <div className="scenario-expected"><b>Simulator role:</b> {recommendations.simulator_model}</div>
        <div className="scenario-expected"><b>Evaluator role:</b> {recommendations.evaluator_model}</div>
        {recommendations.models.map(model => {
          const installed = modelInventory?.models.some(item => item.name === model.name) === true;
          const downloading = downloadJob?.model === model.name && ["queued", "running", "cancelling"].includes(downloadJob.status);
          return <article className="scenario-row" key={model.name}><div className="scenario-main"><strong>{model.name}</strong><p>{model.parameters} parameters · approximately {model.size_min_gb}–{model.size_max_gb} GB download</p><small>{model.description}</small><p><a href={model.library_url} target="_blank" rel="noreferrer">View official Ollama model page</a></p>
            {installed ? <span className="severity">Installed</span> : downloading ? <span className="severity warning">{downloadJob?.status === "cancelling" ? "Cancelling…" : downloadJob?.status === "queued" ? "Queued" : "Downloading"}</span> : <button className="upload-button" type="button" disabled={downloadBusy || !ollamaReady || Boolean(downloadJob && ["queued", "running", "cancelling"].includes(downloadJob.status))} onClick={() => void prepareModelDownload(model.name)}>{downloadBusy ? "Checking…" : "Check storage & prepare download"}</button>}
            {preflight?.model === model.name && <div className="scenario-expected"><b>Storage check:</b> {preflight.disk_status === "likely_enough" ? "Likely enough" : preflight.disk_status === "low" ? "Low free space" : "Could not verify"} · {preflight.home_volume_free_gb === null ? "Free space unavailable" : preflight.home_volume_free_gb + " GB free"}<p>{preflight.warning}</p><p className="knowledge-footnote">{preflight.limitation}</p><button className="primary-button" type="button" disabled={downloadBusy} onClick={() => void beginModelDownload()}>{downloadBusy ? "Starting…" : preflight.disk_status === "likely_enough" ? "Confirm & download model" : "I understand — download anyway"}</button><button className="upload-button" type="button" onClick={() => setPreflight(null)}>Cancel</button></div>}
          </div></article>;
        })}
      {downloadJob && <div className="scenario-expected"><b>Download: {downloadJob.model}</b><p>{downloadJob.message}</p>{downloadJob.progress_percent !== null && <><progress max="100" value={downloadJob.progress_percent} aria-label="Model download progress" /> <b>{downloadJob.progress_percent}%</b></>}{downloadJob.total_bytes !== null && <p>{(downloadJob.completed_bytes / (1024 ** 3)).toFixed(2)} / {(downloadJob.total_bytes / (1024 ** 3)).toFixed(2)} GB transferred</p>}{["queued", "running", "cancelling"].includes(downloadJob.status) && <button className="upload-button" type="button" disabled={downloadBusy || downloadJob.status === "cancelling"} onClick={() => void cancelModelDownload()}>{downloadJob.status === "cancelling" ? "Cancelling…" : "Cancel download"}</button>}{downloadJob.status === "completed" && <p>Model is ready. Refresh Settings to assign it to the simulator or evaluator.</p>}{downloadJob.status === "cancelled" && <p>Partial layers may remain in Ollama's cache; a future pull can resume them.</p>}</div>}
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

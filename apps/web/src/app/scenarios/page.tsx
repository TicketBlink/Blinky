"use client";

import { FormEvent, useEffect, useState } from "react";

type Scenario = { id: string; title: string; customer_goal: string; opening_message: string; expected_behavior: string; source_document_id: string | null; source_chunk_id: string | null; origin: string; status: "draft" | "ready" | "archived"; created_at: string; updated_at: string };
type Run = { id: string; scenario_id: string; status: string; execution_mode: string; transcript_json: string; result_json: string | null; created_at: string };
const API = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export default function ScenariosPage() {
  const [items, setItems] = useState<Scenario[]>([]);
  const [runs, setRuns] = useState<Run[]>([]);
  const [title, setTitle] = useState("");
  const [goal, setGoal] = useState("");
  const [opening, setOpening] = useState("");
  const [expected, setExpected] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function refresh() {
    const results = await Promise.all([fetch(API + "/api/v1/scenarios", { cache: "no-store" }), fetch(API + "/api/v1/simulation-runs", { cache: "no-store" })]);
    if (!results[0].ok || !results[1].ok) throw new Error("Could not load scenarios. Check that the local API is running and migrations are applied.");
    setItems(await results[0].json() as Scenario[]);
    setRuns(await results[1].json() as Run[]);
  }
  useEffect(() => { void refresh().catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load scenarios.")); }, []);

  async function request(path: string, method: string, body?: unknown) {
    const response = await fetch(API + path, { method, headers: body ? { "Content-Type": "application/json" } : undefined, body: body ? JSON.stringify(body) : undefined });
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
  async function changeStatus(item: Scenario, status: Scenario["status"]) {
    try { await request("/api/v1/scenarios/" + item.id, "PATCH", { status }); await refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not update scenario."); }
  }
  async function queue(item: Scenario) {
    try { await request("/api/v1/simulation-runs", "POST", { scenario_id: item.id }); await refresh(); setNotice("An empty simulation-run record was created. No chatbot was contacted."); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not create run record."); }
  }

  return <main className="knowledge-page">
    <div className="knowledge-breadcrumb"><a href="/">Workspace</a><span>/</span>Test scenarios</div>
    <div className="knowledge-heading"><div><div className="eyebrow">REPEATABLE CUSTOMER TESTS</div><h1>Test scenarios</h1><p>Create test cases manually or prepare drafts from verified knowledge.</p></div><button className="upload-button" type="button" disabled={busy} onClick={() => void generate()}>{busy ? "Working…" : "Generate drafts from knowledge"}</button></div>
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
    <div className="library-toolbar"><div><h2>Scenario library ({items.length})</h2><p>Generated items remain drafts until a person reviews and marks them ready.</p></div><button type="button" onClick={() => void refresh()}>↻ Refresh</button></div>
    <section className="document-list">{items.length === 0 ? <div className="empty-state"><h3>No scenarios yet</h3><p>Create one manually or generate drafts from your knowledge library.</p></div> : items.map(item => <article className="scenario-row" key={item.id}><div className="scenario-main"><strong>{item.title}</strong><p>{item.customer_goal}</p><small>{item.origin === "knowledge" ? "From knowledge source" : "Manually authored"}{item.source_chunk_id ? " · Source chunk " + item.source_chunk_id.slice(0, 8) : ""}</small><div className="scenario-expected"><b>Expected:</b> {item.expected_behavior}</div></div><div className="scenario-controls"><span className={"severity " + (item.status === "ready" ? "" : "warning")}>{item.status}</span>{item.status === "draft" && <button type="button" onClick={() => void changeStatus(item, "ready")}>Mark ready</button>}{item.status === "ready" && <button type="button" onClick={() => void queue(item)}>Create run record</button>}{item.status !== "archived" && <button type="button" onClick={() => void changeStatus(item, "archived")}>Archive</button>}</div></article>)}</section>
    <div className="library-toolbar"><div><h2>Simulation run records ({runs.length})</h2><p>Records only. Execution is deliberately disabled until a safe chatbot sandbox is implemented.</p></div></div>
    <section className="document-list">{runs.length === 0 ? <div className="empty-state">No run records created yet.</div> : runs.map(run => <article className="scenario-row" key={run.id}><div className="scenario-main"><strong>Run {run.id.slice(0, 8)}</strong><p>Scenario {run.scenario_id.slice(0, 8)} · {new Date(run.created_at).toLocaleString()}</p><small>Status: {run.status} · Mode: {run.execution_mode}</small></div><span className="severity warning">Not executed</span></article>)}</section>
    <p className="knowledge-footnote">Creating a run record does not contact a chatbot, call an external service, send messages, or trigger automations. Keep Blinky local; authentication and workspace isolation are not implemented yet.</p>
  </main>;
}

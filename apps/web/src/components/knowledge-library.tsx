"use client";

import { ChangeEvent, useCallback, useEffect, useState } from "react";

type DocumentItem = {
  id: string; original_filename: string; media_type: string; file_extension: string;
  size_bytes: number; status: string; processing_status: "pending" | "processed" | "failed";
  extracted_characters: number; created_at: string;
};
type DocumentDetail = DocumentItem & { extracted_text: string | null; extraction_error: string | null };
type KnowledgeChunk = { id: string; document_id: string; chunk_index: number; start_char: number; end_char: number; content: string; content_hash: string; created_at: string };
type QualityFinding = { type: string; severity: "warning" | "info"; title: string; description: string; document_ids: string[]; evidence: string[] };
type QualityReport = { document_count: number; chunk_count: number; finding_count: number; warning_count: number; info_count: number; analysis_mode: string; analysis_limited: boolean; findings: QualityFinding[]; limitations: string[] };
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
const ACCEPTED = ".pdf,.docx,.txt,.md,.csv";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function KnowledgeLibrary() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [selected, setSelected] = useState<DocumentDetail | null>(null);
  const [selectedChunks, setSelectedChunks] = useState<{ filename: string; chunks: KnowledgeChunk[] } | null>(null);
  const [qualityReport, setQualityReport] = useState<QualityReport | null>(null);
  const [qualityLoading, setQualityLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/knowledge/documents`, { cache: "no-store" });
      if (!response.ok) throw new Error("The knowledge service is not responding. Check that the API is running.");
      setDocuments(await response.json() as DocumentItem[]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load knowledge documents.");
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  async function showDocument(id: string) {
    setError("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/knowledge/documents/${id}`, { cache: "no-store" });
      if (!response.ok) throw new Error("Could not load extracted document text.");
      setSelected(await response.json() as DocumentDetail);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load document details.");
    }
  }

  async function showChunks(document: DocumentItem) {
    setError("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/knowledge/documents/${document.id}/chunks`, { cache: "no-store" });
      if (!response.ok) throw new Error("Could not load prepared knowledge chunks.");
      setSelectedChunks({ filename: document.original_filename, chunks: await response.json() as KnowledgeChunk[] });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load knowledge chunks.");
    }
  }


  async function runQualityCheck() {
    setQualityLoading(true); setError(""); setNotice("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/knowledge/documents/quality-report`, { cache: "no-store" });
      if (!response.ok) throw new Error("Could not analyze knowledge quality.");
      setQualityReport(await response.json() as QualityReport);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not analyze knowledge quality.");
    } finally { setQualityLoading(false); }
  }

  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setUploading(true); setError(""); setNotice("");
    try {
      const body = new FormData(); body.append("file", file);
      const response = await fetch(`${API_BASE}/api/v1/knowledge/documents`, { method: "POST", body });
      if (!response.ok) {
        const payload = await response.json().catch(() => null) as { detail?: string } | null;
        throw new Error(payload?.detail ?? "Upload failed. Please try again.");
      }
      const saved = await response.json() as DocumentItem;
      setDocuments((current) => [saved, ...current]);
      setSelected(null);
      setNotice(saved.processing_status === "processed"
        ? `${saved.original_filename}: extracted ${saved.extracted_characters.toLocaleString()} characters.`
        : `${saved.original_filename} uploaded, but text extraction needs attention.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Upload failed.");
    } finally { setUploading(false); }
  }

  return <div className="app-shell">
    <aside className="sidebar">
      <a className="brand" href="/"><span className="brand-mark">b</span><span>Blinky</span></a>
      <div className="workspace-label">WORKSPACE</div>
      <div className="workspace-switch"><span className="workspace-avatar">T</span><span><strong>My workspace</strong><small>Local environment</small></span></div>
      <nav aria-label="Main navigation">
        <a className="nav-link" href="/"><span className="nav-dot">◈</span>Overview</a>
        <a className="nav-link active" href="/knowledge" aria-current="page"><span className="nav-dot">▤</span>Knowledge library</a>
        <a className="nav-link" href="#"><span className="nav-dot">·</span>Simulation lab<span className="soon">Soon</span></a>
        <a className="nav-link" href="#"><span className="nav-dot">·</span>Test scenarios<span className="soon">Soon</span></a>
        <a className="nav-link" href="#"><span className="nav-dot">·</span>Reports &amp; insights<span className="soon">Soon</span></a>
        <a className="nav-link" href="#"><span className="nav-dot">·</span>Integrations<span className="soon">Soon</span></a>
        <a className="nav-link" href="#"><span className="nav-dot">·</span>Settings<span className="soon">Soon</span></a>
      </nav>
      <div className="sidebar-bottom"><span className="status-dot" /> Local-first mode <small>v0.2.0 · Knowledge processing</small></div>
    </aside>
    <section className="main-panel">
      <header className="topbar"><div className="breadcrumb">Workspace <span>/</span> Knowledge library</div><div className="topbar-right"><span className="connection"><i /> Local environment</span><div className="avatar">TB</div></div></header>
      <main className="knowledge-page">
        <div className="knowledge-breadcrumb"><a href="/">Workspace</a><span>/</span> Knowledge library</div>
        <div className="knowledge-heading">
          <div><div className="eyebrow">YOUR BRAND&apos;S SOURCE OF TRUTH</div><h1>Knowledge library</h1><p>Collect the documents your support AI should know and follow.</p></div>
          <label className={`upload-button ${uploading ? "disabled" : ""}`}>{uploading ? "Processing…" : "＋ Add documents"}<input type="file" accept={ACCEPTED} disabled={uploading} onChange={upload} /></label>
        </div>
        <section className="upload-guidance"><div className="upload-symbol">↥</div><div><h2>Bring your brand knowledge together</h2><p>Upload FAQs, product guides, policies and support documentation. Blinky extracts text locally; files are not sent to an AI provider.</p><span>PDF · DOCX · TXT · MD · CSV <i /> Up to 20 MB per file</span></div></section>
        {error && <div className="message error" role="alert">{error}</div>}
        {notice && <div className="message success" role="status">{notice}</div>}
        <div className="library-toolbar"><div><h2>Your documents</h2><p>{documents.length} {documents.length === 1 ? "source" : "sources"} in this workspace</p></div><div className="library-actions"><button type="button" onClick={() => void runQualityCheck()} disabled={qualityLoading || loading}>{qualityLoading ? "Checking…" : "Analyze quality"}</button><button type="button" onClick={() => void refresh()} disabled={loading}>↻ Refresh</button></div></div>
        <section className="document-list" aria-live="polite">
          {loading ? <div className="empty-state">Loading your knowledge library…</div> : documents.length === 0 ? <div className="empty-state"><div className="empty-icon">▤</div><h3>Your library is ready for its first document</h3><p>Start with a returns policy, FAQ or product guide. You can add more sources at any time.</p></div> : documents.map((document) => <article className="document-row" key={document.id}>
            <div className="file-icon">{document.file_extension.replace(".", "").toUpperCase()}</div>
            <div className="document-info"><strong>{document.original_filename}</strong><span>{formatBytes(document.size_bytes)} · Added {new Date(document.created_at).toLocaleString()}</span></div>
            <span className="document-status">{document.processing_status === "processed" ? `Processed · ${document.extracted_characters.toLocaleString()} chars` : document.processing_status === "failed" ? "Extraction failed" : "Pending"}</span>
            <button type="button" onClick={() => void showDocument(document.id)}>View text</button>
            <button type="button" onClick={() => void showChunks(document)}>View chunks</button>
          </article>)}
        </section>

        {qualityReport && <section className="quality-panel" aria-label="Knowledge quality report">
          <div className="quality-heading"><div><div className="eyebrow">LOCAL DOCUMENT REVIEW</div><h2>Knowledge quality report</h2><p>Rule-based review candidates. Findings are not automatic proof of an error.</p></div><button type="button" onClick={() => setQualityReport(null)}>Close</button></div>
          <div className="quality-stats"><div><strong>{qualityReport.finding_count}</strong><span>Findings</span></div><div><strong>{qualityReport.warning_count}</strong><span>Needs review</span></div><div><strong>{qualityReport.chunk_count}</strong><span>Chunks scanned</span></div></div>
          {qualityReport.analysis_limited && <div className="message error">The report reached its safety scan limit (100 documents or 5,000 chunks). Review a smaller library or run another pass after narrowing the sources.</div>}{qualityReport.findings.length === 0 ? <div className="quality-empty">No issues were detected by the current checks. This does not guarantee that the knowledge is complete or correct.</div> : qualityReport.findings.map((finding, index) => <article className="quality-finding" key={`${finding.type}-${index}`}><div className="quality-finding-top"><strong>{finding.title}</strong><span className={finding.severity === "warning" ? "severity warning" : "severity"}>{finding.severity === "warning" ? "Review" : "Info"}</span></div><p>{finding.description}</p><div className="quality-evidence">{finding.evidence.map((item, evidenceIndex) => <blockquote key={evidenceIndex}>{item}</blockquote>)}</div><small>{finding.document_ids.length} source document(s)</small></article>)}
          <ul className="quality-limitations">{qualityReport.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
        </section>}
        {selectedChunks && <section className="chunks-panel" aria-label="Prepared knowledge chunks"><div className="chunks-heading"><div><h2>{selectedChunks.filename}</h2><p>{selectedChunks.chunks.length} source-linked chunks · local text only</p></div><button type="button" onClick={() => setSelectedChunks(null)}>Close</button></div>{selectedChunks.chunks.length === 0 ? <p className="knowledge-footnote">No chunks are available because this document has no successfully extracted text.</p> : selectedChunks.chunks.map((chunk) => <article className="chunk-card" key={chunk.id}><div className="chunk-meta">CHUNK {chunk.chunk_index + 1} · CHARACTERS {chunk.start_char.toLocaleString()}–{chunk.end_char.toLocaleString()}</div><pre>{chunk.content}</pre></article>)}</section>}
        {selected && <section className="upload-guidance" aria-label="Extracted document text"><div><h2>{selected.original_filename}</h2>{selected.processing_status === "processed" ? <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", maxHeight: 360, overflow: "auto" }}>{selected.extracted_text}</pre> : <p>{selected.extraction_error ?? "No extracted text is available."}</p>}</div><button type="button" onClick={() => setSelected(null)}>Close</button></section>}
        <p className="knowledge-footnote">Text is split into overlapping, source-linked chunks for future retrieval. Embeddings, semantic search and AI interpretation are not included yet.</p>
      </main>
    </section>
  </div>;
}

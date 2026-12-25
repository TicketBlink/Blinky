"use client";
import { ChangeEvent, useCallback, useEffect, useState } from "react";

type DocumentItem = { id: string; original_filename: string; media_type: string; file_extension: string; size_bytes: number; status: string; created_at: string };
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
const ACCEPTED = ".pdf,.docx,.txt,.md,.csv";
function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function KnowledgeLibrary() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const refresh = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/knowledge/documents`, { cache: "no-store" });
      if (!response.ok) throw new Error("The knowledge service is not responding. Check that the API is running.");
      setDocuments(await response.json() as DocumentItem[]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load knowledge documents.");
    } finally { setLoading(false); }
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);

  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]; event.target.value = "";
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
      setNotice(`${saved.original_filename} uploaded. Content extraction is the next processing step.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Upload failed.");
    } finally { setUploading(false); }
  }

  return <main className="knowledge-page">
    <div className="knowledge-breadcrumb"><a href="/">Workspace</a><span>/</span> Knowledge library</div>
    <div className="knowledge-heading">
      <div><div className="eyebrow">YOUR BRAND'S SOURCE OF TRUTH</div><h1>Knowledge library</h1><p>Collect the documents your support AI should know and follow.</p></div>
      <label className={`upload-button ${uploading ? "disabled" : ""}`}>{uploading ? "Uploading…" : "＋ Add documents"}<input type="file" accept={ACCEPTED} disabled={uploading} onChange={upload} /></label>
    </div>
    <section className="upload-guidance"><div className="upload-symbol">↥</div><div><h2>Bring your brand knowledge together</h2><p>Upload FAQs, product guides, policies and support documentation. Files stay in your local Blinky storage.</p><span>PDF · DOCX · TXT · MD · CSV <i /> Up to 20 MB per file</span></div></section>
    {error && <div className="message error" role="alert">{error}</div>}
    {notice && <div className="message success" role="status">{notice}</div>}
    <div className="library-toolbar"><div><h2>Your documents</h2><p>{documents.length} {documents.length === 1 ? "source" : "sources"} in this workspace</p></div><button type="button" onClick={() => void refresh()} disabled={loading}>↻ Refresh</button></div>
    <section className="document-list" aria-live="polite">
      {loading ? <div className="empty-state">Loading your knowledge library…</div> : documents.length === 0 ? <div className="empty-state"><div className="empty-icon">▤</div><h3>Your library is ready for its first document</h3><p>Start with a returns policy, FAQ or product guide. You can add more sources at any time.</p></div> : documents.map((document) => <article className="document-row" key={document.id}><div className="file-icon">{document.file_extension.replace(".", "").toUpperCase()}</div><div className="document-info"><strong>{document.original_filename}</strong><span>{formatBytes(document.size_bytes)} · Added {new Date(document.created_at).toLocaleString()}</span></div><span className="document-status">{document.status === "uploaded" ? "Uploaded" : document.status}</span></article>)}
    </section>
    <p className="knowledge-footnote">Files are stored locally. Blinky has not extracted or interpreted their contents yet.</p>
  </main>;
}

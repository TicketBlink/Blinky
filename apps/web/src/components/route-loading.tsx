type RouteLoadingProps = { title: string; description: string; variant?: "cards" | "list" | "form" };

export default function RouteLoading({ title, description, variant = "cards" }: RouteLoadingProps) {
  const rows = variant === "list" ? 5 : variant === "form" ? 3 : 4;
  return (
    <main className="knowledge-page route-loading" aria-busy="true" aria-label={`Loading ${title}`}>
      <span className="sr-only" role="status">Loading {title.toLowerCase()}…</span>
      <div className="knowledge-breadcrumb"><span className="skeleton skeleton-line short" /></div>
      <div className="knowledge-heading">
        <div style={{ display: "grid", gap: 12, flex: 1 }}>
          <span className="skeleton skeleton-line short" />
          <span className="skeleton skeleton-title" />
          <span className="skeleton skeleton-line medium" />
        </div>
        <span className="skeleton" style={{ width: 126, height: 40, borderRadius: 8 }} />
      </div>
      {variant === "cards" && <div className="metric-grid route-loading-metrics">{Array.from({ length: 3 }, (_, i) => <div className="skeleton skeleton-card" key={i} />)}</div>}
      <section className="document-list route-loading-content" aria-hidden="true">
        <div className="route-loading-toolbar"><span className="skeleton skeleton-line medium" /><span className="skeleton skeleton-line short" /></div>
        {Array.from({ length: rows }, (_, i) => (
          <div className="route-loading-row" key={i}>
            <span className="skeleton skeleton-circle" />
            <div className="route-loading-row-copy"><span className="skeleton skeleton-line medium" /><span className="skeleton skeleton-line short" /></div>
            <span className="skeleton" style={{ width: 74, height: 25, borderRadius: 20 }} />
          </div>
        ))}
      </section>
      <p className="sr-only">{description}</p>
    </main>
  );
}

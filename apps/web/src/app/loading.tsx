export default function Loading() {
  return (
    <main className="app-shell" aria-busy="true" aria-label="Loading Blinky">
      <span className="sr-only" role="status">Loading workspace…</span>
      <aside className="sidebar" aria-hidden="true">
        <div className="brand"><span className="brand-mark">b</span><span>Blinky</span></div>
        <div className="skeleton skeleton-line short" style={{ margin: "4px 10px 16px" }} />
        <div className="skeleton skeleton-block" style={{ minHeight: 52, marginBottom: 28 }} />
        <div style={{ display: "grid", gap: 12 }}>
          {Array.from({ length: 8 }, (_, index) => (
            <div key={index} className="skeleton skeleton-line" style={{ width: index % 3 === 0 ? "72%" : "88%", margin: "5px 10px" }} />
          ))}
        </div>
      </aside>
      <section className="main-panel" aria-hidden="true">
        <header className="topbar">
          <div className="skeleton skeleton-line medium" />
          <div className="skeleton skeleton-circle" />
        </header>
        <div className="content">
          <div style={{ display: "grid", gap: 12, marginBottom: 26 }}>
            <div className="skeleton skeleton-line short" />
            <div className="skeleton skeleton-title" />
            <div className="skeleton skeleton-line medium" />
          </div>
          <div className="skeleton skeleton-block" style={{ minHeight: 250, marginBottom: 28 }} />
          <div className="skeleton skeleton-line medium" style={{ marginBottom: 14 }} />
          <div className="metric-grid">
            {Array.from({ length: 4 }, (_, index) => <div key={index} className="skeleton skeleton-card" />)}
          </div>
          <div className="steps-grid" style={{ marginTop: 16 }}>
            {Array.from({ length: 3 }, (_, index) => <div key={index} className="skeleton skeleton-card" style={{ minHeight: 170 }} />)}
          </div>
        </div>
      </section>
    </main>
  );
}

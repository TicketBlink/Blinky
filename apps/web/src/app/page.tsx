const navigation = [
  ["Overview", "Overview", "/", true],
  ["Knowledge", "Knowledge library", "/knowledge", false],
  ["Simulations", "Simulation lab", "#", false],
  ["Scenarios", "Test scenarios", "/scenarios", false],
  ["Reports", "Reports & insights", "#", false],
  ["Integrations", "Integrations", "#", false],
  ["Get started", "Browser setup & AI prompt", "/get-started", false],
  ["Setup", "First-launch setup", "/onboarding", false],
  ["Models", "Model management", "/models", false],
  ["Settings", "Settings", "/settings", false],
] as const;

const metrics = [
  { label: "Knowledge sources", value: "—", note: "Not connected yet" },
  { label: "Scenarios created", value: "—", note: "Your test library" },
  { label: "Simulations run", value: "—", note: "Conversation tests" },
  { label: "Latest pass rate", value: "—", note: "Available after testing" },
];

export default function Home() {
  return (
    <main className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#" aria-label="Blinky home"><span className="brand-mark">b</span><span>Blinky</span></a>
        <div className="workspace-label">WORKSPACE</div>
        <button className="workspace-switch"><span className="workspace-avatar">T</span><span><strong>My workspace</strong><small>Local environment</small></span><span className="chevron">⌄</span></button>
        <nav aria-label="Main navigation">
          {navigation.map(([key, label, href, active]) => (
            <a key={key} href={href} className={active ? "nav-link active" : "nav-link"} aria-current={active ? "page" : undefined}>
              <span className="nav-dot">{active ? "◈" : "·"}</span>{label}{href === "#" && <span className="soon">Soon</span>}
            </a>
          ))}
        </nav>
        <div className="sidebar-bottom"><span className="status-dot" /> Local-first mode <small>v0.1.0 · Foundation</small></div>
      </aside>

      <section className="main-panel">
        <header className="topbar"><div className="breadcrumb">Workspace <span>/</span> Overview</div><div className="topbar-right"><span className="connection"><i /> Local environment</span><div className="avatar">TB</div></div></header>
        <div className="content">
          <div className="welcome-row"><div><div className="eyebrow">YOUR AI QUALITY WORKSPACE</div><h1>Good to see you.</h1><p className="intro">Make every customer conversation a better one.</p></div><span className="build-tag">EARLY ACCESS · FOUNDATION</span></div>

          <section className="hero-card">
            <div className="hero-copy"><div className="hero-kicker"><span className="spark">✳</span> THE BLINKY WORKFLOW</div><h2>Know your support AI<br />is ready for customers.</h2><p>Bring your brand knowledge, create realistic customer conversations, and uncover problems before they reach your customers.</p><div className="hero-actions"><a className="primary-button" href="/get-started">Run Blinky in browser <span>↗</span></a><span className="local-note"><i /> Runs on your infrastructure</span></div></div>
            <div className="hero-art" aria-hidden="true"><div className="orbit orbit-one" /><div className="orbit orbit-two" /><div className="orbit-core"><span>✳</span></div><div className="orbit-label label-top">KNOWLEDGE</div><div className="orbit-label label-right">SIMULATE</div><div className="orbit-label label-bottom">EVALUATE</div><div className="orbit-label label-left">IMPROVE</div></div>
          </section>

          <div className="section-heading"><div><h2>Workspace snapshot</h2><p>Your testing activity will appear here.</p></div><a className="upload-button" href="/get-started">Open setup guide</a></div>
          <div className="metric-grid">{metrics.map((metric) => <article className="metric-card" key={metric.label}><div className="metric-label">{metric.label}<span>↗</span></div><div className="metric-value">{metric.value}</div><div className="metric-note">{metric.note}</div></article>)}</div>

          <section className="getting-started" id="getting-started"><div className="section-heading"><div><h2>Getting started</h2><p>Three steps to your first meaningful test.</p></div><span className="progress-label">0 of 3 complete</span></div><div className="steps-grid"><article className="step-card"><span className="step-number">01</span><div className="step-icon">▤</div><h3>Add brand knowledge</h3><p>Bring FAQs, policies, product details and support documentation into one place.</p><span className="step-state">Coming soon</span></article><article className="step-card"><span className="step-number">02</span><div className="step-icon">◉</div><h3>Connect a support AI</h3><p>Choose the chatbot you want to test, with safe test-mode isolation.</p><span className="step-state">Coming soon</span></article><article className="step-card"><span className="step-number">03</span><div className="step-icon">⌁</div><h3>Run your first simulation</h3><p>Simulate customers, inspect the evidence and improve your AI experience.</p><span className="step-state">Coming soon</span></article></div></section>
          <footer>Built for safer, more reliable customer-support AI. <span>Open source · Apache 2.0</span></footer>
        </div>
      </section>
    </main>
  );
}

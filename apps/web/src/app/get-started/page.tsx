"use client";

import { useState } from "react";

const repository = "https://github.com/TicketBlink/Blinky";
const macCommand = String.raw`git clone https://github.com/TicketBlink/Blinky.git && cd Blinky && npm install && node scripts/run-python.mjs -m pip install -e "apps/api[dev]" && npm run start:browser`;
const windowsCommand = String.raw`git clone https://github.com/TicketBlink/Blinky.git; if ($LASTEXITCODE -ne 0) { throw "Git clone failed" }; Set-Location Blinky; npm install; if ($LASTEXITCODE -ne 0) { throw "npm install failed" }; node scripts/run-python.mjs -m pip install -e "apps/api[dev]"; if ($LASTEXITCODE -ne 0) { throw "API dependency installation failed" }; npm run start:browser`;
const vibePrompt = `You are my setup assistant. Help me run Blinky locally in my web browser.

OFFICIAL PROJECT
- Repository: https://github.com/TicketBlink/Blinky
- Product: Blinky, an open-source local-first AI customer-support chatbot testing and evaluation platform.
- License: Apache 2.0.

GOAL
Clone the official repository, check prerequisites, install dependencies, start Blinky locally, and open the browser interface. Do not redesign or rewrite the project. Do not deploy it publicly.

REQUIREMENTS
- Node.js 22+ and npm 10+
- Python 3.11+
- Git
- macOS, Windows 10/11 x64, or Linux
- A local AI runtime is optional and only needed for local AI simulation/evaluation. Blinky supports Ollama and OpenAI-compatible local servers such as LM Studio, Jan, and llama.cpp. Do not install a runtime or download model weights if I already have one; ask me before installing anything.

SETUP
1. Check that Node.js 22+, npm 10+, Python 3.11+, and Git are installed. Explain any missing prerequisite and link only to official download sites.
2. Locate the repository safely. If the current directory is already the Blinky Git repository, verify its origin is exactly https://github.com/TicketBlink/Blinky.git. Otherwise, if a child folder named Blinky is the repository, enter it and verify its origin. If neither exists, clone the official repository. Inspect git status and preserve all local changes. Never reset, clean, overwrite, or automatically pull. If an existing repository has a different origin, stop and ask me.
3. In the verified repository root, install dependencies and start both local services.

   macOS/Linux (works from the repository root or its parent folder):
   if [ -d .git ]; then
     test "$(git remote get-url origin)" = "https://github.com/TicketBlink/Blinky.git" || { echo "Not the official Blinky repository; stopping."; exit 1; }
     git status --short
   elif [ -d Blinky/.git ]; then
     cd Blinky || exit 1
     test "$(git remote get-url origin)" = "https://github.com/TicketBlink/Blinky.git" || { echo "Not the official Blinky repository; stopping."; exit 1; }
     git status --short
   else
     git clone https://github.com/TicketBlink/Blinky.git || exit 1
     cd Blinky || exit 1
   fi
   npm install
   node scripts/run-python.mjs -m pip install -e "apps/api[dev]"
   npm run start:browser

   Windows PowerShell (works from the repository root or its parent folder):
   if (Test-Path ".git") {
     if ((git remote get-url origin) -ne "https://github.com/TicketBlink/Blinky.git") { throw "This is not the official Blinky repository; stopping without changes." }
     git status --short
   } elseif (Test-Path "Blinky/.git") {
     Set-Location Blinky
     if ((git remote get-url origin) -ne "https://github.com/TicketBlink/Blinky.git") { throw "This is not the official Blinky repository; stopping without changes." }
     git status --short
   } else {
     git clone https://github.com/TicketBlink/Blinky.git
     if ($LASTEXITCODE -ne 0) { throw "Git clone failed" }
     Set-Location Blinky
   }
   npm install
   if ($LASTEXITCODE -ne 0) { throw "npm install failed" }
   node scripts/run-python.mjs -m pip install -e "apps/api[dev]"
   if ($LASTEXITCODE -ne 0) { throw "API dependency installation failed" }
   npm run start:browser
4. Open http://127.0.0.1:3000 in my browser. The browser setup guide is https://github.com/TicketBlink/Blinky/blob/main/docs/BROWSER-SETUP.md.
5. Keep the terminal process running while Blinky is in use. Explain how to stop it with Ctrl+C.
6. If a command fails, diagnose the actual error, make the smallest safe correction, and retry. Never claim success without checking that the API and browser both respond.
7. In Blinky Settings → Local AI runtime, help me connect to an existing Ollama or OpenAI-compatible local server (LM Studio, Jan, llama.cpp). Discover already-installed model IDs and test them. Do not install a runtime or download model weights unless I explicitly ask.

SECURITY AND COST RULES
- Run locally only. Do not expose the API or web server to the public internet or local network.
- Do not create cloud resources, paid accounts, API keys, GitHub Actions, CI workflows, or deploy anything.
- Do not send project files, prompts, knowledge documents, or data to third-party services.
- Do not delete, reset, overwrite, or migrate existing user data without explicit permission.
- Do not install Ollama, LM Studio, Jan, llama.cpp, models, packages outside the listed project dependencies, or system tools without explaining what is needed and getting approval. If I already have a compatible local runtime, use it from Blinky Settings and discover its existing model IDs.
- Never put secrets in source files or terminal output.

WHAT TO REPORT
Tell me which prerequisites passed, the exact commands run, any errors and fixes, whether the API and browser started, the local URL, where local data is stored, and how to stop Blinky. If setup cannot be completed, explain the precise blocker and the next action. `;

export default function GetStartedPage() {
  const [copied, setCopied] = useState("");
  async function copy(label: string, value: string) {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(label);
      window.setTimeout(() => setCopied(""), 2200);
    } catch {
      setCopied("Clipboard unavailable — select and copy the text manually.");
    }
  }

  return <main className="knowledge-page">
    <div className="knowledge-breadcrumb"><a href="/">Workspace</a><span>/</span>Get started</div>
    <div className="knowledge-heading"><div><div className="eyebrow">BLINKY · LOCAL SETUP</div><h1>Run Blinky in your browser</h1><p>Choose the setup style that suits you. Everything runs on your own computer.</p></div></div>
    {copied && <div className="message" role="status">{copied === "Clipboard unavailable — select and copy the text manually." ? copied : copied + " copied."}</div>}
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>Option 1 · Let an AI coding assistant set it up</h2><p>Copy the complete prompt into ChatGPT, Claude, Cursor, Windsurf, VS Code or another coding assistant that can use your terminal.</p></div></div>
      <p>The prompt includes the official repository, prerequisites, commands, local-only security rules, no-cost restrictions and success checks.</p>
      <button className="primary-button" type="button" onClick={() => void copy("AI setup prompt", vibePrompt)}>Copy complete AI setup prompt</button>
      <details className="scenario-expected"><summary>Preview the prompt</summary><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{vibePrompt}</pre></details>
    </section>
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>Option 2 · One command</h2><p>For computers that already have Git, Node.js 22+ and Python 3.11+ installed.</p></div></div>
      <p>Open Terminal on macOS/Linux or PowerShell on Windows, then use the matching command below:</p>
      <pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{macCommand}</pre>
      <button className="primary-button" type="button" onClick={() => void copy("macOS/Linux commands", macCommand)}>Copy macOS/Linux commands</button>
      <p><b>Windows PowerShell:</b></p>
      <pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{windowsCommand}</pre>
      <button className="upload-button" type="button" onClick={() => void copy("Windows PowerShell commands", windowsCommand)}>Copy Windows commands</button>
      <p>When startup completes, open <a href="http://127.0.0.1:3000" target="_blank" rel="noreferrer">http://127.0.0.1:3000</a>. Keep the terminal open. Press Ctrl+C to stop Blinky.</p>
      <p className="knowledge-footnote">The command is for a fresh checkout. If you already have a Blinky folder with changes, use the step-by-step method instead so your work is not overwritten.</p>
    </section>
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>Option 3 · Step by step</h2><p>Install only what is missing, then run each command separately.</p></div></div>
      <ol>
        <li><b>Install Git.</b> <a href="https://git-scm.com/downloads" target="_blank" rel="noreferrer">Official Git downloads</a>.</li>
        <li><b>Install Node.js 22 or newer (npm 10+).</b> <a href="https://nodejs.org/en/download" target="_blank" rel="noreferrer">Official Node.js downloads</a>.</li>
        <li><b>Install Python 3.11 or newer.</b> <a href="https://www.python.org/downloads/" target="_blank" rel="noreferrer">Official Python downloads</a>.</li>
        <li><b>Clone the repository:</b><pre>git clone {repository}</pre><button className="upload-button" type="button" onClick={() => void copy("Clone command", "git clone " + repository)}>Copy command</button></li>
        <li><b>Enter the project folder:</b><pre>cd Blinky</pre><button className="upload-button" type="button" onClick={() => void copy("Folder command", "cd Blinky")}>Copy command</button></li>
        <li><b>Install web dependencies:</b><pre>npm install</pre><button className="upload-button" type="button" onClick={() => void copy("Web dependencies command", "npm install")}>Copy command</button></li>
        <li><b>Install API dependencies:</b><pre>node scripts/run-python.mjs -m pip install -e "apps/api[dev]"</pre><button className="upload-button" type="button" onClick={() => void copy("API dependencies command", 'node scripts/run-python.mjs -m pip install -e "apps/api[dev]"')}>Copy command</button></li>
        <li><b>Start Blinky:</b><pre>npm run start:browser</pre><button className="upload-button" type="button" onClick={() => void copy("Start command", "npm run start:browser")}>Copy command</button></li>
        <li><b>Open the app:</b> <a href="http://127.0.0.1:3000" target="_blank" rel="noreferrer">http://127.0.0.1:3000</a>. Leave the terminal running; press Ctrl+C when finished.</li>
      </ol>
    </section>
    <section className="quality-panel">
      <div className="quality-heading"><div><h2>Use an AI model you already have</h2><p>No need to download the same model again.</p></div></div>
      <p>If you already use Ollama, LM Studio, Jan, llama.cpp, or another OpenAI-compatible local server, start its local API server before opening Blinky. Go to <a href="/settings">Settings → Local AI runtime</a>, choose the matching provider, discover existing model IDs, test a model, and select it for the simulator and evaluator.</p>
      <p>Model files are not copied into Blinky; Blinky uses the existing local runtime. Compatible local server URLs must use localhost or a loopback IP and the standard OpenAI-compatible /v1/models and /v1/chat/completions endpoints. Built-in model download management is currently Ollama-only.</p>
    </section>
    <p><a href={repository} target="_blank" rel="noreferrer">View the official Blinky repository</a> · <a href="/onboarding">Local AI onboarding</a> · <a href="/settings">Settings</a></p>
  </main>;
}

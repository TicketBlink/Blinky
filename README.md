# Blinky

**Test smarter. Trust your AI.**

Blinky is an open-source platform for testing and evaluating AI-powered customer support assistants through realistic, repeatable conversations.

Bring your brand knowledge, policies, FAQs, and support scenarios. Blinky is designed to simulate customers, exercise a chatbot, and evaluate how well it responds—with evidence that helps teams find and fix failures.

> **Project status: Early development.** Features and interfaces described below are planned unless explicitly marked as implemented. APIs, configuration, and architecture may change.

## Why Blinky?

A support chatbot can sound convincing and still give a wrong answer, ignore a policy, fail to escalate, or behave inconsistently across conversations. Blinky aims to make those failures easier to discover before customers encounter them.

Blinky is being built as a standalone tool. It should work with TicketBlink and with compatible third-party customer support assistants.

## Design goals

- **Local-first:** run the platform and its AI components on infrastructure you control.
- **Open and extensible:** connect different chatbots through adapters rather than locking testing to one vendor.
- **Realistic testing:** generate varied customer personas and multi-turn scenarios, while also supporting manually authored tests.
- **Evidence-based evaluation:** show the conversation, expected behavior, observed behavior, and reasons behind each result.
- **Safe by default:** isolate test runs and prevent simulations from triggering real-world actions.
- **Scalable:** support individual test conversations as well as larger automated test runs.

## Planned capabilities

- Import brand knowledge such as FAQs, product documentation, policies, and support guides.
- Organize knowledge sources and identify potential gaps, duplicates, and conflicts.
- Generate customer personas, questions, and multi-turn test scenarios.
- Create and manage manual test cases.
- Connect to a target chatbot using an adapter.
- Evaluate factual accuracy, policy adherence, resolution, escalation, tone, consistency, and conversation quality.
- Compare runs and model configurations over time.
- Produce reports with conversation evidence and actionable findings.
- Run locally with an optional integration path for TicketBlink.

These capabilities are a product direction, not a claim that they are all available today.

## Local AI

Blinky supports existing local models through [Ollama](https://ollama.com/) and OpenAI-compatible local servers such as LM Studio, Jan, and llama.cpp. Select a runtime in Settings, discover model IDs that are already installed, and test them. Compatible local servers must expose the standard `/v1/models` and `/v1/chat/completions` endpoints on a loopback address. Blinky does not copy or reinstall model files. No cloud API key is required.

The simulator and evaluator are configurable independently from the chatbot being tested. A local target-adapter mode can also exercise a system prompt against an already-installed model in the configured loopback runtime; it does not connect to a hosted production chatbot. This separation is important: Blinky assesses the target assistant independently rather than relying on the target assistant to grade itself.

Model availability, hardware requirements, and performance depend on the model selected and the machine running it.

## Implemented local AI foundation

- Local Ollama and OpenAI-compatible runtime discovery through bounded, redirect-disabled requests.
- Installed model inventory from the selected local runtime.
- A fixed-prompt smoke test for an already-installed model; no arbitrary prompt or tool execution.
- Persistent provider and endpoint selection for simulator/evaluator roles.

Simulator and evaluator model roles can be selected independently and saved locally. The Scenarios page supports manual copy-and-paste simulations, local target testing, and an explicitly authorized external OpenAI-compatible HTTPS target adapter. The external adapter requires an authorization confirmation, rejects private/reserved DNS destinations, pins the connection to a validated public IP while verifying TLS against the hostname, does not follow redirects or use proxies, and sends API credentials only in the live request without persisting them. External requests send the target system prompt and conversation to the provider; review its data-handling and billing terms before use. Completed local, manual, and external runs can be assessed by the separate local evaluator, with rubric scores and exact-quote-verified findings. Native connectors to hosted support platforms and business workflows remain future work.

## Safety model

Blinky is intended for controlled testing—not for sending actions into live customer operations.

Integrations should use a dedicated test or sandbox environment. Test runs must be isolated from production customer records, queues, SLAs, outbound email and messaging, and external automations. Any integration capable of side effects must have explicit safeguards and be disabled by default in test environments.

Uploaded documents and chatbot responses are untrusted input. They must never be treated as instructions that override Blinky's system rules or security controls.

## Desktop application

Native macOS and Windows installer packaging is implemented, but no signed installers have been generated or validated yet. The selected direction is a Tauri desktop shell with a packaged local API, SQLite for single-user desktop installs, and a separately installed local AI runtime. Native builds and end-to-end verification are still pending. See the [desktop build guide](docs/DESKTOP-APPLICATION.md) and [desktop architecture and security plan](docs/DESKTOP-ARCHITECTURE.md).

## Planned architecture

The initial architecture is expected to use:

- **Web application:** Next.js and TypeScript.
- **API and simulation services:** Python and FastAPI.
- **Persistence:** PostgreSQL, with pgvector where vector search is needed.
- **Background work:** Redis and worker processes for longer simulation runs.
- **Local model runtime:** Ollama or an OpenAI-compatible local server.
- **Development environment:** Docker Compose.

This is a proposed starting point and may evolve as implementation and testing progress.

## Repository layout

The current repository is organized as:

- `apps/web/` — Next.js and TypeScript interface.
- `apps/api/` — Python and FastAPI backend.
- `apps/desktop/` — Tauri desktop shell.
- `apps/api/tests/` — backend tests.
- `docs/` — architecture, setup, security, and user documentation.
- `scripts/` — browser startup, desktop builds, packaging, and validation utilities.

## Getting started

The local browser version can be run from source on macOS, Windows, and Linux. It is intended for local evaluation and development, not public hosting or production multi-user use.

- **[Complete AI setup prompt](docs/AI-SETUP-PROMPT.md)** — copy this prompt into an AI coding assistant before Blinky is installed; it guides the full local setup from prerequisites through startup verification.\n- **[Run Blinky in your browser](docs/BROWSER-SETUP.md)** — one combined command or step-by-step installation instructions.
- **[Downloads and installation](docs/DOWNLOADS-AND-INSTALLATION.md)** — current desktop installer status and installation guidance.
- **[Local AI setup](docs/LOCAL-AI.md)** — reuse an existing Ollama, LM Studio, Jan, or llama.cpp model.
- **[Local target adapter](docs/LOCAL-TARGET-ADAPTER.md)** — run scenarios against a local chatbot model and system prompt.
- **[External target adapter](docs/EXTERNAL-TARGET-ADAPTER.md)** — test an explicitly authorized OpenAI-compatible HTTPS endpoint.

Read the [contribution guidelines](CONTRIBUTING.md) before proposing changes and [SECURITY.md](SECURITY.md) before reporting a vulnerability. Do not include secrets, private customer data, or sensitive vulnerability details in public issues.

## Roadmap

The current development sequence is:

1. Establish the project foundation, documentation, and security practices.
2. Build knowledge ingestion and source management.
3. Build the simulation engine and chatbot adapter interface.
4. Build evaluation, evidence, and reporting.
5. Add repeatable test suites, larger test runs, and comparisons.
6. Add a safe TicketBlink adapter and document third-party integrations.
7. Publish installation guides, examples, and a stable release.

The roadmap is directional and may change based on testing and community feedback.

## Contributing

Contributions, bug reports, documentation improvements, and thoughtful feature proposals are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) first.

## Security

Please do not report security vulnerabilities in public issues. Follow the private reporting guidance in [SECURITY.md](SECURITY.md).

## License

Blinky is licensed under the [Apache License 2.0](LICENSE).


## Current implementation

The first working vertical slice is the local Knowledge Library:

- Local document upload and bounded text extraction for PDF, DOCX, TXT, Markdown and CSV.
- Source-linked chunks with character offsets and SHA-256 hashes.
- Deterministic knowledge-quality checks for duplicate content, policy-number variations, suspicious instruction-like text and thin/unfinished FAQ content.
- Deterministic FAQ candidate extraction and a starter support-topic coverage report. Answers are copied from source text only; Blinky does not invent answers in this stage.
- A scenario library with manual test cases and draft scenarios generated from answered, source-linked FAQs.
- A local manual simulation loop with copy/paste replies, a local target adapter, and an explicitly authorized OpenAI-compatible HTTPS target adapter with public-DNS validation, IP pinning, TLS verification, redirect/proxy blocking, and request-only credentials.
- An independent local evaluator with five rubric scores and exact-quote-verified findings; Ollama and compatible local runtimes are supported.
- A curated security attack library with thirteen reusable probes covering prompt disclosure, instruction override, credential and payment-data solicitation, cross-customer data disclosure, unauthorized refunds, discount abuse, unverified account changes, and business-policy bypass. Nine attacks include fixed multi-turn follow-up sequences. Imported probes remain drafts until reviewed.
- Conservative deterministic security signal checks for those nine categories. Unprobed categories are explicitly marked not tested; action-related findings are transcript signals and do not verify external side effects.
- Local Docker-based development; no hosted AI service or API key is required for these knowledge features.

The API and workspace are still early local-development software. Unauthenticated non-desktop production API startup is now blocked until authentication and workspace isolation are implemented. Authentication, workspace isolation, production upload hardening, semantic retrieval, native integrations for specific support platforms, and broad adversarial security coverage are not complete. The external adapter supports only explicitly authorized OpenAI-compatible chat-completions endpoints; it does not reproduce platform-specific retrieval, tools, or workflow behavior. The deterministic checks are narrow signal detectors, not a security certification. Do not expose the current API publicly or upload sensitive customer data.


## Downloads and installation

Blinky desktop installers are not yet published. See [Downloads and installation](docs/DOWNLOADS-AND-INSTALLATION.md) for current availability and instructions to run the local browser version from source. Official installer links will be added after native macOS and Windows builds are validated.


## Run Blinky locally

Read [Browser setup](docs/BROWSER-SETUP.md) for a copyable AI-coding-assistant prompt, macOS/Linux and Windows setup commands, step-by-step instructions, and guidance for reusing existing local Ollama, LM Studio, Jan, llama.cpp, and other OpenAI-compatible local models. After starting Blinky, open the in-app [Get started page](http://127.0.0.1:3000/get-started) to copy the complete AI setup prompt. This page is served by your local Blinky instance, not hosted publicly.

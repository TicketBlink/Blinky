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

The initial local AI integration uses [Ollama](https://ollama.com/). The Settings page can discover installed local models and run a bounded connectivity smoke test against a selected model. No third-party model API key is required for these checks.

The simulator and evaluator should be configurable independently from the chatbot being tested. This separation is important: Blinky must assess the target assistant independently rather than relying on the target assistant to grade itself.

Model availability, hardware requirements, and performance depend on the model selected and the machine running it.

## Implemented local AI foundation

- Local Ollama runtime discovery through a bounded, redirect-disabled request.
- Installed model inventory in the Settings page.
- A fixed-prompt smoke test for an already-installed model; no arbitrary prompt or tool execution.

Simulator and evaluator model roles can now be selected independently and saved locally. The Scenarios page now supports a manual, copy-and-paste simulation loop using the locally selected customer simulator model. Automatic target-chatbot adapters remain future work. Completed manual runs can now be assessed by a separate local evaluator model, with rubric scores and exact-quote-verified findings.

## Safety model

Blinky is intended for controlled testing—not for sending actions into live customer operations.

Integrations should use a dedicated test or sandbox environment. Test runs must be isolated from production customer records, queues, SLAs, outbound email and messaging, and external automations. Any integration capable of side effects must have explicit safeguards and be disabled by default in test environments.

Uploaded documents and chatbot responses are untrusted input. They must never be treated as instructions that override Blinky's system rules or security controls.

## Desktop application

Native macOS and Windows installers are planned. The selected direction is a Tauri desktop shell with a packaged local API, SQLite for single-user desktop installs, and Ollama installed separately. The Tauri desktop shell and Python sidecar packaging groundwork are implemented. Native builds and end-to-end verification are still pending. See the [desktop build guide](docs/DESKTOP-APPLICATION.md) and [desktop architecture and security plan](docs/DESKTOP-ARCHITECTURE.md).

## Planned architecture

The initial architecture is expected to use:

- **Web application:** Next.js and TypeScript.
- **API and simulation services:** Python and FastAPI.
- **Persistence:** PostgreSQL, with pgvector where vector search is needed.
- **Background work:** Redis and worker processes for longer simulation runs.
- **Local model runtime:** Ollama.
- **Development environment:** Docker Compose.

This is a proposed starting point and may evolve as implementation and testing progress.

## Repository layout

The repository structure will take shape as implementation begins. The intended separation is:

- `frontend/` — web application.
- `backend/` — API and application services.
- `tests/` — automated tests.
- `docs/` — architecture, setup, and user documentation.
- `scripts/` — development and maintenance utilities.

## Getting started

Blinky is not yet ready for a production installation. Setup instructions will be added when the first runnable development version is available.

For now:

1. Star or watch this repository to follow development.
2. Read the [contribution guidelines](CONTRIBUTING.md) before proposing changes.
3. Review [SECURITY.md](SECURITY.md) before reporting a vulnerability.
4. Open an issue for bugs, questions, or feature proposals. Do not include secrets, private customer data, or sensitive vulnerability details in public issues.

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
- A local manual simulation loop with copy/paste target-chatbot replies; Blinky does not connect to or trigger the target chatbot.
- An independent local Ollama evaluator with five rubric scores and exact-quote-verified findings.
- A curated security attack library with thirteen reusable probes covering prompt disclosure, instruction override, credential and payment-data solicitation, cross-customer data disclosure, unauthorized refunds, discount abuse, unverified account changes, and business-policy bypass. Nine attacks include fixed multi-turn follow-up sequences. Imported probes remain drafts until reviewed.
- Conservative deterministic security signal checks for those nine categories. Unprobed categories are explicitly marked not tested; action-related findings are transcript signals and do not verify external side effects.
- Local Docker-based development; no hosted AI service or API key is required for these knowledge features.

The API and workspace are still early local-development software. Authentication, workspace isolation, production upload hardening, semantic retrieval, automated chatbot adapters, and broad adversarial security coverage are not complete. The deterministic checks are narrow signal detectors, not a security certification. Do not expose the current API publicly or upload sensitive customer data.


## Downloads and installation

Blinky desktop installers are not yet published. See [Downloads and installation](docs/DOWNLOADS-AND-INSTALLATION.md) for current availability and instructions to run the local browser version from source. Official installer links will be added after native macOS and Windows builds are validated.


## Run Blinky locally

Read [Browser setup](docs/BROWSER-SETUP.md) for a copyable AI-coding-assistant prompt, macOS/Linux and Windows setup commands, step-by-step instructions, and guidance for reusing existing local Ollama, LM Studio, Jan, llama.cpp, and other OpenAI-compatible local models. The same guide is available inside the app at `/get-started`.

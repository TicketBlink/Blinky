# Development setup

## Prerequisites

- macOS or Linux
- Node.js 22+ and npm 10+
- Python 3.11+
- Docker Desktop or Docker Engine with Compose

## One-time local configuration

From the repository root:

```bash
cp .env.example .env
```

Keep .env private; it is ignored by Git. The sample values are for local development only.

## Start PostgreSQL

```bash
docker compose -f infra/docker-compose.yml up -d db
```

The database port is bound to localhost. Do not expose this development database to the internet.

## Start the API

```bash
cd apps/api
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API docs: http://127.0.0.1:8000/docs

Migrations create the knowledge document metadata and extracted-text fields. Uploaded bytes remain in local storage (default: ./local-data relative to the API working directory).

## Start the web app

In a second terminal from the repository root:

```bash
npm install
npm run dev:web
```

Open http://localhost:3000 and choose Knowledge library in the sidebar.

## Checks

```bash
cd apps/api && pytest
cd apps/api && ruff check .
cd ../.. && npm run typecheck:web
cd ../.. && npm run lint:web
```

## Current knowledge-library scope

The library accepts PDF, DOCX, TXT, Markdown and CSV files, stores them locally, and extracts bounded plain text locally. PDF extraction is text-based only; scanned images require OCR, which is not included. Extraction is capped at 200 PDF pages, 20,000 CSV rows, 200 CSV columns, and 1,000,000 extracted characters per document. AI interpretation, embeddings, antivirus scanning, authentication, and multi-user workspace authorization are not implemented. Keep the app on your own machine and do not upload sensitive customer information yet.


## Knowledge chunk preparation

After successful extraction, Blinky deterministically splits each document into overlapping text chunks (up to 1,200 characters with a 150-character overlap). Each chunk stores its document ID, stable position within that document, source character offsets, and SHA-256 content hash. Use `GET /api/v1/knowledge/documents/{document_id}/chunks` to inspect the prepared chunks. Failed extractions do not create chunks. This stage does not create embeddings or perform semantic search.


## Knowledge quality review

Use `GET /api/v1/knowledge/documents/quality-report` or the **Analyze quality** action in the Knowledge Library. The first-pass report runs locally without an AI model and checks for identical chunks across sources, numeric variations in similarly worded policy statements, instruction-like text, very short extracted sources, and FAQ-like questions without substantial following text. Findings include source document IDs and short evidence excerpts.

These are review candidates, not authoritative conclusions. The analyzer can miss subtle conflicts and can flag harmless wording. A clean report does not prove that the knowledge is complete, correct, or safe. Review all warnings manually.


## Scenario library and simulation records

Open **Test scenarios** in the sidebar. You can create manual test cases or use **Generate drafts from knowledge** to turn answered, source-linked FAQ candidates into editable draft scenarios. Generated scenarios retain their source document and chunk IDs. Review the copied source answer and expected behavior before marking a scenario ready.

Scenario API endpoints are documented in [SCENARIOS-AND-SIMULATIONS.md](SCENARIOS-AND-SIMULATIONS.md). A ready scenario can create an empty simulation-run record. This is bookkeeping only: it does not call a chatbot, generate customer messages, or evaluate a response. Execution remains disabled until a sandbox contract and side-effect protections are implemented.

## Knowledge intelligence and FAQ discovery

Use `GET /api/v1/knowledge/documents/intelligence-report` or **Analyze coverage & FAQs** in the Knowledge Library. The report scans up to 100 documents and 5,000 chunks and provides:

- Explicit FAQ candidates extracted from question-mark lines, simple Q/A prefixes, and tab-delimited question/answer rows.
- Answers copied from adjacent source text only; missing answers remain blank and are clearly marked.
- Source document, chunk, and character-offset references for every detected FAQ candidate.
- A starter support-topic taxonomy covering shipping, returns, refunds, billing, accounts, products, warranty, cancellations, privacy, subscriptions, escalation, and business hours.
- Examples of source chunks supporting each detected topic, plus topics not detected.

This is deterministic local analysis, not semantic AI. Topic gaps are prompts for human review, not requirements. It does not create FAQ answers, decide policy truth, or prove that a topic is irrelevant. Check each candidate against the original source before using it. The endpoint is unauthenticated local-development functionality; do not expose it publicly.


## Local AI model configuration

Start Ollama locally and install the models you want to use. Blinky does not download model weights. The default API address is `http://localhost:11434`; when the API runs in Docker and Ollama runs on the host, set `OLLAMA_BASE_URL=http://host.docker.internal:11434` in your private `.env` file.

Open **Settings** to inspect installed models, run a fixed local connectivity test, and choose separate models for the customer simulator and response evaluator. Different models are recommended to reduce self-evaluation bias. The model-role selections are stored in the local database; `alembic upgrade head` applies the required migration.

The smoke test sends only a fixed, non-customer prompt to the selected installed model. This does not yet execute scenarios or connect to a target chatbot. See [LOCAL-AI.md](LOCAL-AI.md) for endpoint and safety details.

# Development setup

## Prerequisites

- macOS or Linux
- Node.js 22+ and npm 10+
- Python 3.11+
- Docker Desktop or Docker Engine with Compose

## One-time local configuration

From the repository root, run:\n\n```bash\ncp .env.example .env\n```\n\nKeep .env private; it is ignored by Git. The sample values are for local development only.

## Start PostgreSQL

From the repository root:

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

The first migration creates the knowledge document metadata table. Uploaded file bytes are stored in the local storage directory configured by LOCAL_STORAGE_PATH (default: ./local-data relative to the API working directory).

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

The initial library accepts PDF, DOCX, TXT, Markdown and CSV files, stores them locally, and lists their metadata. It does not yet extract text, index content, scan files with antivirus, or interpret document contents. Authentication and multi-user workspace authorization are not implemented, so keep the app on your own machine and do not upload sensitive customer information.

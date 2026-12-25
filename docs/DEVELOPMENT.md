# Development setup

## Prerequisites

- macOS or Linux
- Node.js 22+ and npm 10+
- Python 3.11+
- Docker Desktop or Docker Engine with Compose

## Start PostgreSQL

From the repository root:

```bash
docker compose -f infra/docker-compose.yml up -d db
```

The database listens only on localhost. Development defaults are intentionally local-only and must never be reused in production.

## Start the API

```bash
cd apps/api
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API docs: http://127.0.0.1:8000/docs

## Start the web app

In a second terminal from the repository root:

```bash
npm install
npm run dev:web
```

Open http://localhost:3000.

## Checks

```bash
cd apps/api && pytest
cd apps/api && ruff check .
cd ../.. && npm run typecheck:web
cd ../.. && npm run lint:web
```

The current web dashboard is a static foundation shell. Product workflows are not implemented yet.

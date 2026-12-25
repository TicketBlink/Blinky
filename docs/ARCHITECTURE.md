# Blinky architecture

## Current foundation

Blinky is a local-first application with a Next.js web client, a FastAPI service, and PostgreSQL with the pgvector extension available. The initial foundation intentionally has no external AI dependency and does not execute uploaded content.

- **Web:** Next.js App Router, React, strict TypeScript.
- **API:** FastAPI, Pydantic Settings, SQLAlchemy 2.x dependencies.
- **Database:** PostgreSQL 16 with pgvector installed for future retrieval workflows.
- **Local models:** Ollama is an optional local endpoint. No model is downloaded or invoked automatically.
- **Infrastructure:** Docker Compose currently manages the database only. The API and web app can be run in development mode.

## Planned boundaries

1. Knowledge ingestion will store original files separately from extracted, normalized text.
2. Simulation, target-chatbot adapters, and evaluation will be separate modules and trust boundaries.
3. Simulator and evaluator model settings will be independently configurable.
4. Integration adapters will default to disabled and must support an explicit test/sandbox mode.
5. Workspace ownership will be part of persisted domain models and every data access path.

Redis/workers, authentication, workspace persistence, migrations, and integration adapters are intentionally deferred until their first real use case is implemented.

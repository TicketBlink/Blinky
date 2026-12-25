# Scenarios and simulation records

## Scenario library

Scenarios are reusable test definitions with a customer goal, opening message, expected behavior, status, and optional source links. Manually authored scenarios are supported. The **Generate drafts from knowledge** endpoint creates draft scenarios only from FAQ candidates that have an extracted answer and source chunk. It copies source answer text into expected behavior; it does not invent policy or answers. Review and edit every generated draft.

Endpoints:

- `GET /api/v1/scenarios`
- `POST /api/v1/scenarios`
- `POST /api/v1/scenarios/from-knowledge`
- `PATCH /api/v1/scenarios/{id}`
- `DELETE /api/v1/scenarios/{id}` (blocked when run history exists; archive instead)

Statuses are `draft`, `ready`, and `archived`. Only ready scenarios can create a simulation-run record.

## Simulation-run records (not execution)

- `POST /api/v1/simulation-runs` creates an isolated, empty run record for a ready scenario.
- `GET /api/v1/simulation-runs` lists records.
- New records are `not_started`, use `not_configured` execution mode, and contain an empty transcript.

**This does not execute a chatbot, call an integration, generate messages, or evaluate a response.** No adapter is connected. This intentional boundary prevents accidental production side effects until a dedicated sandbox contract, target capability declaration, and deny-by-default tool policy exist.

The API is still unauthenticated local-development software. Keep it bound to localhost; do not expose it publicly or upload sensitive customer information.

# Simulation batches

Blinky can prepare and track a batch of up to 100 reviewed scenarios at once.

## Create a batch

1. Review scenario drafts and mark suitable scenarios as **Ready**.
2. Select the ready scenarios in the scenario library.
3. Choose **Queue batch**. Blinky creates one independent simulation-run record per scenario and groups them under a persistent batch ID.
4. Open each queued run and use the existing manual conversation flow.
5. Complete each conversation, then run its local evaluation. You can run deterministic security checks across every completed run in the batch with one action.

The batch summary reports queued, in-progress, completed, and evaluated run counts, plus how many runs have deterministic security checks, failure signals, or untested categories. It tracks run records; it does not claim that every conversation passed.

## API

- `POST /api/v1/simulation-batches` accepts `scenario_ids` with 1–100 unique scenario IDs.
- Every referenced scenario must exist and have status `ready`. Validation happens before any batch or run is committed.
- `GET /api/v1/simulation-batches` returns the 50 most recent batch summaries.
- `POST /api/v1/simulation-batches/{batch_id}/security-checks` applies deterministic transcript-only checks to all completed runs in that batch (up to 100), preserving any existing evaluator report. The operation validates and prepares every report before committing updates.
- `GET /api/v1/simulation-runs` includes the optional `batch_id` for each run.

Each batch is committed atomically with its run records. Existing single-run creation remains supported. Existing runs have a null `batch_id`.

## Important execution boundary

This milestone is batch orchestration, not unattended target-chatbot automation. Runs are queued in `batch_manual` mode and still require the operator to copy customer messages into the target chatbot and paste its replies into Blinky. Blinky does not call a target chatbot, send messages, trigger integrations, or alter customer records. A future adapter must introduce an explicit test/sandbox contract and side-effect protections before unattended execution can be enabled.

## Storage

Migration `0006_simulation_batches` creates the batch table and adds a nullable foreign key from simulation runs. Deleting a batch record sets the run association to null; the runs themselves remain intact. Desktop SQLite and PostgreSQL are both supported by the migration's Alembic batch operation.

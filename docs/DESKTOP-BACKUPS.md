# Desktop data backups

Blinky desktop can export a local backup. The archive is a ZIP containing:

- A consistent SQLite database snapshot, including scenarios, simulation transcripts, evaluator results, model-role settings, and knowledge metadata.
- The original knowledge files referenced by that database.
- A manifest with the format version, entry sizes, and SHA-256 checksums.

Backups are created locally. No files are uploaded to TicketBlink or any other service. The export endpoint is available only in desktop mode and is protected by the per-launch desktop token and trusted Tauri origin checks.

## Important limitations

- The current export format is version 1. A restore workflow is not yet included; do not treat an exported archive as a verified restore until the restore feature is shipped.
- Keep backups somewhere separate from the computer running Blinky. A backup on the same disk does not protect against disk failure.
- The archive contains business knowledge, customer-like test conversations, and evaluation results. Store it as sensitive data and share it only with trusted people.
- The export refuses to proceed if the database is unhealthy, a referenced knowledge file is missing, a storage reference is unsafe, or the archive would exceed 2 GiB.
- Ollama model weights are not included. Install Ollama and download models separately after restoring an installation.

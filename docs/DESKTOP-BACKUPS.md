# Desktop data backups and restore

Blinky desktop can export and restore a local backup from **Settings → Data backup**.

A version 1 ZIP archive contains:

- A consistent SQLite database snapshot, including scenarios, simulation transcripts, evaluator results, model-role settings, and knowledge metadata.
- The original knowledge files referenced by that database.
- A manifest with the format version, entry sizes, and SHA-256 checksums.

Backups and restore staging happen locally. No files are uploaded to TicketBlink or any other service. Both endpoints are available only in desktop mode and are protected by the per-launch desktop token and trusted Tauri origin checks.

## Restore process

1. Select a Blinky backup ZIP in Settings and choose **Validate & prepare restore**.
2. Blinky checks the archive format, file paths, file sizes, SHA-256 checksums, SQLite integrity, and consistency between database records and knowledge files.
3. Close Blinky completely and reopen it. The desktop sidecar applies the staged restore before opening the database or running migrations.
4. If current data exists and is healthy, Blinky first creates `pre-restore-backup.zip` in its local app-data folder. Keep a separate backup outside the computer as well.

The current data remains active until the next application startup. Do not delete the pending restore file or interrupt the application while the restore is being applied. If startup reports that a restore could not be applied, keep the pending ZIP and the existing app-data folder; do not manually delete either.

## Safety and limitations

- Only version 1 Blinky backup archives are accepted.
- Restore rejects duplicate entries, path traversal, symbolic links, encrypted ZIP entries, unexpected files, invalid checksums, incomplete knowledge files, and archives larger than 2 GiB.
- The database is integrity-checked and its knowledge document references must match the files in the archive.
- Restore is applied before Alembic migrations. The current application may migrate an older backup forward, but backups from a newer incompatible application version are not guaranteed to work.
- The archive contains business knowledge, customer-like test conversations, and evaluation results. Store it as sensitive data and share it only with trusted people.
- Ollama model weights are not included. Install Ollama and download models separately after restoring an installation.

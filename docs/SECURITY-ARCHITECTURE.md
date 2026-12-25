# Security architecture

## Security principles

- Local-first: no telemetry or third-party AI calls are enabled by default.
- Secrets: real credentials belong in an ignored local environment file or a secrets manager, never in source control.
- Network exposure: the database port is bound to loopback; CORS is restricted to the configured local web origin by default.
- Least privilege: the API container runs as a non-root user.
- Uploads: future ingestion must enforce size limits, allowlisted formats, content inspection, generated storage names, and storage outside the web root. Documents are data, never trusted instructions.
- Integrations: future chatbot adapters must use explicit sandbox credentials and deny side-effecting actions by default.
- Isolation: future workspaces, knowledge records, runs, and reports must carry workspace ownership; authorization must be enforced server-side on every read and write.

## Current limitations

This is an early development foundation, not a production-secured deployment. Authentication, authorization, database migrations, encrypted file storage, rate limiting, audit events, backup/restore, and database readiness checks are not implemented. Do not expose this service to the public internet or use real customer data yet.

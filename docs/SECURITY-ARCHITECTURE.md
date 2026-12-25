# Security architecture

## Security principles

- Local-first: no telemetry or third-party AI calls are enabled by default.
- Secrets: real credentials belong in an ignored local environment file or a secrets manager, never in source control.
- Network exposure: the database port is bound to loopback; CORS is restricted to the configured local web origin by default.
- Least privilege: the API container runs as a non-root user.
- Uploads: extensions are allowlisted, stored under random server-generated names outside the web root, streamed with a configured byte limit, and checked against basic file-format signatures and structure. DOCX archives have entry-count, expanded-size and compression-ratio limits.
- Extraction: document content is converted to bounded plain text locally. Parsers do not execute macros, scripts, links, or embedded content. PDF extraction is text-only; OCR is not included.
- Untrusted content: extracted text is untrusted data, never trusted instructions. It must not override Blinky's system rules or security controls.
- Integrations: future chatbot adapters must use explicit sandbox credentials and deny side-effecting actions by default.
- Isolation: future workspaces, knowledge records, runs, and reports must carry workspace ownership; authorization must be enforced server-side on every read and write.

## Current limitations

This is an early local-development feature, not a production-secured deployment. Authentication, authorization, encrypted file storage, antivirus scanning, rate limiting, audit events, backup/restore, and per-workspace access control are not implemented. The API has no user authentication and the knowledge endpoints are not safe to expose publicly. Do not expose this service to the public internet or upload sensitive customer data yet.


- Chunk preparation: chunks are generated locally from extracted text with fixed size and overlap limits. Each chunk retains its source document ID and character offsets; a SHA-256 hash is recorded for integrity and later duplicate analysis. Chunk reads are currently local-development endpoints and inherit the knowledge API's lack of authentication.


- Knowledge quality checks run locally using deterministic patterns. They flag suspicious instruction-like phrases as untrusted content; they do not execute or follow document instructions. Duplicate, possible policy conflict, thin-content, and unanswered-question results are advisory and require human review.

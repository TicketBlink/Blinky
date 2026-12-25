# Local AI runtime

Blinky currently supports local Ollama discovery. The API reads the configured Ollama `/api/tags` endpoint to report whether the runtime is reachable and which models are already installed.

## Configure

The default endpoint is `http://localhost:11434`. For Docker-based development, `host.docker.internal` and the Compose service name `ollama` are also accepted:

```env
OLLAMA_BASE_URL=http://host.docker.internal:11434
```

Only plain HTTP on explicitly approved local hostnames is accepted. Remote hostnames, embedded credentials, URL paths, query strings, and fragments are rejected. The request has a short timeout, does not follow redirects, and reads at most 1 MB.

## Endpoint

- `GET /api/v1/local-ai/models` — returns runtime availability and normalized installed-model metadata.

This endpoint only discovers installed models. It does not download, start, or invoke a model and does not send prompts or documents to Ollama. A missing/unreachable runtime is reported as `available: false`, not as an API failure.

## Current limitations

Model discovery is the first local-AI integration step. Model selection, prompt execution, customer simulation, evaluation, and run orchestration are not implemented yet. Keep the API bound to localhost; authentication and workspace isolation are still outstanding.

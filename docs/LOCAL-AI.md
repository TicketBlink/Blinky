# Local AI runtime

Blinky currently supports local Ollama discovery and a bounded model smoke test. The API reads the configured Ollama `/api/tags` endpoint to report whether the runtime is reachable and which models are already installed.

## Configure

The default endpoint is `http://localhost:11434`. For Docker-based development, `host.docker.internal` and the Compose service name `ollama` are also accepted:

```env
OLLAMA_BASE_URL=http://host.docker.internal:11434
```

Only plain HTTP on explicitly approved local hostnames is accepted. Remote hostnames, embedded credentials, URL paths, query strings, and fragments are rejected. Requests have strict time and response-size limits and do not follow redirects.

## Endpoints

- `GET /api/v1/local-ai/models` — returns runtime availability and normalized installed-model metadata.
- `POST /api/v1/local-ai/test` — runs one fixed smoke-test prompt against a model that is already installed.

The smoke test does not accept a caller-supplied prompt, download a model, invoke tools, or send documents or customer data. It limits generation to 24 tokens, requests non-streaming output, and asks Ollama to unload the model after the request. The API verifies that the selected model appears in the installed-model list before invoking it.

## Current limitations

This is a runtime connectivity test, not a customer simulation. Model selection for simulator/evaluator roles, target chatbot adapters, scenario execution, evaluation, and run orchestration are not implemented yet. Keep the API bound to localhost; authentication and workspace isolation are still outstanding.

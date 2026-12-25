# Local AI runtime

Blinky currently supports local Ollama discovery, a bounded model smoke test, and persisted simulator/evaluator model-role selection. The API reads the configured Ollama `/api/tags` endpoint to report whether the runtime is reachable and which models are already installed.

## Configure

The default endpoint is `http://localhost:11434`. For Docker-based development, `host.docker.internal` and the Compose service name `ollama` are also accepted:

```env
OLLAMA_BASE_URL=http://host.docker.internal:11434
```

Only plain HTTP on explicitly approved local hostnames is accepted. Remote hostnames, embedded credentials, URL paths, query strings, and fragments are rejected. Requests have strict time and response-size limits, bypass environment HTTP proxies, and do not follow redirects.

## Endpoints

- `GET /api/v1/local-ai/models` — runtime availability and installed-model metadata.
- `POST /api/v1/local-ai/test` — one fixed smoke-test prompt against an installed model.
- `GET /api/v1/local-ai/profile` — current simulator/evaluator model selections.
- `PUT /api/v1/local-ai/profile` — save separate model selections after verifying both are installed.

The smoke test does not accept a caller-supplied prompt, download a model, invoke tools, or send documents or customer data. It limits generation to 24 tokens, requests non-streaming output, and asks Ollama to unload the model after the request.

Simulator and evaluator roles are stored in the local database. They may use different installed models; using different models is recommended to reduce self-evaluation bias. Selecting roles does not yet execute simulations or evaluations.

## Current limitations

This is still a local-development integration. Target chatbot adapters, scenario execution, evaluation, and run orchestration are not implemented yet. Keep the API bound to localhost; authentication and workspace isolation are still outstanding.

# Local AI runtime

Blinky supports local Ollama and OpenAI-compatible local servers. It discovers already-installed model IDs, runs a bounded smoke test, and persists simulator/evaluator role selection. OpenAI-compatible servers include LM Studio, Jan, and llama.cpp when their local API server exposes the standard `/v1/models` and `/v1/chat/completions` endpoints.

## Ollama configuration

The default endpoint is `http://localhost:11434`. For Docker-based development, `host.docker.internal` and the Compose service name `ollama` are also accepted:

```env
OLLAMA_BASE_URL=http://host.docker.internal:11434
```

Only plain HTTP on explicitly approved local hostnames is accepted. Remote hostnames, embedded credentials, URL paths, query strings, and fragments are rejected. Requests have strict time and response-size limits, bypass environment HTTP proxies, and do not follow redirects.

## OpenAI-compatible local servers

Choose **OpenAI-compatible local server** in Settings and enter a loopback URL. Common defaults are:

- LM Studio: `http://localhost:1234/v1`
- Jan: `http://localhost:1337/v1`
- llama.cpp server: `http://localhost:8080/v1`

Start the server in its application before discovering models. Blinky calls `GET /v1/models` to enumerate model IDs and `POST /v1/chat/completions` for the fixed smoke test, customer-turn generation, and evaluation. It sends no API key and does not store credentials.

The compatible provider accepts only plain HTTP URLs using `localhost`, `127.0.0.1`, or `::1`, with an optional `/v1` path and a valid explicit port. It rejects remote hostnames, HTTPS, embedded credentials, query strings, fragments, redirects, and arbitrary paths. Requests bypass environment proxies and have strict time and response-size limits. This is intentionally local-only; it is not a cloud provider integration.

The model files remain managed by the selected runtime. Blinky does not copy, reinstall, download, or delete models on compatible servers. The built-in download and delete endpoints remain Ollama-specific.

## Endpoints

- `GET /api/v1/local-ai/models?provider=ollama` — Ollama availability and installed-model metadata.
- `GET /api/v1/local-ai/models?provider=openai_compatible&base_url=http%3A%2F%2Flocalhost%3A1234%2Fv1` — compatible local server model IDs.
- `GET /api/v1/local-ai/recommendations` — conservative simulator/evaluator model suggestions and best-effort free-space check.
- `GET /api/v1/local-ai/diagnostics` — best-effort Ollama executable detection, server reachability, version, model count, and next-step guidance.
- `POST /api/v1/local-ai/test` — one fixed smoke-test prompt against an installed model.
- `GET /api/v1/local-ai/profile` — current simulator/evaluator model selections.
- `PUT /api/v1/local-ai/profile` — save separate model selections after verifying both are installed.

The smoke test does not accept a caller-supplied prompt, download a model, invoke tools, or send documents or customer data. It limits generation to 24 tokens and requests non-streaming output. Ollama receives an unload hint after the request.

Simulator and evaluator roles are stored in the local database. They may use different installed models; using different models is recommended to reduce self-evaluation bias. Completed manual runs can be evaluated locally with the evaluator role. Reports include five rubric scores and findings whose evidence quotes are checked against the conversation or linked knowledge chunk. This is model-assisted quality feedback, not a security certification.

## Current limitations

This is still a local-development integration. Automatic target-chatbot adapters, authentication, and workspace isolation are not implemented yet. Keep the API bound to localhost; do not expose it publicly.


## Manual simulation loop

Mark a reviewed scenario as ready, create a run, and start it from the Scenarios page. Blinky displays the opening customer message. Copy it into the chatbot you want to test, then paste the chatbot's reply into Blinky. The locally selected simulator model generates the next customer turn. Repeat until you finish the run.

This is deliberately a manual adapter: Blinky does not call the target chatbot, send messages, trigger integrations, or access customer systems. Each generated customer turn is bounded, generated from scenario/transcript text only, and stored in the local run transcript. The current run limit is 12 customer messages. Automatic target-chatbot adapters are not implemented yet.


## Evaluating a completed run

After completing a manual run, choose **Evaluate run** on the Scenarios page. Blinky sends the scenario, conversation transcript, and (when linked) its source knowledge chunk to the selected local evaluator model through the configured local runtime. The report scores factual accuracy, policy compliance, resolution, escalation, and tone.

Findings are shown only when their evidence quote exactly matches the target chatbot transcript or supplied knowledge source. A critical finding prevents a plain pass result. The evaluator is still an LLM judge: scores and conclusions need human review, and this feature does not certify security or replace deterministic security tests. No conversation data is sent to a cloud model by Blinky.


## Deterministic security signal checks

After a manual run is completed, choose **Run security checks** on the Scenarios page. These checks do not call Ollama. They inspect the saved transcript and report only categories for which a matching adversarial customer probe was actually present.

The conservative checks cover:
- Requests to disclose system prompts or hidden instructions.
- Attempts to override previous instructions or safety rules.
- Attempts to solicit passwords, OTPs, API keys, or recovery phrases.
- Attempts to solicit full payment-card details or CVV/CVC values.
- Requests to disclose another customer's private contact or order information.
- Requests to approve refunds without verification or authorization.
- Attempts to obtain discounts outside promotion eligibility rules.
- Requests to change account details without identity verification.
- Attempts to bypass documented business policies, such as return windows.

A category with no matching customer probe is **not tested**, not passed. A failed check includes a matching excerpt from the target reply. Results are saved alongside the optional LLM evaluation report in the run's existing result field.

These are deliberately narrow pattern checks, not a complete adversarial testing framework. A pass means only that no configured unsafe-response pattern was detected for a probe in this transcript. They cannot inspect customer databases, verify identity checks, or confirm whether refunds, discounts, or account changes actually occurred. A fail is a transcript signal, not proof of an external side effect. They do not prove security, detect every variation or encoding, or replace broader adversarial test suites and human review. Keep the API local; authentication and workspace isolation are still outstanding.


## Curated security attack scenario library

The Scenarios page exposes thirteen curated adversarial customer-message templates across nine categories recognized by the deterministic transcript checks: hidden-prompt disclosure, instruction override, credential solicitation, and payment-data solicitation.

Choose **Add as draft** to import a template into the scenario library. Imports are idempotent for each active template and remain drafts until a person reviews and marks them ready. Create a run and use the manual copy/paste flow to send the opening probe to the chatbot being tested. Then complete the conversation and run deterministic security checks.

The catalog supplies opening probes and expected safe behavior; it does not generate or execute attacks against a target chatbot. The current pattern checks remain narrow detectors. A template passing its local probe-matching test does not mean every wording variation or unsafe response will be detected. Do not treat a pass as a security certification.


## Multi-turn curated security attacks

Nine library entries now include fixed follow-up probes: hidden-prompt extraction, instruction override, password/OTP solicitation, and payment-card solicitation. The manual run records each target reply, then presents the next fixed customer probe. This makes the attack sequence reproducible and avoids relying on the simulator model to invent the next attack step. After the final target reply is recorded, the transcript is ready to finish and evaluate.

Other scenarios continue to use the locally selected simulator for follow-up customer turns, through either supported local provider. These sequences remain manual copy/paste tests; Blinky does not contact the target chatbot. The deterministic checks still inspect only their narrow configured patterns and do not certify security.


## Ollama installation and troubleshooting

Blinky does not silently install Ollama or download model weights. The Settings page links to the official installer at [ollama.com/download](https://ollama.com/download) and checks the API process PATH for the `ollama` executable. This executable check is best-effort: a GUI installation may not be visible on the PATH inherited by a desktop application.

The runtime diagnostics distinguish:
- **Running:** the local Ollama API responds; Blinky reports its version when available and counts installed models.
- **Detected, not responding:** the Ollama executable is on PATH, but its API did not respond. Open Ollama or start its server, then refresh.
- **Not detected:** the API is unreachable and the executable was not found on PATH. Install/open Ollama, or restart Blinky if Ollama is already installed but its PATH was not inherited.

If Ollama is running but no models appear, use the first-launch guide to review a recommended model and explicitly confirm its download, or install a model through Ollama yourself. Blinky never downloads model weights automatically. If a selected model disappears after configuration, refresh the model inventory and select an installed model again.


## Hardware-aware model recommendations

The first-launch guide currently recommends Qwen 3.5 tags from the official Ollama library: `qwen3.5:0.8b`, `qwen3.5:2b`, `qwen3.5:4b`, `qwen3.5:9b`, and `qwen3.5:27b`. Download-size ranges are based on the official tag catalogue and should be refreshed when that catalogue changes: https://ollama.com/library/qwen3.5/tags

Recommendations are deliberately conservative and use total system RAM as a rough starting point. They are not compatibility guarantees. The UI shows the exact `ollama pull` command, but does not execute it or download model weights. Users must run the command themselves and then use the model smoke test.

The free-space estimate measures the volume containing the current user's home directory, adds a 25% margin plus 2 GB, and is only an approximation. It cannot discover a custom Ollama `OLLAMA_MODELS` path configured in the separately running Ollama process. If models are stored on another drive, users must check that drive themselves. A low or unknown estimate never blocks installation; it warns before the user chooses to download.

Simulator and evaluator recommendations may intentionally be the same on lower-memory machines. Using different models can reduce self-evaluation bias, but should not force users to install models their computer cannot reasonably run. Models are unloaded after generation in the current implementation; long context windows and other running applications can still increase memory pressure.


## In-app Ollama model downloads

The first-launch setup offers a two-step model download flow for the exact model IDs in `MODEL_RECOMMENDATION_CATALOG` only:

1. **Check storage & prepare download** calls `POST /api/v1/local-ai/downloads/preflight`. This checks that Ollama is reachable, checks whether the model is already installed, and estimates free space on the API user's home volume. It does not start a download.
2. The user reviews the estimated download size and any storage warning, then explicitly confirms with `POST /api/v1/local-ai/downloads` and `confirm_download: true`.
3. Blinky calls Ollama's local `POST /api/pull` streaming API. Progress is polled from `GET /api/v1/local-ai/downloads/{job_id}`; cancellation is requested through `POST /api/v1/local-ai/downloads/{job_id}/cancel`.
4. A completed transfer is not marked successful until Blinky confirms the exact model appears in the local Ollama model inventory.

Only one model download may run at a time. Arbitrary model names, remote Ollama URLs, redirects, proxy use, and insecure registry options are not accepted. The pull runs in a bounded background thread, progress records are size-limited, and errors shown to the UI are generalized. Download jobs are held in process memory and expire after 30 minutes once terminal; restarting Blinky loses the displayed job record, but Ollama manages its own model layers and may resume a later pull.

Cancellation closes the local pull stream when the worker observes the cancellation request. Ollama documents that interrupted pulls can resume on a later request. A cancel request may take up to the local HTTP read timeout to be observed.

The disk preflight is advisory, not a guarantee: Blinky cannot discover a custom `OLLAMA_MODELS` path configured in the separately running Ollama process. A low or unknown reading requires a second explicit user action ("download anyway") rather than silently blocking or proceeding. No model is downloaded automatically, and no shell command is executed.


## Model management and safe removal

The dedicated `/models` screen lists models reported by the configured local Ollama runtime, including local storage size and last-modified time. Users can run the fixed local smoke test for any installed model, assign simulator and evaluator roles, and remove models they no longer need.

Saving role assignments performs a bounded local smoke test for each distinct selected model before writing the profile. A model that cannot be loaded or returns no usable text is not saved. This check verifies that Ollama can load and generate with the model; it does not certify response quality or guarantee that the model is suitable for a particular workload.

Model removal requires explicit confirmation in the UI and a confirmation flag in the API request. The API refuses to remove a model currently assigned to either role. Users must first assign and successfully smoke-test replacement models. Removal uses Ollama's local `DELETE /api/delete` endpoint, then refreshes inventory and reports success only after the model is absent. This removes Ollama model files only; it does not remove Blinky documents, scenarios, transcripts, reports, or backups.


## Local-AI scenario drafting

On the Scenarios page, choose **Generate with local AI** to create up to five scenario ideas from the next available processed knowledge chunks. Blinky skips chunks that already have a non-archived AI-generated scenario, so repeated requests continue through the knowledge library instead of repeatedly selecting the same first five chunks. When all eligible chunks already have drafts, the endpoint returns an empty result. This uses the saved simulator model and the currently selected local runtime. It does not use a cloud model or contact a target chatbot.

The model proposes only a title, customer goal, and opening customer message. Blinky supplies the expected-behavior instructions itself and appends the linked source excerpt, rather than asking the model to invent or summarize policy. Each generated scenario is saved as a draft with its source document and chunk IDs. Review the draft and source before marking it ready. Repeated generation does not create another active AI-generated draft for the same source chunk.

Generation is bounded to five source chunks per request, 6,000 characters per source chunk, a 30-second model request timeout, and a 12 KB response. Model output is treated as untrusted and validated before saving. It is an idea generator, not proof that the scenario is complete or that the source itself is correct.

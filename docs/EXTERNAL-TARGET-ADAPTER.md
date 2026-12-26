# Authorized external HTTPS target adapter

Blinky supports an optional external target adapter for OpenAI-compatible chat-completions endpoints. Use it only with an endpoint you own or are explicitly authorized to test.

## Setup

1. Configure a local simulator and evaluator in Settings. The simulator still generates the customer turns locally.
2. Create and review a scenario, then mark it ready.
3. In Scenarios, enter the provider's exact HTTPS chat-completions URL, model identifier, API credential, and target system prompt.
4. Confirm the authorization checkbox.
5. Create a run and select **Start authorized HTTPS test**.
6. Open the run and select **Send conversation to external target & continue**. Repeat until the conversation is complete, then finish, evaluate, and run security checks.

The endpoint must expose an OpenAI-compatible `POST` chat-completions interface. Endpoint details, model, API credential and system prompt are held only in the open page; re-enter them after a refresh or restart.

## Run a batch

1. Select up to 100 reviewed, ready scenarios and queue them as a batch.
2. Enter the endpoint, model, credential and system prompt in the External HTTPS chatbot section.
3. Confirm that you are authorized to test the endpoint.
4. Select **Run external HTTPS batch** on the batch row.
5. Blinky prepares the queued runs atomically, then processes them sequentially. The local simulator generates customer follow-ups; each external target exchange is a separate HTTPS request.
6. You can pause after the current request and resume later. Completed conversations remain saved. If you close or refresh the page, re-enter the endpoint, model, API credential and system prompt, then confirm authorization again before resuming.
7. When the batch finishes, run the local batch evaluator and deterministic security checks.

The batch is not an unattended background job. Keep the Scenarios page open while it runs. The provider may charge for each target request. A run is capped at 12 customer turns; the UI processes no more than one batch conversation at a time.

## Network protections

- HTTPS only, port 443 only; the URL must include an explicit endpoint path.
- DNS hostnames only; IP-literal hosts are rejected.
- DNS is resolved before every request. Every returned IPv4/IPv6 address must be globally routable; private, loopback, link-local, reserved, and mixed public/private DNS answers are rejected.
- The connection is pinned to one of the validated IP addresses while TLS certificate verification and SNI use the original hostname. This prevents a second DNS lookup during the TCP connection from silently redirecting the request to a private address.
- Redirects are not followed. Environment proxy settings are not used.
- Connection timeout is 20 seconds; response size is capped at 256 KB; request and conversation sizes are bounded.
- The API key is sent as a Bearer authorization header and is not stored in the database, run transcript, or result metadata. Do not paste credentials into the system prompt or scenario text.
- The full system prompt is not persisted; only a SHA-256 fingerprint is stored to bind the run to its original configuration.

## Data sent to the provider

Each target request sends the system prompt and the conversation transcript to the configured provider, together with the selected model identifier. The scenario and conversation may contain business-sensitive material. The provider may retain or process request data under its own terms, and usage may incur charges. Review the provider's privacy, retention, and billing terms before use.

## Isolation and limitations

- The adapter only invokes the chat-completions endpoint. It does not expose function tools, business APIs, ticket actions, email, SMS, workflow automation, or production customer records.
- The target endpoint can still receive and process all prompt and conversation content sent to it. Explicit authorization is required in the UI and rechecked for each request.
- This is not a native connector to Intercom, Zendesk, TicketBlink, or another support platform. It tests the behavior exposed by the supplied OpenAI-compatible endpoint and does not automatically reproduce the production platform's retrieval, tools, memory, or middleware.
- This feature does not implement user authentication or multi-tenant isolation. Run Blinky on a trusted device and do not expose its API to a network.
- A successful evaluation is not a security certification or proof that a deployed chatbot is safe.

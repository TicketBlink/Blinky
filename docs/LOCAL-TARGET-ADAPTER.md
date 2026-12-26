# Local target chatbot adapter

Blinky can run a scenario against a target model already installed in the same local runtime configured under Settings. This is an optional local-only adapter for testing a chatbot system prompt against a model exposed by Ollama or an OpenAI-compatible local server.

## How to use it

1. Start Ollama or your local OpenAI-compatible server.
2. In Settings, discover installed models and save the simulator/evaluator roles.
3. Create and review a scenario, then mark it ready.
4. In Test scenarios, select an installed target model and enter the system prompt you want to test.
5. Create a run and choose **Start local AI target test**.
6. Choose **Generate target reply & next customer turn** to advance the conversation. Finish the run when appropriate, then run the local evaluator and deterministic transcript checks.

The target model is selected independently for each run. Blinky stores the selected model/runtime and a SHA-256 fingerprint of the target system prompt, but never stores the prompt itself. Each step must use the same model, runtime and prompt that were selected at the start; changing any of them is rejected. Keep the prompt available in the page while the run is active. If the page is refreshed, re-enter the exact same prompt before continuing.

## Run a local batch

1. Select up to 100 reviewed, ready scenarios and queue a batch.
2. Select the installed target model and enter the system prompt in Test scenarios.
3. Choose **Run local AI batch** on the batch row.
4. Blinky prepares the queued runs after confirming the target model is already installed, then tests the conversations sequentially. The simulator still generates customer follow-ups locally.
5. You can pause after the current local model request and resume later. Completed conversations are retained. After a page refresh, select the same model and re-enter the exact same system prompt before resuming.
6. When the batch finishes, run the independent local evaluator and deterministic security checks.

Batch execution stays in the foreground while the Scenarios page is open; it is not an unattended background job. Each conversation is limited to 12 customer turns.

## Security and boundaries

- Only the local runtime already configured in Settings is used. OpenAI-compatible URLs are restricted to loopback HTTP addresses; remote hosts, credentials in URLs, redirects, and proxy use are not accepted by the underlying local client.
- Target model names must appear in the runtime's installed-model inventory. Blinky does not download, install, or delete the target model.
- Requests are non-streaming, time-limited, and response-size bounded. Conversations are limited to 12 customer turns and 24 transcript messages.
- The target system prompt is sent only to the local model server. It is not persisted by this feature; do not enter API keys, passwords, customer data, or other secrets.
- No tools or external actions are exposed to the target model by Blinky. The adapter does not send emails or SMS, trigger automations, modify customer records, or access production queues.
- The target and simulator may use the same local runtime/model, but separate models are recommended to reduce correlated behavior.

## Important limitation

This tests a system prompt against a local model. It is **not** a connector to a hosted production chatbot, a third-party support platform, or a business's live chat API. It does not automatically reproduce the target application's retrieval, tools, memory, middleware, or runtime configuration unless those behaviors are separately represented in the local test setup. A good result is not proof that a deployed chatbot is safe or correct.

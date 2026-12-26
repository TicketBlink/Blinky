# Contributing to Blinky

Thanks for your interest in improving Blinky. Contributions to code, tests, documentation, bug reports, and product discussions are welcome.

Blinky is in early development, so major interfaces and architecture may change. For substantial changes, please open an issue first so the approach can be discussed before you spend time implementing it.

## Before you start

- Search existing issues and pull requests to avoid duplicate work.
- For a significant feature or architectural change, open an issue describing the problem and proposed approach.
- Keep changes focused and explain the user problem they solve.
- Never include credentials, API keys, private customer information, production data, or proprietary TicketBlink code.

## Development principles

Please keep these principles in mind:

1. **Local-first:** core functionality should not require sending user knowledge or conversations to an external AI provider.
2. **Provider separation:** the model used to simulate or evaluate conversations should be independent of the chatbot under test.
3. **Safe testing:** integrations must not trigger real emails, messages, customer updates, queue changes, or other production side effects.
4. **Evidence over unsupported scores:** evaluation results should show the conversation evidence and explain why a result was assigned.
5. **Security by design:** validate inputs, enforce access boundaries, protect secrets, and treat uploaded content and model output as untrusted.
6. **Testable changes:** add or update automated tests for behavior you change.

## Local verification

Before opening a pull request, run `npm run check:local` when the required local dependencies are installed. It checks the API test suite, SQLite migrations, frontend TypeScript and production build, and desktop frontend CSP. See [Local Verification](docs/LOCAL-VERIFICATION.md) for prerequisites and limitations.

## Pull requests

- Use a clear, descriptive title.
- Explain the problem and the solution.
- Link related issues.
- Include tests and documentation updates where appropriate.
- Describe any security, privacy, data migration, or compatibility implications.
- Keep unrelated formatting or refactoring out of the pull request.
- Do not submit generated files, local databases, model weights, secrets, or real user data.

A maintainer may ask for changes before merging. By submitting a contribution, you agree that it is provided under the project's [Apache License 2.0](LICENSE), subject to its terms.

## Reporting bugs

Open a GitHub issue with:

- What you expected to happen.
- What actually happened.
- Steps to reproduce.
- Relevant logs with secrets and personal data removed.
- Your operating system and relevant software versions.

Do not use public issues for security vulnerabilities. Follow [SECURITY.md](SECURITY.md) instead.

## Suggesting features

Describe the user problem, the intended outcome, and why the feature should be part of Blinky. Where relevant, include examples of expected behavior and possible trade-offs.

Thank you for helping make AI customer support safer and more reliable.

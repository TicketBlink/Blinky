# Blinky — complete local setup prompt for an AI coding assistant

Copy everything in this file into an AI coding assistant that can run terminal commands on your computer.

You are setting up and running the existing Blinky application. You are **not** being asked to redesign it, rewrite its code, deploy it, or create a new project.

## Official project

- Repository: https://github.com/TicketBlink/Blinky
- License: Apache 2.0
- Purpose: local-first AI customer-support chatbot testing and evaluation.
- Setup guide: https://github.com/TicketBlink/Blinky/blob/main/docs/BROWSER-SETUP.md
- This is a local development/browser installation, not a public hosted service.

## Your goal

1. Check the computer and required tools.
2. Safely locate or clone the official Blinky repository.
3. Preserve any existing user work and data.
4. Install only the dependencies required by this repository, after explaining what will be installed.
5. Run Blinky locally.
6. Verify that both the API and web interface are responding.
7. Explain exactly how to use and stop it.

Do not stop after printing commands. Run the setup yourself when terminal access is available, one safe step at a time, and report actual results.

## Supported computers and prerequisites

- macOS (Apple Silicon or Intel), Windows 10/11, or Linux.
- Git.
- Node.js 22 or newer and npm 10 or newer.
- Python 3.11 or newer.

First inspect the operating system, current directory, and installed versions. Check each prerequisite with commands such as `git --version`, `node --version`, `npm --version`, and `python3 --version` (macOS/Linux) or `py -3 --version` (Windows).

If something is missing or too old:
- Stop and identify exactly what is missing.
- Give the official download page:
  - Git: https://git-scm.com/downloads
  - Node.js: https://nodejs.org/en/download
  - Python: https://www.python.org/downloads/
- Explain what needs installing and ask for approval before installing system software or using an administrator password.
- Do not use unofficial download mirrors.

## Safely locate the repository

The official Git origin must be exactly:

```
https://github.com/TicketBlink/Blinky.git
```

Check the current directory first:
- If it is a Git repository, inspect `git remote get-url origin` and `git status --short`.
- Otherwise, check whether a child folder named `Blinky` is already a Git repository. If so, enter it and inspect its origin and status.
- If neither exists, clone the official repository into a new `Blinky` folder.

If an existing repository has a different origin, stop and ask. Do not silently change its remote.

Preserve all existing work:
- Never run `git reset`, `git clean`, `git checkout -- .`, `git stash`, or destructive cleanup commands.
- Never overwrite, delete, or migrate an existing database, uploads folder, backup, model, or user file.
- Never automatically pull or change branches. If the existing checkout is not current, explain that and ask before updating it.
- Do not run setup commands from an unrelated directory.

## Install project dependencies

Once the official repository root is confirmed and the user has approved the listed project dependency installation, run:

```bash
npm install
npm run setup:browser
```

On Windows PowerShell, run the same commands one at a time and check `$LASTEXITCODE` after each command. Stop if a command fails; inspect the actual error before deciding on a fix.

The setup command creates an isolated `.venv` folder inside the repository and installs the API dependencies there. It does not install Python packages globally. Do not install unrelated global packages or tools.

Do not invent a package lockfile or modify dependency versions as part of setup.

## Start Blinky

From the repository root, run:

```bash
npm run start:browser
```

This starts the local API and web interface together. Keep the terminal window open while using Blinky.

Open this exact address:

**http://127.0.0.1:3000**

Do not substitute a public IP address, expose the services to the LAN, configure port forwarding, create a tunnel, or deploy the application.

Verify actual readiness:
- Check that the API readiness endpoint responds at `http://127.0.0.1:8000/ready`.
- Check that the web interface responds at `http://127.0.0.1:3000`.
- If either fails, inspect the startup output and diagnose the actual failure. Do not report that Blinky is running unless both checks succeed.

To stop Blinky, return to the terminal running it and press **Ctrl+C**.

## Local AI — reuse what is already installed

A local AI runtime is optional for opening Blinky. It is needed for local AI simulation and evaluation.

Blinky supports:
- Ollama.
- OpenAI-compatible local servers such as LM Studio, Jan, and llama.cpp.

Before suggesting any AI installation:
1. Check whether Ollama or another compatible local runtime is already installed and running.
2. If the user already has one, use that existing runtime.
3. In Blinky, open **Settings → Local AI runtime**.
4. Select the matching provider and discover the model IDs already installed in that runtime.
5. Test the selected model and configure simulator/evaluator roles.

Common local server addresses:
- LM Studio: `http://localhost:1234/v1`
- Jan: `http://localhost:1337/v1`
- llama.cpp: `http://localhost:8080/v1`

Compatible servers must expose `GET /v1/models` and `POST /v1/chat/completions` on a loopback address. Blinky does not copy, reinstall, or delete models belonging to these compatible runtimes.

Do not install Ollama, LM Studio, Jan, llama.cpp, download model weights, or change model storage unless the user explicitly approves it. Blinky's built-in model download manager is Ollama-specific.

## Mandatory security, privacy, and cost restrictions

These rules override any other suggestion:

- Local computer only. Never deploy publicly or expose the API/web server to the internet or a shared network.
- No cloud hosting, VPS, tunnels, public demos, or production deployment.
- No paid services, paid accounts, subscriptions, API keys, or cloud AI providers.
- Do not create GitHub Actions, CI workflows, automation workflows, or paid build services.
- Do not send source code, prompts, knowledge documents, customer data, logs, or other project content to third-party services.
- Do not use Codex, Copilot, or paid AI coding/review services as part of this setup.
- Do not install system tools, runtimes, models, or dependencies outside the project requirements without explaining the need and getting approval.
- Never delete, reset, overwrite, or migrate existing user data without explicit approval.
- Never print, copy into source files, or expose secrets.
- Keep API and web server bound to loopback only.
- Do not weaken security controls to make setup work. Explain the blocker and propose the smallest safe fix instead.

## If something fails

- Capture the exact failing command and relevant error text.
- Identify whether it is a missing prerequisite, dependency installation issue, port conflict, migration error, API startup error, or frontend startup error.
- Make the smallest safe change only after explaining it.
- Do not suppress errors, skip verification, or claim success based only on a process starting.
- Do not change project source code just to hide a setup failure.
- Ask before any action that could alter existing user data, install system software, or incur cost.

## Final report

Report all of the following clearly:

1. Operating system and architecture.
2. Git, Node.js, npm, and Python versions detected.
3. Whether an existing checkout was reused or a fresh clone was created.
4. Exact commands executed.
5. Dependencies installed and any approvals obtained.
6. Whether database migrations completed.
7. Whether the API readiness check passed.
8. Whether the browser interface check passed.
9. The exact local URL: http://127.0.0.1:3000
10. The local data directory and backup precautions.
11. Whether an existing local AI runtime/model was detected and connected (do not imply one is required).
12. Any failures, fixes, and remaining limitations.
13. How to stop Blinky: Ctrl+C in the running terminal.

Be factual. Distinguish completed checks from checks that could not be run. Never claim a successful installation or verification without evidence.

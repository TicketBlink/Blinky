# Simple browser setup

Official repository: https://github.com/TicketBlink/Blinky

Blinky can run locally in a web browser. It is not a hosted website. The API and browser interface run on your computer, and the API binds to loopback only.

## Pick one setup method

### Option A — Copy the complete AI setup prompt (before installing Blinky)

**[Open the complete AI setup prompt](https://github.com/TicketBlink/Blinky/blob/main/docs/AI-SETUP-PROMPT.md)**

**[Copy the raw prompt text](https://raw.githubusercontent.com/TicketBlink/Blinky/main/docs/AI-SETUP-PROMPT.md)**

These links work before Blinky is installed or running. Open the prompt, copy its full contents, and paste them into an AI coding assistant that can run terminal commands on your computer. It instructs the assistant to check prerequisites, safely clone or reuse the official repository, install the required project dependencies, start Blinky locally, verify the API and browser, and report the exact results.

The prompt explicitly prohibits public deployment, paid services, cloud AI, GitHub Actions/CI, unapproved installations, and destructive changes to existing data. Review commands and approve installations when requested.

After Blinky is running, the same setup choices are also available inside the app at **http://127.0.0.1:3000/get-started**.

### Option B — One command after prerequisites

Install these first if missing:

- Git
- Node.js 22+ (npm 10+)
- Python 3.11+

On macOS/Linux, open Terminal and run this command on a fresh checkout:

```bash
git clone https://github.com/TicketBlink/Blinky.git && cd Blinky && npm install && node scripts/run-python.mjs -m pip install -e "apps/api[dev]" && npm run start:browser
```

On Windows, open PowerShell and run:

```powershell
git clone https://github.com/TicketBlink/Blinky.git
if ($LASTEXITCODE -ne 0) { throw "Git clone failed" }
Set-Location Blinky
npm install
if ($LASTEXITCODE -ne 0) { throw "npm install failed" }
node scripts/run-python.mjs -m pip install -e "apps/api[dev]"
if ($LASTEXITCODE -ne 0) { throw "API dependency installation failed" }
npm run start:browser
```

Open http://127.0.0.1:3000 and keep the terminal window open. Press Ctrl+C to stop the services.

Do not run the fresh-checkout command over an existing Blinky folder that contains local changes or data. Use the step-by-step method below instead.

### Option C — Step by step

1. Install Git from https://git-scm.com/downloads.
2. Install Node.js 22+ from https://nodejs.org/en/download.
3. Install Python 3.11+ from https://www.python.org/downloads/.
4. If you do not already have a checkout, clone the repository:

   ```bash
   git clone https://github.com/TicketBlink/Blinky.git
   ```

5. Enter the project folder (skip this step if your terminal is already in the repository root; skip cloning if you already have the official checkout):

   ```bash
   cd Blinky
   ```

6. For an existing checkout, verify its origin and inspect local changes before continuing:

   ```bash
   git remote get-url origin
   git status --short
   ```

   The origin must be `https://github.com/TicketBlink/Blinky.git`. Do not reset, clean, or pull over local changes.

7. Install frontend dependencies:

   ```bash
   npm install
   ```

8. Install API dependencies:

   ```bash
   node scripts/run-python.mjs -m pip install -e "apps/api[dev]"
   ```

9. Start both services:

   ```bash
   npm run start:browser
   ```

10. Open http://127.0.0.1:3000. Leave the terminal running. Press Ctrl+C to stop Blinky.

## Reuse an existing local AI model

Blinky can connect to models you already have running locally. You do not need to download the same model again.

### Ollama
1. Open/start Ollama before starting Blinky.
2. Open **Settings → Local AI runtime** and choose Ollama.
3. Select **Discover installed models**.
4. Choose installed models for simulator and evaluator and save the roles.

### LM Studio, Jan, llama.cpp and compatible local servers
These applications can expose an OpenAI-compatible local API. Start the server in the application first, then:

1. Open **Settings → Local AI runtime**.
2. Choose **OpenAI-compatible local server**.
3. Enter the local server address. Common defaults:
   - LM Studio: `http://localhost:1234/v1`
   - Jan: `http://localhost:1337/v1`
   - llama.cpp: `http://localhost:8080/v1`
4. Select **Discover installed models**.
5. Select the model IDs returned by that server for the simulator and evaluator, then choose **Test & save roles**.

Blinky only accepts local loopback HTTP addresses for this provider. Remote hosts, HTTPS endpoints, credentials in URLs, redirects, and arbitrary proxy paths are rejected. No API key is requested or stored. The compatible server must implement the standard `GET /v1/models` and `POST /v1/chat/completions` endpoints. Some applications or configurations may not expose both; Blinky will report that the connection could not be completed.

Blinky does not copy, reinstall, or manage the model files in these applications. Load/download models inside the runtime you already use. Blinky's built-in model download and delete controls remain Ollama-specific; it will not delete models from compatible servers.

Blinky currently does not support importing arbitrary model files directly, or connecting to cloud model APIs.

## Data, privacy and limitations

- The browser launcher stores its SQLite database and uploaded documents in `local-data/` inside the repository.
- On macOS and Linux, the launcher applies owner-only permissions to the local data and uploads directories, sets a restrictive process umask for files it creates, and restricts the SQLite database file to owner read/write. It also refuses symlinked data directories or a symlink/special file at the SQLite database path.
- On Windows, local data uses the current user's inherited Windows folder permissions; keep the repository in a folder that is not shared with other accounts.
- Do not expose the local API or web server to the internet or a shared network.
- Back up `local-data/` before deleting the checkout or changing machines.
- Ollama and model weights are separate from Blinky and are not installed automatically.
- The browser launcher and setup flow are local-development software, not a hosted multi-user production service.

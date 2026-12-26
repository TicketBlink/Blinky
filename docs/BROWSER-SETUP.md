# Simple browser setup

Official repository: https://github.com/TicketBlink/Blinky

Blinky can run locally in a web browser. It is not a hosted website. The API and browser interface run on your computer, and the API binds to loopback only.

## Pick one setup method

### Option A — Ask an AI coding assistant

Copy the complete setup prompt from the app's **Get started** page at `/get-started`. It includes the official repository URL, prerequisites, exact commands, local-only security requirements, no-cost restrictions, and verification instructions.

Use a coding assistant that can run terminal commands on your computer. Review any proposed command before approving it. The prompt explicitly forbids public deployment, paid services, CI workflows, unapproved installs, and deleting existing data.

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
4. Clone the repository:

   ```bash
   git clone https://github.com/TicketBlink/Blinky.git
   ```

5. Enter the project:

   ```bash
   cd Blinky
   ```

6. Install frontend dependencies:

   ```bash
   npm install
   ```

7. Install API dependencies:

   ```bash
   node scripts/run-python.mjs -m pip install -e "apps/api[dev]"
   ```

8. Start both services:

   ```bash
   npm run start:browser
   ```

9. Open http://127.0.0.1:3000. Leave the terminal running. Press Ctrl+C to stop Blinky.

## Reuse an existing local AI model

Blinky currently connects to a local Ollama server. If Ollama and a model are already installed:

1. Open/start Ollama before starting Blinky.
2. Open Blinky's **Settings** or **First-launch setup** page and refresh the checks.
3. Blinky lists models already installed in the connected Ollama instance.
4. Choose an installed model for the simulator and evaluator and run the smoke test.

Blinky does not copy or reinstall those model files. It asks the existing Ollama runtime to use them. A model download is optional and requires a separate explicit confirmation.

If Ollama is installed but its server is stopped, start Ollama and refresh. If Ollama is installed in a non-standard location, the server can still be detected when reachable at the configured local address; executable detection on PATH is diagnostic only.

**Other runtimes:** LM Studio, Jan, llama.cpp, and other OpenAI-compatible local servers are not yet supported as model providers. Blinky does not currently import arbitrary model files directly. Support for additional local runtimes should be added as explicit, tested provider integrations rather than asking customers to reinstall a working model.

## Data, privacy and limitations

- The browser launcher stores its SQLite database and uploaded documents in `local-data/` inside the repository.
- Do not expose the local API or web server to the internet or a shared network.
- Back up `local-data/` before deleting the checkout or changing machines.
- Ollama and model weights are separate from Blinky and are not installed automatically.
- The browser launcher and setup flow are local-development software, not a hosted multi-user production service.

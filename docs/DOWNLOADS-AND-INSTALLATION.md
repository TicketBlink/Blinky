# Blinky downloads and installation

## Release availability

**There is no public installer release yet.** The repository currently has no published release assets, so there are no valid DMG, ZIP, or Windows installer download links to provide. Do not download binaries from unofficial mirrors or treat build folders from a developer checkout as release packages.

The macOS DMG, macOS app ZIP, and Windows setup EXE will be linked here only after native builds and installation checks have passed. The first supported desktop targets are Apple Silicon macOS and Windows 10/11 x64. Intel Mac support is not promised for the first release.

## Choose how to run Blinky

| Method | Availability | Notes |
| --- | --- | --- |
| macOS DMG | Not released | Requires a native macOS build and install test. |
| macOS app ZIP | Not released | ZIP contains the macOS `.app` bundle; it is an alternative to the DMG, not a source-code ZIP. |
| Windows installer (.exe) | Not released | Requires a native Windows x64 build and clean-machine install test. |
| Local web browser | Developer/local preview | Available from a source checkout using the one-command launcher below; this is not a hosted website. |

## Run locally in a web browser

The app's **Get started** page at `http://127.0.0.1:3000/get-started` includes a copyable setup prompt for AI coding assistants, OS-specific all-in-one commands, and step-by-step instructions.

This mode runs both the API and Next.js development server on the same computer. It stores its SQLite database and uploaded knowledge documents in the repository's `local-data/` folder. It does not send documents or prompts to a hosted Blinky service.

### Requirements

- Node.js 22 or newer and npm 10 or newer.
- Python 3.11 or newer.
- A supported desktop OS (macOS, Windows, or Linux).
- The repository source code.

### First-time setup

For the simplest guided instructions, open the in-app Get started page after starting Blinky. The commands below are the manual equivalent.

1. Install Node.js and Python from their official websites.
2. Download or clone this repository.
3. Open a terminal in the repository folder.
4. Install JavaScript dependencies:

   ```bash
   npm install
   ```

5. Install the local API and development dependencies:

   ```bash
   node scripts/run-python.mjs -m pip install -e "apps/api[dev]"
   ```

6. Start Blinky:

   ```bash
   npm run start:browser
   ```

7. Open [http://127.0.0.1:3000](http://127.0.0.1:3000).

The launcher creates a local SQLite database, applies database migrations, starts the API on loopback address `127.0.0.1:8000`, and starts the browser interface on `127.0.0.1:3000`. It binds to loopback rather than exposing the development server to the local network. The launcher waits for both the API/database and the browser page to respond before printing the ready message; it stops with an error if either service fails to start. Keep the terminal open while using Blinky. Press Ctrl+C in that terminal to stop both services.

### Local AI

Local AI runtimes are separate and are not installed by the launcher. Blinky can reuse installed models from Ollama or an OpenAI-compatible local server such as LM Studio, Jan, or llama.cpp. Start the runtime, select it in Settings, and discover its installed model IDs. Blinky does not duplicate model files. Built-in model download and delete controls are Ollama-specific; for other runtimes, manage model files in that runtime application. See [Browser setup](BROWSER-SETUP.md).

### Data and backups

The browser-development launcher stores its local database and uploaded files in `local-data/` inside the repository. Back up that folder before deleting the checkout or changing machines. Do not put customer-sensitive material into a shared or public development computer.

### Troubleshooting

- **Python not found:** install Python 3.11+ and reopen the terminal.
- **API dependencies missing:** rerun the pip install command above.
- **Port 3000 or 8000 already in use:** the launcher checks both ports before database migrations and stops with the port number and service name. Stop the other process using that port, then restart Blinky.
- **Local AI runtime unavailable:** start the selected Ollama or OpenAI-compatible local server, verify its local address, and use Settings → Discover installed models.
- **Database migration fails:** keep the entire `local-data/` directory and the terminal error output. Do not delete the database as a first troubleshooting step.

## Desktop installation instructions (when released)

### macOS DMG

1. Download the DMG from the official GitHub Releases page linked here after a release is published.
2. Open the DMG and drag Blinky into Applications if the installer window provides that step.
3. Open Blinky from Applications.
4. Install Ollama separately if local AI is required, then download a model from within Blinky.
5. Use Blinky's backup feature to make a backup before moving or replacing local app data.

The first release may be unsigned. If macOS displays a Gatekeeper warning, do not bypass it unless the release's integrity and provenance have been independently verified. Signing and notarization are not currently configured.

### Windows installer

1. Download the Windows x64 installer from the official GitHub Releases page linked here after a release is published.
2. Run the installer and follow its prompts.
3. Launch Blinky from the Start menu.
4. Install Ollama separately if local AI is required, then download a model from within Blinky.
5. Use Blinky's backup feature before moving or replacing local app data.

The first release may be unsigned and Windows SmartScreen may show a warning. Do not claim that the installer is signed.

### macOS app ZIP

The planned ZIP download contains the complete `Blinky.app` application bundle. After downloading, extract the ZIP on macOS and move `Blinky.app` into Applications. The ZIP is not a source-code archive and is not intended to be portable between operating systems. It will be published only after the native macOS build and clean-machine installation checks pass.

## Official release links

- **GitHub Releases:** https://github.com/TicketBlink/Blinky/releases
- **Source code:** https://github.com/TicketBlink/Blinky

When a release is published, this section will list the exact macOS DMG, macOS app ZIP, and Windows setup EXE asset links, checksums, supported operating systems, and release notes. Until then, the GitHub Releases page may be empty.

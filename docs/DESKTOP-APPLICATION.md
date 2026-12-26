# Blinky desktop application

## Current implementation

The Tauri v2 shell lives in `apps/desktop`. It loads the static Next.js export, starts the bundled Python API as a child process, and stops that process when the application exits.

At startup the shell:

1. Resolves the operating-system application-data directory.
2. Creates an uploads directory there (POSIX permissions are restricted to the current user).
3. Generates a fresh 256-bit random token and asks the API child process to bind its own ephemeral loopback port.
4. Starts the packaged API with desktop mode enabled, production environment in release builds (development builds use the localhost dev origin), a file-backed SQLite URL, and absolute data paths.
5. Reads the actual bound port from the child process startup pipe and verifies the API with an authenticated database-readiness request before exposing runtime configuration through the `get_api_config` Tauri command.
6. Kills and waits for the API process on application exit.

The frontend API client obtains the port and token only through the Tauri IPC command. The token is not written to the static frontend bundle or URL. The desktop WebView uses a generated Content Security Policy: the build hashes each inline Next.js script and permits only those hashes plus same-origin scripts. The API binds to `127.0.0.1`.

## Build prerequisites

- Node.js 22 or newer and npm 10 or newer.
- Rust stable and the platform's Tauri prerequisites.
- Python 3.11 or newer for building the API sidecar.
- macOS builds must run on macOS; Windows builds must run on Windows.
- Ollama is installed separately. Model weights are not bundled.

Install JavaScript dependencies and the optional desktop Python packaging dependency from the repository root:

```bash
npm install
node scripts/run-python.mjs -m pip install -e "apps/api[desktop]"
```

The Tauri hooks automatically locate Python 3.11 or newer and build the API sidecar on the target operating system. The launcher checks `python3` then `python` on macOS, and `py -3` then `python` on Windows. You can also build it explicitly with:

```bash
npm run desktop:sidecar
```

Run `npm run desktop:doctor` again after installing prerequisites. The checker reports missing generated outputs as informational by default because the Tauri release hook creates them automatically. Use `npm run desktop:doctor -- --require-sidecar --require-frontend` when you want those outputs to be mandatory before proceeding.

The Python launcher avoids assuming that the command is named `python` on every operating system. The script must produce `apps/desktop/resources/blinky-api/blinky-api` on macOS or `apps/desktop/resources/blinky-api/blinky-api.exe` on Windows, alongside the PyInstaller `_internal` directory. The build is native to the operating system where it runs.

## Run and package

From the repository root:

```bash
npm run desktop:dev
npm run desktop:build
```

The build produces the native platform's configured installer targets (DMG on macOS; Windows installer packages such as NSIS and MSI where supported by the host prerequisites). A portable ZIP is not yet a validated release format. Run the build on each native operating system. Do not copy one platform's sidecar or installer to another platform.

## Current limitations and release gates

- No DMG or Windows installer is committed or claimed to have been built by this change.
- The API sidecar and Tauri application have not yet been compiled or run in this environment.
- The shell waits up to 120 seconds for the child to report its bound port and then performs an authenticated `/ready` database-readiness check; a full end-to-end test must still verify migrations, uploads, app exit cleanup, and restart behavior.
- The current frontend token bridge is available to JavaScript executing in the trusted desktop WebView. The CSP reduces remote script exposure, but a future security review must also assess dependency supply-chain risk and any local XSS before release.
- The API chooses and binds its own ephemeral port before reporting readiness to the launcher. The launcher then checks the authenticated `/ready` endpoint (including a database query), allowing up to 120 seconds for first-launch migration and readiness work on slower machines. The launcher never sends its token to an unrelated process that has claimed a previously reserved port.
- Unsigned installers may show Gatekeeper or SmartScreen warnings. Signing/notarization is not configured and must not be represented as complete.
- The desktop edition is single-user local software. It is not a multi-user server deployment.

Do not distribute a desktop release until native builds and the end-to-end security checks pass.


## Native shell source

The Tauri v2 project is in `apps/desktop`. It uses a strict local-content policy, a single main window, and a minimal default capability. The shell starts the bundled API with a fresh 256-bit token, receives the child-bound ephemeral port through stdout, checks the authenticated `/ready` endpoint, and only then exposes the API configuration through Tauri IPC. It kills and waits for the child process on exit.

The root npm scripts are `desktop:dev`, `desktop:build`, and `desktop:sidecar`. Both Tauri development and release hooks build the Python sidecar automatically after the desktop packaging dependency has been installed. The Tauri CLI is a free development dependency. Installer signing and notarization are not configured.


The Tauri production build runs `scripts/prepare-desktop-frontend.mjs` after the Next.js export. The script calculates SHA-256 hashes for inline script blocks in each exported HTML file and inserts a Content Security Policy meta tag before the page scripts. This avoids granting blanket `unsafe-inline` permission to scripts. Inline styles remain allowed for framework styling; no remote script sources are permitted.


## First-launch setup and hardware guidance

The workspace links to a guided setup page. It checks the bundled local API, detects the operating system, CPU architecture, logical CPU count, and (where the operating system exposes it) total system memory. These facts are used only for conservative starting guidance; they are not sent to a cloud service.

Memory tiers are intentionally approximate. System RAM is not the same as available GPU memory, and model requirements vary with quantization, context length, architecture, and concurrent applications. The recommendation never guarantees that a model will load. Users must install Ollama separately, then use Blinky's explicit model-download flow or an existing local model and run the bounded model smoke test. Model downloads require user confirmation and are never automatic.


## One-command native release builds

After checking out the exact release commit, use `bash scripts/build-release-macos.sh` on Apple Silicon macOS or `powershell -ExecutionPolicy Bypass -File scripts/build-release-windows.ps1` on Windows x64. Each script installs the required JavaScript and Python desktop dependencies, runs the local preflight, removes only old Tauri installer bundle outputs, performs the native Tauri build, and collects the installer artifacts plus SHA-256 checksums. These scripts do not sign or notarize installers and do not replace the clean-machine installation and security checks in `docs/DESKTOP-RELEASE-CHECKLIST.md`.

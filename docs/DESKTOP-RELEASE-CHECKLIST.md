# Native desktop release checklist

This checklist is the release gate for the macOS DMG and Windows installer. A successful source-code merge is not a successful desktop release. Build and test each platform on its own operating system.

## Before building

- [ ] Start from a clean checkout of the exact commit intended for release.
- [ ] Confirm the working tree has no uncommitted changes.
- [ ] Install Node.js 22+ and npm 10+.
- [ ] Install Rust stable and the platform-specific Tauri prerequisites.
- [ ] Install Python 3.11+.
- [ ] Confirm sufficient disk space for npm dependencies, the PyInstaller sidecar, frontend export, and native packaging.
- [ ] Install Ollama separately if performing the runtime smoke test. Model weights are not part of the installer.

From the repository root:

```bash
npm install
node scripts/run-python.mjs -m pip install -e "apps/api[desktop]"
npm run desktop:doctor
```

For a one-command native build, use `bash scripts/build-release-macos.sh` on Apple Silicon macOS or `powershell -ExecutionPolicy Bypass -File scripts/build-release-windows.ps1` on Windows x64. These scripts install dependencies, run the preflight, clear only previous bundle outputs, build, and package the platform artifacts. Do not treat the doctor output as a substitute for a successful native build.

## macOS (Apple Silicon first)

Run on a supported Apple Silicon Mac:

```bash
npm run desktop:doctor -- --require-sidecar --require-frontend
npm run desktop:build
```

Expected deliverables: a Blinky DMG under `apps/desktop/target/release/bundle/dmg/` and an application bundle under `apps/desktop/target/release/bundle/macos/`. After the native build succeeds, run `npm run desktop:package:macos` to copy the DMG, create a metadata-preserving ZIP of the `.app` bundle, and write SHA-256 checksums under `release-artifacts/v0.1.0/`. Confirm the files and checksums; do not distribute artifacts that have not been tested.

### macOS install and runtime checks

- [ ] Mount the DMG and drag/install Blinky using the packaged instructions.
- [ ] Launch the installed app; verify the window opens without a development server.
- [ ] Confirm the API becomes ready and the dashboard loads.
- [ ] Open Settings and verify local Ollama diagnostics work when Ollama is installed and running.
- [ ] Upload a small test knowledge document; verify it persists after quitting and reopening Blinky.
- [ ] Create and run a manual scenario; verify transcript and evaluation report persist.
- [ ] Export a backup; verify the ZIP can be opened and contains the expected manifest.
- [ ] Exercise restore only with disposable test data; verify the recovery backup is retained.
- [ ] Quit normally and verify the API child process exits.
- [ ] Reopen the app and confirm it starts cleanly.

Unsigned builds may be blocked or warned about by Gatekeeper. Do not instruct users to bypass macOS security controls as a routine installation step. Developer ID signing and notarization are not configured; do not claim the app is signed or notarized.

## Windows (x64)

Run on Windows 10/11 x64 with the required Rust and Tauri build prerequisites installed:

```powershell
npm install
node scripts/run-python.mjs -m pip install -e "apps/api[desktop]"
npm run desktop:doctor -- --require-sidecar --require-frontend
npm run desktop:build
```

Expected Windows setup executable is under `apps/desktop/target/release/bundle/nsis/`. After the native build succeeds, run `npm run desktop:package:windows` to copy the NSIS `.exe` and write its SHA-256 checksum under `release-artifacts/v0.1.0/`. Confirm the exact file and checksum; do not distribute an artifact that has not been tested.

### Windows install and runtime checks

- [ ] Install the generated package on a clean Windows test account or VM.
- [ ] Launch Blinky without Node.js, Python, or a development server running in the background.
- [ ] Confirm the dashboard and authenticated local API start successfully.
- [ ] Upload a small knowledge document and verify persistence after restart.
- [ ] Create a scenario, complete a manual run, and verify its report persists.
- [ ] Export a backup and inspect the ZIP.
- [ ] Exercise restore only with disposable test data and verify the pre-restore recovery archive.
- [ ] Quit normally and verify the API sidecar exits.
- [ ] Reopen the app and confirm normal startup.

Unsigned installers may trigger Microsoft SmartScreen warnings. Do not describe the installer as signed. Code signing is not configured.

## Artifact packaging

The packaging helpers run only on the matching native operating system. They refuse cross-platform packaging and require exactly one expected installer output. macOS packaging creates two downloads: the DMG installer and a ZIP containing the `.app` bundle (not a source-code ZIP). Windows packaging creates the NSIS setup `.exe`. Each platform folder includes `SHA256SUMS.txt`. These helpers collect build outputs; they do not sign, notarize, or validate installers.

## Cross-platform security and release gates

- [ ] Confirm the API listens only on loopback; it must not bind to a LAN or public interface.
- [ ] Confirm each app launch generates a fresh token and the token is not embedded in static frontend assets or URLs.
- [ ] Confirm the trusted desktop origin is enforced and browser-originated cross-site requests are rejected.
- [ ] Confirm the frontend CSP verification passes and no remote scripts or blanket `unsafe-inline` script permission are present.
- [ ] Confirm app shutdown requests graceful API shutdown and the process is reaped.
- [ ] Confirm the database and uploaded files are stored in the OS application-data directory, not the installation directory.
- [ ] Confirm backups contain only the intended local workspace data and do not contain runtime tokens or secrets.
- [ ] Run the API test suite, SQLite migration tests, frontend typecheck/build, and desktop frontend CSP verification on the native build machine.
- [ ] Record the tested OS version, architecture, commit SHA, build result, and test result for each platform.

## Release status

Until all applicable checks above are completed on native macOS and Windows machines, Blinky desktop packaging is **implemented but not release-validated**. Do not publish installers, label them stable, or claim production readiness based only on a successful compile.

The project currently does not configure automatic release workflows, paid build services, code signing, or notarization. Native builds are intentionally manual.

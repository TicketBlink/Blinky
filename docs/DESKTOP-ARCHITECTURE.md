# Desktop application architecture

## Decision

Blinky will use a **Tauri desktop shell** for macOS and Windows, with the existing Next.js interface exported as static assets and the existing FastAPI service packaged as a local sidecar.

The desktop distribution is intended to:

- Install as a macOS DMG (Apple Silicon first) and a Windows x64 installer.
- Run the interface and API on the same computer.
- Keep knowledge files and the database in the current user's application-data directory, not inside the installation directory.
- Use SQLite for the single-user desktop edition; PostgreSQL remains supported for server and advanced deployments.
- Connect to an existing Ollama runtime or an OpenAI-compatible local server (such as LM Studio, Jan, or llama.cpp) installed separately. Model weights are not bundled in the installer.
- Work without Docker, cloud AI credentials, or mandatory paid services.

## Database portability groundwork

The API now supports SQLite connection setup through DATABASE_URL=sqlite:///...:

- SQLite foreign-key enforcement is explicitly enabled on every connection.
- A 30-second busy timeout reduces immediate lock failures for normal desktop workloads.
- Cross-thread connections are enabled for the API's synchronous SQLAlchemy sessions.
- Existing PostgreSQL configuration remains unchanged.

The desktop launcher now creates the app-data directory before starting the API and supplies absolute paths for both DATABASE_URL and UPLOADS_DIRECTORY.

## Packaging plan

1. Finish desktop-safe API startup and local-only security controls.
2. Confirm all Alembic migrations run on SQLite and PostgreSQL.
3. Build the Next.js app as static assets (`apps/web/out`) and verify all routes work without a Next.js server.
4. Bundle the FastAPI API as a platform-specific executable sidecar using the PyInstaller spec in `apps/api/desktop.spec`.
5. Build and test the Tauri shell, controlled sidecar lifecycle, app-data paths, and installer configuration.
6. Build and manually test macOS and Windows installers on their native operating systems.
7. Add release signing/notarization only when signing credentials and the associated costs are explicitly approved.

## Security requirements before shipping

The current API is an early-development API and is not ready to be exposed as a desktop service. Before a public desktop release, it must:

- Bind only to loopback interfaces; never listen on a public network interface.
- Authenticate requests from the desktop UI with a per-install or per-launch secret that is not hard-coded into the application bundle.
- Reject browser-originated cross-site requests and validate the expected desktop origin.
- Restrict CORS to the exact desktop UI origin.
- Use a dynamically selected local port and communicate it safely to the UI.
- Store uploads and database files under the OS application-data directory with restrictive permissions.
- Shut down the API child process cleanly when the desktop application exits.

A localhost-only bind and CORS policy alone are not sufficient protection against malicious websites making requests to local services.

## Build and release constraints

Tauri and Python sidecars must be built separately for each target platform. A macOS build does not produce a Windows installer. With no GitHub Actions or paid build service, release builds will be produced and tested manually on native macOS and Windows machines.

Unsigned installers can be produced without a paid signing service, but macOS Gatekeeper and Windows SmartScreen may show warnings. Do not describe an unsigned build as signed, notarized, or trusted by the operating system.

## Current status

This document records the selected direction and constraints. It does not claim that a desktop installer or production-ready desktop runtime exists yet.


## Python sidecar bundle groundwork

The API includes a native entry point at `apps/api/desktop_entry.py` and a PyInstaller one-directory spec at `apps/api/desktop.spec`. The launcher must provide `BLINKY_DESKTOP_MODE=true`, a fresh random `BLINKY_DESKTOP_TOKEN`, `BLINKY_DESKTOP_PORT`, an absolute file-backed SQLite `DATABASE_URL`, and an absolute `UPLOADS_DIRECTORY`. The entry point refuses to start without these settings, creates the data directories, applies Alembic migrations before serving, and binds Uvicorn to `127.0.0.1` only.

Build the API sidecar separately on each target operating system from the repository root:

```bash
node scripts/run-python.mjs -m pip install -e "apps/api[desktop]"
npm run desktop:sidecar
```

The resulting `apps/desktop/resources/blinky-api/` directory is platform-specific and is bundled by Tauri. Do not copy a macOS build to Windows or vice versa. This packaging recipe is source groundwork only; no binary has been built or tested yet.


## Tauri shell implementation

The Tauri v2 project is now scaffolded in `apps/desktop`. It loads the static Next.js export, bundles the PyInstaller sidecar resources, creates app-data storage, starts the API child process, exposes the runtime port/token through the Tauri IPC command, and terminates the child on application exit. The Tauri bundle is configured to produce the platform-supported installer targets (DMG on macOS and NSIS/MSI on Windows).

The API now binds its own ephemeral loopback port and writes a single readiness line to its private child-process stdout pipe only after the socket is bound. The desktop shell reads that port and verifies the API with an authenticated health request before opening the UI. This avoids reserving a port, releasing it, and exposing the token to a process that might win a local port race.

See [DESKTOP-APPLICATION.md](DESKTOP-APPLICATION.md) for native build instructions. The shell, Python sidecar, static export, and installers have not yet been compiled or run together; this is implementation groundwork, not a release-ready installer.

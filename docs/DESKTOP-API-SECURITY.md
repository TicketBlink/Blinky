# Desktop API security boundary

The desktop launcher must start the bundled API with all of the following:

- Bind Uvicorn to `127.0.0.1` only. Do not bind to `0.0.0.0`, a LAN address, or a public interface.
- Set `BLINKY_DESKTOP_MODE=true`.
- Generate a cryptographically random, per-launch token containing at least 32 characters and pass it as `BLINKY_DESKTOP_TOKEN` to the API child process. Never hard-code a token in the app bundle, static JavaScript, URL, or repository.
- Obtain the API port and token at runtime through a private Tauri command; do not expose them in a public static configuration file.
- Send the token in the `X-Blinky-Desktop-Token` header for every API request.
- Use the Tauri v2 origins `tauri://localhost` (macOS) and `http://tauri.localhost` (Windows). The API rejects other origins and non-loopback Host headers in desktop mode.
- Stop the API child process when the desktop application exits.

Desktop mode disables the interactive API documentation and OpenAPI document. CORS is restricted to the two desktop origins, but CORS is not an authorization mechanism: the per-launch token is also required.

The token protects against ordinary browser-originated cross-site requests. It is not a security boundary against malware or another process running as the same operating-system user; such a process may be able to inspect or control the user's desktop session. A future packaging step must add a restrictive Content Security Policy and safely implement the Tauri command that hands the runtime token to the UI.

Do not ship a desktop build until the launcher enforces loopback binding, generates a fresh token, passes it only to the API child process, and the UI retrieves it through the trusted Tauri bridge.


## Frontend API bridge contract

The web client now routes API calls through `apps/web/src/lib/api.ts`. In a Tauri v2 runtime it invokes the native `get_api_config` command, validates the returned port and token, and sends the token in `X-Blinky-Desktop-Token`. The command must return only the current app instance's loopback port and per-launch token; it must not accept caller-supplied values. The client keeps the response in memory only. In ordinary browser development, the helper continues to use `NEXT_PUBLIC_API_BASE_URL` (or `http://127.0.0.1:8000`) without desktop authorization.

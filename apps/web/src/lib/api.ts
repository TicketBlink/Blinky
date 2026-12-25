import { invoke } from "@tauri-apps/api/core";

type DesktopApiConfig = { port: number; token: string };

declare global {
  interface Window {
    __TAURI_INTERNALS__?: unknown;
  }
}

const DEVELOPMENT_API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

let desktopConfigPromise: Promise<DesktopApiConfig> | null = null;

async function getDesktopApiConfig(): Promise<DesktopApiConfig> {
  if (!desktopConfigPromise) {
    desktopConfigPromise = invoke<DesktopApiConfig>("get_api_config").then((config) => {
      if (
        !Number.isInteger(config.port) ||
        config.port < 1 ||
        config.port > 65535 ||
        typeof config.token !== "string" ||
        config.token.length < 32
      ) {
        throw new Error("The desktop application returned invalid local API configuration.");
      }
      return config;
    }).catch((error: unknown) => {
      desktopConfigPromise = null;
      throw error;
    });
  }
  return desktopConfigPromise;
}

/**
 * Send API requests through the per-launch Tauri bridge in desktop mode.
 * Browser development retains the configurable local API URL and needs no token.
 */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  let baseUrl = DEVELOPMENT_API_BASE;
  const headers = new Headers(init.headers);

  if (typeof window !== "undefined" && window.__TAURI_INTERNALS__) {
    const config = await getDesktopApiConfig();
    baseUrl = `http://127.0.0.1:${config.port}`;
    headers.set("X-Blinky-Desktop-Token", config.token);
  }

  return fetch(`${baseUrl}${path}`, { ...init, headers });
}

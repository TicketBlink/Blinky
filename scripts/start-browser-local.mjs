import { spawn, spawnSync } from "node:child_process";
import { createServer } from "node:net";
import { chmodSync, existsSync, lstatSync, mkdirSync } from "node:fs";
import path from "node:path";
import process from "node:process";

const root = process.cwd();
const apiDir = path.join(root, "apps", "api");
const dataDir = path.join(root, "local-data");
const uploadsDir = path.join(dataDir, "uploads");
const databasePath = path.join(dataDir, "blinky-browser.sqlite").replaceAll("\\", "/");
const databaseUrl = `sqlite:///${databasePath}`;

async function requireFreeLoopbackPort(port, serviceName) {
  await new Promise((resolve, reject) => {
    const server = createServer();
    server.once("error", (error) => {
      if (error.code === "EADDRINUSE") {
        reject(new Error(
          `Port ${port} is already in use; stop the other ${serviceName} service before starting Blinky.`,
        ));
      } else {
        reject(error);
      }
    });
    server.listen(port, "127.0.0.1", () => {
      server.close((error) => error ? reject(error) : resolve());
    });
  });
}

try {
  await requireFreeLoopbackPort(8000, "API");
  await requireFreeLoopbackPort(3000, "browser interface");
} catch (error) {
  console.error(error instanceof Error ? error.message : "Could not verify local browser ports.");
  process.exit(1);
}

// Browser mode can contain private knowledge documents and conversation data.
// Restrict newly created files and tighten existing local-data directories on POSIX.
if (process.platform !== "win32") {
  process.umask(0o077);
}

function ensureLocalDirectory(directory) {
  mkdirSync(directory, { recursive: true, mode: 0o700 });
  const stat = lstatSync(directory);
  if (stat.isSymbolicLink() || !stat.isDirectory()) {
    throw new Error(`Refusing unsafe local data path: ${directory} must be a real directory, not a symbolic link.`);
  }
  if (process.platform !== "win32") {
    chmodSync(directory, 0o700);
  }
}

try {
  ensureLocalDirectory(dataDir);
  ensureLocalDirectory(uploadsDir);
  try {
    const databaseStat = lstatSync(databasePath);
    if (databaseStat.isSymbolicLink() || !databaseStat.isFile()) {
      throw new Error("The local SQLite database path must be a regular file, not a symbolic link or special file.");
    }
  } catch (error) {
    if (error?.code !== "ENOENT") {
      throw error;
    }
  }
} catch (error) {
  console.error(error instanceof Error ? error.message : "Could not secure the local data directory.");
  process.exit(1);
}

const venvDirectory = path.join(root, ".venv");
const venvPython = process.platform === "win32"
  ? path.join(venvDirectory, "Scripts", "python.exe")
  : path.join(venvDirectory, "bin", "python");

function probePython(command, prefix = []) {
  const probe = spawnSync(command, [...prefix, "--version"], {
    encoding: "utf8",
    timeout: 5000,
  });
  const match = `${probe.stdout ?? ""} ${probe.stderr ?? ""}`.match(/Python\s+(\d+)\.(\d+)/);
  if (!probe.error && probe.status === 0 && match &&
      (Number(match[1]) > 3 || (Number(match[1]) === 3 && Number(match[2]) >= 11))) {
    return true;
  }
  return false;
}

let venvStat = null;
try {
  venvStat = lstatSync(venvDirectory);
} catch (error) {
  if (error?.code !== "ENOENT") throw error;
}

let python = null;
if (venvStat) {
  if (venvStat.isSymbolicLink() || !venvStat.isDirectory()) {
    console.error("Refusing to use .venv because it is not a real directory.");
    process.exit(1);
  }
  if (!existsSync(venvPython) || !probePython(venvPython)) {
    console.error("The project .venv is incomplete or does not contain Python 3.11+. Run npm run setup:browser or inspect the environment.");
    process.exit(1);
  }
  python = { command: venvPython, prefix: [] };
}

if (!python) {
  const pythonCandidates = process.platform === "win32"
    ? [{ command: "py", prefix: ["-3"] }, { command: "python", prefix: [] }]
    : [{ command: "python3", prefix: [] }, { command: "python", prefix: [] }];

  for (const candidate of pythonCandidates) {
    if (probePython(candidate.command, candidate.prefix)) {
      python = candidate;
      break;
    }
  }
}

if (!python) {
  console.error("Python 3.11+ is required. Install Python, run npm run setup:browser, then start Blinky again.");
  process.exit(1);
}

const env = {
  ...process.env,
  ENVIRONMENT: "development",
  DATABASE_URL: databaseUrl,
  UPLOADS_DIRECTORY: uploadsDir,
  NEXT_PUBLIC_API_BASE_URL: "http://127.0.0.1:8000",
  CORS_ORIGINS: '["http://127.0.0.1:3000","http://localhost:3000"]',
};
delete env.BLINKY_DESKTOP_MODE;
delete env.BLINKY_DESKTOP_TOKEN;
delete env.BLINKY_DESKTOP_PORT;

const migration = spawnSync(
  python.command,
  [...python.prefix, "-m", "alembic", "upgrade", "head"],
  { cwd: apiDir, env, stdio: "inherit" },
);
if (migration.error || migration.status !== 0) {
  console.error(
    "Database setup failed. Install API dependencies with: " +
    "npm run setup:browser",
  );
  process.exit(migration.status ?? 1);
}

// Apply restrictive permissions to an existing database as well as a newly created one.
if (process.platform !== "win32") {
  try {
    chmodSync(databasePath, 0o600);
  } catch {
    console.error("Could not secure the local SQLite database file permissions.");
    process.exit(1);
  }
}

const children = [];
let stopping = false;
function stopAll(signal = "SIGTERM") {
  if (stopping) return;
  stopping = true;
  for (const child of children) {
    if (child.exitCode !== null || child.killed) continue;
    if (process.platform === "win32" && child.pid) {
      // npm.cmd starts a command tree; terminate the tree, not only the shell wrapper.
      spawn("taskkill", ["/pid", String(child.pid), "/T", "/F"], { stdio: "ignore" });
    } else {
      child.kill(signal);
    }
  }
}
process.on("SIGINT", () => stopAll("SIGINT"));
process.on("SIGTERM", () => stopAll("SIGTERM"));
process.on("exit", () => stopAll());

const api = spawn(
  python.command,
  [...python.prefix, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
  { cwd: apiDir, env, stdio: "inherit" },
);
children.push(api);
api.on("error", (error) => {
  console.error(`Could not start the local API: ${error.message}`);
  stopAll();
});
api.on("exit", (code) => {
  if (!stopping) {
    console.error(`The local API stopped (exit code ${code ?? "unknown"}).`);
    stopAll();
  }
});

async function waitForApiReady(child, timeoutMs = 60_000) {
  const startedAt = Date.now();
  console.log("Waiting for the local API and database to become ready…");
  while (Date.now() - startedAt < timeoutMs) {
    if (child.exitCode !== null || child.signalCode !== null) {
      throw new Error("The local API stopped before becoming ready. Check the API startup messages above.");
    }
    try {
      const response = await fetch("http://127.0.0.1:8000/ready", {
        signal: AbortSignal.timeout(1500),
        headers: { Accept: "application/json" },
      });
      if (response.ok) {
        const payload = await response.json();
        if (payload?.status === "ready" && payload?.database === "ok") {
          console.log("Local API and database are ready.");
          return;
        }
      }
    } catch {
      // The API may still be starting or applying its lifespan setup.
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error("The local API did not become ready within 60 seconds. Check the API startup messages and ensure port 8000 is available.");
}

try {
  await waitForApiReady(api);
} catch (error) {
  console.error(error instanceof Error ? error.message : "The local API did not become ready.");
  stopAll();
  process.exitCode = 1;
  if (api.exitCode === null && api.signalCode === null) {
    await new Promise((resolve) => api.once("exit", resolve));
  }
  process.exit(1);
}

const web = spawn(
  process.platform === "win32" ? "npm.cmd" : "npm",
  ["run", "dev", "--workspace", "@blinky/web", "--", "--hostname", "127.0.0.1", "--port", "3000"],
  { cwd: root, env, stdio: "inherit", shell: process.platform === "win32" },
);
children.push(web);
web.on("error", (error) => {
  console.error(`Could not start the browser interface: ${error.message}`);
  stopAll();
});
web.on("exit", (code) => {
  if (!stopping) {
    console.error(`The browser interface stopped (exit code ${code ?? "unknown"}).`);
    stopAll();
  }
});

async function waitForWebReady(child, timeoutMs = 120_000) {
  const startedAt = Date.now();
  console.log("Waiting for the browser interface to become ready…");
  while (Date.now() - startedAt < timeoutMs) {
    if (stopping) {
      throw new Error("Startup was interrupted because one of Blinky's services stopped.");
    }
    if (child.exitCode !== null || child.signalCode !== null) {
      throw new Error("The browser interface stopped before becoming ready. Check the frontend startup messages above.");
    }
    try {
      const response = await fetch("http://127.0.0.1:3000/", {
        signal: AbortSignal.timeout(2000),
        headers: { Accept: "text/html" },
      });
      if (response.ok) {
        await response.body?.cancel();
        console.log("Browser interface is ready.");
        return;
      }
      await response.body?.cancel();
    } catch {
      // The frontend may still be compiling its first page.
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error("The browser interface did not become ready within 120 seconds. Check the frontend startup messages and ensure port 3000 is available.");
}

try {
  await waitForWebReady(web);
} catch (error) {
  console.error(error instanceof Error ? error.message : "The browser interface did not become ready.");
  stopAll();
  process.exitCode = 1;
  if (web.exitCode === null && web.signalCode === null) {
    await new Promise((resolve) => web.once("exit", resolve));
  }
  process.exit(1);
}

console.log("");
console.log("Blinky is ready.");
console.log("Web interface: http://127.0.0.1:3000");
console.log("Local API:      http://127.0.0.1:8000");
console.log("Local data:     " + dataDir);
console.log("Press Ctrl+C to stop both services.");

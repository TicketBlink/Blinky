import { spawnSync } from "node:child_process";
import { existsSync, lstatSync } from "node:fs";
import path from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const venvDirectory = path.join(root, ".venv");
const venvPython = process.platform === "win32"
  ? path.join(venvDirectory, "Scripts", "python.exe")
  : path.join(venvDirectory, "bin", "python");

const requestedExtra = process.argv[2] ?? "dev";
const allowedExtras = new Set(["dev", "desktop", "dev,desktop"]);
if (!allowedExtras.has(requestedExtra)) {
  console.error("Usage: node scripts/setup-python.mjs [dev|desktop|dev,desktop]");
  process.exit(2);
}

function probePython(command, prefix = []) {
  const result = spawnSync(command, [...prefix, "--version"], {
    encoding: "utf8",
    timeout: 5000,
  });
  const versionText = `${result.stdout ?? ""} ${result.stderr ?? ""}`;
  const match = versionText.match(/Python\s+(\d+)\.(\d+)\.(\d+)/);
  if (result.error || result.status !== 0 || !match) return null;
  const major = Number(match[1]);
  const minor = Number(match[2]);
  if (major < 3 || (major === 3 && minor < 11)) return null;
  return { version: match[0].trim() };
}

function findSystemPython() {
  const candidates = process.platform === "win32"
    ? [{ command: "py", prefix: ["-3"] }, { command: "python", prefix: [] }]
    : [{ command: "python3", prefix: [] }, { command: "python", prefix: [] }];
  for (const candidate of candidates) {
    const details = probePython(candidate.command, candidate.prefix);
    if (details) return { ...candidate, ...details };
  }
  return null;
}

let venvStat = null;
try {
  venvStat = lstatSync(venvDirectory);
} catch (error) {
  if (error?.code !== "ENOENT") throw error;
}

let python;
if (venvStat) {
  if (venvStat.isSymbolicLink() || !venvStat.isDirectory()) {
    console.error("Refusing to use .venv because it is not a real directory.");
    process.exit(1);
  }
  if (!existsSync(venvPython)) {
    console.error("The existing .venv folder is incomplete. It was not changed. Inspect it or rename it manually, then rerun this setup.");
    process.exit(1);
  }
  const details = probePython(venvPython);
  if (!details) {
    console.error("The existing .venv does not contain Python 3.11+. It was not changed. Inspect it or rename it manually, then rerun this setup.");
    process.exit(1);
  }
  python = { command: venvPython, prefix: [], ...details };
  console.log("Using existing project virtual environment.");
} else {
  const systemPython = findSystemPython();
  if (!systemPython) {
    console.error("Python 3.11 or newer is required. Install it from https://www.python.org/downloads/ and rerun this command.");
    process.exit(1);
  }
  console.log(`Creating project-local .venv with ${systemPython.version}...`);
  const created = spawnSync(
    systemPython.command,
    [...systemPython.prefix, "-m", "venv", venvDirectory],
    { cwd: root, stdio: "inherit" },
  );
  if (created.error || created.status !== 0) {
    console.error("Could not create the project virtual environment. No existing environment was removed.");
    process.exit(created.status ?? 1);
  }
  const details = probePython(venvPython);
  if (!details) {
    console.error("The new .venv did not provide a working Python 3.11+ interpreter.");
    process.exit(1);
  }
  python = { command: venvPython, prefix: [], ...details };
}

const requirement = `apps/api[${requestedExtra}]`;
console.log(`Installing Blinky API ${requestedExtra} dependencies into .venv using ${python.version}...`);
const install = spawnSync(
  python.command,
  ["-m", "pip", "install", "-e", requirement],
  { cwd: root, stdio: "inherit" },
);
if (install.error) {
  console.error(`Could not start pip: ${install.error.message}`);
  process.exit(1);
}
if (install.status !== 0) {
  console.error("Python dependency installation failed. The .venv was left in place for diagnosis; no global Python packages were changed.");
  process.exit(install.status ?? 1);
}
console.log("Python dependencies are installed in the project-local .venv.");

import { spawnSync } from "node:child_process";
import { existsSync, lstatSync } from "node:fs";
import path from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";

const scriptArguments = process.argv.slice(2);
if (scriptArguments.length === 0) {
  console.error("Usage: node scripts/run-python.mjs <script.py or Python arguments>");
  process.exit(2);
}

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const venvDirectory = path.join(root, ".venv");
const venvPython = process.platform === "win32"
  ? path.join(venvDirectory, "Scripts", "python.exe")
  : path.join(venvDirectory, "bin", "python");

function probePython(command, prefix = []) {
  const probe = spawnSync(command, [...prefix, "--version"], {
    encoding: "utf8",
    timeout: 5000,
  });
  if (probe.error || probe.status !== 0) return null;
  const versionText = `${probe.stdout ?? ""} ${probe.stderr ?? ""}`;
  const match = versionText.match(/Python\s+(\d+)\.(\d+)\.(\d+)/);
  if (!match) return null;
  const major = Number(match[1]);
  const minor = Number(match[2]);
  if (major < 3 || (major === 3 && minor < 11)) return null;
  return match[0].trim();
}

let venvStat = null;
try {
  venvStat = lstatSync(venvDirectory);
} catch (error) {
  if (error?.code !== "ENOENT") throw error;
}

let selected = null;
if (venvStat) {
  if (venvStat.isSymbolicLink() || !venvStat.isDirectory()) {
    console.error("Refusing to use .venv because it is not a real directory.");
    process.exit(1);
  }
  if (!existsSync(venvPython)) {
    console.error("The existing .venv is incomplete. Run npm run setup:browser or inspect the environment before continuing.");
    process.exit(1);
  }
  const version = probePython(venvPython);
  if (!version) {
    console.error("The existing .venv does not contain Python 3.11+. Inspect it and rerun npm run setup:browser.");
    process.exit(1);
  }
  selected = { command: venvPython, prefix: [], version };
}

if (!selected) {
  const candidates = process.platform === "win32"
    ? [
        { command: "py", prefix: ["-3"] },
        { command: "python", prefix: [] },
      ]
    : [
        { command: "python3", prefix: [] },
        { command: "python", prefix: [] },
      ];

  for (const candidate of candidates) {
    const version = probePython(candidate.command, candidate.prefix);
    if (version) {
      selected = { ...candidate, version };
      break;
    }
  }
}

if (!selected) {
  console.error(
    "Python 3.11 or newer is required. Install it, then run npm run setup:browser. " +
    "On macOS use python3; on Windows use the Python launcher (py -3).",
  );
  process.exit(1);
}

const result = spawnSync(
  selected.command,
  [...selected.prefix, ...scriptArguments],
  { stdio: "inherit", cwd: root },
);
if (result.error) {
  console.error(`Could not start Python: ${result.error.message}`);
  process.exit(1);
}
process.exit(result.status ?? 1);

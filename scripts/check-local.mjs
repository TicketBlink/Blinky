import { spawnSync } from "node:child_process";
import { mkdtempSync, mkdirSync, rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import process from "node:process";

const root = process.cwd();
const apiDir = path.join(root, "apps", "api");
const temporaryDirectory = mkdtempSync(path.join(os.tmpdir(), "blinky-check-"));
const uploadsDirectory = path.join(temporaryDirectory, "uploads");
mkdirSync(uploadsDirectory, { recursive: true });

function findPython() {
  const candidates = process.platform === "win32"
    ? [{ command: "py", prefix: ["-3"] }, { command: "python", prefix: [] }]
    : [{ command: "python3", prefix: [] }, { command: "python", prefix: [] }];

  for (const candidate of candidates) {
    const probe = spawnSync(candidate.command, [...candidate.prefix, "--version"], {
      encoding: "utf8",
      timeout: 5000,
    });
    const match = `${probe.stdout ?? ""} ${probe.stderr ?? ""}`.match(/Python\s+(\d+)\.(\d+)/);
    if (!probe.error && probe.status === 0 && match &&
        (Number(match[1]) > 3 || (Number(match[1]) === 3 && Number(match[2]) >= 11))) {
      return candidate;
    }
  }
  return null;
}

function run(label, command, args, options = {}) {
  console.log(`\\n=== ${label} ===`);
  const result = spawnSync(command, args, {
    cwd: options.cwd ?? root,
    env: options.env ?? process.env,
    stdio: "inherit",
    shell: process.platform === "win32" && command.toLowerCase().endsWith(".cmd"),
    timeout: options.timeout ?? 15 * 60 * 1000,
  });
  if (result.error) {
    console.error(`${label} could not start: ${result.error.message}`);
    return false;
  }
  if (result.signal) {
    console.error(`${label} was interrupted by ${result.signal}.`);
    return false;
  }
  if (result.status !== 0) {
    console.error(`${label} failed with exit code ${result.status ?? "unknown"}.`);
    return false;
  }
  console.log(`PASS: ${label}`);
  return true;
}

let failures = 0;
try {
  console.log("Blinky local verification (no CI, cloud services, or paid tools)");
  console.log("This command uses installed dependencies only; it does not install or update packages.");

  const python = findPython();
  if (!python) {
    console.error("Python 3.11+ is required. Install it and rerun: npm run check:local");
    process.exitCode = 1;
  } else {
    const pythonRun = (label, args, options = {}) =>
      run(label, python.command, [...python.prefix, ...args], options);

    const pythonEnv = {
      ...process.env,
      ENVIRONMENT: "test",
      DATABASE_URL: `sqlite:///${path.join(temporaryDirectory, "migration-smoke.sqlite").replaceAll("\\", "/")}`,
      UPLOADS_DIRECTORY: uploadsDirectory,
    };

    const steps = [
      ["Python syntax compilation", () => pythonRun(
        "Python syntax compilation",
        ["-m", "compileall", "-q", "app", "migrations", "tests"],
        { cwd: apiDir },
      )],
      ["Backend test suite", () => pythonRun(
        "Backend test suite",
        ["-m", "pytest", "-q"],
        { cwd: apiDir, timeout: 15 * 60 * 1000 },
      )],
      ["Fresh SQLite migrations", () => pythonRun(
        "Fresh SQLite migrations",
        ["-m", "alembic", "upgrade", "head"],
        { cwd: apiDir, env: pythonEnv },
      )],
      ["SQLite migration repeatability", () => pythonRun(
        "SQLite migration repeatability",
        ["-m", "alembic", "upgrade", "head"],
        { cwd: apiDir, env: pythonEnv },
      )],
      ["Frontend TypeScript check", () => run(
        "Frontend TypeScript check",
        process.platform === "win32" ? "npm.cmd" : "npm",
        ["run", "typecheck:web"],
      )],
      ["Frontend production static build", () => run(
        "Frontend production static build",
        process.platform === "win32" ? "npm.cmd" : "npm",
        ["run", "build:web"],
        { timeout: 15 * 60 * 1000 },
      )],
      ["Desktop frontend CSP preparation", () => run(
        "Desktop frontend CSP preparation",
        process.execPath,
        ["scripts/prepare-desktop-frontend.mjs"],
      )],
      ["Desktop frontend CSP verification", () => pythonRun(
        "Desktop frontend CSP verification",
        ["scripts/verify_desktop_frontend.py"],
      )],
    ];

    for (const [label, execute] of steps) {
      if (!execute()) {
        failures += 1;
        break;
      }
    }
    if (failures) process.exitCode = 1;
  }
} finally {
  try {
    rmSync(temporaryDirectory, { recursive: true, force: true });
  } catch {
    console.error(`Could not remove temporary verification data: ${temporaryDirectory}`);
    process.exitCode = 1;
  }
}

if (process.exitCode === 1) {
  console.error("\\nLocal verification stopped after a failure. Fix the reported issue and rerun.");
} else {
  console.log("\\nAll local verification checks passed.");
}

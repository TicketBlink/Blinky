import { spawnSync } from "node:child_process";
import { existsSync, lstatSync, mkdtempSync, mkdirSync, rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import process from "node:process";

const root = process.cwd();
const apiDir = path.join(root, "apps", "api");
const temporaryDirectory = mkdtempSync(path.join(os.tmpdir(), "blinky-check-"));
const uploadsDirectory = path.join(temporaryDirectory, "uploads");
mkdirSync(uploadsDirectory, { recursive: true });

function findPython() {
  const venvDirectory = path.join(root, ".venv");
  const venvPython = process.platform === "win32"
    ? path.join(venvDirectory, "Scripts", "python.exe")
    : path.join(venvDirectory, "bin", "python");
  const candidates = [];
  let venvStat = null;
  try {
    venvStat = lstatSync(venvDirectory);
  } catch (error) {
    if (error?.code !== "ENOENT") throw error;
  }

  if (venvStat) {
    if (venvStat.isSymbolicLink() || !venvStat.isDirectory() || !existsSync(venvPython)) {
      console.error("The project .venv exists but is not a usable real virtual environment.");
      return null;
    }
    candidates.push({ command: venvPython, prefix: [] });
  } else if (process.platform === "win32") {
    candidates.push({ command: "py", prefix: ["-3"] }, { command: "python", prefix: [] });
  } else {
    candidates.push({ command: "python3", prefix: [] }, { command: "python", prefix: [] });
  }

  for (const candidate of candidates) {
    const probe = spawnSync(candidate.command, [...candidate.prefix, "--version"], {
      encoding: "utf8", timeout: 5000,
    });
    const match = `${probe.stdout ?? ""} ${probe.stderr ?? ""}`.match(/Python +([0-9]+)[.]([0-9]+)/);
    if (!probe.error && probe.status === 0 && match &&
        (Number(match[1]) > 3 || (Number(match[1]) === 3 && Number(match[2]) >= 11))) {
      return candidate;
    }
  }
  return null;
}

function run(label, command, args, options = {}) {
  console.log(`\n=== ${label} ===`);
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

const results = [];
const record = (label, passed) => results.push({ label, passed });
try {
  console.log("Blinky local verification (no CI, cloud services, or paid tools)");
  console.log("Uses installed dependencies only; does not install or update packages.");

  const python = findPython();
  if (!python) {
    console.error("Python 3.11+ is required. Install it and rerun: npm run check:local");
    record("Python availability", false);
  } else {
    const pythonRun = (label, args, options = {}) =>
      run(label, python.command, [...python.prefix, ...args], options);
    const pythonEnv = {
      ...process.env,
      ENVIRONMENT: "test",
      DATABASE_URL: `sqlite:///${path.join(temporaryDirectory, "migration-smoke.sqlite").replaceAll("\\", "/")}`,
      UPLOADS_DIRECTORY: uploadsDirectory,
    };

    record("Python syntax validation", pythonRun(
      "Python syntax validation (AST parse; no bytecode files)",
      ["-c", "import ast,pathlib,sys; files=[p for root in (pathlib.Path('app'),pathlib.Path('migrations'),pathlib.Path('tests')) for p in root.rglob('*.py')]; errors=[];\nfor p in files:\n try: ast.parse(p.read_text(encoding='utf-8'), filename=str(p))\n except (SyntaxError,UnicodeError) as e: errors.append((str(p),e))\nprint(f'Parsed {len(files)} Python files'); [print(f'{p}: {e}',file=sys.stderr) for p,e in errors]; sys.exit(bool(errors))"],
      { cwd: apiDir },
    ));
    record("Backend test suite", pythonRun(
      "Backend test suite", ["-m", "pytest", "-q"],
      { cwd: apiDir, timeout: 15 * 60 * 1000 },
    ));
    const migrationPassed = pythonRun(
      "Fresh SQLite migrations", ["-m", "alembic", "upgrade", "head"],
      { cwd: apiDir, env: pythonEnv },
    );
    record("Fresh SQLite migrations", migrationPassed);
    if (migrationPassed) {
      record("SQLite migration repeatability", pythonRun(
        "SQLite migration repeatability", ["-m", "alembic", "upgrade", "head"],
        { cwd: apiDir, env: pythonEnv },
      ));
    } else {
      console.log("SKIP: SQLite migration repeatability (fresh migration failed).");
      record("SQLite migration repeatability", false);
    }
  }

  record("Frontend TypeScript check", run(
    "Frontend TypeScript check",
    process.platform === "win32" ? "npm.cmd" : "npm",
    ["run", "typecheck:web"],
  ));
  const buildPassed = run(
    "Frontend production static build",
    process.platform === "win32" ? "npm.cmd" : "npm",
    ["run", "build:web"],
    { timeout: 15 * 60 * 1000 },
  );
  record("Frontend production static build", buildPassed);

  if (buildPassed) {
    const cspPreparationPassed = run(
      "Desktop frontend CSP preparation", process.execPath,
      ["scripts/prepare-desktop-frontend.mjs"],
    );
    record("Desktop frontend CSP preparation", cspPreparationPassed);
    if (cspPreparationPassed) {
      const cspPassed = run(
        "Desktop frontend CSP verification",
        process.execPath,
        ["scripts/run-python.mjs", "scripts/verify_desktop_frontend.py"],
      );
      record("Desktop frontend CSP verification", cspPassed);
    } else {
      console.log("SKIP: CSP verification (CSP preparation failed).");
      record("Desktop frontend CSP verification", false);
    }
  } else {
    console.log("SKIP: CSP preparation and verification (frontend build failed).");
    record("Desktop frontend CSP preparation", false);
    record("Desktop frontend CSP verification", false);
  }
} finally {
  try {
    rmSync(temporaryDirectory, { recursive: true, force: true });
  } catch {
    console.error(`Could not remove temporary verification data: ${temporaryDirectory}`);
    record("Temporary data cleanup", false);
  }
}

console.log("\n=== Verification summary ===");
for (const item of results) console.log(`${item.passed ? "PASS" : "FAIL/SKIP"}: ${item.label}`);
const failed = results.filter((item) => !item.passed);
if (failed.length) {
  console.error(`\n${failed.length} check(s) failed or were skipped because a prerequisite failed.`);
  process.exitCode = 1;
} else {
  console.log("\nAll local verification checks passed.");
}

import { spawnSync } from "node:child_process";
import process from "node:process";

const scriptArguments = process.argv.slice(2);
if (scriptArguments.length === 0) {
  console.error("Usage: node scripts/run-python.mjs <script.py or Python arguments>");
  process.exit(2);
}

const candidates = process.platform === "win32"
  ? [
      { command: "py", prefix: ["-3"] },
      { command: "python", prefix: [] },
    ]
  : [
      { command: "python3", prefix: [] },
      { command: "python", prefix: [] },
    ];

let selected = null;
for (const candidate of candidates) {
  const probe = spawnSync(
    candidate.command,
    [...candidate.prefix, "--version"],
    { encoding: "utf8", timeout: 5000 },
  );
  if (probe.error || probe.status !== 0) continue;

  const versionText = `${probe.stdout ?? ""} ${probe.stderr ?? ""}`;
  const match = versionText.match(/Python\s+(\d+)\.(\d+)\.(\d+)/);
  if (!match) continue;

  const major = Number(match[1]);
  const minor = Number(match[2]);
  if (major > 3 || (major === 3 && minor >= 11)) {
    selected = candidate;
    break;
  }
}

if (!selected) {
  console.error(
    "Python 3.11 or newer is required. Install it, then rerun this command. " +
    "On macOS use python3; on Windows use the Python launcher (py -3).",
  );
  process.exit(1);
}

const result = spawnSync(
  selected.command,
  [...selected.prefix, ...scriptArguments],
  { stdio: "inherit" },
);
if (result.error) {
  console.error(`Could not start Python: ${result.error.message}`);
  process.exit(1);
}
process.exit(result.status ?? 1);

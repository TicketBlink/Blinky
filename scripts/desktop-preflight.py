"""Check local prerequisites for building Blinky's native desktop app."""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def version(command: list[str]) -> tuple[int, ...] | None:
    try:
        result = subprocess.run(
            command, cwd=ROOT, check=True, capture_output=True, text=True, timeout=10
        )
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.search(r"(\d+(?:\.\d+)+)", result.stdout + result.stderr)
    return tuple(int(part) for part in match.group(1).split(".")) if match else None


def at_least(actual: tuple[int, ...] | None, minimum: tuple[int, ...]) -> bool:
    if actual is None:
        return False
    padded = actual + (0,) * max(0, len(minimum) - len(actual))
    return padded[: len(minimum)] >= minimum


def show(label: str, ok: bool, detail: str, required: bool = True) -> bool:
    status = "OK" if ok else ("MISSING" if required else "INFO")
    print(f"[{status}] {label}: {detail}")
    return ok or not required


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Blinky desktop build prerequisites.")
    parser.add_argument(
        "--require-sidecar",
        action="store_true",
        help="Fail unless the platform-native API sidecar has already been built.",
    )
    parser.add_argument(
        "--require-frontend",
        action="store_true",
        help="Fail unless the static Next.js export already exists.",
    )
    args = parser.parse_args()

    print("Blinky desktop build preflight")
    print(f"Host: {platform.system()} {platform.machine()}")
    failures = 0

    node = version(["node", "--version"])
    failures += not show(
        "Node.js >= 22",
        at_least(node, (22,)),
        ".".join(map(str, node)) if node else "Install Node.js 22 or newer.",
    )

    npm = version(["npm", "--version"])
    failures += not show(
        "npm >= 10",
        at_least(npm, (10,)),
        ".".join(map(str, npm)) if npm else "Install npm 10 or newer.",
    )

    py = sys.version_info[:3]
    failures += not show(
        "Python >= 3.11",
        at_least(py, (3, 11)),
        ".".join(map(str, py)),
    )

    rustc = version(["rustc", "--version"])
    cargo = version(["cargo", "--version"])
    failures += not show(
        "Rust compiler",
        rustc is not None,
        ".".join(map(str, rustc)) if rustc else "Install the stable Rust toolchain.",
    )
    failures += not show(
        "Cargo",
        cargo is not None,
        ".".join(map(str, cargo)) if cargo else "Install the stable Rust toolchain.",
    )

    pyinstaller = importlib.util.find_spec("PyInstaller") is not None
    failures += not show(
        "PyInstaller",
        pyinstaller,
        "Installed" if pyinstaller else 'Run: python -m pip install -e "apps/api[desktop]"',
    )

    cli_path = ROOT / "node_modules" / "@tauri-apps" / "cli"
    failures += not show(
        "Tauri CLI dependencies",
        cli_path.exists(),
        "Installed" if cli_path.exists() else "Run npm install from the repository root.",
    )

    config_path = ROOT / "apps" / "desktop" / "tauri.conf.json"
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
        config_ok = (
            config.get("productName") == "Blinky"
            and config.get("identifier") == "com.ticketblink.blinky"
            and bool(config.get("build", {}).get("beforeBuildCommand"))
            and bool(config.get("bundle", {}).get("resources"))
        )
        config_detail = "Valid JSON and expected desktop build/resource settings found."
    except (OSError, json.JSONDecodeError):
        config_ok = False
        config_detail = "Desktop Tauri configuration is missing or invalid JSON."
    failures += not show("Tauri configuration", config_ok, config_detail)

    sidecar_dir = ROOT / "apps" / "desktop" / "resources" / "blinky-api"
    executable = sidecar_dir / ("blinky-api.exe" if platform.system() == "Windows" else "blinky-api")
    sidecar_ok = executable.is_file() and (sidecar_dir / "_internal").is_dir()
    failures += not show(
        "Native API sidecar",
        sidecar_ok,
        str(executable) if sidecar_ok else "Not built yet; the desktop build hook builds it automatically.",
        required=args.require_sidecar,
    )

    frontend_ok = (ROOT / "apps" / "web" / "out" / "index.html").is_file()
    failures += not show(
        "Static frontend export",
        frontend_ok,
        "apps/web/out/index.html exists." if frontend_ok else "Not built yet; the desktop build hook exports it automatically.",
        required=args.require_frontend,
    )

    system = platform.system()
    if system not in {"Darwin", "Windows"}:
        print(
            "[INFO] Native release target: build the macOS DMG on macOS and the Windows installer on Windows."
        )
    elif system == "Darwin":
        print("[INFO] macOS target: this host can produce the Apple Silicon/macOS installer.")
        print("[INFO] Ensure Xcode Command Line Tools are installed.")
    else:
        print("[INFO] Windows target: this host can produce the Windows installer.")
        print("[INFO] Ensure Microsoft C++ Build Tools and WebView2 prerequisites are installed.")

    if failures:
        print(f"\nPreflight found {failures} required issue(s). Resolve them before packaging.")
        return 1
    print("\nPreflight passed. The native Tauri build can now be attempted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

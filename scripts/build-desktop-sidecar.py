"""Build the platform-native PyInstaller API sidecar for Tauri."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "apps" / "api"
RESOURCE_DIR = ROOT / "apps" / "desktop" / "resources"
WORK_DIR = API_DIR / "build"


def main() -> int:
    if sys.version_info < (3, 11):
        print("Blinky desktop packaging requires Python 3.11 or newer.", file=sys.stderr)
        return 2

    if importlib.util.find_spec("PyInstaller") is None:
        print(
            "PyInstaller is missing. Install it with: "
            "python -m pip install -e \\"apps/api[desktop]\\"",
            file=sys.stderr,
        )
        return 2

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--distpath",
        str(RESOURCE_DIR),
        "--workpath",
        str(WORK_DIR),
        str(API_DIR / "desktop.spec"),
    ]
    print("Building the local API sidecar for " + sys.platform + "...")
    try:
        subprocess.run(command, cwd=ROOT, check=True)
    except FileNotFoundError:
        print(
            "PyInstaller is missing. Install it with: "
            "python -m pip install -e \"apps/api[desktop]\"",
            file=sys.stderr,
        )
        return 2
    except subprocess.CalledProcessError as error:
        return error.returncode or 1

    executable_name = "blinky-api.exe" if os.name == "nt" else "blinky-api"
    sidecar_dir = RESOURCE_DIR / "blinky-api"
    executable = sidecar_dir / executable_name
    internal_dir = sidecar_dir / "_internal"
    if not executable.is_file() or not internal_dir.is_dir():
        print(
            "PyInstaller finished but the expected one-directory sidecar was not found at "
            + str(sidecar_dir),
            file=sys.stderr,
        )
        return 1

    print("Sidecar ready: " + str(executable))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

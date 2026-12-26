"""Collect native Blinky installers, create the macOS app ZIP, and write SHA-256 checksums.

Run only after a successful native Tauri release build on the target OS.
"""

from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "apps" / "desktop"
BUNDLE = DESKTOP / "target" / "release" / "bundle"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def release_version() -> str:
    config = json.loads((DESKTOP / "tauri.conf.json").read_text(encoding="utf-8"))
    version = config.get("version")
    if not isinstance(version, str) or not version.strip():
        raise RuntimeError("Tauri configuration has no valid application version.")
    return version


def exactly_one(paths: list[Path], label: str) -> Path:
    candidates = sorted(path for path in paths if path.is_file())
    if len(candidates) != 1:
        names = ", ".join(str(path) for path in candidates) or "none"
        raise RuntimeError(f"Expected exactly one {label}; found {len(candidates)}: {names}")
    return candidates[0]


def exactly_one_directory(paths: list[Path], label: str) -> Path:
    candidates = sorted(path for path in paths if path.is_dir())
    if len(candidates) != 1:
        names = ", ".join(str(path) for path in candidates) or "none"
        raise RuntimeError(f"Expected exactly one {label}; found {len(candidates)}: {names}")
    return candidates[0]


def package_macos(output: Path, version: str) -> list[Path]:
    if platform.system() != "Darwin":
        raise RuntimeError("Build and package macOS releases on macOS.")
    if platform.machine().lower() not in {"arm64", "aarch64"}:
        raise RuntimeError("The initial macOS release target is Apple Silicon (arm64).")
    dmg = exactly_one(list((BUNDLE / "dmg").glob("*.dmg")), "DMG installer")
    app = exactly_one_directory(list((BUNDLE / "macos").glob("*.app")), "macOS application bundle")
    ditto = shutil.which("ditto")
    if not ditto:
        raise RuntimeError("The macOS ditto utility is required to create a faithful .app ZIP.")

    dmg_target = output / f"Blinky-{version}-macos-aarch64.dmg"
    zip_target = output / f"Blinky-{version}-macos-aarch64.zip"
    shutil.copy2(dmg, dmg_target)
    subprocess.run(
        [ditto, "-c", "-k", "--sequesterRsrc", "--keepParent", str(app), str(zip_target)],
        check=True,
    )
    return [dmg_target, zip_target]


def package_windows(output: Path, version: str) -> list[Path]:
    if platform.system() != "Windows":
        raise RuntimeError("Build and package Windows releases on Windows.")
    if platform.machine().lower() not in {"amd64", "x86_64"}:
        raise RuntimeError("The initial Windows release target is x64.")
    installer = exactly_one(list((BUNDLE / "nsis").glob("*.exe")), "NSIS setup executable")
    target = output / f"Blinky-{version}-windows-x64-setup.exe"
    shutil.copy2(installer, target)
    return [target]


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in {"macos", "windows"}:
        print("Usage: python scripts/package-desktop-artifacts.py macos|windows", file=sys.stderr)
        return 2

    target = sys.argv[1]
    expected_host = "Darwin" if target == "macos" else "Windows"
    if platform.system() != expected_host:
        print(f"Refusing {target} packaging on {platform.system()}; use a native {expected_host} host.", file=sys.stderr)
        return 2

    created_output = False
    try:
        version = release_version()
        output = ROOT / "release-artifacts" / f"v{version}"
        output.mkdir(parents=True, exist_ok=False)
        created_output = True
        artifacts = package_macos(output, version) if target == "macos" else package_windows(output, version)

        checksum_file = output / "SHA256SUMS.txt"
        checksum_file.write_text(
            "".join(f"{sha256(path)}  {path.name}\n" for path in artifacts),
            encoding="utf-8",
        )
    except (OSError, RuntimeError, subprocess.CalledProcessError, json.JSONDecodeError) as error:
        if created_output:
            shutil.rmtree(output, ignore_errors=True)
        print(f"Release packaging failed: {error}", file=sys.stderr)
        return 1

    print(f"Release artifacts prepared in {output}")
    for artifact in artifacts:
        print(f"  {artifact.name} ({artifact.stat().st_size} bytes)")
    print(f"  {checksum_file.name}")
    print("Verify the installers on clean native machines before publishing a GitHub Release.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

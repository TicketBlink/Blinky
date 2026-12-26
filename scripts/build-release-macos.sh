#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "Build the macOS release on macOS." >&2
  exit 2
fi
if [[ "$(uname -m)" != "arm64" ]]; then
  echo "The first macOS release target is Apple Silicon (arm64)." >&2
  exit 2
fi

echo "Installing JavaScript dependencies..."
npm install

echo "Installing the Python desktop sidecar builder..."
node scripts/run-python.mjs -m pip install -e "apps/api[desktop]"

echo "Checking native build prerequisites..."
npm run desktop:doctor

echo "Removing previous installer bundle outputs..."
rm -rf apps/desktop/target/release/bundle

echo "Building the Blinky macOS application and DMG..."
npm run desktop:build

echo "Collecting the DMG, macOS app ZIP, and SHA-256 checksums..."
npm run desktop:package:macos

echo ""
echo "macOS release artifacts are in:"
echo "  $ROOT/release-artifacts/v$(node -p 'require("./apps/desktop/tauri.conf.json").version')"
echo "Do not publish until the DMG and ZIP pass the clean-machine checks in docs/DESKTOP-RELEASE-CHECKLIST.md."

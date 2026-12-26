$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if ($env:OS -ne "Windows_NT") {
    throw "Build the Windows release on Windows."
}
if (-not [Environment]::Is64BitOperatingSystem) {
    throw "The first Windows release target is x64."
}

Write-Host "Installing JavaScript dependencies..."
npm install
if ($LASTEXITCODE -ne 0) { throw "npm install failed." }

Write-Host "Installing the Python desktop sidecar builder..."
node scripts/run-python.mjs -m pip install -e "apps/api[desktop]"
if ($LASTEXITCODE -ne 0) { throw "Python desktop dependency installation failed." }

Write-Host "Checking native build prerequisites..."
npm run desktop:doctor
if ($LASTEXITCODE -ne 0) { throw "Desktop preflight failed." }

$Bundle = Join-Path $Root "apps/desktop/target/release/bundle"
if (Test-Path $Bundle) {
    Write-Host "Removing previous installer bundle outputs..."
    Remove-Item -Recurse -Force $Bundle
}

Write-Host "Building the Blinky Windows application and installer..."
npm run desktop:build
if ($LASTEXITCODE -ne 0) { throw "Native Windows build failed." }

Write-Host "Collecting the Windows setup EXE and SHA-256 checksum..."
npm run desktop:package:windows
if ($LASTEXITCODE -ne 0) { throw "Windows artifact packaging failed." }

$Config = Get-Content "apps/desktop/tauri.conf.json" -Raw | ConvertFrom-Json
Write-Host ""
Write-Host "Windows release artifacts are in: release-artifacts/v$($Config.version)"
Write-Host "Do not publish until the installer passes the clean-machine checks in docs/DESKTOP-RELEASE-CHECKLIST.md."

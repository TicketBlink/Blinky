# Local verification

Run the repository's local verification sequence before merging or preparing a release:

```bash
npm run check:local
```

This command runs on the developer's own computer. It does not create GitHub Actions, contact cloud AI services, install packages, or require paid services.

## What it checks

1. Compiles API Python source, migrations, and tests for syntax errors.
2. Runs the API pytest suite.
3. Applies all Alembic migrations to a fresh temporary SQLite database.
4. Runs migrations a second time to check that an already-current database remains valid.
5. Runs the web application's TypeScript check.
6. Builds the Next.js static production export.
7. Applies the desktop frontend's parser-based Content Security Policy hashes to the generated export.
8. Verifies the CSP, inline-script hashes, and external script restrictions.

The temporary migration database and upload directory are removed when the command exits. Generated frontend build output remains in the normal ignored build directory.

## Prerequisites

- Node.js 22 or newer and npm 10 or newer.
- Python 3.11 or newer.
- Repository dependencies already installed:
  - Run `npm install` from the repository root.
  - Install API development dependencies with `node scripts/run-python.mjs -m pip install -e "apps/api[dev]"`.

The verification command itself does not install or update dependencies. It stops at the first failing check and reports the command that failed. Fix the issue and run it again.

## What this does not verify

A successful run is not a full release certification. It does not build the native Tauri app, produce a DMG or Windows installer, test on a clean machine, validate every runtime interaction, or replace a manual security review. Native macOS packaging must be tested on macOS, and Windows packaging must be tested on Windows.

For desktop build prerequisites, see [Desktop Release Checklist](DESKTOP-RELEASE-CHECKLIST.md).

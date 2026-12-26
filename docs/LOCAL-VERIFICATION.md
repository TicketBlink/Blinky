# Local verification

Run the repository's local verification sequence before merging or preparing a release:

```bash
npm run check:local
```

This runs on the developer's own computer. It does not create GitHub Actions, contact cloud AI services, install packages, or require paid services.

## What it checks

1. Parses API Python source, migrations, and tests for syntax errors without creating bytecode files in the source tree.
2. Runs the API pytest suite.
3. Applies all Alembic migrations to a fresh temporary SQLite database.
4. Runs migrations a second time to check that an already-current database remains valid.
5. Runs the web application's TypeScript check.
6. Builds the Next.js static production export.
7. Applies the desktop frontend's parser-based Content Security Policy hashes to the generated export.
8. Verifies the CSP, inline-script hashes, and external script restrictions.

Independent checks continue after failures so one run provides a useful diagnostic summary. Checks that depend on a failed prerequisite are marked as failed/skipped. Temporary migration data is removed on exit; normal ignored frontend build output remains.

## Prerequisites

- Node.js 22 or newer and npm 10 or newer.
- Python 3.11 or newer.
- Repository dependencies already installed:
  - Run `npm install` from the repository root.
  - Create the project-local Python environment and install API development dependencies with `npm run setup:browser`.

The verification command itself does not install or update dependencies.

## What this does not verify

A successful run is not full release certification. It does not build the native Tauri app, produce a DMG or Windows installer, test on a clean machine, validate every runtime interaction, or replace a manual security review. Native macOS packaging must be tested on macOS, and Windows packaging must be tested on Windows.

For desktop build prerequisites, see [Desktop Release Checklist](DESKTOP-RELEASE-CHECKLIST.md).

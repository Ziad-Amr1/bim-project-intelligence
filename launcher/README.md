# REKA Windows Launcher

The REKA launcher starts and supervises the API and Web app locally with no Docker required. It provides a graphical window plus an equivalent command-line interface.

> REKA is a codename, not a trademark-cleared product name. Local launcher mode runs without authentication; do not expose its ports outside your machine.

## Two ways to run

### 1. Portable release package (recommended for testers)

Download `REKA-Portable-<version>-win-x64.zip` from the GitHub Releases page, extract the **entire** folder anywhere (for example `C:\Apps\REKA`), and double-click **`REKA-Launcher.exe`**.

The portable package bundles:

- `REKA-Launcher.exe` — self-contained GUI/CLI launcher (no Python install required)
- `reka-api.exe` — self-contained FastAPI backend including IfcOpenShell (no Python install required)
- `node\node.exe` — Node.js runtime (no Node install required)
- `web\` — prebuilt Next.js standalone application
- `web\node_modules-links.json` — relative link manifest; at first start the launcher creates local directory junctions (`mklink /J`, no admin rights needed) inside `web\node_modules` on your machine so pnpm peer dependencies resolve correctly without shipping machine-specific absolute junction paths

Runtime data is stored in `%LOCALAPPDATA%\REKA` by default (or `--data-dir` if specified):

- `reka.db` — SQLite database (SQLAlchemy schema created on startup, verified drift-free against Alembic migrations in CI; seeded demo project on first run)
- `storage\` — uploaded IFC files (atomic writes, relative paths)
- `logs\api.log` and `logs\web.log` — service logs (also viewable inside the launcher)
- `state.json` — tracked process IDs and command markers for safe shutdown

### 2. From a source checkout (for developers)

Prerequisites: Python 3.11+ with `.venv` (`pip install -e ".[dev]"`) and Node 20+ with pnpm (`cd apps/web && pnpm install --frozen-lockfile`).

Double-click `launcher\Start-REKA.cmd`, or run:

```powershell
.\.venv\Scripts\python.exe launcher\reka_launcher.py
```

In source mode the launcher uses `.venv\Scripts\python.exe` for the API. If `apps/web/.next/BUILD_ID` exists it runs `next start` (note: `NEXT_PUBLIC_API_URL` is baked into production builds at build time, so keep the default API port 8000 or rebuild with your chosen `NEXT_PUBLIC_API_URL`); otherwise it runs `next dev` and passes `NEXT_PUBLIC_API_URL` live.

## What the launcher guarantees

- **Real health checks:** reports Running only after `GET /health` returns `{"status": "ok"}` for the API and HTTP `200` from `/` for the web app. No simulated timers.
- **Port-conflict safety:** if the chosen port is occupied by a process REKA did not start, it refuses to start that service and tells you which port is busy. **It never kills unknown processes.**
- **Tracked shutdown only:** `Stop` and `Restart` terminate a process tree only when its PID is recorded in REKA's `state.json` **and** its live command line still contains the expected launch markers (protects against PID reuse).
- **Lifecycle safety:** background threads keep the UI responsive; closing the window asks whether to leave services running or stop them cleanly.

## Command-line interface (CLI)

Works with `REKA-Launcher.exe` or `python launcher/reka_launcher.py`:

```powershell
# Environment / prerequisite report
.\REKA-Launcher.exe --cli doctor

# Start (options: --api-port, --web-port, --data-dir, --no-seed, --timeout)
.\REKA-Launcher.exe --cli start --api-port 8000 --web-port 3000

# Status (exit code 0 only when both API and Web respond healthy)
.\REKA-Launcher.exe --cli status

# Graceful stop of tracked processes only
.\REKA-Launcher.exe --cli stop
```

## Notes and troubleshooting

- **Prebuilt web + custom API port:** `NEXT_PUBLIC_API_URL` is compiled into prebuilt Next.js client bundles (`http://127.0.0.1:8000` in official portable builds). Keep API port `8000` for prebuilt portable packages, or use source `next dev` mode if you need a custom API port.
- **Port already in use on 8000/3000:** close the other application (for example another local dev server) or run with `--api-port` / `--web-port` in source dev mode.
- **Upload returns 413:** file exceeds `REKA_MAX_UPLOAD_SIZE_MB` (default 500 MB). Upload returns 422 for empty files, non-`.ifc` extensions, missing STEP headers, or missing `source_model_identifier`.
- **Quantities are empty after uploading your own model:** enable **Base Quantities** (`Qto_*`) in your BIM authoring tool's IFC export settings.

## Building the executables and portable package

From the repository root (requires PyInstaller, which is a build-only tool and is not imported by application code):

```powershell
.\scripts\build-windows-package.ps1
```

See `scripts/build-windows-package.ps1`, `scripts/stage_portable.py`, and `scripts/make_release_zip.py` (also in the repository). `reka-api.exe` is built from `launcher/api_entry.py` and embeds the exact `apps/api` and `src/reka_core` code from the build checkout.

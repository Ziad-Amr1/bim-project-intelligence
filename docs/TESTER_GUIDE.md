# REKA External Tester Guide

Thank you for testing REKA (BIM Project Intelligence Platform). REKA ingests open IFC models and turns them into queryable, versioned BIM data for project overviews, element exploration, quantity takeoff, quality rules, and revision comparison.

> **Status:** Public pre-release MVP (`0.2.0-alpha.2` / release candidate snapshots).
> **Brand & legal notice:** REKA is the official product brand (owner-supplied brand kit in `branding/`), **not a trademark-cleared or registered trademark**. Formal trademark clearance is required before commercial adoption (see `docs/PRODUCT_IDENTITY.md`).

## Before you start: 5 things to know

1. **No login / no authentication.** REKA runs locally for single-user testing. Do not expose its ports to the public internet.
2. **Enable Base Quantities in your IFC export.** REKA reads quantities from IFC `Qto_*` (Base Quantities) sets — it does not compute geometry volumes/areas from scratch. Without Base Quantities, QTO tables are empty and `QTO-MISSING-QUANTITIES` flags every element.
3. **IFC versions:** IFC2x3 and IFC4 are the primary supported schemas. IFC4x3 is experimental.
4. **Large models use memory.** A 115 MB IFC2x3 model (~15.6k elements) took ~17 s to parse and peaked near ~834 MB RAM. Close heavy apps when testing large models and avoid uploading several huge files simultaneously.
5. **Never upload confidential BIM files to public issue reports.** Share sanitized findings, error messages, and aggregate numbers instead.

---

## Option A — Portable Windows package (no Python/Node/Docker required)

1. Download `REKA-Portable-<version>-win-x64.zip` from GitHub Releases (or build it with `scripts/build-windows-package.ps1`).
2. Verify the zip hash against the accompanying `.sha256` file if desired.
3. Extract the **entire** zip to a short path such as `C:\Apps\REKA-Portable` (do not run inside the zip archive).
4. Double-click `REKA-Launcher.exe` (note the official purple monogram exe/taskbar icon, dark Windows title bar, dark `#110F1C` branded splash with the official `REKA` lockup, and deep-purple **Start** button).
5. Leave ports at `API 8000` and `Web 3000` (the prebuilt web bundle points to `http://127.0.0.1:8000`; changing the API port in portable mode shows an inline warning).
6. Click **Start** (purple progress bar appears while starting and hides once idle) and wait for both cards to show **Running & healthy**. The browser opens to `http://127.0.0.1:3000`, and card URLs become clickable links.
7. Right-click `REKA-Launcher.exe` and `reka-api.exe` → **Properties → Details**: verify Product Name `REKA`, File version / Product version `0.2.0-alpha.2`, and File description (`REKA Launcher` / `REKA Local API Service`).

Where files go: `%LOCALAPPDATA%\REKA` (`reka.db`, `storage\`, `logs\`, `state.json`).

To stop: click **Stop** in the launcher (or close the launcher and choose **Stop & Exit**, **Keep Running**, or **Cancel** in the branded dark confirmation dialog). To start fresh: click **Stop**, delete `%LOCALAPPDATA%\REKA\reka.db` (and optionally `storage\`), then click **Start**.

CLI equivalents (in `cmd` or PowerShell):
```powershell
.\REKA-Launcher.exe --cli doctor
.\REKA-Launcher.exe --cli start
.\REKA-Launcher.exe --cli status
.\REKA-Launcher.exe --cli stop
```

## Option B — Source checkout (Windows, no Docker)

Prerequisites: Python 3.11+ (3.12 recommended), Node 20+, pnpm (`npm i -g pnpm@12.4.1`).

```powershell
git clone https://github.com/Ziad-Amr1/bim-project-intelligence.git
cd bim-project-intelligence
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
cd apps\web
pnpm install --frozen-lockfile
cd ..\..
```

Start with the launcher:
- Double-click `launcher\Start-REKA.cmd` for the GUI, or
- Run `.\.venv\Scripts\python.exe launcher\reka_launcher.py --cli start` (defaults to ports 8000 and 3000).

Or start manually in two terminals:

Terminal 1 (API, from repo root):
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir apps/api --port 8000
```
- SQLite DB created at `./reka_dev.db`, tables auto-created, demo project seeded (`Horizon Business Park - Tower B`).
- IFC jobs run in background threads (`LocalThreadJobQueue`) because Redis is not configured.

Terminal 2 (Web, from `apps/web`):
```powershell
cd apps\web
pnpm run dev
```
Open `http://localhost:3000`. API docs: `http://localhost:8000/docs`.

## Option C — Docker Compose (PostgreSQL + Redis + worker + MinIO)

Prerequisites: Docker Desktop running.

```powershell
git clone https://github.com/Ziad-Amr1/bim-project-intelligence.git
cd bim-project-intelligence
docker compose up --build
```

- Web: `http://localhost:3000`
- API docs: `http://localhost:8000/docs`
- API runs `alembic upgrade head` at container startup; worker consumes Redis list and sweeps `QUEUED` rows in Postgres.

Stop with `docker compose down` (add `-v` only if you want to wipe database and storage volumes).

---

## Suggested test scenarios

Use the seeded demo project first, then your own IFC exports.

### 1. Workspace tour (demo data)
- **Overview (`/`):** KPI cards, category/level/material charts, quality health, recent versions. Confirm numbers render and there are no uncaught console errors.
- **Projects (`/projects`):** open `Horizon Business Park - Tower B`; create a new project with a unique code.
- **Models (`/models`):** browse models and versions for the active project; filter elements by category/level/server-side search; click an element to open the slide-over property inspector drawer, copy a `GlobalId`, or export CSV.
- **Quantity Takeoff (`/quantities`):** filter by category, toggle between **By Element** and **By Category** summary views, check canonical SI units (`m2`, `m3`, `m`) and `qset_name` provenance, and export CSV.
- **Quality (`/quality`):** review findings by severity tab (with live count badges) and humanized category labels; click **Inspect** on a finding to jump directly to that element in Model Explorer; re-run checks or export CSV.
- **Versions (`/versions`):** compare Rev 01 against Rev 02; verify added/removed/changed/unchanged counts, inline before → after `field_diffs`, **Inspect** links, and CSV export.
- **Analytics (`/analytics`):** inspect category composition, area by category, elements by building level, and materials distribution.

### 2. Real IFC upload and lifecycle
1. Upload an IFC file from the UI (or via API `/docs` → `POST /api/v1/projects/{project_id}/models`) with:
   - `source_model_identifier`: a stable identifier like `BuildingA_ARC.rvt`
   - `idempotency_key`: a unique value per upload attempt (e.g. `test-001`)
   - `model_version_label`: `Rev A`
2. Watch status transition: `queued` → `processing` → `processed` (or `failed` with a readable `processing_error`).
3. Upload the **exact same file again with the same `idempotency_key`**:
   - Expected: same `model_version_id` returned, no duplicate version created.
4. Upload a **modified file with a new `idempotency_key` and label `Rev B`** for the same `source_model_identifier`:
   - Expected: new `ModelVersion` under the same Model; compare Rev A vs Rev B in `/versions`.
5. Negative tests:
   - Upload a `.txt` file renamed to `.ifc` → `422` (`STEP header` error).
   - Upload an empty `.ifc` → `422` (`empty`).
   - Reuse the same `idempotency_key` with **different** file bytes in the same model → `409 Conflict`.
   - Try a file larger than `REKA_MAX_UPLOAD_SIZE_MB` (set to a small value like `5` for quick testing) → `413` and no model version created.

### 3. Theme, branding, responsiveness, and error states
- Open `http://localhost:3000/login` directly: confirm the standalone **REKA Workspace Access** brand screen renders without the workspace sidebar/header, with the official `REKA` lockup on the dark `#110F1C` panel, the three pillars (`Architecture & BIM`, `Data & Intelligence`, `Project & Build`), and the message `"Authentication is not enabled in this local development build. Open the workspace directly."` Clicking **Continue to Project Overview** opens `/`.
- Check browser tab favicon (`/favicon.ico`, SVG icon link) and `http://localhost:3000/manifest.webmanifest` (HTTP 200).
- Toggle dark/light theme (header toggle). Check the official `REKA` lockup switches appropriately (dark lockup on `#110F1C`, primary-light lockup on `#F3F1ED`), primary buttons stay deep purple with readable off-white text, and tables, badges, and charts remain readable.
- Resize the browser to tablet (~768 px) and mobile (~390 px) widths. Note horizontal overflow or overlapping cards.
- Stop the API in the launcher, then reload the web UI. Note whether error banners / retry states appear cleanly (and then restart the API).

---

## Reporting bugs

Open a GitHub issue using the **Bug report** form:
`https://github.com/Ziad-Amr1/bim-project-intelligence/issues/new/choose`

Include:
- How you ran REKA (portable, source, Docker) and version/commit
- Steps to reproduce and expected vs actual result
- Logs (sanitized: remove `C:\Users\<you>\...` paths, tokens, and confidential model data):
  - Portable/source launcher: `%LOCALAPPDATA%\REKA\logs\api.log` and `web.log`
  - Browser console errors (F12 → Console) if UI-related

Please do **not** attach proprietary `.ifc` files or real project models unless they are public sample models (e.g. buildingSMART open samples) with license attribution.

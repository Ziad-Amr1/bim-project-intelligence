# REKA (BIM Project Intelligence) — v0.2.0-alpha.1 Pre-release Notes

**Tag:** `v0.2.0-alpha.1` · **Status:** Public testing pre-release (**pre-release software, not for production**) · **License:** Apache-2.0

> "REKA" is an internal codename and is not trademark-cleared. This build has **no authentication** and must only be run locally — never expose ports `8000` or `3000` to the internet.

## Download (Windows x64 Portable)

Asset on the release page: **`REKA-Portable-0.2.0-alpha.1-win-x64.zip`**

- Size: **159,397,687 bytes (152.01 MiB)**
- SHA-256: `c1e8a619c0195dbbc7d8c212c67b63ad951599405baaad63d8a8aab76aa0271c`
- Sidecar asset `REKA-Portable-0.2.0-alpha.1-win-x64.zip.sha256` contains the same digest.

Verify your download before running:

```powershell
(Get-FileHash .\REKA-Portable-0.2.0-alpha.1-win-x64.zip -Algorithm SHA256).Hash.ToLower()
# Must print: c1e8a619c0195dbbc7d8c212c67b63ad951599405baaad63d8a8aab76aa0271c
```

## Quick start (Windows — no Python, Node, or Docker needed)

1. Extract the **entire** zip somewhere writable (for example `C:\Apps\REKA`). Do not run from inside the zip viewer.
2. Double-click **`REKA-Launcher.exe`** (Windows SmartScreen may show a notice because the exe is not code-signed; choose *More info → Run anyway* only if your downloaded SHA-256 matches above).
3. Keep default ports (**API 8000**, **Web 3000**) and click **Start**.
4. When both services show **Running & healthy**, the browser opens to `http://127.0.0.1:3000` with seeded demo data (`Horizon Business Park - Tower B`). Swagger API docs are at `http://127.0.0.1:8000/docs`.
5. To stop cleanly, click **Stop** in the launcher (or run `REKA-Launcher.exe --cli stop --data-dir "%LOCALAPPDATA%\REKA"` from the package folder).

The package includes `START-HERE.txt` and `TESTER_GUIDE.md` for offline reading, plus `SHA256SUMS.txt` for every file inside the package.

### Running from source or Docker

- Source (zero Docker, SQLite + local thread queue): see `README.md` "Quick Start" and `launcher/README.md` (`launcher\Start-REKA.cmd`).
- Docker Compose (`docker compose up --build`): validated with `docker compose config`; container builds were not executed on the release machine because its Docker daemon was off.

## Highlights of this pre-release

### End-to-end BIM workspace

- IFC2x3 and IFC4 ingestion via IfcOpenShell into canonical SQLAlchemy/Alembic persistence (SQLite or PostgreSQL).
- Seven Next.js workspaces: Overview Dashboard, Projects, Model Explorer, Quantity Takeoff, Model Quality Report, Model Versions & Comparison, and Analytics.
- GlobalId-based revision comparison (`added`, `removed`, `changed`, `unchanged` with changed fields).
- Quantity takeoff from IFC `Qto_*` Base Quantities normalized to canonical units (`m`, `m2`, `m3`) with quantity-set provenance.

### Reliability and security hardening (Steps 1–6A + release readiness)

- **Idempotent uploads scoped per model** (`(model_id, idempotency_key)` unique constraint): replaying the same file with the same key returns the existing version without re-saving or re-enqueuing; reusing a key with different bytes raises HTTP **409**. Duplicate/retry writes to storage are prevented.
- **Atomic GlobalId validation:** versions with missing or duplicate GlobalIds fail atomically with `processing_error`; GlobalIds are never fabricated.
- **Upfront domain validation & `processing_warnings`:** string length/domain checks run before model creation so rejected uploads leave no orphan rows; warnings persist and reset on reprocessing; failed queue enqueue marks versions `FAILED`. Alembic migration `c4d8e2f10a91` matches ORM metadata (`alembic check` clean).
- **Hardened local file storage:** relative portable keys, path traversal / drive-letter / UNC / symlink containment checks, `mkstemp` + `fsync` + `os.replace` atomic writes (19 dedicated storage tests).
- **HTTP upload limits:** oversized uploads rejected with **HTTP 413** at the boundary without parsing or creating records; empty files rejected with **HTTP 422**.
- **Tracked upload cleanup:** generic `IntegrityError` retry no longer duplicates files for conflicting idempotency keys.
- **CORS settings parsing:** `REKA_CORS_ORIGINS` accepts both comma-separated strings and JSON arrays (`NoDecode` fix).

### Windows launcher and portable package

- GUI (Tkinter) + full CLI (`doctor`, `start`, `stop`, `status`, `restart`) with real `/health` and `/` HTTP checks, port-conflict protection, tracked PID + command-line-marker verified shutdown, and log viewer.
- Self-contained PyInstaller backend (`reka-api.exe` with bundled Python + IfcOpenShell), windowed launcher, and bundled `node.exe` running Next.js standalone.
- Local directory junctions created at first start on the user's machine from a relative `node_modules-links.json` manifest, so extraction to any path works without admin rights.

### Reproducible builds and CI

- GitHub Actions CI (`ci.yml`): backend pytest, Alembic `upgrade head` + `alembic check` drift gate on SQLite, and frontend frozen-lockfile install, typecheck, lint, production build, and lockfile-unchanged guard.
- Fonts self-hosted locally (WOFF2 subsets under SIL OFL 1.1) so builds work offline without reaching `fonts.googleapis.com`.
- pnpm 12 build-script policy pinned (`allowBuilds: { es5-ext: false }`, `verifyDepsBeforeRun: false`).
- Fixed unanchored `.gitignore` rules that previously hid `apps/web/lib/` and `infrastructure/storage/` from version control.

## Verification summary

- **Backend (local Windows + clean clone):** `107 passed, 0 skipped`, 0 failures; Alembic `upgrade head` and `alembic check` exit 0 on SQLite.
- **Backend (GitHub Actions CI, `ubuntu-latest`):** `106 passed, 1 skipped in 4.72s` — the single skip is an optional external-model benchmark test (`test_working_ifc_reference.py`) whose local file is intentionally not committed. Alembic drift gate green.
- **Frontend (clean clone and GitHub Actions CI on Node 20 / pnpm 12.4.1):** `pnpm install --frozen-lockfile`, `typecheck`, `lint`, and `build` all exit 0 with no lockfile mutation.
- **CI run:** https://github.com/Ziad-Amr1/bim-project-intelligence/actions/runs/53019429628
- **Portable artifact:** verified from an isolated extracted zip (`repo_root: null`), frozen API parsed an uploaded IFC to 12 elements, web and API healthy, self-hosted fonts served locally, clean shutdown freeing ports 8000 and 3000. All 2,052 `SHA256SUMS.txt` hashes verified inside the zip.

Full details, timings, and unverified areas: [docs/QA_REPORT.md](https://github.com/Ziad-Amr1/bim-project-intelligence/blob/main/docs/QA_REPORT.md).

## Known limitations (read before testing)

1. **No authentication or multi-tenancy.** Local use only. See `SECURITY.md` for responsible disclosure and security posture.
2. **Unsigned executables / no `.exe` installer.** Windows SmartScreen may warn on unsigned binaries; verify SHA-256 above. Inno Setup installer was not built (`iscc` unavailable).
3. **Upload bytes buffered in memory.** After the HTTP size gate, accepted file bytes are held in memory during hashing and storage write.
4. **Worker crash lease recovery absent.** Hard-killed workers can leave versions in `processing` until manually retried/failed.
5. **IFC Base Quantities required for QTO.** Models exported without Base Quantities (common default in some Revit IFC presets) yield empty quantity takeoffs and `QTO-MISSING-QUANTITIES` findings by design. Enable Base Quantities in your export settings.
6. **Memory footprint on large models.** A 15,598-element IFC2x3 benchmark peaked around ~834 MB RAM during isolated parsing; concurrent large-model parsing is not benchmarked.
7. **Prebuilt web requires API port `8000`.** Keep API port at default `8000` in the portable package (`NEXT_PUBLIC_API_URL` is baked at build time).
8. **Frontend unit test runner not configured.** Frontend gates are TypeScript typecheck, ESLint, and Next production build; Vitest/Playwright tests are planned.
9. **Clean Architecture & roadmap scope.** This release stabilizes ingestion, storage, launcher, and packaging. It does not add Step 6B–E features (cloud object storage, full IDS/BCF integrations, geometry viewer, AI agents). See `ROADMAP.md`.

## Feedback

Please file reports using the repository's **Bug report** issue form: https://github.com/Ziad-Amr1/bim-project-intelligence/issues
Do not attach confidential BIM models; include anonymized logs and clear reproduction steps.

# REKA — Public Pre-release QA Report (`0.2.0-alpha.1`)

Status date: **2026-12-31**
Release tag: `v0.2.0-alpha.1` (pre-release, not `v0.1.0`)

This report records what was actually executed and verified for the public-testing pre-release, the exact commands and measured results, and what was **not** verified.

## 1. Verification environment

| Item | Local verification environment | GitHub Actions CI (`ci.yml`) |
|---|---|---|
| OS | Windows (win32, x64), PowerShell 5.1 | `ubuntu-latest` |
| Python | 3.12.10 (`ifcopenshell 0.9.0.post1`, `pydantic-settings 2.16.4`, SQLAlchemy 2.x, Alembic) | Python 3.12 |
| Node.js | `v26.15.1` (local), Next.js `15.5.31` | Node `20` |
| pnpm | `12.4.1` | `12.4.1` (`pnpm/action-setup@v4`) |
| Browser for UI captures | Microsoft Edge (`--headless=new`) | Not part of CI |
| Docker | Docker CLI 29.9.3 present; **Docker Desktop daemon was not running** (`docker info` failed to connect) | Not used |
| Inno Setup (`iscc`) | **Not installed** | Not used |

> Local frontend runs used Node `v26.15.1` on Windows; CI runs on Ubuntu with Node `20` and pnpm `12.4.1`. Both use the same `pnpm-lock.yaml` and `apps/web/pnpm-workspace.yaml`.

## 2. Code identity verified

- Full clean-clone verification was executed on a fresh `git clone --no-local` at commit **`953909974353d66da082c7cbc5e8d4cfa6b252d0`**.
- That commit contains all application code, tests, launcher, packaging scripts, and CI workflow for this pre-release. Any later commit in the release branch is documentation/media/marketing-only (no application logic changes).

## 3. Automated test and build results

### 3.1 Backend pytest suite (full, no warning suppression beyond project config)

| Run | Command | Result | Duration |
|---|---|---|---|
| Working tree | `python -m pytest -q --basetemp <temp>` | **107 passed**, exit code 0 | 24.60 s |
| Clean clone (fresh `.venv` + `pip install -e ".[dev]"`) | `python -m pytest -q --basetemp <temp>` | **107 passed**, exit code 0 (`107 passed in 21.67s`) | 26.14 s wall |

Test count breakdown (from `pytest --collect-only`):

| File | Tests |
|---|---|
| `tests/unit/test_ingestion_versioning_accuracy.py` | 28 |
| `tests/unit/test_storage_local.py` | 19 |
| `tests/unit/test_compare_versions_accuracy.py` | 8 |
| `tests/unit/test_units.py` | 8 |
| `tests/unit/test_domain.py` | 7 |
| `tests/unit/test_ifc_parser_accuracy.py` | 6 |
| `tests/unit/test_ingestion.py` | 6 |
| `tests/unit/test_job_queue_port.py` | 6 |
| `tests/integration/test_api_overview.py` | 4 |
| `tests/integration/test_persistence_idempotency_traceability.py` | 3 |
| `tests/unit/test_quality_and_compare.py` | 3 |
| `tests/unit/test_settings_cors.py` *(new)* | 3 |
| `tests/integration/test_ifc_pipeline.py` | 2 |
| `tests/integration/test_upload_limits.py` *(new)* | 2 |
| `tests/integration/test_ifc_revision_compare.py` | 1 |
| `tests/integration/test_working_ifc_reference.py` | 1 |
| **Total** | **107** |

Architecture dependency rules (`domain/` and `application/` forbidden from importing `fastapi`, `sqlalchemy`, `redis`, `ifcopenshell`, or `reka_core.infrastructure`) are enforced inside the passing suite.

### 3.2 Database migrations and model drift

On a fresh SQLite file:

```
alembic upgrade head   # exit 0: b82ecf339125 -> c4d8e2f10a91 (model version scoped idempotency and processing warnings)
alembic check          # exit 0: "No new upgrade operations detected."
```

Executed successfully both in the working tree and in the clean clone (3.14 s wall in clean clone).

### 3.3 Frontend checks (clean clone, empty `node_modules` and `.next`)

Executed with `CI=true`, `NEXT_TELEMETRY_DISABLED=1`, `NEXT_PUBLIC_API_URL=http://localhost:8000`:

| Step | Command | Exit code | Duration (clean clone) | Output summary |
|---|---|---|---|---|
| Install | `pnpm install --frozen-lockfile` | 0 | 18.91 s | 613 packages, pnpm v12.4.1, no postinstall failures |
| Typecheck | `pnpm run typecheck` (`tsc --noEmit`) | 0 | 6.69 s | No TypeScript errors |
| Lint | `pnpm run lint` (`next lint`) | 0 | 5.59 s | `✔ No ESLint warnings or errors` (Next 15 prints informational deprecation notice for `next lint` in Next 16) |
| Production build | `pnpm run build` (`next build`) | 0 | 48.05 s | Compiled in 16.6s; all 11 routes statically prerendered (`/`, `/projects`, `/models`, `/quantities`, `/quality`, `/versions`, `/analytics`, `/login`, `/_not-found`, etc.) |
| Clean-tree check | `git diff --exit-code` | 0 | 0.17 s | No tracked file modified by install or build (and CI runs `git diff --exit-code -- pnpm-lock.yaml`, passed) |

Additional frontend verification notes:
- **No frontend unit-test script exists** in `apps/web/package.json` (`typecheck`, `lint`, and `build` are the automated frontend gates). This is a documented gap and contributor opportunity.
- **Build is now network-independent for fonts.** Cold-cache clean-clone builds previously failed when `fonts.googleapis.com` DNS resolution failed. Fonts are now self-hosted WOFF2 subsets served from `apps/web/public/fonts/` with `styles/fonts.css` `@font-face` rules; cold `next build` no longer accesses Google Fonts.
- **pnpm 12 install policy.** Clean-clone `pnpm install --frozen-lockfile` with pnpm 12 previously failed with `ERR_PNPM_IGNORED_BUILDS` on `es5-ext@0.10.64`. `apps/web/pnpm-workspace.yaml` now sets `allowBuilds: { es5-ext: false }` (its postinstall is only a notice script) and `verifyDepsBeforeRun: false` so `pnpm run` never triggers silent auto-installs. `pnpm-lock.yaml` remains byte-identical.

### 3.4 Docker Compose static validation

- `docker compose config --quiet` → **exit code 0** (compose file and environment interpolation valid).
- **Docker images were not built and containers were not started** because the Docker daemon was not running on this machine. Container runtime behavior is therefore not claimed as locally verified here. `apps/web/Dockerfile` was updated to copy `pnpm-workspace.yaml`, pin `pnpm@12.4.1` via corepack, and install with `--frozen-lockfile` (static review only, not a container build test).

## 4. Bugs found during this release verification and fixed

Clean-clone and launcher testing uncovered real defects that incremental local runs had masked:

1. **`pydantic-settings` CORS parsing crash:** comma-separated `REKA_CORS_ORIGINS="http://localhost:3001,..."` raised a JSON decode error before the field validator ran. Fixed with `Annotated[list[str], NoDecode]` in `src/reka_core/core/settings.py` and covered by `test_settings_cors.py` (3 tests).
2. **HTTP upload boundary lacked size and empty checks:** `POST /projects/{id}/models` now reads the upload in 1 MiB chunks up to `REKA_MAX_UPLOAD_SIZE_MB` (default 500 MiB) and returns **HTTP 413** as soon as the limit is exceeded (no parsing, storage write, or model record created). Empty files return **HTTP 422**. Covered by `test_upload_limits.py` (2 integration tests).
3. **pnpm 12 `ERR_PNPM_IGNORED_BUILDS`:** broke fresh `pnpm install --frozen-lockfile` (and would have broken CI and Docker). Fixed via `allowBuilds` in `apps/web/pnpm-workspace.yaml`.
4. **Google Fonts build-time dependency:** broke clean `next build` when Google Fonts was unreachable. Fixed by self-hosting font subsets locally.
5. **Earlier audit issues included in this pre-release (`0.1.0` → `0.2.0-alpha.1`):**
   - Unanchored `.gitignore` rules (`lib/`, `storage/`) had hidden `apps/web/lib/**` and `src/reka_core/infrastructure/storage/*` from git, breaking clean-clone builds. Verified tracked in clean clone: all 9 files (`client.ts`, `hooks.ts`, `types.ts`, `workspace-store.ts`, `chart-colors.ts`, `cn.ts`, `format.ts`, storage `__init__.py`, `local.py`) present.
   - Step 5 ingestion/idempotency and Step 6A storage containment/atomic-write hardening (see `CHANGELOG.md`).

## 5. Windows launcher verification

Tested both unfrozen (`python launcher/reka_launcher.py`) and frozen (`REKA-Launcher.exe`):

- **Real health gating:** start returns exit 0 only after `GET http://127.0.0.1:<api>/health` returns `{"status": "ok"}` and `GET http://127.0.0.1:<web>/` returns HTTP 200.
- **Tracked-only shutdown:** `state.json` records PIDs plus command-line markers; `stop` checks live command lines via CIM (`Win32_Process`) before running `taskkill /PID /T /F`.
- **Foreign process safety (verified on ports 8017, 8015, 3015):** binding an untracked socket on a conflicting port causes launcher start to fail with a port-conflict error and leaves the foreign socket running and reachable. It never kills untracked processes.
- **Idempotent lifecycle:** calling `start` when both services are healthy reuses existing PIDs; `stop` stops tracked processes and frees ports; calling `stop` again returns exit code 0 with `not running (untracked)`.
- **Source-mode lifecycle test:** API 8015 and Web 3015 started, reported healthy via `--cli status` (exit 0), and stopped cleanly (ports freed).
- **GUI construction smoke test:** Tkinter window constructed and entered event loop without error (test closed event loop programmatically after 1.2 s; exit code 0). Visual aesthetics of the GUI were not human-reviewed.

## 6. Portable package verification (release artifact)

Artifact: `dist/REKA-Portable-0.2.0-alpha.1-win-x64.zip`

| Property | Verified value |
|---|---|
| Size | **159,397,687 bytes (152.01 MiB)** |
| SHA-256 | **`c1e8a619c0195dbbc7d8c212c67b63ad951599405baaad63d8a8aab76aa0271c`** |
| Sidecar `.sha256` | Matches computed zip hash |
| Internal `SHA256SUMS.txt` | **All 2,052 payload file hashes verified** by streaming hashes directly from the zip |

Isolated runtime verification (zip extracted to a temporary directory outside the repo, clean environment variables, `--data-dir` pointing to a fresh temp folder):

1. `REKA-Launcher.exe --cli doctor` → exit 0, reports `frozen_executable: true`, `repo_root: null`, `bundled_api_binary: true`, `bundled_web_standalone: true`, `bundled_node: true` (confirms no fallback to the source checkout).
2. `REKA-Launcher.exe --cli start --api-port 8000 --web-port 3000` → exit 0; API and Web `tracked: true`, `healthy: true`.
3. `/health` → `{"status":"ok","service":"reka-api","version":"0.2.0-alpha.1"}`.
4. Bundled `node\node.exe` runs Next.js standalone `web/server.js`; on startup the launcher created local directory junctions (`mklink /J`) from `web/node_modules-links.json` (`web/node_modules/next/package.json` verified present).
5. Uploaded `tests/fixtures/sample_rev1.ifc` via multipart `POST /api/v1/projects/{project_id}/models` → status transitioned `queued` → `processed` (`processing_error: null`), and `/api/v1/model-versions/{id}/elements` returned **12 elements** — proving the PyInstaller `reka-api.exe` bundles a working IfcOpenShell and parser pipeline.
6. Self-hosted fonts served correctly: HTML contains `<link rel="preload" href="/fonts/inter-latin.woff2">`; `/fonts/inter-latin.woff2` and `/fonts/cairo-arabic.woff2` return HTTP 200 with `wOF2` magic bytes; served stylesheet contains all 19 local `@font-face` rules with `unicode-range`.
7. `--cli stop` → exit 0 (`web: stopped`, `api: stopped`); TCP ports **8000 and 3000 confirmed free** after stop. Verified on two independent start/stop cycles with separate fresh data directories.

## 7. UI screenshots and walkthrough media

- Captured from the **running final portable build** (seeded demo project `Horizon Business Park - Tower B`, code `REKA-DEMO`, Rev `01` and `Rev 02`, 148 elements on Rev 02) using headless Microsoft Edge at `1600x1000`, one fresh browser profile per route.
- Each route was verified by re-rendering in Edge with `--dump-dom` and asserting visible text (UTF-8 decoded) and absence of error strings:

| Route | File | PNG bytes | DOM bytes | Required visible text found | Error text found |
|---|---|---|---|---|---|
| `/` | `dashboard.png` | 160,368 | 142,102 | `Horizon Business Park`, `148`, `1,872.3`, `Rev` | None |
| `/projects` | `projects.png` | 124,913 | 30,846 | `Horizon Business Park`, `REKA-DEMO` | None |
| `/models` | `models.png` | 193,201 | 45,318 | `Horizon Business Park`, `Rev`, `rows` (`148 rows`), `GlobalId` | None |
| `/quantities` | `quantities.png` | 164,156 | 47,039 | `NetVolume`, `m2` | None |
| `/quality` | `quality.png` | 219,411 | 65,781 | `MODEL-`, `Ifc` | None |
| `/versions` | `versions.png` | 140,637 | 52,940 | `Rev` | None |
| `/analytics` | `analytics.png` | 110,573 | 133,901 | `Rev` (plus category/area/material sections) | None |

> **Verification-method disclosure:** the AI model executing this release session did not support image input (`read` on PNG is unsupported). Therefore screenshots were verified programmatically via rendered DOM text, image dimensions, and non-trivial byte sizes — **not** by model vision or human eyeballing. Provenance and reviewer instructions are in `docs/images/README.md`.
>
> `reka-walkthrough.mp4` (18.2 s, 1280x800 H.264, ~1.3 MB) and `reka-walkthrough.gif` (800 px, 8 fps, ~3.5 MB) are FFmpeg crossfade montages assembled **from these real application screenshots**, labeled as such — not a live mouse-session screen recording.

## 8. Architecture benchmarks preserved (Step 5/6A evidence)

On the benchmark IFC2x3 model (15,598 elements, length unit mm → scaled by `0.001`):

- 15,598 / 15,598 elements with matching GlobalIds (no fabricated GlobalIds), 15,294 / 15,294 materials, 15,598 storey levels.
- 88,269 properties matched reference extraction with `should_inherit=True` (0 value/unit mismatches); 7,926 symbolic unit properties handled.
- Model contained **0 IFC Base Quantities** (`IfcElementQuantity` = 0, omitted by Revit export); `QTO-MISSING-QUANTITIES` flags 15,598 elements rather than fabricating quantities.
- Isolated parse: 17.06 s (open 6.44 s); resident working set 623.4 MB, peak working set 834.2 MB.

## 9. Items not verified / remaining known limitations

1. **GitHub Actions CI:** executed and **passed** on GitHub `ubuntu-latest` runners for release commit `10ff6841e1c50c2cab5102ad1f3284a44d7c4fa4` (run `https://github.com/Ziad-Amr1/bim-project-intelligence/actions/runs/53019429628`):
   - **Backend tests & migrations:** passed in **31 s**. Pytest on Ubuntu reported **`106 passed, 1 skipped in 4.72s`** — the single skip is `tests/integration/test_working_ifc_reference.py`, an intentional `skipif(not _WORKING_IFC.exists())` guard for an external local benchmark model (`Working.ifc`) that is never committed. On the local Windows machine (where that file is present) it runs and passes (`107 passed, 0 skipped`).
   - **Alembic migrations & model drift:** `alembic upgrade head` + `alembic check` passed on `ubuntu-latest` (`No new upgrade operations detected.`).
   - **Frontend typecheck, lint, build:** passed in **53 s** on Ubuntu with Node `20` and pnpm `12.4.1` — frozen-lockfile install, typecheck, lint, production build, and lockfile-unchanged check all green.
2. **No native Windows installer (`.exe` setup / uninstaller):** Inno Setup (`iscc`) is not installed on this machine, so no Inno Setup installer was built or tested. The deliverable is the tested self-contained portable zip. Executables and zip are **not code-signed** (SmartScreen may warn).
3. **No authentication / multi-tenancy:** local use only. Do not expose ports `8000` or `3000` to untrusted networks. See `SECURITY.md`.
4. **Upload body memory buffering:** HTTP 413 prevents oversized bodies from being read in full, but accepted files are buffered in memory before hashing and `LocalFileStorage.save` (streaming-to-disk is on the roadmap).
5. **Worker crash recovery:** jobs stuck in `PROCESSING` after a hard worker crash are not yet reclaimed by a lease timeout. (`QUEUED` backlog sweep handles queued jobs.)
6. **Concurrency & OOM behavior:** multi-file concurrent parsing memory ceiling on large IFC models is unverified. Keep Base Quantities enabled in BIM exports if quantity takeoff is needed.
7. **Prebuilt web port coupling:** `NEXT_PUBLIC_API_URL` is inlined at build time (`http://127.0.0.1:8000` in official portable builds), so prebuilt portable mode requires API port `8000`. Source `next dev` mode can use other ports.
8. **Codename & trademark:** "REKA" is an internal codename and is not trademark-cleared; commercial brand clearance remains an owner decision.

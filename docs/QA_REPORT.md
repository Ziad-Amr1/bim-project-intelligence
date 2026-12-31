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

- **Pre-branding baseline (historical runs in sections below):** full clean-clone verification was executed on a fresh `git clone --no-local` at commit `953909974353d66da082c7cbc5e8d4cfa6b252d0`, and pre-branding `main` CI ran on `10ff6841` / `dd73d7e` (runs `53019429628` / `53019747211`). Those runs predate the official brand integration and are explicitly labeled as baseline/pre-branding where cited.
- **Official brand-integration commit (this rebuild):** modifies web brand UI (`apps/web`), launcher GUI branding (`launcher/reka_launcher.py`), packaging/staging/version-info scripts, brand assets (`branding/`, `github/`, `launcher/assets/`, `apps/web/public/branding/`), and docs/media. It was verified in the working tree with backend pytest, Alembic drift check, frontend typecheck/lint/build, real PyInstaller/Next packaging builds (twice), isolated extracted-zip runtime verification, and native GUI runs; CI runs on GitHub Actions for the exact pushed commit (exact commit SHA and CI run URL are recorded in the GitHub Release `v0.2.0-alpha.1` notes to avoid rewriting commit history to embed self-referential URLs).

## 3. Automated test and build results

### 3.1 Backend pytest suite (full, no warning suppression beyond project config)

| Run | Command | Result | Duration |
|---|---|---|---|
| Working tree (pre-branding baseline) | `python -m pytest -q --basetemp <temp>` | **107 passed**, exit code 0 | 24.60 s |
| Clean clone (fresh `.venv` + `pip install -e ".[dev]"`, pre-branding baseline) | `python -m pytest -q --basetemp <temp>` | **107 passed**, exit code 0 (`107 passed in 21.67s`) | 26.14 s wall |
| Brand-integration working tree (`PYTEST_ADDOPTS=""`, isolated `--basetemp`) | `.venv\Scripts\python.exe -m pytest -q --basetemp <temp>` | **107 passed, 0 skipped**, exit code 0 (`107 passed in 27.53s`) | 27.53 s pytest-reported |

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

Executed successfully both in the working tree and in the clean clone (3.14 s wall in clean clone). Re-executed again on an isolated temporary SQLite database for the brand-integration build (`REKA_DATABASE_URL`/`REKA_REDIS_URL` scoped to the command only): `upgrade head` and `check` both exit 0 with `No new upgrade operations detected.`.

### 3.3 Frontend checks (clean clone, empty `node_modules` and `.next`)

Executed with `CI=true`, `NEXT_TELEMETRY_DISABLED=1`, `NEXT_PUBLIC_API_URL=http://localhost:8000`:

| Step | Command | Exit code | Duration (clean clone) | Output summary |
|---|---|---|---|---|
| Install | `pnpm install --frozen-lockfile` | 0 | 18.91 s | 613 packages, pnpm v12.4.1, no postinstall failures |
| Typecheck | `pnpm run typecheck` (`tsc --noEmit`) | 0 | 6.69 s | No TypeScript errors |
| Lint | `pnpm run lint` (`next lint`) | 0 | 5.59 s | `✔ No ESLint warnings or errors` (Next 15 prints informational deprecation notice for `next lint` in Next 16) |
| Production build | `pnpm run build` (`next build`) | 0 | 48.05 s | Compiled in 16.6s; all 11 routes statically prerendered (`/`, `/projects`, `/models`, `/quantities`, `/quality`, `/versions`, `/analytics`, `/login`, `/_not-found`, etc.) |
| Clean-tree check | `git diff --exit-code` | 0 | 0.17 s | No tracked file modified by install or build (and CI runs `git diff --exit-code -- pnpm-lock.yaml`, passed) |

Brand-integration working-tree frontend gates (re-run after all web brand changes, plus twice inside `build-windows-package.ps1` with `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000`):
- `pnpm.CMD install --frozen-lockfile` → exit 0 (`Lockfile is up to date`).
- `pnpm.CMD run typecheck` → exit 0 (no TypeScript errors).
- `pnpm.CMD run lint` → exit 0 (`✔ No ESLint warnings or errors`).
- `pnpm.CMD run build` (`CI=true`, `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000`) → `✓ Compiled successfully in 73s`, `✓ Generating static pages (12/12)`, static routes `/` (11.1 kB), `/analytics`, `/login` (176 B), `/models`, `/projects`, `/quality`, `/quantities`, `/versions`, `/_not-found`.
- `git diff --exit-code -- apps/web/pnpm-lock.yaml` → exit 0 (lockfile byte-identical; `apps/web/pnpm-lock.yaml` is the lockfile path for the `apps/web` workspace root).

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
- **GUI construction smoke test (brand GUI):** subclassed `tk.Tk` inside `mainloop` verified root background `#110F1C`, brand icon references retained (`icon refs: 1`), `doctor` `brand_assets.all_present: true`, and both `no_splash=False` (splash auto-closes after `min_duration_ms` and reveals main window) and `no_splash=True` paths; event loop exited with return code 0.
- **Packaged `REKA-Launcher.exe` GUI runs:** launched the frozen branded launcher multiple times against isolated `--data-dir` folders; splash (`880x495`) and main window (`REKA — BIM Project Intelligence Launcher`) both rendered and closed cleanly via `WM_CLOSE` (`rc=0`, zero orphaned child processes), with services on ports 8000/3000 left running untouched (status cards correctly displayed `Port in use (unmanaged process)` and did not adopt them).
- Visual aesthetics of the GUI were programmatically checked (Pillow + Windows OCR) and were not human/vision-reviewed by the model.

## 6. Portable package verification (release artifact)

Artifact: `dist/REKA-Portable-0.2.0-alpha.1-win-x64.zip`

| Property | Final shipped value (brand integration, Pass 2) |
|---|---|
| Size | **168,647,831 bytes (160.84 MiB)** |
| SHA-256 | **`93d9a61892cd13913f83247beb7d6b1b10f49788c7be97faf8a02a8e6acb0eed`** |
| Sidecar `.sha256` | Matches computed zip hash |
| Payload files | **2,112** files plus `SHA256SUMS.txt` |
| Internal `SHA256SUMS.txt` | **All 2,112 payload file hashes verified** by streaming SHA-256 directly from inside the zip |
| Superseded pre-branding draft zip (obsolete, replaced) | `159,397,687` bytes, SHA-256 `c1e8a619c0195dbbc7d8c212c67b63ad951599405baaad63d8a8aab76aa0271c` |
| Superseded Pass 1 pre-screenshot zip (intermediate only, not shipped) | `165,922,160` bytes, SHA-256 `64a2d0b8f5f966b97c7d6d79f8abda0e20de1384210a55d1ebce6257811288cb` |

Two-pass packaging explained: Pass 1 ran full `build-windows-package.ps1` (PyInstaller + Next standalone + stage + zip) and was fully runtime-verified from an extracted zip. After regenerating `docs/images/*` and `reka-walkthrough.{mp4,gif}` from that running package, Pass 2 re-ran `stage_portable.py` (which re-copies the identical `dist/bin` executables and `.next` standalone output) + `make_release_zip.py` so the final zip contains the exact same verified binaries plus the new screenshots/media and sanitized `docs/BRAND_ASSETS.md`. The **Pass 2 final zip itself** was then extracted to a fresh temp directory and verified end to end.

Executable icon and version-resource verification (checked on both `dist/bin/*.exe` and Pass 2 staged copies via Win32 `version.dll`/`kernel32`/`shell32` APIs and PyInstaller `versioninfo` parser):

| Exe | Size (bytes) | `ProductName` | `FileVersion` / `ProductVersion` | Fixed `filevers` | `FileDescription` | `OriginalFilename` | `CompanyName` / `LegalCopyright` | Icon resources |
|---|---|---|---|---|---|---|---|---|
| `reka-api.exe` | 89,236,238 | `REKA` | `0.2.0-alpha.1` | `(0, 2, 0, 1)` | `REKA Local API Service` | `reka-api.exe` | empty | 1 `RT_GROUP_ICON`, 7 `RT_ICON` sizes (16–256), `ExtractIconExW` succeeds |
| `REKA-Launcher.exe` | 12,083,857 | `REKA` | `0.2.0-alpha.1` | `(0, 2, 0, 1)` | `REKA Launcher` | `REKA-Launcher.exe` | empty | 1 `RT_GROUP_ICON`, 7 `RT_ICON` sizes (16–256), `ExtractIconExW` succeeds |

Isolated runtime verification (zip extracted to a temporary directory outside the repo, clean environment variables, `--data-dir` pointing to a fresh temp folder):

1. `REKA-Launcher.exe --cli doctor` → exit 0, reports `frozen_executable: true`, `repo_root: null`, `bundled_api_binary: true`, `bundled_web_standalone: true`, `bundled_node: true`, and **`brand_assets.all_present: true`** (confirms no fallback to the source checkout and bundled launcher brand assets resolve).
2. `REKA-Launcher.exe --cli start --api-port 8000 --web-port 3000` → exit 0; API and Web `tracked: true`, `healthy: true`; `/health` → `{"status":"ok","service":"reka-api","version":"0.2.0-alpha.1"}`.
3. Local directory junctions created from `web/node_modules-links.json` (`web/node_modules/next/package.json` verified present).
4. Uploaded `tests/fixtures/sample_rev1.ifc` via multipart `POST /api/v1/projects/{project_id}/models` → status `processed`, `/api/v1/model-versions/{id}/elements` returned **12 elements** (verified on frozen `reka-api.exe` from Pass 1 extraction; IFC upload in Pass 1 was run after pristine demo screenshots were captured).
5. Brand asset HTTP verification on the running server (both Pass 1 and final Pass 2 extractions):
   - **All 20 `/branding/...` files** return HTTP 200 and their response bytes are **byte-identical** to `apps/web/public/branding/` originals.
   - `/favicon.ico` returns HTTP 200 with valid ICO magic (`00 00 01 00`); `/manifest.webmanifest` returns HTTP 200 JSON with `name` containing `REKA`; `/branding/social-preview.png` returns HTTP 200 valid PNG (1280×640).
   - Every `<link rel="icon">` / `apple-touch-icon` / `manifest` `href` and `og:image`/`twitter:image` URL from `/` and `/login` resolves over HTTP to 200 on `http://127.0.0.1:3000`.
   - `/fonts/inter-latin.woff2` and `/fonts/cairo-arabic.woff2` return HTTP 200 with `wOF2` magic bytes.
6. DOM verification on the final Pass 2 shipped zip (Edge `--dump-dom`): `/` contains `Horizon Business Park`, `148`, `1,872.3`, `Rev` (DOM 148,946 bytes); `/login` contains `REKA Workspace Access`, `Authentication is not enabled in this local development build. Open the workspace directly.`, `Continue to Project Overview` (DOM 21,941 bytes); neither contains `Application error`, `Something went wrong`, or `Failed to fetch`.
7. `--cli stop` → exit 0 (`web: stopped`, `api: stopped`); TCP ports **8000 and 3000 confirmed free** after stop on **both** start/stop cycles in final Pass 2 verification (and both cycles in additional extracted-package lifecycle checks).

## 7. UI screenshots and walkthrough media (re-captured on branded build)

All screenshots below were captured from the **running branded packaged app extracted from the built zip** (seeded demo project `Horizon Business Park - Tower B`, code `REKA-DEMO`, Rev `01` and `Rev 02`, 148 elements on Rev 02) before the verification IFC upload ran on a separate check. Web captures used headless Microsoft Edge driven via Chrome DevTools Protocol (CDP) at `1600x1000` viewport with `document.fonts.ready` awaited, extra settle time, `localStorage['reka-theme']` set explicitly (`dark` or `light`) before navigation, and `Page.captureScreenshot`. Native launcher captures used `PrintWindow(hwnd, ..., PW_RENDERFULLCONTENT)` on the packaged `REKA-Launcher.exe` window surfaces.

Every web route check also asserted: expected visible text present, zero forbidden error strings, theme class matches (`dark`/`light`), workspace sidebar (`<aside>` and `nav[aria-label="Main workspaces"]`) present on the 7 workspaces and **absent** on `/login`, and every **visible** `/branding/` `<img>` fully decoded (`complete: true`, `naturalWidth > 0`). (Hidden light-theme lazy images inside CSS-hidden nodes are not fetched by Chromium in dark mode — expected browser lazy-loading behavior; all 20 brand files were separately verified over HTTP.)

| Route / window | File | Dimensions | PNG bytes | Required visible text / check found | Error text |
|---|---|---|---|---|---|
| `/` (dark) | `dashboard.png` | 1600×1000 | 169,914 | `Horizon Business Park`, `148`, `1,872.3`, `Rev` (4 visible `/branding/` images) | None |
| `/projects` (dark) | `projects.png` | 1600×1000 | 124,379 | `Horizon Business Park`, `REKA-DEMO` | None |
| `/models` (dark) | `models.png` | 1600×1000 | 194,785 | `Horizon Business Park`, `Rev`, `rows`, `GlobalId` | None |
| `/quantities` (dark) | `quantities.png` | 1600×1000 | 166,021 | `NetVolume`, `m2` | None |
| `/quality` (dark) | `quality.png` | 1600×1000 | 221,616 | `MODEL-`, `Ifc` | None |
| `/versions` (dark) | `versions.png` | 1600×1000 | 141,747 | `Rev` | None |
| `/analytics` (dark) | `analytics.png` | 1600×1000 | 110,887 | `Rev` | None |
| `/` (`reka-theme=light`) | `dashboard-light.png` | 1600×1000 | 171,857 | `Horizon Business Park`, `148`, `1,872.3`, `Rev`; `documentElement.classList` has `light` | None |
| `/login` (standalone) | `login.png` | 1600×1000 | 84,646 | `REKA Workspace Access`, exact no-auth text, `Continue to Project Overview`; no sidebar; plus OCR confirmed brand + text | None |
| Native launcher splash | `launcher-splash.png` | 880×495 | 32,156 | `PrintWindow` surface capture; `winsdk` OCR: `REKA BIM Project Intelligence Platform Starting local launcher… v0.2.0-alpha.1` | N/A |
| Native launcher main window | `launcher.png` | 956×819 (outer window rect incl. borders) | 55,649 | `PrintWindow` surface capture (ports free during capture → cards show `Stopped`); `winsdk` OCR confirmed `REKA`, `Start`, `Stop`, `v0.2.0-alpha.1` (`ALPHA`), `BIM Project Intelligence Platform`, and no-auth notice | N/A |

All 11 PNGs passed Pillow dimension checks and grayscale standard-deviation non-blank checks (luma stddev 16.24–53.28). For native windows, an initial `ImageGrab` screen capture picked up overlapping desktop windows; final `launcher.png` and `launcher-splash.png` were captured via `PrintWindow` so no other window overlaps the capture.

> **Verification-method disclosure:** the AI model executing this release session has no image input (cannot visually see PNGs). Verification was programmatic — rendered DOM via CDP/`--dump-dom`, HTTP status and byte equality, Pillow dimensions/variance, and Windows native OCR (`winsdk` `Windows.Media.Ocr`) — **not** visual model or human eyeball review. The owner/reviewer should open `docs/images/*.png` (and run `REKA-Launcher.exe` once) for final aesthetic sign-off. Provenance details are in `docs/images/README.md`.
>
> `reka-walkthrough.mp4` (18.2 s, 1280×800 H.264, 1,320,553 bytes) and `reka-walkthrough.gif` (960×600, 10 fps, 6,038,230 bytes) were regenerated from the 7 new branded workspace captures using FFmpeg crossfades — they are montages of real captured screens, **not** live mouse-click session recordings.

## 8. Architecture benchmarks preserved (Step 5/6A evidence)

On the benchmark IFC2x3 model (15,598 elements, length unit mm → scaled by `0.001`):

- 15,598 / 15,598 elements with matching GlobalIds (no fabricated GlobalIds), 15,294 / 15,294 materials, 15,598 storey levels.
- 88,269 properties matched reference extraction with `should_inherit=True` (0 value/unit mismatches); 7,926 symbolic unit properties handled.
- Model contained **0 IFC Base Quantities** (`IfcElementQuantity` = 0, omitted by Revit export); `QTO-MISSING-QUANTITIES` flags 15,598 elements rather than fabricating quantities.
- Isolated parse: 17.06 s (open 6.44 s); resident working set 623.4 MB, peak working set 834.2 MB.

## 9. Items not verified / remaining known limitations

1. **GitHub Actions CI (pre-branding baseline numbers below; brand-integration commit CI tracked on the release):**
   - Historical pre-branding baseline CI on `ubuntu-latest` passed for commit `10ff6841e1c50c2cab5102ad1f3284a44d7c4fa4` (run `https://github.com/Ziad-Amr1/bim-project-intelligence/actions/runs/53019429628`) and pre-branding `main` commit `dd73d7e` (run `53019747211`). On those baseline runs:
     - **Backend tests & migrations:** pytest on Ubuntu reported `106 passed, 1 skipped` — the single skip is `tests/integration/test_working_ifc_reference.py`, an intentional guard for an external local benchmark model (`Working.ifc`) that is never committed. Alembic `upgrade head` + `alembic check` passed (`No new upgrade operations detected.`).
     - **Frontend typecheck, lint, build:** passed on Ubuntu with Node `20` and pnpm `12.4.1` — frozen-lockfile install, typecheck, lint, production build, and lockfile-unchanged check all green.
   - For the **brand-integration commit** (this branded rebuild), CI was required to pass on the pushed commit before replacing release assets; the exact commit SHA and CI run URL are recorded in the GitHub Release `v0.2.0-alpha.1` notes (kept out of committed files so committing the report does not invalidate its own CI link).
2. **No native Windows installer (`.exe` setup / uninstaller):** Inno Setup (`iscc`) is not installed on this machine, so no Inno Setup installer was built or tested. The deliverable is the tested self-contained portable zip. Executables and zip are **not code-signed** (SmartScreen may warn).
3. **No authentication / multi-tenancy:** local use only. Do not expose ports `8000` or `3000` to untrusted networks. See `SECURITY.md`.
4. **Upload body memory buffering:** HTTP 413 prevents oversized bodies from being read in full, but accepted files are buffered in memory before hashing and `LocalFileStorage.save` (streaming-to-disk is on the roadmap).
5. **Worker crash recovery:** jobs stuck in `PROCESSING` after a hard worker crash are not yet reclaimed by a lease timeout. (`QUEUED` backlog sweep handles queued jobs.)
6. **Concurrency & OOM behavior:** multi-file concurrent parsing memory ceiling on large IFC models is unverified. Keep Base Quantities enabled in BIM exports if quantity takeoff is needed.
7. **Prebuilt web port coupling:** `NEXT_PUBLIC_API_URL` is inlined at build time (`http://127.0.0.1:8000` in official portable builds), so prebuilt portable mode requires API port `8000`. Source `next dev` mode can use other ports.
8. **Trademark & legal status:** REKA is the official product brand from the owner-supplied brand kit (integrated across web UI, launcher, and docs), **not a trademark-cleared or registered trademark**; formal trademark clearance/registration before commercial adoption remains an owner legal decision (see `docs/PRODUCT_IDENTITY.md`).

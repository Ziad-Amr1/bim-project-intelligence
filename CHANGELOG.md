# Changelog

All notable changes to REKA (BIM Project Intelligence Platform) are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions aim to follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html) once the public API stabilizes. `v0.1.0` and pre-release tags are early MVP snapshots.

## [Unreleased]

### Added
- **Component-Aware Incremental Build & Transactional Deployment (`scripts/incremental_build.py`, `scripts/build-windows-package.ps1`):** Default `-Mode Incremental` rebuilds only affected components (`launcher`, `api`, `web`, `assets`, `docs`) while reusing `.build-cache/` PyInstaller and `.next/cache` caches, deploys only changed files directly into `E:\REKA-Testing\` with SHA-256 verification and automatic rollback, and performs a sub-second no-op when up to date. Explicit `-Mode Release` remains available for full production archives and patches.
- **GitHub Release Update Manager (`launcher/reka_updater.py`, `launcher/reka_launcher.py`, `.github/workflows/release.yml`, `docs/updates/README.md`):** Official GitHub REST API discovery for Stable and Preview channels, ETag conditional caching (`304 Not Modified`), explicit 11-state update machine, incremental patch preference with full-package fallback, HTTPS + allowed-GitHub-host validation, disk-space pre-check, cancellable streaming downloads with speed, Ed25519 signature verification, two-step explicit user consent, and atomic rollback.
- **Website Motion System & 11 Micro-Interactions (`apps/web/styles/motion.css`, `apps/web/components/motion/`, `docs/MOTION_INTERACTIONS.md`):** Circular View Transition theme reveal, connected 3-stage IFC upload progress steps, geometry-matched skeleton loaders, real-time form validation feedback, elastic overscroll, project card swipe actions, hold-to-confirm permanent deletion, contextual floating Copy toolbar on selection, lightweight CSS particle bursts on success, multi-file IFC dropzone stacking, and natural empty-state transitions—all with `prefers-reduced-motion` and keyboard accessibility.
- **Assets Distribution Policy (`docs/ASSETS_DISTRIBUTION_POLICY.md`):** Full inventory and security/licensing classification of Portable static assets and runtimes.

### Fixed
- **Launcher UI Consistency & Single Taskbar Identity:** Extracted centralized `configure_reka_styles()`, styled custom dark `ttk.Scrollbar` and `Reka.TEntry` controls across all dialogs, added live search & health refresh to Diagnostics & Error Center, and assigned `SetCurrentProcessExplicitAppUserModelID("REKA.BIMProjectIntelligence.Launcher")` with `transient()` ownership on all `Toplevel` windows.
- **Headless CLI `CONOUT$` Crash:** Fixed `OSError: [WinError 6] The handle is invalid: 'CONOUT$'` when `REKA-Launcher.exe --cli` is launched without an attached parent console by checking `AttachConsole(-1)` and falling back to `os.devnull`.

## [0.3.1] - Release

### Fixed
- **Portable Launcher Stale Junction Fix (`REKA-LAUNCH-002`):** Fixed `ensure_web_junctions()` in `launcher/reka_launcher.py` so moving or renaming a Portable REKA folder after first launch no longer fails with `Unsafe web link path in manifest`. Link paths are validated lexically under `web_root` before inspecting existing junctions, stale/relocated junctions are safely recreated pointing to the local target, and malicious traversal/external-target entries remain strictly blocked. `scripts/stage_portable.py` now emits normalized POSIX relative paths.
- **High-DPI Crisp Launcher Rendering:** Enabled native Windows Per-Monitor V2 DPI awareness (`SetProcessDpiAwarenessContext(-4)` + embedded `scripts/reka-launcher.manifest` + `tk scaling` synced to `GetDpiForWindow / 72.0`) eliminating DWM bitmap blurriness at 125%–200% Windows scaling.
- **Launcher Terminal UX:** Removed horizontal scrolling (`wrap="char"`), added `Ctrl + Mouse Wheel` font zoom (`7pt–22pt`), `Ctrl + 0` reset, persisted font preference (`launcher-settings.json`), `Cascadia Mono`/`Consolas` font, and severity highlighting.

### Added
- **Centralized Error Catalog & Unified Error Object:** Single-source-of-truth `shared/diagnostics/error-catalog.json` (26 permanent codes across `REKA-LAUNCH`, `REKA-UPD`, `REKA-API`, `REKA-NET`, `REKA-DATA`, `REKA-FS`, `REKA-IMPORT`, `REKA-EXPORT`, `REKA-UI`, `REKA-CONFIG`), consumed by both Python (`reka_core.diagnostics`) and TypeScript (`apps/web/lib/diagnostics/catalog.ts`), with UUID `X-REKA-Diagnostic-ID` propagation.
- **Structured JSONL Logging, Rotation & Privacy Redaction:** `CompressingRotatingFileHandler` (5 MB max, 5 gzipped archives in `logs/archives/`, lock-safe, read-only fallback to `%LOCALAPPDATA%\REKA\logs`), centralized secret & user-path redaction.
- **Diagnostics & Error Center + Report Export:** New `/diagnostics` web workspace, Launcher **Diagnostics** dialog, user-friendly Error Dialogs with expandable technical details, offline redacted ZIP export (`REKA-Diagnostic-Report-*.zip`), and consent-gated HTTPS submission (`REKA_ERROR_REPORT_URL`).

## [0.3.0] - Release

### Added
- **Runtime API Proxy (`apps/web/app/api/v1/[...path]/route.ts`, `apps/web/app/api/health/route.ts`, `apps/web/lib/server/api-proxy.ts`):** All browser API calls now use same-origin routes (`/api/v1/...`, `/api/health`) forwarded at runtime to `REKA_API_URL`, removing build-time `NEXT_PUBLIC_API_URL` port baking so Portable and Docker builds work on any API port without rebuilding. Streams multipart IFC uploads, preserves status/headers/query strings, blocks open-proxy abuse, and returns clean `502`/`504` JSON on upstream errors/timeouts.
- **Intelligent Automatic Port Selection (`launcher/reka_launcher.py`):** Automatically probes a bounded range (`--port-search-range`, default 50) when default ports `8000` or `3000` are occupied by external apps, passes the selected `REKA_API_URL` to Next.js at runtime, and displays the actual selected ports in the GUI and CLI.
- **Strict OS Process Ownership Verification:** Records PID + OS process creation timestamp (`GetProcessTimes` on Windows / `/proc/<pid>/stat` on Linux) + executable + command-line markers in `state.json`. Never assumes ownership from port occupancy or `200 OK` on `/health`, safely handles stale PIDs and PID reuse, reuses already-running REKA services without duplicating them, and never interferes with external processes.

## [0.2.5] - Pre-release

### Added
- **Incremental Update System (`scripts/build-update-patch.py`, `launcher/reka_updater.py`):** Diff-based incremental patch generation, `update-manifest.json`, SemVer comparison, SHA-256 archive and per-file integrity checks, optional Ed25519 signature verification, atomic swap with automatic rollback, user-data protection, and Launcher **Check for Updates** dialog (`Current Version`, `Latest Version`, `Release Notes`, `Download Progress`, `Install & Restart`, and local patch testing).
- **3D Spatial Issue View (`/viewer`):** Real IFC `ObjectPlacement` and `IfcBoundingBox` coordinate extraction (`elements.spatial` + Alembic migration `d7e9a3c41b02`), `GET /api/v1/model-versions/{id}/spatial-issues`, WebGL 3D severity markers (errors/warnings/info), camera navigation, bounding-box highlighting, direct **3D** links from Quality Findings, and a dedicated **No Location** tab for unplaced findings.
- **Delete Project:** Transactional cascade deletion (`DELETE /api/v1/projects/{project_id}`) with confirmation dialog and cache/state cleanup.
- **Toast Notifications & Web Audio Sound Feedback:** Bottom-right `<Toaster />` (`success`, `warning`, `error`, `info`), Web Audio tone synthesizer with cooldown deduplication, and Header sound mute/unmute toggle.
- **GitHub Issue Forms:** Updated `bug_report.yml` and added `update_issue.yml`.

### Fixed
- **Desktop Launcher Layout:** Packed footer first (`side="bottom"`), compacted default Service Logs height (`height=8`), and added a **Collapse / Expand** toggle so controls underneath Service Logs are always visible across all window sizes and resizes.
- **Website Charts & Empty States:** Added `ResizeObserver` chart responsiveness, `rangemode: "tozero"`, label headroom, and graceful empty states for zero-project and empty-dataset states.

## [0.2.0-alpha.2] - Pre-release

### Fixed & Improved
- **Backend & Worker reliability:** Added per-job exception isolation and pooled Redis connections in `apps/worker`, respected `REKA_CREATE_TABLES_ON_STARTUP`, bounded `LocalThreadJobQueue` with `ThreadPoolExecutor(max_workers=2)`, enabled SQLite WAL mode + `busy_timeout`, added SQL-level element filtering/pagination and bulk inserts, enabled zero-copy local IFC path parsing, removed hidden write side-effects from `GET /overview`, added `IfcWallStandardCase` to required property checks, preserved unfiltered `by_severity` counts on filtered quality queries, and added before/after `field_diffs` to revision comparison.
- **Web UI/UX overhaul:** Fixed header version-switcher sync across Models, Quantities, and Quality; added responsive mobile drawer navigation; upgraded `DataTable` (removed clipped row cap, added page-size selector & CSV export); added slide-over Element Inspector Drawer and one-click `GlobalId` copy; added drag-and-drop IFC upload with real XHR progress bar and clear success/error feedback; added cross-workspace Inspect links from Quality & Versions into Model Explorer; added By Category summary view in Quantity Takeoff; and fixed Top Materials bar scaling.
- **Windows Launcher UI/UX:** Fixed native Windows 10/11 dark title bar repaint (`SWP_FRAMECHANGED` + border color), replaced white native `messagebox` popups with branded dark modal dialogs (including 3-button Stop / Keep Running / Cancel close prompt), moved status polling off the UI thread, synced custom port inputs with status cards, hid the idle progress bar, added state-aware buttons and clickable card URLs, and upgraded the log console with scrollbars, All/API/Web filter tabs, Copy Logs, and non-disruptive auto-scroll.

## [0.2.0-alpha.1] - Pre-release

### Added
- Official REKA brand integration across the web app (purple palette tokens, primary/dark/light lockups, monogram, official background art, favicons, `manifest.webmanifest`, Open Graph/Twitter metadata, Workspace Access screen at `/login`, branded sidebar/header/overview banner/loading/error/404 states), Windows launcher (`#110F1C` branded GUI, startup splash screen, branded window/taskbar icon, deep-purple primary buttons, purple indeterminate progress bar), PyInstaller Windows icon and version resources (`ProductName=REKA`, `FileDescription` per executable, version `0.2.0-alpha.1`), README banner/dividers, release notes, and complete inventory in `docs/BRAND_ASSETS.md`. Reproducible staging scripts: `scripts/prepare_brand_assets.py` and `scripts/generate_version_info.py`.
- Bounded chunked read at the HTTP upload boundary: oversized IFC uploads are rejected with HTTP `413` as soon as `REKA_MAX_UPLOAD_SIZE_MB` is exceeded (no parsing, storage write, or model record created); empty uploads return `422`.
- GitHub Actions CI workflow covering backend `pytest`, Alembic migration upgrade + model drift check (`alembic check`), and frontend typecheck, lint, and production build.
- Community and contributor documentation: `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `ROADMAP.md`, `CHANGELOG.md`, issue forms, and pull request template.
- External tester guide (`docs/TESTER_GUIDE.md`) and QA report (`docs/QA_REPORT.md`).
- Windows launcher with prerequisite checks, tracked child-process lifecycle, HTTP health gating, port-conflict detection, logs, and open-browser support (`launcher/`).
- Architecture diagrams and real UI screenshots in project documentation.

### Fixed
- Self-hosted the Inter, Cairo, Newsreader, and JetBrains Mono variable font subsets (`apps/web/public/fonts/`, `styles/fonts.css`) so `next build` works offline and never fails fetching Google Fonts from `fonts.googleapis.com`.
- Added `apps/web/pnpm-workspace.yaml` (`allowBuilds: { es5-ext: false }`, `verifyDepsBeforeRun: false`) and `packageManager`-independent pnpm `12.4.1` pinning in `Dockerfile` so fresh `pnpm install --frozen-lockfile` succeeds under pnpm 12's strict dependency build review without mutating `pnpm-lock.yaml`.
- Tracked required frontend modules in `apps/web/lib/api/` and `apps/web/lib/store/` that had been excluded by an unanchored Python `lib/` ignore rule, which previously broke clean-clone builds.
- Tracked `src/reka_core/infrastructure/storage/` (`__init__.py`, `local.py`) that had been excluded by an unanchored `storage/` ignore rule.
- Narrowed pytest warning filter to the specific upstream Starlette `TestClient` deprecation instead of ignoring all deprecations.

### Hardened (Steps 1–6A of technical audit)
- Queue abstraction and local thread queue behavior; IFC unit/quantity normalization and property traceability.
- Revision comparison and data-model provenance fields.
- Per-model idempotency keys (scoped unique constraint + non-unique standalone index), domain conflict translation to HTTP `409`, atomic GlobalId validation (no fabricated GlobalIds), persisted `processing_warnings`, upfront field-length validation, and Alembic migration `c4d8e2f10a91`.
- Local storage path containment, traversal/absolute/symlink protection, normalized relative storage keys, and atomic file writes (`mkstemp` + `fsync` + `os.replace`).

## [0.1.0] - Initial MVP vertical slice

- Clean Architecture core (`reka_core`), FastAPI REST API under `/api/v1`, Next.js 15 dashboard with 7 workspaces, SQLAlchemy + Alembic persistence (SQLite/PostgreSQL), Redis queue with local thread fallback, and Docker Compose stack.

[Unreleased]: https://github.com/Ziad-Amr1/bim-project-intelligence/compare/v0.3.1...HEAD
[0.3.1]: https://github.com/Ziad-Amr1/bim-project-intelligence/releases/tag/v0.3.1
[0.3.0]: https://github.com/Ziad-Amr1/bim-project-intelligence/releases/tag/v0.3.0
[0.2.5]: https://github.com/Ziad-Amr1/bim-project-intelligence/releases/tag/v0.2.5
[0.2.0-alpha.2]: https://github.com/Ziad-Amr1/bim-project-intelligence/releases/tag/v0.2.0-alpha.2
[0.2.0-alpha.1]: https://github.com/Ziad-Amr1/bim-project-intelligence/releases/tag/v0.2.0-alpha.1
[0.1.0]: https://github.com/Ziad-Amr1/bim-project-intelligence/releases/tag/v0.1.0

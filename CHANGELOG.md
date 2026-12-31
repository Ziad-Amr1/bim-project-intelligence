# Changelog

All notable changes to REKA (BIM Project Intelligence Platform) are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions aim to follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html) once the public API stabilizes. `v0.1.0` and pre-release tags are early MVP snapshots.

## [Unreleased]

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

[Unreleased]: https://github.com/Ziad-Amr1/bim-project-intelligence/compare/v0.2.0-alpha.1...HEAD
[0.2.0-alpha.1]: https://github.com/Ziad-Amr1/bim-project-intelligence/releases/tag/v0.2.0-alpha.1
[0.1.0]: https://github.com/Ziad-Amr1/bim-project-intelligence/releases/tag/v0.1.0

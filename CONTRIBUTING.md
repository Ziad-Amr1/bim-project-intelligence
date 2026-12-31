# Contributing to REKA (BIM Project Intelligence)

Thank you for considering a contribution. REKA is an early-stage BIM data platform in public testing; clear bug reports, reproducible IFC edge cases (sanitized), and focused pull requests are especially valuable.

> **Brand & trademark notice:** REKA is the official product brand, **not a trademark-cleared or registered trademark**. Keep that legal status accurate (do not claim trademark registration/clearance). Use only official brand files per [docs/BRAND_ASSETS.md](./docs/BRAND_ASSETS.md) — never recolor, crop, stretch, or redraw logo artwork, and never modify originals in `branding/` or `github/`.

## Code of Conduct

This project follows the [Code of Conduct](./CODE_OF_CONDUCT.md). By participating, you agree to uphold it.

## Development setup

### Prerequisites

- Python 3.11+ (3.12 verified)
- Node.js 20+ and pnpm (verified with pnpm 12.4.1)
- Optional for full-stack runs: Docker and Docker Compose, PostgreSQL 16, Redis 7

### Local backend (zero external services)

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -q
```

Run the API with SQLite and in-process background threads (no Redis required):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir apps/api --reload --port 8000
```

API docs: `http://localhost:8000/docs`. Health: `http://localhost:8000/health` and `http://localhost:8000/ready`.

### Local frontend

```powershell
cd apps/web
pnpm install --frozen-lockfile
pnpm run dev
```

Open `http://localhost:3000`. Set `NEXT_PUBLIC_API_URL=http://localhost:8000` (origin only, no `/api/v1` suffix) in `apps/web/.env.local` if your API runs on another origin.

### PostgreSQL + Redis + external worker

Use `docker compose up --build` or configure `REKA_DATABASE_URL`, `REKA_REDIS_URL`, and `REKA_CREATE_TABLES_ON_STARTUP=false`, then run `alembic upgrade head` before starting API and worker.

> **Important module naming detail:** `apps/api/app` and `apps/worker/app` both use the Python package name `app`. Never put both on `sys.path` in one process. Use `--app-dir apps/api` for Uvicorn and run the worker from `apps/worker`.

## Repository layout and architecture rules

REKA follows Clean Architecture in `src/reka_core`:

- `domain/` — pure Python entities, value objects, domain exceptions. **Must not** import `fastapi`, `sqlalchemy`, `redis`, or `ifcopenshell`.
- `application/` — use cases, DTOs, ports (`application/ports.py`). **Must not** import infrastructure frameworks or `reka_core.infrastructure`.
- `infrastructure/` — SQLAlchemy repositories/UoW, IfcOpenShell parser, filesystem storage, queue adapters.
- `bootstrap.py` — `AppContainer` composition root shared by API and worker.

AST-level architecture tests enforce these boundaries. Keep business rules in domain/application layers and wire I/O through ports.

## Testing requirements

Before submitting a PR, run:

```powershell
# Backend (from repo root)
.\.venv\Scripts\python.exe -m pytest -q

# If you changed ORM models or migrations
$env:REKA_DATABASE_URL = "sqlite:///./tmp_migration_check.db"
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\alembic.exe check
Remove-Item Env:REKA_DATABASE_URL

# Frontend (from apps/web)
pnpm run typecheck
pnpm run lint
pnpm run build
```

Notes on tests:

- Backend tests live in `tests/unit` and `tests/integration`. Test count is tracked by CI, not hardcoded badges.
- Frontend currently has no unit-test runner configured; CI verifies typecheck, lint, and production build.
- Do not add blanket warning filters such as `-W ignore`. Only narrow filters for specific upstream warnings belong in `pyproject.toml`.
- Do not commit IFC test files containing confidential project data. Use the programmatic builder in `tests/fixtures/ifc_builder.py` to generate synthetic IFC fixtures.

## Database migrations

When modifying `reka_core/infrastructure/persistence/orm.py`:

1. Generate a migration with `alembic revision --autogenerate -m "describe change"` and review it manually.
2. Verify upgrade/downgrade behavior and run `alembic check` to ensure zero metadata drift.
3. Include a migration test when adding constraints or data transformations.

## Pull request workflow

1. Fork the repository and create a branch from `main` (e.g. `fix/quantity-unit-normalization`).
2. Keep changes focused. Do not mix unrelated refactors with bug fixes.
3. Add or update tests for behavior changes.
4. Fill in the pull request template and link related issues.
5. Ensure GitHub Actions CI is green.

## Reporting security issues

Do **not** open public issues for security vulnerabilities. Follow [SECURITY.md](./SECURITY.md).

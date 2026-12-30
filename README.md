# REKA — BIM Project Intelligence Platform

> **Understand your building. Transform your project data.**

![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)
![Status](https://img.shields.io/badge/Status-Working%20MVP%20Vertical%20Slice-2ea44f)
![IFC](https://img.shields.io/badge/Standard-IFC%20(IFC2x3%20%26%20IFC4)-1f6feb)
![Stack](https://img.shields.io/badge/Stack-FastAPI%20%7C%20Next.js%2015%20%7C%20PostgreSQL-2ea44f)

**REKA** is the product codename for **BIM Project Intelligence Platform**, hosted in the `bim-project-intelligence` repository. It ingests IFC models and turns them into versioned, queryable canonical BIM data for project dashboards, element exploration, quantity takeoff, model quality auditing, and revision comparison.

> **Codename notice:** REKA is an **internal codename only**, not a cleared commercial trademark. Existing software uses include Reka UI and REKA App Builder; trademark and domain clearance is required before commercial adoption. The UI displays a codename notice in the sidebar. See [docs/PRODUCT_IDENTITY.md](./docs/PRODUCT_IDENTITY.md).

| Identity layer | Value |
|---|---|
| Product codename (UI display) | **REKA** |
| Product descriptor | **BIM Project Intelligence Platform** |
| Tagline | Understand your building. Transform your project data. |
| GitHub repository | `bim-project-intelligence` |
| Python core package | `reka_core` |

---

## Current Status: Implemented MVP Vertical Slice

The platform is implemented end to end and verified by automated tests and live HTTP smoke runs:

- **Clean Architecture core (`src/reka_core`)**: domain entities and invariants, application use cases and ports, SQLAlchemy / IfcOpenShell / filesystem / queue adapters, and a shared `AppContainer` composition root.
- **FastAPI service (`apps/api`)**: REST + OpenAPI endpoints under `/api/v1`, Pydantic v2 schemas, domain exception mapping, CORS, `/health` and `/ready`, and a seeded demo project (`Horizon Business Park - Tower B`, two revisions) on startup by default.
- **Background worker (`apps/worker`)**: Redis-backed queue consumer with a database `QUEUED` sweep fallback, plus an in-process `LocalThreadJobQueue` fallback for single-process local runs without Redis.
- **Next.js frontend (`apps/web`)**: all 7 REKA workspaces (`/`, `/projects`, `/models`, `/quantities`, `/quality`, `/versions`, `/analytics`) built on the REKA Design System (Tailwind CSS, owned shadcn-style UI primitives, Lucide icons, TanStack Query & Table, Plotly charts, Zustand workspace selection, dark-first theme with light toggle).
- **Database migrations**: Alembic setup in `database/migrations` (`alembic upgrade head`).
- **Contracts**: versioned JSON Schema contracts in `packages/contracts/v1`.
- **Tests**: 30 unit and integration tests covering domain rules, units, ingestion idempotency, quality rules, revision comparison, and full upload → queue → worker → overview pipeline over both in-memory and SQLite stores.

---

## Core Capabilities (MVP)

1. **IFC Upload & Asynchronous Processing** — multipart IFC submission with `idempotency_key` and SHA-256 file hashing, `202 Accepted` response, status tracking (`queued` → `processing` → `processed` / `failed`).
2. **Model Explorer** — filter elements by category, level, and free-text search; inspect IFC property sets on click.
3. **Project Overview (Dashboard)** — 8 core KPIs (elements, types, levels, area, volume, completeness, quality errors, revision delta), category and level charts, materials, quality health, recent versions, and automatic polling while jobs are active.
4. **Quantity Takeoff** — quantities extracted from IFC `Qto_*` sets and normalized to canonical units (`m`, `m2`, `m3`), with `qset_name` provenance and per-kind totals.
5. **Model Quality Report** — four deterministic rules (`IDS-REQUIRED-PROPERTY` for `IsExternal`/`LoadBearing`, `MODEL-MISSING-TYPE`, `MODEL-MISSING-LEVEL`, `QTO-MISSING-QUANTITIES`) with severity/category counts, filtering, and on-demand re-run.
6. **Model Versions & Revision Compare** — immutable `ModelVersion` records matched across revisions by IFC `GlobalId` into `added`, `removed`, `changed`, and `unchanged` sets with changed field lists.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS 3, Radix UI primitives, Lucide React, TanStack Query 5 & Table 8, Plotly (`plotly.js-dist-min`), React Hook Form + Zod, Zustand |
| Backend API | Python 3.11+ (3.12 verified), FastAPI, Pydantic v2, Pydantic Settings |
| IFC Processing | IfcOpenShell 0.8+ (`ifcopenshell.util.element`, `ifcopenshell.util.unit`) |
| Persistence | SQLAlchemy 2, Alembic; PostgreSQL 16 in Docker, SQLite for zero-config local dev and tests |
| Background Jobs | Redis 7 list queue (`reka:queue:process_ifc`) + Python worker; in-process thread fallback |
| Object Storage | Local filesystem adapter (`REKA_STORAGE_DIR`) behind a storage port (MinIO service included in Compose for S3 evolution) |
| Packaging & Deploy | `pyproject.toml`, pnpm, Docker multi-stage builds, Docker Compose |

---

## Repository Structure

```text
bim-project-intelligence/
├── apps/
│   ├── api/
│   │   ├── Dockerfile
│   │   └── app/
│   │       ├── main.py                 # create_app(), exception handlers, /health, /ready, seeding
│   │       ├── api/v1/                 # APIRouter composition + endpoints (projects, models, quantities, quality)
│   │       ├── core/                   # config.py (Settings alias), dependencies.py (get_container), logging.py
│   │       └── schemas/                # Pydantic request/response contracts
│   ├── worker/
│   │   ├── Dockerfile
│   │   └── app/
│   │       ├── main.py                 # CLI entrypoint (--once, --poll-seconds) + build_container()
│   │       ├── queue.py                # WorkerQueue: drains Redis queue then sweeps DB QUEUED versions
│   │       └── jobs/                   # process_ifc.py, calculate_quantities.py job entrypoints
│   └── web/
│       ├── Dockerfile                  # Multi-stage Next.js standalone build
│       ├── app/                        # App Router routes: /, /projects, /models, /quantities, /quality, /versions, /analytics, /login
│       ├── components/                 # ui primitives, data-display, charts, feedback, layout
│       ├── features/                   # Workspace-level feature components
│       ├── lib/                        # Typed API client/hooks, Zustand store, formatters, chart colors
│       └── styles/                     # Design tokens, dark/light HSL themes, typography
├── src/
│   └── reka_core/                      # Shared Clean Architecture package (pip install -e .)
│       ├── core/settings.py            # AppSettings (env prefix REKA_)
│       ├── bootstrap.py                # AppContainer composition root shared by API and worker
│       ├── domain/                     # Entities, value objects, domain exceptions (pure Python)
│       ├── application/                # Use cases, DTOs, ports.py interfaces
│       └── infrastructure/             # persistence (orm.py, sqlalchemy_uow.py, in_memory.py, seed.py),
│                                       # ifc (ifcopenshell_parser.py), storage/local.py, queue/jobs.py
├── database/
│   ├── migrations/                     # Alembic env.py + versions/
│   └── README.md
├── packages/
│   └── contracts/                      # Versioned JSON Schemas (ifc-submission, model-version-event)
├── tests/
│   ├── unit/                           # Domain, units, ingestion, quality/compare unit tests
│   ├── integration/                    # API overview + full IFC pipeline integration tests
│   └── fixtures/                       # Programmatic IFC builder + sample_rev1.ifc / sample_rev2.ifc
├── alembic.ini
├── docker-compose.yml
├── pyproject.toml
├── ARCHITECTURE.md
└── docs/
```

---

## Quick Start (Local, Zero Docker)

Requires Python 3.11+ and Node 20+ with pnpm.

### 1. Backend API

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir apps/api --reload --port 8000
```

- Without any environment variables, the API uses SQLite (`./reka_dev.db`), creates tables on startup, seeds the demo project (2 processed revisions), and processes uploaded IFC files in background threads (`LocalThreadJobQueue`) because `REKA_REDIS_URL` is unset.
- OpenAPI UI: `http://localhost:8000/docs`. Health: `http://localhost:8000/health` and `http://localhost:8000/ready`.

To run against PostgreSQL + Redis and an external worker instead:

1. Set environment variables (see `.env.example`):
   - `REKA_DATABASE_URL=postgresql+psycopg://reka:reka@localhost:5432/reka`
   - `REKA_REDIS_URL=redis://localhost:6379/0`
   - `REKA_CREATE_TABLES_ON_STARTUP=false`
2. Apply migrations from the repo root:

   ```powershell
   .\.venv\Scripts\alembic.exe upgrade head
   ```

3. Start the worker from `apps/worker` (uses the same `.env` / env vars; `reka_core` comes from the editable install):

   ```powershell
   cd apps\worker
   ..\..\.venv\Scripts\python.exe -m app.main
   # Options: --once (drain and exit) or --poll-seconds 2
   ```

   When `REKA_REDIS_URL` is configured, the worker drains Redis list `reka:queue:process_ifc` and also sweeps database versions still marked `QUEUED` so no queued upload is stranded. Note that `apps/api/app` and `apps/worker/app` both use the Python package name `app`, so run each with its own directory on `sys.path` (`--app-dir apps/api` for the API, cwd `apps/worker` for the worker).

### 2. Frontend

From `apps/web`:

```powershell
cd apps\web
pnpm install
pnpm dev
```

Open `http://localhost:3000`. `NEXT_PUBLIC_API_URL` defaults to `http://localhost:8000` (override in `apps/web/.env.local` if needed; it is inlined at build time for production builds).

---

## Quick Start (Docker Compose)

```powershell
docker compose up --build
```

Services started:

| Service | Port(s) | Notes |
|---|---|---|
| `web` | `3000` | Next.js standalone server; `NEXT_PUBLIC_API_URL` passed as build arg (default `http://localhost:8000`) |
| `api` | `8000` | Runs `alembic upgrade head` on start, then Uvicorn against PostgreSQL; seeds demo project |
| `worker` | — | Runs `python -m app.main` consuming Redis + DB `QUEUED` jobs |
| `postgres` | `5432` | PostgreSQL 16 (`reka` / `reka`, db `reka`) |
| `redis` | `6379` | Redis 7 queue broker |
| `minio` | `9000`, `9001` | MinIO (included for object-storage evolution; API currently writes raw IFC via `LocalFileStorage` on the `reka_storage` volume) |

> `NEXT_PUBLIC_API_URL` is resolved in the **browser**, so when `web` runs in Docker for host-browser access, keep it `http://localhost:8000` (the published `api` port), not `http://api:8000`.

---

## Environment Variables

Settings use the `REKA_` prefix (`AppSettings` in `src/reka_core/core/settings.py`):

| Variable | Default | Description |
|---|---|---|
| `REKA_DATABASE_URL` | `sqlite:///./reka_dev.db` | SQLAlchemy database URL (`postgresql+psycopg://...` for PostgreSQL) |
| `REKA_REDIS_URL` | unset (`None`) | Redis URL for `RedisJobQueue`; unset enables in-process `LocalThreadJobQueue` |
| `REKA_STORAGE_DIR` | `storage` | Directory for stored raw IFC files |
| `REKA_CREATE_TABLES_ON_STARTUP` | `true` | Create SQLAlchemy tables directly on startup (set `false` when Alembic manages schema) |
| `REKA_SEED_DEMO_DATA` | `true` | Seed the demo project with two processed IFC revisions (API only; worker sets this to `false`) |
| `REKA_CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated or JSON list of allowed origins |
| `REKA_MAX_UPLOAD_SIZE_MB` | `500` | Maximum IFC upload size in megabytes |
| `NEXT_PUBLIC_API_URL` (web) | `http://localhost:8000` | Base URL used by browser-side API client |

---

## Database Migrations (Alembic)

From the repo root:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\alembic.exe revision --autogenerate -m "describe change"
```

`alembic.ini` points `script_location` to `database/migrations` and `database/migrations/env.py` reads `REKA_DATABASE_URL` (or falls back to `AppSettings.database_url`) and targets `reka_core.infrastructure.persistence.orm.Base.metadata`.

---

## Tests & Verification

### Backend

From the repo root (using `.venv`):

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Expected: **30 passed**. Coverage includes domain invariants, unit scaling, ingestion idempotency, quality rules, revision diffing, API overview endpoints, and a parametrized end-to-end pipeline test over in-memory and SQLite persistence using worker queue execution and real generated IFC4 fixtures.

### Frontend

From `apps/web`:

```powershell
pnpm run typecheck
pnpm run lint
pnpm run build
```

All three pass cleanly (`tsc --noEmit`, `next lint` with zero warnings/errors, Next.js production build).

---

## API Overview

All application routes are prefixed with `/api/v1` (full interactive spec at `/docs`):

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/projects` | List projects |
| `POST` | `/projects` | Create project (`201`) |
| `GET` | `/projects/{project_id}` | Project detail with models and versions |
| `GET` | `/projects/{project_id}/overview` | Aggregated KPIs, category/level/material stats, quality summary, recent versions |
| `GET` | `/projects/{project_id}/models` | Models with their versions |
| `POST` | `/projects/{project_id}/models` | Upload IFC (multipart, `202 Accepted`, idempotent) |
| `GET` | `/model-versions/{id}` | Model version status, progress, provenance |
| `POST` | `/model-versions/{id}/process` | Process a version synchronously (manual trigger) |
| `GET` | `/model-versions/{id}/elements` | Filtered/paginated elements with properties (`category`, `level`, `search`, `limit`, `offset`) |
| `GET` | `/model-versions/{id}/compare/{other_id}` | Revision diff (`added`, `removed`, `changed`, `unchanged`) |
| `GET` | `/model-versions/{id}/quantities` | Quantity takeoff report (`kind`, `category` filters) |
| `GET` | `/model-versions/{id}/quality-findings` | Quality findings (`severity`, `status` filters) |
| `POST` | `/model-versions/{id}/quality-checks` | Run quality rules and persist findings |

Health endpoints (outside `/api/v1`): `GET /health`, `GET /ready`.

---

## Ecosystem: RevitAI Studio + REKA

REKA complements **RevitAI Studio** as a separate product in its own repository:

| Product | Responsibility |
|---|---|
| **RevitAI Studio** | Authoring & automation inside Revit: create/edit elements, documentation, in-Revit validation, running Revit commands |
| **REKA (BIM Project Intelligence Platform)** | Ingesting IFC exports, building a canonical model database, QTO, quality auditing, revision comparison, and cross-version analytics |

Integration boundaries:

- **No shared database** and no direct internal code dependency between the two products.
- Communication through **IFC** files, **REST APIs**, **versioned contracts** (`packages/contracts/v1`), and later **BCF** issue exchange.
- Open standards: **IFC**, **IDS** (direction), **BCF** (later phase), **OpenAPI**.

---

## Design Principles

1. **IFC-first, not Revit-only** — works from open IFC exports regardless of authoring tool.
2. **Data engine before AI** — trustworthy extraction, units, and versioning before higher-level intelligence.
3. **Versioning and quality by design** — immutable `ModelVersion`s, `GlobalId`-based matching, explicit provenance (`qset_name`, `source_type`, `unit`).
4. **Traceability everywhere** — quantities and properties keep links to their model version and IFC source.
5. **Clean Architecture boundaries** — domain code has zero FastAPI/SQLAlchemy imports; HTTP routers and workers share use cases via ports.

---

## Documentation

- [docs/README.md](./docs/README.md) — Documentation index
- [ARCHITECTURE.md](./ARCHITECTURE.md) — System architecture, data model, queues, and ADRs
- [docs/architecture/BACKEND_ARCHITECTURE.md](./docs/architecture/BACKEND_ARCHITECTURE.md) — Clean Architecture layers and dependency rules
- [docs/PRODUCT_IDENTITY.md](./docs/PRODUCT_IDENTITY.md) — Brand vs repository identity and trademark status
- [docs/DESIGN_SYSTEM.md](./docs/DESIGN_SYSTEM.md) — REKA Design System tokens and UI standards
- [docs/data-model.md](./docs/data-model.md), [docs/system-architecture.md](./docs/system-architecture.md), [docs/roadmap-and-mvp.md](./docs/roadmap-and-mvp.md) — Original design baseline documents
- [packages/contracts/README.md](./packages/contracts/README.md), [database/README.md](./database/README.md)

---

## License

Licensed under the **Apache License, Version 2.0** (Apache-2.0). See [LICENSE](./LICENSE) for the full text.

Copyright © 2026 Ziad Amr.

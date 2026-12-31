# Backend Architecture

## 1. Architectural Decision

REKA's backend uses **Modular Monolith + Clean Architecture principles**.

We explicitly **do not** apply literal, traditional **MVC** to FastAPI.

### Why Not Traditional MVC?

- Traditional MVC frameworks assume a rigid `Model`–`View`–`Controller` triad.
- REKA is a **REST API + background worker** platform, not server-rendered MVC views; its "views" are JSON API contracts consumed by Next.js.
- FastAPI provides **`APIRouter`** to organize endpoints by functional area and include them in the application. In practice, **the API Router already plays the role of a Controller**.

Therefore:

- **Do not** create an extra `controller.py` for every router.
- Use `APIRouter` modules for HTTP transport concerns, and push business workflows into **Application / Use Cases** and **Domain** layers.

---

## 2. Request Execution Lifecycle

Every HTTP request flows through explicit layers with clear responsibilities:

```text
+------------------------------------------------------------------+
| API Router                                                       |
| HTTP Request / Response (status codes, headers, path/query/body) |
+-------------------------------+----------------------------------+
                                v
+------------------------------------------------------------------+
| Schema & Validation                                              |
| Pydantic request/response schemas, payload validation            |
+-------------------------------+----------------------------------+
                                v
+------------------------------------------------------------------+
| Application / Use Cases                                          |
| Business workflows and orchestration (upload model, run check)   |
+-------------------------------+----------------------------------+
                                v
+------------------------------------------------------------------+
| Domain Layer                                                     |
| Business rules, invariants, domain entities, value objects       |
+-------------------------------+----------------------------------+
                                v
+------------------------------------------------------------------+
| Infrastructure / Repositories                                    |
| SQLAlchemy repositories · IfcOpenShell adapters · File storage   |
+-------------------------------+----------------------------------+
                                v
              +-----------------+----------------+
              |                                  |
              v                                  v
+------------------------+        +-------------------------+
| PostgreSQL             |        | File Storage (S3/MinIO) |
+------------------------+        +-------------------------+
```

### Responsibility Matrix

| Component | Responsibility | What It Must NOT Do |
|---|---|---|
| **Router (`APIRouter`)** | Receive HTTP requests, map path/query/body parameters, return HTTP responses and status codes | Contain business rules, SQL queries, or IFC parsing logic |
| **Schema (Pydantic)** | Validate incoming data shape and types; serialize outgoing response shapes | Hold database session logic or business calculations |
| **Service / Use Case (Application)** | Execute the requested workflow, coordinate domain objects, repositories, and external services | Know HTTP details or build SQL strings |
| **Domain (Entities & Rules)** | Express core business rules, invariants, and canonical concepts (e.g., `ModelVersion`, `Quantity`) | Import FastAPI, SQLAlchemy, or HTTP libraries |
| **Repository** | Provide an interface for loading and persisting domain entities | Decide business policy or format API responses |
| **ORM Model (SQLAlchemy)** | Represent database tables, columns, and relationships in PostgreSQL | Act as the internal domain entity or API response model |

---

## 3. Separation of the Four Model Types

A critical rule in REKA's backend: **never mix different model types in a single `models.py` file**.

| Model Type | What It Represents | Example | Where It Lives |
|---|---|---|---|
| **1. IFC Entities** | Objects coming directly from the original IFC file via IfcOpenShell | `IfcWall`, `IfcDoor`, `IfcSlab`, `IfcPropertySet` | Read only inside `infrastructure/ifc/` adapters |
| **2. Domain Entities** | Our internal, unified representation of engineering concepts — independent of source format or database | `Element`, `ModelVersion`, `QuantityValue`, `QualityFinding` | `src/reka_core/domain/...` |
| **3. Database Models** | PostgreSQL table mappings for persistence | `ElementORM`, `ModelVersionORM` (SQLAlchemy declarative models) | `src/reka_core/infrastructure/persistence/orm.py` (mapped via `sqlalchemy_uow.py` Unit of Work) |
| **4. Pydantic Schemas** | Data shapes exchanged between API and Frontend (or contracts between systems) | `ProjectResponse`, `ModelUploadMetadata`, `QuantityItemSchema` | `apps/api/app/schemas/` (HTTP) and `packages/contracts/` (shared contracts) |

### Why This Separation Matters

- **IFC Entities** reflect IFC's complex inheritance and entity relationships (`IfcRelDefinesByProperties`, etc.) — callers of our domain should not need to understand IFC plumbing.
- **Domain Entities** enforce REKA's engineering rules and survive changes to API version or ORM technology.
- **Database Models** can evolve with indexes, constraints, and foreign keys via **Alembic** migrations without polluting domain logic.
- **Pydantic Schemas** control what the frontend sees (field names, nullability, computed summaries) without leaking internal columns.

Explicit mapper functions translate between these four boundaries (`orm_to_domain`, `domain_to_schema`, `ifc_to_domain`).

---

## 4. Backend Directory Structure

REKA uses the existing monorepo layout with three executable surfaces and one shared core:

```plaintext
apps/
│
├── api/
│   └── app/
│       ├── main.py
│       ├── api/
│       │   └── v1/
│       │       ├── router.py
│       │       └── endpoints/
│       │           ├── projects.py
│       │           ├── models.py
│       │           ├── quantities.py
│       │           └── quality.py
│       │
│       ├── core/
│       │   ├── config.py            # Settings = AppSettings alias, get_settings()
│       │   ├── dependencies.py      # get_container(request) -> request.app.state.container
│       │   └── logging.py
│       │
│       └── schemas/
│
├── worker/
│   └── app/
│       ├── main.py                 # build_container() + CLI (--once, --poll-seconds)
│       ├── jobs/
│       │   ├── process_ifc.py
│       │   └── calculate_quantities.py
│       └── queue.py                # WorkerQueue (Redis drain + DB QUEUED sweep)
│
packages/
└── contracts/
    └── v1/

src/
└── reka_core/
    ├── core/
    │   └── settings.py             # AppSettings (env prefix REKA_), get_app_settings()
    ├── bootstrap.py                # AppContainer composition root shared by API and worker
    ├── domain/
    │   ├── projects/
    │   ├── models/                 # Model, ModelVersion, QualityFinding, status/severity enums
    │   ├── elements/
    │   └── quantities/
    │
    ├── application/
    │   ├── ports.py                # Repository, UnitOfWork, storage, parser, queue interfaces
    │   ├── projects/
    │   ├── ingestion/
    │   ├── extraction/
    │   ├── quantities/
    │   ├── validation/
    │   └── analytics/
    │
    └── infrastructure/
        ├── ifc/                    # ifcopenshell_parser.py
        ├── persistence/            # orm.py, sqlalchemy_uow.py, in_memory.py, seed.py
        ├── queue/                  # jobs.py (LocalThreadJobQueue, RedisJobQueue)
        └── storage/                # local.py (LocalFileStorage)

database/
└── migrations/                     # Alembic env.py + versions/
```

### Component Responsibilities

| Component | Responsibility |
|---|---|
| `apps/api` | Receives HTTP requests, validates schemas, calls application use cases, formats HTTP responses |
| `apps/worker` | Executes heavy, long-running background jobs (IFC parsing, QTO, quality checks) |
| `src/reka_core` | Contains the core product logic: domain rules, use cases, and infrastructure adapters |
| API & Worker relationship | **Both use the same `src/reka_core`** — business logic is never duplicated between API and worker |
| `packages/contracts` | Defines shared data contracts between systems (schemas, versioned contract definitions) |
| `database/migrations` | Alembic database schema migrations |

---

## 5. Dependency Direction (Clean Architecture)

Dependencies always point **inward** toward the domain:

```text
apps/api, apps/worker  ──►  application  ──►  domain
                                    ▲
infrastructure (persistence, ifc, storage) ──┘
(implement interfaces defined by application/domain)
```

### Rules

1. **`domain/`** imports only Python standard library and pure value types. Zero imports from FastAPI, SQLAlchemy, Redis, or boto3.
2. **`application/`** imports `domain/` and defines **ports (interfaces)** for repositories, file storage, and job queues. Use cases depend on these abstractions, not concrete PostgreSQL or S3 classes.
3. **`infrastructure/`** implements those ports:
   - `persistence/` — SQLAlchemy repositories, ORM models, session management
   - `ifc/` — IfcOpenShell readers/extractors
   - `storage/` — S3/MinIO (boto3) or local filesystem adapters
4. **Composition roots wire adapters to use cases** via `AppContainer` in `src/reka_core/bootstrap.py` and `AppSettings` in `src/reka_core/core/settings.py`. They live inside `reka_core` (rather than `apps/api/app`) because both executables use the top-level Python package name `app` and cannot safely import each other. `apps/api` exposes the container through FastAPI `Depends(get_container)` (`app/core/dependencies.py`); `apps/worker/app/main.py` constructs its own `AppContainer` via `build_container()` (`seed_demo_data=False`).

This structure also allows fast unit tests: use cases can be tested with **in-memory repository implementations** without a live PostgreSQL or Redis server.

---

## 6. Asynchronous IFC Processing Flow

When handling real BIM models (often tens or hundreds of megabytes), **the API must never wait for a full model analysis inside a single HTTP request**.

### Flow Example

```text
User / RevitAI Studio uploads IFC
            │
            v
FastAPI (apps/api)
  1. Receives multipart IFC + metadata
  2. Validates file extension/schema/metadata
  3. Stores raw IFC file in File Storage (S3/MinIO)
  4. Creates ModelVersion record + Processing Job in PostgreSQL
  5. Enqueues job on queue (Redis)
            │
            |  Returns HTTP 202 Accepted immediately with model_version_id & status="queued"
            v
Worker (apps/worker) — picks up job asynchronously (WorkerQueue)
  0. Drains Redis list `reka:queue:process_ifc` (skipping versions no longer QUEUED)
     and sweeps PostgreSQL for ModelVersions still in `QUEUED` status
  1. Marks ModelVersion as "processing"
  2. Reads IFC bytes from File Storage
  3. Parses with IfcOpenShell (reka_core.infrastructure.ifc)
  4. Runs extraction & quantity use cases (reka_core.application.extraction)
  5. Normalizes and persists structured data via Unit of Work (PostgreSQL)
  6. Runs quality checks (RunQualityChecksUseCase)
  7. Marks ModelVersion as "processed" (or "failed" with error details)
            │
            v
Frontend polls / subscribes to status and renders Project Overview, Explorer, QTO, Quality
```

When `REKA_REDIS_URL` is **not** set (single-process local development and tests), `AppContainer` substitutes `LocalThreadJobQueue`, which runs `ProcessIfcJobUseCase` in a background daemon thread immediately after `202 Accepted`. A synchronous trigger is also available at `POST /api/v1/model-versions/{id}/process` for manual reprocessing.

### Key Consequences

- HTTP responses stay fast and predictable.
- Large jobs can be retried independently.
- Multiple workers can process different models in parallel.
- Progress can be tracked via `ModelVersion.status` and timestamps.

---

## 7. Domain Boundaries (Initial Slices)

| Domain Slice (`reka_core/domain`) | Core Concepts | Related Use Cases (`application`) |
|---|---|---|
| `projects` | `Project`, project lifecycle, project KPIs summary | Project creation, listing, project overview aggregation (`analytics/`) |
| `models` | `Model`, `ModelVersion`, ingestion status, provenance metadata | IFC upload intake (`ingestion/`), version comparison (`analytics/`) |
| `elements` | `Element`, `ElementType`, `Property`, spatial level/space references | IFC extraction mapping (`extraction/`) |
| `quantities` | `Quantity`, unit types, quantity provenance, aggregation rules | Quantity calculation (`extraction/`, worker QTO jobs), costing later |

Infrastructure adapters cut across domains cleanly: `infrastructure/ifc` produces domain objects; `infrastructure/persistence` stores and retrieves domain objects; `infrastructure/storage` stores raw IFC artifacts and reports.

---

## 8. Database, ORM, and Migrations

- **Database:** PostgreSQL in production/Docker; SQLite (`sqlite:///./reka_dev.db` by default) for zero-config local development and integration tests. Relational columns hold core query/filter fields; `JSON` columns hold `elements.properties`, `elements.material_names`, and `quality_findings.details`.
- **ORM:** **SQLAlchemy 2** — declarative ORM models in `src/reka_core/infrastructure/persistence/orm.py` (6 tables: `projects`, `models`, `model_versions`, `elements`, `quantities`, `quality_findings`), accessed through repositories exposed by `SqlAlchemyUnitOfWork` (`sqlalchemy_uow.py`).
- **Migrations:** **Alembic** — versioned migrations in `database/migrations/` (`alembic.ini` at repo root, `env.py` reads `REKA_DATABASE_URL` and `Base.metadata`).

### Session & Transaction Rules

- Sessions are not passed to routers directly; routers depend on `get_container` (`apps/api/app/core/dependencies.py`), and use cases open `SqlAlchemyUnitOfWork` instances through `uow_factory`.
- Workers use the same `AppContainer.uow_factory`, committing/rolling back per Unit of Work block.
- Multi-table extraction writes run inside a single Unit of Work commit per model version so partial versions never appear as `processed`. Reprocessing a version replaces its prior elements/quantities/findings atomically.

---

## 9. API & Contracts

- **API style:** REST over HTTP with **OpenAPI** documentation generated by FastAPI.
- **Versioning:** all application routes live under `/api/v1` via `apps/api/app/api/v1/router.py`.
- **Contracts:** shared, versioned data contracts live in `packages/contracts/` so external consumers (like RevitAI Studio) and the frontend share a stable contract definition.
- **Health endpoints:** `/health` (liveness) and `/ready` (readiness checking DB/queue connectivity) outside or alongside versioned routes.

---

## 10. Backend Decision Summary

| Decision | Choice |
|---|---|
| GitHub Repo | `bim-project-intelligence` |
| Product Name | **REKA** (official brand; legal trademark clearance pending) |
| Frontend | Next.js + TypeScript |
| UI Components | shadcn/ui |
| Icons | Lucide React |
| Styling | Tailwind CSS + CSS Variables |
| Design System | REKA Design System |
| Backend | Python + FastAPI |
| Architecture | **Modular Monolith + Clean Architecture** (not traditional MVC) |
| Database | PostgreSQL + **SQLAlchemy** |
| Migrations | **Alembic** |
| IFC Processing | **IfcOpenShell** |
| Background Processing | **Separate Worker** (`apps/worker`) |
| API Style | **REST + OpenAPI** |
| Contracts | **Versioned API Contracts** (`packages/contracts`) |

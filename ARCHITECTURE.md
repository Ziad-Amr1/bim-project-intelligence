<p align="center">
  <img src="./github/technical-header.svg" alt="REKA technical documentation" width="1280" height="160" />
</p>

# Architecture

This document describes the implemented system architecture of **REKA (BIM Project Intelligence Platform)**, repository `bim-project-intelligence`.

> **Brand notice:** REKA is the official product brand from the owner-supplied brand kit, not a trademark-cleared or registered trademark (formal clearance required before commercial adoption; see [docs/PRODUCT_IDENTITY.md](./docs/PRODUCT_IDENTITY.md) and [docs/BRAND_ASSETS.md](./docs/BRAND_ASSETS.md)). Repository name: `bim-project-intelligence`. Python core package: `reka_core`.

For Clean Architecture layer rules, see [docs/architecture/BACKEND_ARCHITECTURE.md](./docs/architecture/BACKEND_ARCHITECTURE.md). For delivery phases, see [docs/roadmap-and-mvp.md](./docs/roadmap-and-mvp.md).

---

## 1. Architectural Style

The backend is a **Modular Monolith + Clean Architecture** core with a separate background worker executable. It is explicitly **not** traditional server-rendered MVC:

- FastAPI `APIRouter` modules (`apps/api/app/api/v1/endpoints/`) handle HTTP transport only.
- Pydantic v2 schemas (`apps/api/app/schemas/`) define request/response contracts with `from_attributes=True`.
- Application use cases (`src/reka_core/application/`) orchestrate workflows and depend on ports (`application/ports.py`).
- Pure Python domain entities (`src/reka_core/domain/`) enforce business invariants with no FastAPI, SQLAlchemy, Redis, or IfcOpenShell imports.
- Infrastructure adapters (`src/reka_core/infrastructure/`) implement persistence, IFC parsing, file storage, and job queues.

### Shared Composition Root

Both executables (`apps/api` and `apps/worker`) build the exact same container:

- `AppSettings` in `src/reka_core/core/settings.py` (Pydantic Settings, prefix `REKA_`, reads `.env`).
- `AppContainer` in `src/reka_core/bootstrap.py` wires all use cases and selects adapters from `AppSettings` and optional overrides (`uow_factory`, `storage`, `job_queue`, `ifc_parser`).

Why in `reka_core` rather than `apps/api/app/core`? Both `apps/api` and `apps/worker` use the top-level Python package name `app`. Sharing `AppContainer` and `AppSettings` inside `reka_core` avoids cross-process `app` module collisions and prevents logic duplication. `apps/api/app/core/config.py` and `dependencies.py` re-export/adapt them for FastAPI `Depends(get_container)`; `apps/worker/app/main.py` calls `AppContainer(...)` directly.

---

## 2. System Context & Deployment View

```text
                   +-----------------------------------------+
                   |           apps/web (Next.js 15)          |
                   |  Overview · Projects · Explorer · QTO    |
                   |  Quality · Versions · Analytics          |
                   |  TanStack Query · Plotly · Zustand        |
                   +--------------------+--------------------+
                                        |
                                        | HTTP JSON (/api/v1), CORS-enabled
                                        v
+-------------+  enqueue   +-------------------------+        +----------------------+
|    Redis    |<-----------|    apps/api (FastAPI)   |------->|   SQL Database       |
| Queue list  |            |  Pydantic v2 · UoW      |  SQL   |   PostgreSQL (prod)  |
| reka:queue: |            +------------+------------+        |   SQLite (local dev)  |
| process_ifc |                         |                     +----------------------+
+------+------+                          | raw IFC write                  ^
       | dequeue                         v                                |
       v                        +------------------+                      | read/persist
+--------------------+          |  File Storage    |                      |
| apps/worker        |---------->| LocalFileStorage |                  (same UoW)
| WorkerQueue        |  read    | (port-backed,    |                      ^
| process_ifc_job    |          |  S3/MinIO path)  |                      |
| reka_core use cases|          +------------------+          +-----------+----------+
+---------+----------+                                         | SQLAlchemy UoW       |
          | shared reka_core use cases -------------------------> | sqlalchemy_uow.py    |
          |                                                        +----------------------+
```

Persistence uses `JSON` columns (portable across PostgreSQL and SQLite) for `elements.properties`, `elements.material_names`, and `quality_findings.details`.

---

## 3. IFC Processing Pipeline

1. **Intake** — `POST /api/v1/projects/{project_id}/models` receives multipart `file` plus form metadata (`source_model_identifier` required; `source_application` defaults to `"Revit"`; `model_version_label`, `discipline`, `ifc_schema`, `export_configuration`, `idempotency_key` optional). An `idempotency_key` is generated if not supplied.
2. **Idempotency & Limits** — `UploadIfcModelUseCase` checks file size (`max_upload_size_mb`) and `idempotency_key` uniqueness (unique index on `model_versions.idempotency_key`); re-submitting the same key returns the existing version instead of duplicating work. File SHA-256 hash is stored on `ModelVersion.file_hash`.
3. **Artifact Storage** — raw IFC bytes written through the `FileStorage` port (`LocalFileStorage` at `REKA_STORAGE_DIR`).
4. **Version Creation** — logical `Model` is reused per `(project_id, source_model_identifier)` (`uq_model_identifier_per_project`); a new immutable `ModelVersion` is created with `status = queued`.
5. **Dispatch**:
   - With `REKA_REDIS_URL` set: `RedisJobQueue` pushes `model_version_id` (`RPUSH`) to Redis list `reka:queue:process_ifc`.
   - Without `REKA_REDIS_URL`: `LocalThreadJobQueue` starts a daemon thread running `ProcessIfcJobUseCase` in-process.
6. **Worker Execution** (`apps/worker/app/queue.py` `WorkerQueue`):
   - Pops version IDs from Redis (`LPOP`, or `BLPOP` on initial wait) and processes only versions still in `QUEUED` status (skips already-processed or duplicate queue messages).
   - Additionally sweeps `uow.models.list_versions_by_status(QUEUED)` so jobs enqueued while Redis was unavailable still get processed.
   - `ProcessIfcJobUseCase` marks `processing` (progress tracked on `ModelVersion.progress`), parses IFC via `IfcOpenShellParser`, normalizes units and quantities, persists elements/quantities, runs `RunQualityChecksUseCase`, and marks `processed` (or `failed` with `processing_error`).
7. **Manual Sync Trigger** — `POST /api/v1/model-versions/{id}/process` runs `ProcessIfcJobUseCase` synchronously (used by UI "Process Now" and tests). For `queued` or `failed` versions it performs extraction; for an already-`processed` version parsing is skipped (no-op returning current version) and quality checks are re-run; for `processing` versions it returns `409 Conflict` to prevent concurrent runs.
8. **Consumption** — frontend TanStack Query hooks poll project overview and version status (4s interval on Overview while versions are `queued`/`processing`) and render updated analytics.

### Version State Machine

```text
queued ──► processing ──► processed
  ▲            │             │ (start_processing rejected)
  │            v             └──► POST /process returns 200 (quality refresh only)
  │          failed
  └────────────┘  (start_processing allowed from queued or failed)
```

Within an actual extraction run, `uow.elements.replace_for_version` and `uow.quantities.replace_for_version` write in a single Unit of Work transaction (`replace_for_version` deletes-and-replaces for that version), and `uow.findings.replace_for_version` replaces quality findings so partial versions never appear as `processed` and rows are never duplicated.

---

## 4. Clean Architecture Layout & Responsibilities

| Area | Location | Responsibility |
|---|---|---|
| Settings | `src/reka_core/core/settings.py` | `AppSettings` env configuration (`REKA_` prefix, JSON or CSV `cors_origins` parsing) |
| Composition root | `src/reka_core/bootstrap.py` | `AppContainer`: builds session factory, UoW factory, storage, parser, queue, and use cases |
| Domain | `src/reka_core/domain/{projects,models,elements,quantities}` | Entities (`Project`, `Model`, `ModelVersion`, `Element`, `Quantity`, `PropertyValue`, `QualityFinding`), enums (`ModelVersionStatus`, `QuantityKind`, `FindingSeverity`), exceptions |
| Application | `src/reka_core/application/{projects,ingestion,extraction,quantities,validation,analytics}` | Use cases (`CreateProject`, `UploadIfcModel`, `ProcessModelVersion`, `ProcessIfcJob`, `ListElements`, `GetQuantities`, `RunQualityChecks`, `GetProjectOverview`, `CompareModelVersions`), DTOs, `ports.py` protocols |
| Infrastructure — DB | `src/reka_core/infrastructure/persistence/` | `orm.py` (`Base` + 6 ORM tables), `sqlalchemy_uow.py` (`create_session_factory`, `SqlAlchemyUnitOfWork`), `in_memory.py` (test doubles + `InMemoryJobQueue`), `seed.py` (demo project) |
| Infrastructure — IFC | `src/reka_core/infrastructure/ifc/ifcopenshell_parser.py` | IfcOpenShell extraction: schema, spatial containment (`level_name`), types, Psets/Qto sets, materials, `IsExternal`, category mapping, unit scaling via `ifcopenshell.util.unit.calculate_unit_scale` |
| Infrastructure — Storage | `src/reka_core/infrastructure/storage/local.py` | `LocalFileStorage` implementing the file storage port |
| Infrastructure — Queue | `src/reka_core/infrastructure/queue/jobs.py` | `LocalThreadJobQueue`, `RedisJobQueue` (`QUEUE_KEY = "reka:queue:process_ifc"`) |
| API | `apps/api/app/` | `main.py` (`create_app`, exception handlers, CORS, seeding, `/health`, `/ready`), `api/v1/endpoints/*`, `schemas/*`, `core/{config,dependencies,logging}.py` |
| Worker | `apps/worker/app/` | `main.py` (`build_container`, argparse `--once` / `--poll-seconds`), `queue.py` (`WorkerQueue`), `jobs/{process_ifc,calculate_quantities}.py` |

### Dependency Rules

- `domain/` depends only on Python stdlib.
- `application/` depends on `domain/` and `application/ports.py` abstractions.
- `infrastructure/` implements `application/` ports and maps ORM ↔ domain (`orm_to_domain` style mappers in `sqlalchemy_uow.py`).
- `apps/api` and `apps/worker` never import each other; they meet only through `reka_core`.
- Four model types stay separate: IFC entities (only inside `ifcopenshell_parser.py`), domain dataclasses, SQLAlchemy ORM classes (`orm.py`), and Pydantic schemas (`apps/api/app/schemas/`).

---

## 5. Data Architecture

### Six Relational Tables (`orm.py`, migrated via `database/migrations`)

| Table | Key Columns & Constraints | Notes |
|---|---|---|
| `projects` | `id` (PK, string UUID), `name`, `code` (unique), `description`, timestamps | `code` normalized/stripped |
| `models` | `id` (PK), `project_id` FK, `name`, `source_model_identifier`, `discipline`, `created_at` | Unique `(project_id, source_model_identifier)` |
| `model_versions` | `id` (PK), `model_id` FK, `version_label`, `source_application`, `ifc_schema`, `export_configuration`, `file_name`, `file_uri`, `file_size_bytes`, `file_hash`, `idempotency_key` (unique, indexed), `status` (indexed), `progress`, `processing_error`, `uploaded_at`, `processed_at` | Immutable revision record |
| `elements` | `id` (PK), `model_version_id` FK, `global_id`, `ifc_entity_type`, `category` (indexed), `name`, `object_type`, `type_name`, `level_name`, `is_external`, `properties` (JSON), `material_names` (JSON) | Unique `(model_version_id, global_id)` |
| `quantities` | `id` (PK), `model_version_id` FK, `element_id`, `element_global_id`, `element_category`, `name`, `kind` (indexed), `value`, `unit`, `source_type`, `qset_name`, `is_estimated` | Canonical units `m`, `m2`, `m3` for length/area/volume |
| `quality_findings` | `id` (PK), `model_version_id` FK, `element_id`, `element_global_id`, `rule_id`, `severity` (indexed), `category`, `message`, `status` (default `open`), `details` (JSON), `detected_at` | Rule-level findings per version |

### Identity, Versioning, Provenance

- `global_id` is preserved per element and unique within a `model_version_id`.
- `CompareModelVersionsUseCase` compares two versions by `global_id` and reports `added`, `removed`, `changed`, `unchanged` plus `changed_fields` per modified element (properties, type, level, `IsExternal`, materials — compare tests verify level moves and `IsExternal` toggles).
- Quantities carry `unit`, `kind`, `source_type`, `qset_name`, and `is_estimated` provenance fields. Extraction currently sources `ifc_quantity` (from IFC `Qto_*` sets) scaled to canonical units (`m`, `m2`, `m3`, `count`); quantities of kind `OTHER` (unrecognized quantity names) are skipped so non-negative/non-empty-unit invariants are never violated. `quantity_kind` and `source_type` enums also define `count`/`weight` and `ifc_property`/`derived` for future extractors.

---

## 6. Quality Rules

`RunQualityChecksUseCase` evaluates quality on stored domain data (no IFC re-parse per check) and replaces the version's findings atomically (`uow.findings.replace_for_version`). It requires `status = processed` (returns `EntityNotFoundError` → HTTP 404 otherwise). Four rules run by default:

| `rule_id` | Severity | Category | Trigger |
|---|---|---|---|
| `IDS-REQUIRED-PROPERTY` | `warning` | `missing_data` | Missing required property by IFC class: `IsExternal` on `IfcWall`/`IfcDoor`/`IfcWindow`; `LoadBearing` on `IfcColumn`/`IfcBeam` |
| `MODEL-MISSING-TYPE` | `warning` | `consistency` | Element has no `type_name` |
| `MODEL-MISSING-LEVEL` | `info` | `spatial` | Element is not assigned to a building storey/level (`level_name` empty) |
| `QTO-MISSING-QUANTITIES` | `info` | `quantities` | Element has zero extracted quantity items |

Findings carry `rule_id`, `severity` (`error`, `warning`, `info`), `category`, `message`, `status` (`open`), and `details` (e.g., `missing_properties` list). Results are exposed via `GET .../quality-findings` (`severity`, `status` filters) and refreshed via `POST .../quality-checks` (also run automatically after IFC processing and aggregated into Project Overview KPIs).

---

## 7. Frontend Architecture (`apps/web`)

- **Routing & Shell**: Next.js 15 App Router. `AppShell` renders full chrome (collapsible sidebar with official `BrandLockup`, header with breadcrumbs, project/version selectors, API status badge, theme toggle) on workspace routes and a standalone full-screen layout on `/login` (Workspace Access screen).
- **State & Data**:
  - TanStack Query manages all server state and mutations, with targeted cache invalidation and polling for active processing jobs.
  - Zustand (`persist` middleware, `lib/store/workspace-store.ts`) stores `selectedProjectId` and `selectedVersionId` in `localStorage` (switching project resets version).
  - Zustand selectors read persisted state safely on client components.
- **Design System**:
  - Semantic HSL channel CSS variables in `styles/themes.css` (`.dark` `#110F1C` default + `.light` `#F3F1ED` off-white) driven by the official REKA palette (`--brand` `#8B5CF6`, Deep Purple `--primary-strong` `#6D28D9` filled buttons in both themes, dark text primary `#A78BFA` for WCAG AA contrast), token radii/shadows/durations in `styles/tokens.css`, typography variables (Inter sans, Cairo Arabic, Newsreader editorial, JetBrains Mono). Official logo/background files live in `apps/web/public/branding/` and render via `components/brand/brand-logo.tsx` (`next/image unoptimized` so original SVGs are served byte-identical).
  - Theme initialized pre-hydration via inline script in `app/layout.tsx` (`localStorage.getItem('reka-theme')`, default `dark`) and toggled via `ThemeToggle`.
  - Owned shadcn-style primitives in `components/ui/*` using `class-variance-authority` + `tailwind-merge` (`cn`); status indicators always pair icon + text (`StatusBadge`), never color alone.
  - Fixed category-to-chart-color slot mapping (`lib/utils/chart-colors.ts`) so Walls/Doors/Windows/Slabs/Columns/Beams keep consistent colors across charts.
  - Plotly loaded client-only (`next/dynamic` `ssr: false`) with theme colors read from computed CSS variables (`components/charts/themed-plot.tsx`).

---

## 8. API Surface (`/api/v1`)

Implemented endpoints:

| Method | Path | Response |
|---|---|---|
| `GET` | `/projects` | `list[ProjectResponse]` |
| `POST` | `/projects` | `ProjectResponse` (`201`) |
| `GET` | `/projects/{project_id}` | `ProjectDetailResponse` (`project`, `models`, `versions`) |
| `GET` | `/projects/{project_id}/overview` | `ProjectOverviewResponse` (`?model_version_id=` optional) |
| `GET` | `/projects/{project_id}/models` | `list[ModelWithVersionsResponse]` |
| `POST` | `/projects/{project_id}/models` | `UploadIfcResponse` (`202`, includes `model_version_id`, `status`, `model_version`) |
| `GET` | `/model-versions/{model_version_id}` | `ModelVersionResponse` |
| `POST` | `/model-versions/{model_version_id}/process` | `ModelVersionResponse` (synchronous run from `queued`/`failed`; `processed` refreshes quality checks; `processing` → `409`) |
| `GET` | `/model-versions/{model_version_id}/elements` | `ElementListResponse` (`category`, `level`, `search`, `limit<=1000`, `offset`) |
| `GET` | `/model-versions/{model_version_id}/compare/{other_version_id}` | `VersionComparisonResponse` |
| `GET` | `/model-versions/{model_version_id}/quantities` | `QuantityReportResponse` (`kind`, `category` filters, `totals_by_kind`) |
| `GET` | `/model-versions/{model_version_id}/quality-findings` | `QualityReportResponse` (`severity`, `status` filters, `by_severity`) |
| `POST` | `/model-versions/{model_version_id}/quality-checks` | `QualityReportResponse` |

Domain exceptions are mapped centrally in `main.py`: `EntityNotFoundError` → `404`, `DomainValidationError` → `422`, `InvalidStateTransitionError` → `409`, `DomainError` → `400`.

`ProjectOverviewResponse.selected_version` and `recent_versions` serialize `ModelVersionSummary` (`id`, `model_id`, `version_label`, `source_application`, `ifc_schema`, `status`, `progress`, `file_name`, `uploaded_at`, `processed_at`).

Shared machine-readable contracts live in `packages/contracts/v1/` (`ifc-submission.schema.json`, `model-version-event.schema.json`), alongside FastAPI's generated OpenAPI at `/docs` and `/openapi.json`.

---

## 9. Reliability, Transactions, and Dev Modes

- **Unit of Work**: all multi-table extraction writes commit atomically per model version via `SqlAlchemyUnitOfWork` (session-per-operation via context manager; rollback on exception).
- **Queue at-least-once safety**: worker ignores Redis messages whose version is no longer `QUEUED` and sweeps DB `QUEUED` rows each poll cycle, so Redis message loss does not strand uploads.
- **Zero-dependency local mode**: unset `REKA_REDIS_URL` + default SQLite means the entire platform runs on one API process + Next dev server without external services; tests use `InMemoryUnitOfWork` / SQLite UoW with `InMemoryJobQueue` or `WorkerQueue`.
- **Health**: `/health` returns service liveness metadata; `/ready` queries `list_projects` and returns `200 {"status":"ready"}` or `503`.

---

## 10. Testing Strategy (Implemented)

- **Unit tests** (`tests/unit/`): domain invariants and state transitions, canonical unit scaling, ingestion idempotency and size limits, quality rules, revision comparison logic.
- **Integration tests** (`tests/integration/`):
  - `test_api_overview.py` — FastAPI `TestClient` project list/create/detail/overview endpoints against seeded data.
  - `test_ifc_pipeline.py` — parametrized over `in_memory` and `sqlite` UoWs: uploads `tests/fixtures/sample_rev1.ifc`, runs worker queue, verifies overview/elements/quantities/quality, uploads `sample_rev2.ifc` (verifying idempotency behavior on repeated keys), runs worker again, and asserts revision diff `removed_count == 1`, `added_count == 2`, `changed_count >= 2`.
- **Fixtures** (`tests/fixtures/ifc_builder.py`): programmatic IFC4 generation with `ifcopenshell` (millimetre length unit to verify scaling to metres, storeys `Level 1`/`Level 2`, Psets/Qtos, `Concrete C30/37` material associations, known defects on wall 5 and slab 2). No external IFC binary dependencies required.

Run: `.\.venv\Scripts\python.exe -m pytest -q` → **30 passed**.

---

## 11. Architectural Decision Records

| ID | Decision | Rationale | Consequences |
|---|---|---|---|
| ADR-001 | Separate repository from RevitAI Studio | Independent release cycles and ownership | Integrate via IFC, REST, versioned contracts |
| ADR-002 | IFC as primary exchange format via IfcOpenShell | Vendor-neutral, open standard | Handle exporter-specific Pset/Qto variations |
| ADR-003 | Modular monolith + worker, Clean Architecture (not MVC, not microservices) | Transactional integrity, simple local run, testable pure domain | Module discipline and ports required |
| ADR-004 | Shared `reka_core` package for domain, use cases, adapters, `AppContainer`, and `AppSettings` | API and worker share identical business logic; avoids `app` package name collision between `apps/api` and `apps/worker` | `reka_core` must never import from `apps.*` |
| ADR-005 | PostgreSQL for multi-process deployment, SQLite for zero-config dev/tests; JSON columns for Psets | Portable schema, simple developer onboarding | JSON queries not indexed like relational columns |
| ADR-006 | Raw IFC in storage port (`LocalFileStorage` now, MinIO/S3 adapter path) | Keep binary payloads out of relational tables | Multi-container deployments share `reka_storage` volume until S3 adapter lands |
| ADR-007 | Immutable `ModelVersion` + `GlobalId` diffing | Auditable history and fast stored-data comparison | Per-version storage growth (expected) |
| ADR-008 | Redis list queue with DB `QUEUED` sweep and `LocalThreadJobQueue` dev fallback | Resilient job execution plus frictionless local dev | Workers must tolerate duplicate delivery |
| ADR-009 | REKA official product brand distinct from `bim-project-intelligence` repo name | Consistent product branding from owner-supplied brand kit while keeping descriptive repo/package names | Legal trademark clearance still needed before commercial adoption |
| ADR-010 | Data engine before AI, IDS/BCF later phases | Analytics and quality findings must be deterministic first | IfcTester IDS and BCF export deferred to roadmap phases |

---

## Related Documents

- [README.md](./README.md) — Overview, quick start, Docker Compose, env vars
- [docs/README.md](./docs/README.md) — Full documentation index
- [docs/architecture/BACKEND_ARCHITECTURE.md](./docs/architecture/BACKEND_ARCHITECTURE.md) — Detailed Clean Architecture rules
- [docs/DESIGN_SYSTEM.md](./docs/DESIGN_SYSTEM.md) — REKA Design System specification
- [docs/PRODUCT_IDENTITY.md](./docs/PRODUCT_IDENTITY.md) — Brand governance and legal trademark status
- [docs/data-model.md](./docs/data-model.md), [docs/roadmap-and-mvp.md](./docs/roadmap-and-mvp.md) — Baseline design documents

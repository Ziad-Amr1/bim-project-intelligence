# Architecture

This document describes the system architecture of **BIM Project Intelligence**, its integration with **RevitAI Studio**, the core data pipeline, and the key architectural decisions behind the design.

For the canonical entity schema, see [docs/data-model.md](./docs/data-model.md). For delivery phases, see [docs/roadmap-and-mvp.md](./docs/roadmap-and-mvp.md).

---

## 1. Architectural Goals

- Turn BIM model files into structured, queryable, versioned project data.
- Keep BIM Project Intelligence **independent** from RevitAI Studio and decoupled via versioned contracts.
- Make **model versioning**, **data quality**, and **provenance** first-class architectural concerns.
- Support open BIM workflows through **IFC**, **IDS**, **BCF**, and **OpenAPI**.
- Stay simple to build and operate initially (**modular monolith + worker**) while leaving clean boundaries for future scaling.

---

## 2. System Context

BIM Project Intelligence sits alongside authoring tools. It consumes IFC exports and returns analytics, quality findings, and exchangeable issues.

```text
+------------------+         +----------------------+
|   Revit / BIM    |         |     RevitAI Studio   |
| Authoring Tools  |         | (Authoring & Aut.)   |
+--------+---------+         +----------+-----------+
         |                              |
         | IFC export                   | IFC export / automation trigger
         v                              v
         +---------------+  +-----------+
                         |  |
                         v  v
        +------------------------------------------------+
        |            BIM Project Intelligence            |
        |                                                |
        |  REST API (OpenAPI)  <-->  PostgreSQL          |
        |  Next.js Web UI      <-->  S3 / MinIO (IFC)     |
        |  Workers (Redis)     <-->  IfcOpenShell/IDS     |
        +-----------------------+------------------------+
                                |
                                | BCF / REST (issues & findings, later phase)
                                v
                     +----------------------+
                     |  RevitAI Studio /    |
                     |  External BIM Tools  |
                     +----------------------+
```

### Boundaries

- RevitAI Studio is never accessed through its internal database.
- BIM Project Intelligence does not modify Revit models directly.
- Both systems evolve independently and integrate through documented contracts.

---

## 3. High-Level Architecture

```text
                              +---------------------------+
                              |   apps/web (Next.js)      |
                              | Explorer · Dashboard · QTO|
                              +-------------+-------------+
                                            |
                                            | HTTPS (JSON / OpenAPI)
                                            v
+--------------------+          +-----------+-------------+          +-------------------+
|  S3 / MinIO        |<-------->|  apps/api (FastAPI)     |<-------->|  PostgreSQL       |
|  Raw IFC · Reports |  read    |  Projects · Models · QTO|  SQL     |  Canonical Model  |
+---------+----------+          |  Quality · Comparison   |          |  JSONB Psets      |
          ^                     +-----------+-------------+          +---------+---------+
          | raw IFC write                     |                                ^
          |                                   | enqueue job                    | persist
          |                                   v                                |
          |                     +-------------+-------------+                  |
          +---------------------+  apps/worker (Worker)     +------------------+
                                |  IfcOpenShell · IfcTester |
                                |  Pandas · Normalizers     |
                                +-------------+-------------+
                                              ^
                                              | dequeue
                                    +---------+---------+
                                    |       Redis       |
                                    |  Queue / Broker   |
                                    +-------------------+
```

---

## 4. Processing Pipeline

### Pipeline Stages

1. **Intake** — accept multipart IFC upload or API submission (`POST /api/v1/projects/{project_id}/models`).
2. **Registration & Idempotency** — validate metadata, compute checksum, check `idempotency_key` and file hash to prevent duplicate runs.
3. **Artifact Storage** — write the immutable IFC file to S3/MinIO.
4. **Version Creation** — create a `ModelVersion` row with status `queued`.
5. **Queue Dispatch** — push a processing job referencing `model_version_id` to Redis.
6. **Worker Extraction** — open the IFC with IfcOpenShell, detect schema, extract spatial hierarchy, elements, types, property sets, quantities, materials, classifications, and relationships.
7. **Validation** — run schema/data checks and rule/IDS checks (IfcTester direction).
8. **Normalization** — normalize units, quantities, property types, and category mappings.
9. **Persistence** — write canonical entities and findings in a transaction; mark `model_version` as `processed` (or `failed` with structured error details).
10. **Consumption** — serve dashboard, explorer, QTO, quality, and comparison endpoints from PostgreSQL.

### Model Version State Machine

```text
queued ──► processing ──► processed
                │
                └──► failed ──► (requeue creates new run / transitions back to processing)
```

---

## 5. Domain Modules & Dependency Rules

Business logic lives in `src/` and is independent of HTTP routes or queue drivers.

| Module | Responsibility | Key Dependencies |
|---|---|---|
| `src/ingestion` | Upload handling, metadata validation, job orchestration, idempotency | `packages/contracts`, `src/ifc` (schema check) |
| `src/ifc` | IfcOpenShell wrappers, schema detection, entity/property/pset/qset readers | `ifcopenshell` |
| `src/normalization` | Unit conversion, canonical category mapping, typed value coercion | none (pure functions) |
| `src/elements` | Canonical element/type/level/space domain logic | `src/normalization` |
| `src/relationships` | Containment, connectivity, aggregation, material associations | `src/elements` |
| `src/quantities` | QTO extraction, derived quantities, provenance tagging | `src/ifc`, `src/normalization` |
| `src/validation` | Rule checks, missing data detection, IDS validation orchestration | `ifctester` (direction) |
| `src/analytics` | Dashboard aggregations, KPIs, revision diff algorithms | domain read models |
| `src/costing` | Cost mapping, price lists, BOQ and variance (Phase 05) | `src/quantities` |

### Dependency Rules

- `apps/api` and `apps/worker` are thin composition layers; they call `src/` modules.
- `src/` domain modules never import from `apps/`.
- Infrastructure concerns (database sessions, object storage, queue clients) are injected or wrapped behind interfaces.
- Cross-version comparisons operate on stored canonical data, not on re-parsing old IFC files on every request.

---

## 6. Data Architecture

### Hybrid Storage Model

- **PostgreSQL relational tables:** `projects`, `models`, `model_versions`, `elements`, `element_types`, `levels`, `spaces`, `properties`, `quantities`, `materials`, `classifications`, `relationships`, `quality_findings`.
- **PostgreSQL JSONB columns:** variable/unexpected IFC attributes and property payloads that do not warrant rigid relational columns.
- **S3 / MinIO object storage:** original IFC files, exported QTO/quality reports, future model visualization caches.

### Identity, Versioning, and Provenance

- Every element stores its IFC **`GlobalId`** (`elements.global_id`), unique within a `model_version_id`.
- Revision comparison matches elements by `GlobalId` across two model versions and classifies them as `added`, `removed`, `changed`, or `unchanged`.
- Every quantity and property carries:
  - `model_version_id`
  - `unit`
  - source provenance (`source_path`, `qset_name`, or `source_type`)
  - extraction/derivation method

Full schema details: [docs/data-model.md](./docs/data-model.md).

---

## 7. Integration Contracts

### REST Submission Contract (v1)

`POST /api/v1/projects/{project_id}/models`

Multipart form or multipart + JSON metadata:

| Field | Type | Required | Description |
|---|---|---|---|
| `file` | binary (.ifc) | Yes | IFC model file |
| `source_application` | string | Yes | e.g., `Revit 2026`, `ArchiCAD` |
| `source_model_identifier` | string | Yes | Stable identifier of the logical model |
| `model_version_label` | string | No | Human-readable version label |
| `ifc_schema` | string | No | Declared schema; verified during processing |
| `export_configuration` | string | No | Export preset / view configuration |
| `idempotency_key` | string | Yes | Prevents duplicate processing on retries |

**202 Accepted response:**

```json
{
  "model_version_id": "uuid",
  "status": "queued",
  "message": "IFC accepted for processing"
}
```

### Core API Surface (MVP Target)

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/projects/{project_id}/models` | Submit IFC for ingestion |
| `GET` | `/api/v1/model-versions/{id}` | Model version metadata & processing status |
| `GET` | `/api/v1/model-versions/{id}/elements` | Paginated/filterable element explorer |
| `GET` | `/api/v1/model-versions/{id}/dashboard` | Aggregated dashboard KPIs |
| `GET` | `/api/v1/model-versions/{id}/qto` | Quantity takeoff results |
| `GET` | `/api/v1/model-versions/{id}/quality-findings` | Quality findings list & report |
| `GET` | `/api/v1/model-versions/{id}/compare/{other_id}` | Revision comparison |

### Contract Governance

- OpenAPI specs and shared schemas live in `packages/contracts/`.
- API paths carry major version prefixes (`/api/v1`).
- Breaking changes require a new major version and compatibility notes.
- Future finding exchange with RevitAI Studio uses **BCF** or documented REST endpoints.

---

## 8. Open Standards Strategy

| Standard | Use | Implementation Direction |
|---|---|---|
| **IFC** | Canonical exchange format between tools | `IfcOpenShell` for parsing and extraction |
| **IDS** | Information delivery requirements & compliance | `IfcTester` for IDS execution and report generation (JSON/HTML/BCF) |
| **BCF** | Issue/finding exchange with authoring tools | Export findings with view/element references |
| **OpenAPI** | Service & integration contract definition | FastAPI OpenAPI + `packages/contracts` |

### IFC Version Compatibility Policy

- IFC 4.3.2.0 (ISO 16739-1:2024) is the latest buildingSMART release, but the platform must **not** force IFC 4.3 in its first release.
- Revit exporters commonly produce IFC2x3 or IFC4 depending on configuration and version.
- Support is verified empirically against real Revit exports using IfcOpenShell, especially where geometry-dependent quantities are involved.
- Prefer explicit IFC `Qto_*` quantity sets and psets where present; mark derived geometry calculations with their method and estimation flag.

---

## 9. Background Jobs, Reliability & Scale

- **Queue:** Redis-backed worker queue for ingestion, heavy QTO, and report generation.
- **Idempotency:** re-running a failed job for a `model_version_id` must not create duplicate `elements` (either delete-and-replace staging data for that version in one transaction or upsert by natural keys).
- **Isolation:** large IFC parsing runs out-of-process from the API so web requests stay responsive.
- **Resource limits:** configurable upload size caps, parsing timeouts, and memory guardrails.
- **Evolution path:** because domain logic lives in `src/` behind clean boundaries, heavy subsystems (e.g., geometry processing, IDS validation) can later be extracted into dedicated services only if measured load justifies it.

---

## 10. Security & Operations

- Store secrets in environment variables or a secret manager; never commit `.env` files (`.gitignore` enforced).
- Validate uploaded files (extension, MIME/signature check, size limits, STEP header check).
- Keep raw IFC files immutable in object storage with versioned object keys.
- Use database transactions for version persistence.
- Emit structured logs correlated by `model_version_id` and job ID.
- Provide health/readiness endpoints (`/health`, `/ready`) checking DB and queue connectivity.

---

## 11. Testing & Verification Strategy

1. **Unit tests** (`tests/unit`) — unit conversions, property extraction, quantity math, diff algorithms.
2. **Integration tests** (`tests/integration`) — API upload -> queue -> worker -> database -> query endpoints.
3. **IFC fixtures** (`tests/fixtures`) — small controlled IFC files and real Revit-exported samples (kept small and license-clean).
4. **Reference validation** — compare platform quantities, counts, and spatial containment against known Revit schedules to verify units and correctness.
5. **Revision fixtures** — pairs of model versions with known added/removed/modified elements to verify comparison accuracy.

---

## 12. Architectural Decision Records (Summary)

| ID | Decision | Rationale | Consequences |
|---|---|---|---|
| ADR-001 | Separate repository from RevitAI Studio | Clear ownership, independent release cycles, clean portfolio boundary | Requires documented API/versioned contracts |
| ADR-002 | IFC as primary exchange format | Vendor-neutral, open standard, works across BIM tools | Must handle exporter-specific IFC quirks |
| ADR-003 | Modular monolith + worker, not microservices | Faster delivery, simpler debugging and transactions, async processing where needed | Requires module discipline in `src/` |
| ADR-004 | Canonical model in PostgreSQL + JSONB | Queryable relationships with flexible property storage | Schema design and migrations needed |
| ADR-005 | Raw IFC in object storage, not DB blobs | Decouples large binary storage from relational queries | Needs storage lifecycle management |
| ADR-006 | `GlobalId` + immutable `ModelVersion`s | Enables reliable revision comparison and auditability | Increases storage per version (acceptable) |
| ADR-007 | Model quality & versioning built into core | Prevents rework and makes analytics trustworthy | Must design provenance fields early |
| ADR-008 | Data engine before AI features | Avoids AI recommendations on unreliable data | AI deferred until data accuracy is proven |
| ADR-009 | Open standards (IDS, BCF, OpenAPI) | Avoids reinventing validation and issue formats | Align checks and contracts to standard specs |

---

## Related Documents

- [README.md](./README.md) — Project overview and quick start context
- [docs/product-vision-and-requirements.md](./docs/product-vision-and-requirements.md)
- [docs/system-architecture.md](./docs/system-architecture.md)
- [docs/data-model.md](./docs/data-model.md)
- [docs/roadmap-and-mvp.md](./docs/roadmap-and-mvp.md)

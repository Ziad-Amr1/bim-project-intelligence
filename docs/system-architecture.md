# System Architecture

## 1. Architectural Goal

Design BIM Project Intelligence as an independent, integration-ready platform that ingests BIM models, transforms them into a canonical data model, and serves analytics, quality, and quantity workflows through a web application and APIs.

The architecture must prioritize:

- correctness and traceability of extracted data
- clear module boundaries
- asynchronous processing for large files
- open-standard interoperability
- incremental evolution from MVP to advanced project intelligence

## 2. Recommended Architecture Style

### Recommendation: Modular Monolith + Processing Worker

Start with a **modular monolith** for the backend and a **separate worker** for heavy IFC processing.

**Why this is recommended:**

- simpler to build, test, and deploy than microservices
- keeps domain boundaries clear
- supports asynchronous processing of large IFC files
- avoids premature distributed-system complexity
- can evolve into services later if scale demands it

### High-Level Components

```text
                    +----------------------+
                    |   Next.js Web App    |
                    |  (Dashboard / UI)    |
                    +----------+-----------+
                               |
                               | HTTPS / REST
                               v
+-------------------+   +------+-------------------+   +----------------------+
| Object Storage    |   |  FastAPI Application     |   |  PostgreSQL          |
| (S3 / MinIO)      |<->|  API + Domain Modules    |<->|  Canonical BIM Data  |
| IFC files/reports |   |  Auth, Projects, Query   |   |  Versions, Findings  |
+---------+---------+   +------+-------------------+   +----------+-----------+
          ^                    |                                  ^
          |                    | job enqueue                      |
          |                    v                                  |
          |             +------+-----------+                      |
          +-------------+  Redis + Worker  +----------------------+
                        |  IFC ingestion   |
                        |  extraction/QTO  |
                        +------------------+
```

## 3. Core System Flow

### 3.1 Upload / Submission Flow

```text
Revit / BIM Authoring Tool
        |
        v
   IFC Export
        |
        v
RevitAI Studio (optional source) ----+
                                     |
                                     v
                          BIM Intelligence API
                                     |
                                     v
                          Store IFC in Object Storage
                                     |
                                     v
                          Create ModelVersion (queued)
                                     |
                                     v
                          Enqueue processing job
                                     |
                                     v
                          Worker: parse/validate/normalize
                                     |
                                     v
                          PostgreSQL canonical data + findings
                                     |
                                     v
                          Dashboard / Reports / API responses
```

### 3.2 Processing Pipeline

1. **Receive file** (upload or API).
2. **Register metadata** (project, source app, schema, version, idempotency key).
3. **Store raw IFC** in object storage.
4. **Create ModelVersion** with status `queued`.
5. **Worker parses IFC** using IfcOpenShell.
6. **Validate** structure and required information.
7. **Extract** elements, properties, quantities, materials, relationships, spatial hierarchy.
8. **Normalize** units, types, naming, and references.
9. **Persist** canonical entities and quality findings.
10. **Mark version processed** and expose results.

## 4. Technology Stack

| Layer | Technology | Role |
|---|---|---|
| Frontend | Next.js + React + TypeScript | Web application, dashboards, model explorer |
| Backend | Python + FastAPI | REST APIs, orchestration, business logic |
| IFC Processing | IfcOpenShell | IFC parsing, extraction, geometry/data access |
| Validation | IfcTester / IDS (direction) | Information requirements validation and reporting |
| Database | PostgreSQL | Canonical BIM data, relationships, versioning |
| Data Processing | Pandas | Aggregations, analytics, reporting transforms |
| Visualization | Plotly | Charts and dashboard visuals |
| Background Jobs | Redis + Worker (RQ/Celery/Arq) | Async ingestion and heavy processing |
| Storage | S3-compatible (S3 / MinIO) | IFC files, exports, generated reports |
| Deployment | Docker / Docker Compose | Local dev and deployable runtime packaging |

### Technology Notes

- **PostgreSQL** is preferred for relational integrity plus JSONB flexibility.
- **Python** is a strong fit because IfcOpenShell and BIM data tooling are Python-friendly.
- **Next.js** provides a productive UI layer for dashboards and data exploration.
- A worker is mandatory for safe handling of real-world IFC file sizes.

## 5. Domain Modules

Recommended internal modules (within the monolith):

| Module | Responsibility |
|---|---|
| `ingestion` | Upload/API intake, metadata registration, job creation |
| `ifc` | IFC reading, schema detection, low-level extraction adapters |
| `normalization` | Units, data types, naming, reference cleanup |
| `elements` | Element/type classification and persistence |
| `relationships` | Spatial/element relationships and graph/link handling |
| `quantities` | QTO extraction and computed quantities |
| `validation` | Rules, IDS checks, quality findings generation |
| `costing` | Cost mapping and estimation (later phases) |
| `analytics` | Aggregations, dashboards, revision comparison queries |
| `projects` | Project/model/version management |
| `reporting` | Exportable reports (CSV/JSON/PDF direction) |

## 6. Integration Architecture

### 6.1 Integration Principles

- No shared database between RevitAI Studio and BIM Project Intelligence.
- No direct internal code dependency.
- All integration goes through documented contracts.
- Contracts must be versioned.
- Every submission must be idempotent.

### 6.2 External Interfaces

#### Inbound (to BIM Project Intelligence)

- `POST /api/v1/projects/{project_id}/models` — submit IFC + metadata
- `GET /api/v1/model-versions/{id}` — processing status/results summary
- `GET /api/v1/projects/{project_id}/dashboard` — aggregated metrics
- `GET /api/v1/model-versions/{id}/elements` — explore extracted elements
- `GET /api/v1/model-versions/{id}/qto` — quantity results
- `GET /api/v1/model-versions/{id}/quality-findings` — quality results
- `GET /api/v1/model-versions/{id}/compare/{other_id}` — revision comparison

#### Outbound / Exchange (future)

- BCF-compatible issue/finding exchange to RevitAI Studio or other BIM tools
- Webhooks/events for "model processed" notifications

### 6.3 Submission Metadata Contract (Initial)

```json
{
  "project_id": "uuid",
  "source_application": "Revit 2026",
  "source_model_identifier": "project-abc-main",
  "model_version_label": "2026-04-01T10:30:00Z",
  "ifc_schema": "IFC4",
  "export_configuration": "coordination-view",
  "idempotency_key": "sha256-or-uuid",
  "file_name": "model.ifc"
}
```

### 6.4 Submission Response (Initial)

```json
{
  "model_version_id": "uuid",
  "status": "queued",
  "message": "IFC accepted for processing"
}
```

## 7. Repository Structure

Recommended new repository: `bim-project-intelligence/`

```text
bim-project-intelligence/
│
├── apps/
│   ├── web/                  # Next.js frontend
│   ├── api/                  # FastAPI app entrypoint
│   └── worker/               # Background processing worker
│
├── packages/
│   └── contracts/            # OpenAPI specs, schemas, shared DTO contracts
│
├── src/
│   ├── ingestion/
│   ├── ifc/
│   ├── normalization/
│   ├── elements/
│   ├── relationships/
│   ├── quantities/
│   ├── validation/
│   ├── costing/
│   └── analytics/
│
├── database/
│   ├── models/
│   └── migrations/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/             # IFC fixtures and expected outputs
│
├── docs/
│   ├── architecture/
│   ├── api/
│   └── data-dictionary/
│
├── docker-compose.yml
└── README.md
```

### Structure Notes

- `apps/` holds runnable applications.
- `src/` holds domain logic modules.
- `packages/contracts/` prevents API drift between systems.
- `tests/fixtures/` is critical for IFC regression and acceptance testing.

## 8. Deployment & Runtime (Initial)

### Local / MVP Runtime

- `web` container (Next.js)
- `api` container (FastAPI)
- `worker` container
- `postgres` container
- `redis` container
- `minio` container (S3-compatible local storage)

### Operational Requirements

- Health checks for API, worker, DB, and queue.
- Structured logging with model version correlation IDs.
- Job retries with safe/idempotent processing.
- File size limits and upload validation.
- Separate configuration for dev/staging/prod.

## 9. Security & Reliability Baseline

- Validate file type and size before processing.
- Store secrets in environment/secret manager, never in code.
- Use least-privilege access for storage and database.
- Keep raw IFC files immutable; reprocess into new derived records.
- Make ingestion idempotent using `idempotency_key`.
- Record processing errors per model version.
- Avoid exposing internal stack traces to clients.

## 10. Observability & Traceability

Every processed value should be traceable by:

- project
- model version
- source file
- element `GlobalId` (when applicable)
- source property/quantity set
- unit
- extraction timestamp / processing run

Minimum observability:

- API request logs
- worker job logs
- processing duration metrics
- failure counts by stage
- model version status history

## 11. Key Architectural Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| IFC variability across exporters | Inconsistent extraction | Test multiple IFC fixtures; preserve raw source references |
| Geometry support differences | Missing/incorrect quantities | Validate Revit-exported IFCs against IfcOpenShell; start with reliable quantity/property sources |
| Large file processing timeouts | Failed uploads | Async worker + queue + chunked/progressive processing |
| Schema drift between products | Broken integration | Versioned OpenAPI/contracts and compatibility tests |
| Untrusted quantity outputs | Low user confidence | Provenance, unit normalization, and reference comparisons |
| Premature complexity | Slow delivery | Modular monolith first; microservices only when justified |

## 12. Architecture Decision Summary

- Separate product, separate repository.
- IFC-first, open-standard integration.
- Modular monolith + worker, not microservices-first.
- Canonical PostgreSQL data model with JSONB for flexible properties.
- Object storage for raw files and generated artifacts.
- Versioning, provenance, and quality checks are core design constraints.
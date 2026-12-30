# BIM Project Intelligence

![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)
![Status](https://img.shields.io/badge/Status-Architecture%20%26%20MVP%20Planning-orange)
![IFC](https://img.shields.io/badge/Standard-IFC%20%7C%20IDS%20%7C%20BCF-1f6feb)
![Stack](https://img.shields.io/badge/Stack-FastAPI%20%7C%20Next.js%20%7C%20PostgreSQL-2ea44f)

**BIM Project Intelligence** is a BIM data and analytics platform that transforms IFC models into structured, queryable, versioned project data for dashboards, quantity takeoff, model quality auditing, cost insight, and project intelligence.

It is designed as an independent product that complements **RevitAI Studio**: RevitAI Studio authors and automates inside Revit; BIM Project Intelligence ingests, validates, analyzes, and manages BIM data across versions.

> **Current status:** Planning and architecture baseline. This repository currently contains the product vision, system architecture, canonical data model, roadmap, and directory scaffold. Application code is implemented incrementally following the [Roadmap](./docs/roadmap-and-mvp.md).

---

## Why This Project?

BIM models contain rich engineering data, but teams still struggle to:

- extract and normalize that data consistently across model versions
- audit missing or inconsistent properties at scale
- produce trustworthy, traceable quantity takeoff
- compare revisions beyond simple element counts
- share model intelligence across tools without vendor lock-in

BIM Project Intelligence is a **complete BIM Data Pipeline**, not a dashboard that merely counts walls and doors:

```text
IFC / BIM Models
      │
      ▼
Ingestion & Processing  ──►  Extraction · Parsing · Validation · Normalization
      │
      ▼
BIM Data Engine         ──►  Elements · Properties · Quantities · Relationships · Revisions
      │
      ├──► Analytics        (Dashboards & KPIs)
      ├──► Quality          (Model Auditing & IDS Validation)
      ├──► Quantities & Cost(QTO & Estimation)
      └──► Project Control  (Progress & 4D — later phase)
```

---

## Ecosystem: RevitAI Studio + BIM Project Intelligence

The two products have separate responsibilities and independent repositories, connected through an Integration Layer using open standards and documented APIs.

| Product | Responsibility | Scope |
|---|---|---|
| **RevitAI Studio** | Authoring & Automation | Create/edit elements, furniture layout, stairs & documentation, in-Revit validation, executing Revit commands, assisting design decisions |
| **BIM Project Intelligence** | Data & Analytics | IFC extraction, model database, QTO, cost analysis, model quality analytics, revision comparison, construction progress analytics |

### Integration Rules

- **No shared database** between the two products.
- **No direct internal code dependency.**
- Communication via **IFC**, **REST APIs**, **versioned data contracts**, and **BCF**.
- Open standards only: **IFC** (model exchange), **IDS** (information requirements), **BCF** (issues/findings), **OpenAPI** (API contracts).

### End-to-End Workflow

```text
Engineer in Revit
      │
      ▼
RevitAI Studio  ──►  Audit & fix issues  ──►  Export IFC
                                                  │
                                                  ▼
                                  BIM Intelligence API (POST /models)
                                                  │
                                                  ▼
                                       Ingestion Worker (IfcOpenShell)
                                                  │
                                                  ▼
                                      PostgreSQL (Canonical BIM Data)
                                                  │
                                                  ▼
                           Dashboard · QTO · Quality Findings · Diff
                                                  │
                                                  ▼
                            Findings returned via BCF / API to RevitAI
```

---

## MVP Scope

The MVP deliberately limits scope to **five core capabilities** so the data engine is proven before building advanced features:

1. **IFC Upload & Processing** — upload IFC, detect schema, track processing status.
2. **Model Explorer** — browse elements by Category, Level, Type, and Properties.
3. **BIM Dashboard** — element statistics, areas, materials, and missing property metrics.
4. **Quantity Takeoff** — core quantities with units and source provenance.
5. **Model Quality Report** — information requirement checks and issue reporting.

### MVP Success Criterion

> Upload a real IFC file exported from Revit, process and store it, display results in the UI, then upload a new version and detect the differences between versions.

---

## Delivery Roadmap

| Phase | Focus | Goal |
|---|---|---|
| **01** | IFC Intelligence Engine | Upload, schema detection, extraction, normalization, validation |
| **02** | BIM Data Dashboard | Project overview, filters, materials, completeness, interactive tables |
| **03** | Quantity Takeoff Engine | Wall/slab/concrete QTO, openings counts, exportable reports |
| **04** | BIM Quality & Compliance | Missing data, consistency, classification, IDS validation, quality reports |
| **05** | Cost & Project Intelligence | BOQ, dated unit cost DB, budget analysis, cost changes across versions |
| **06** | 4D & Sustainability | Activity mapping, planned vs actual, embodied carbon, sustainability reports |

---

## Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Frontend | Next.js + React + TypeScript | User platform, explorer, dashboards |
| Backend | Python + FastAPI | REST APIs and business logic |
| IFC Processing | IfcOpenShell (+ IfcTester for IDS) | Reading, analyzing, and validating IFC |
| Database | PostgreSQL (+ JSONB) | Canonical BIM data and relationships |
| Analytics | Pandas | Data processing and aggregations |
| Visualization | Plotly | Charts and dashboards |
| Background Jobs | Redis + Worker | Asynchronous processing of large IFC files |
| Storage | S3 / MinIO | Original IFC files and generated reports |
| Deployment | Docker / Docker Compose | Reproducible local and production runtime |

**Architecture style:** Modular monolith + dedicated processing worker (not microservices from day one).

---

## Repository Structure

```text
bim-project-intelligence/
│
├── apps/
│   ├── web/                    # Next.js frontend (dashboard, explorer, reports)
│   ├── api/                    # FastAPI application entrypoint & HTTP routes
│   └── worker/                 # Background worker entrypoint (IFC jobs)
│
├── packages/
│   └── contracts/              # OpenAPI specs, versioned schemas, API contracts
│
├── src/                        # Core domain modules (shared by api & worker)
│   ├── ingestion/              # Upload intake, job registration, idempotency
│   ├── ifc/                    # IfcOpenShell adapters, schema detection, extraction
│   ├── normalization/          # Units, data types, naming normalization
│   ├── elements/               # Elements, types, spatial structure
│   ├── relationships/          # Spatial & element relationship handling
│   ├── quantities/             # Quantity takeoff extraction & aggregation
│   ├── validation/             # Rules, IDS checks, quality findings
│   ├── costing/                # Cost estimation & BOQ (Phase 05)
│   └── analytics/              # Dashboards, KPIs, revision comparison
│
├── database/
│   ├── models/                 # ORM / persistence models
│   └── migrations/             # Database migrations
│
├── tests/
│   ├── unit/                   # Module-level unit tests
│   ├── integration/            # End-to-end API/worker/DB tests
│   └── fixtures/               # IFC fixtures and expected reference outputs
│
├── docs/
│   ├── architecture/           # Architecture decision records & deep dives
│   ├── api/                    # API documentation
│   ├── data-dictionary/        # Data dictionary and field definitions
│   ├── README.md               # Documentation index
│   ├── product-vision-and-requirements.md
│   ├── system-architecture.md
│   ├── data-model.md
│   └── roadmap-and-mvp.md
│
├── .gitignore
├── ARCHITECTURE.md             # System architecture overview & ADRs
├── LICENSE                     # Apache License 2.0
└── README.md
```

---

## Documentation

- [ARCHITECTURE.md](./ARCHITECTURE.md) — System context, pipeline, modules, integration contracts, and ADRs
- [docs/README.md](./docs/README.md) — Full documentation index
- [docs/product-vision-and-requirements.md](./docs/product-vision-and-requirements.md) — Product vision, goals, scope, and requirements
- [docs/system-architecture.md](./docs/system-architecture.md) — Detailed system design and repository layout
- [docs/data-model.md](./docs/data-model.md) — Canonical data model, entities, versioning, and provenance
- [docs/roadmap-and-mvp.md](./docs/roadmap-and-mvp.md) — Phased roadmap, MVP scope, and acceptance criteria

---

## Design Principles

1. **IFC-first, not Revit-only** — support models from multiple BIM tools via open IFC exchange. Validate Revit's exported IFC schemas with IfcOpenShell before assuming full IFC 4.3 compatibility.
2. **Data engine before AI** — build an accurate, testable extraction and analytics engine first; add AI on top of reliable data later.
3. **Versioning and quality by design** — every element retains its IFC `GlobalId`; every model upload is an immutable version.
4. **Traceability everywhere** — quantities and properties record source, unit, and model version.
5. **Standards over proprietary formats** — use IFC, IDS, BCF, and OpenAPI.

---

## References

- [buildingSMART — IFC Standard](https://www.buildingsmart.org/standards/bsi-standards/industry-foundation-classes/)
- [buildingSMART — IDS](https://www.buildingsmart.org/Standards/Bsi-Standards/Information-Delivery-Specification-Ids/)
- [IfcOpenShell Python](https://docs.ifcopenshell.org/ifcopenshell-python.html)
- [IfcTester Documentation](https://docs.ifcopenshell.org/ifctester.html)
- [Autodesk — Revit IFC Export API](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API/files/Revit_API_Developers_Guide/Advanced_Topics/Export/Revit_API_Revit_API_Developers_Guide_Advanced_Topics_Export_IFC_Export_html.html)

---

## License

Licensed under the **Apache License, Version 2.0** (Apache-2.0). See [LICENSE](./LICENSE) for the full text.

Copyright © 2026 Ziad Amr.

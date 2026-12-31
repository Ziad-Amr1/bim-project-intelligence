# REKA — Documentation

This folder contains the product, design, data, and architecture documentation for **REKA (BIM Project Intelligence Platform)**, hosted in the `bim-project-intelligence` repository.

> **Codename notice:** REKA is currently an **internal codename**. Preliminary searches found existing uses such as Reka UI and REKA App Builder, so trademark and domain clearance is required before commercial adoption.

## Documentation Map

### Product & Design

| Document | Description |
|---|---|
| [PRODUCT_IDENTITY.md](./PRODUCT_IDENTITY.md) | Product definition, REKA codename status, brand vs repository name, users, workspaces, integrations |
| [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md) | REKA Design System: frontend stack, shadcn/ui, Lucide, semantic tokens, dark/light themes, typography, accessibility |
| [product-vision-and-requirements.md](./product-vision-and-requirements.md) | Original product vision, goals, scope, RevitAI Studio integration, requirements |

### Architecture & Data

| Document | Description |
|---|---|
| [architecture/BACKEND_ARCHITECTURE.md](./architecture/BACKEND_ARCHITECTURE.md) | Modular Monolith + Clean Architecture, layers, 4 model types, `reka_core` structure, async IFC flow |
| [system-architecture.md](./system-architecture.md) | System design, technology stack, deployment, integration approach |
| [data-model.md](./data-model.md) | Canonical BIM data model, entities, storage strategy, versioning, provenance |

### Testing, Release & Launching

| Document | Description |
|---|---|
| [TESTER_GUIDE.md](./TESTER_GUIDE.md) | How to run REKA (portable package, source, Docker) and what test scenarios to try |
| [QA_REPORT.md](./QA_REPORT.md) | Verified test/build/packaging results, commands, environment, and unverified areas |
| [RELEASE_NOTES_0.2.0-alpha.1.md](./RELEASE_NOTES_0.2.0-alpha.1.md) | Public pre-release notes for `v0.2.0-alpha.1` |
| [images/README.md](./images/README.md) | Provenance and verification of the UI screenshots and walkthrough media |
| [marketing/README.md](./marketing/README.md) | Community/marketing draft index (drafts only — never auto-posted) |
| [../launcher/README.md](../launcher/README.md) | Windows launcher usage, CLI, health checks, and packaging scripts |

### Planning

| Document | Description |
|---|---|
| [roadmap-and-mvp.md](./roadmap-and-mvp.md) | 6 delivery phases, MVP scope, acceptance criteria, testing strategy |
| [../ARCHITECTURE.md](../ARCHITECTURE.md) | Root-level architecture summary and ADRs |

## Brand & Repository Mapping

| Item | Value |
|---|---|
| Product Codename (UI display) | **REKA** |
| Product Descriptor | **BIM Project Intelligence Platform** |
| Tagline | Understand your building. Transform your project data. |
| GitHub Repository | `bim-project-intelligence` |
| Core Backend Package | `reka_core` |

## Key Architectural Decisions

1. **Product identity is separate from repository name** — REKA in the UI, `bim-project-intelligence` on GitHub.
2. **Complete workspace-based frontend** — Overview, Projects, Model Explorer, Quantities & Cost, Quality & Validation, Model Versions, Analytics.
3. **REKA Design System** — Next.js, TypeScript, Tailwind CSS, shadcn/ui (owned code), Lucide React, TanStack Query/Table, semantic CSS variable tokens, dark-first theme.
4. **Backend is Modular Monolith + Clean Architecture** — not literal MVC; `APIRouter` acts as controller, with clear separation of IFC entities, Domain entities, SQLAlchemy ORM models, and Pydantic schemas.
5. **Shared core logic (`src/reka_core`)** — used by both FastAPI (`apps/api`) and background worker (`apps/worker`).

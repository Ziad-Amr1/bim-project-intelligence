# REKA — Documentation

This folder contains the product, design, data, and architecture documentation for **REKA (BIM Project Intelligence Platform)**, hosted in the `bim-project-intelligence` repository.

> **Brand & legal notice:** REKA is the official product brand from the owner-supplied brand kit (see [BRAND_ASSETS.md](./BRAND_ASSETS.md)). It is not a trademark-cleared or registered trademark: existing software uses include Reka UI and REKA App Builder, so formal trademark and domain clearance is required before commercial adoption.

## Documentation Map

### Product & Design

| Document | Description |
|---|---|
| [PRODUCT_IDENTITY.md](./PRODUCT_IDENTITY.md) | Product definition, official REKA brand status and legal trademark status, brand vs repository name, users, workspaces, integrations |
| [BRAND_ASSETS.md](./BRAND_ASSETS.md) | Complete official brand asset inventory (paths, sizes, verified colors), palette/contrast table, integration map, missing variants, GitHub social preview step |
| [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md) | REKA Design System: frontend stack, shadcn/ui, Lucide, official brand purple tokens, dark/light themes, typography, accessibility |
| [MOTION_INTERACTIONS.md](./MOTION_INTERACTIONS.md) | Website motion tokens and 11 accessible micro-interactions reference |
| [ASSETS_DISTRIBUTION_POLICY.md](./ASSETS_DISTRIBUTION_POLICY.md) | Portable static & runtime assets inventory and distribution/security policy |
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
| [diagnostics/README.md](./diagnostics/README.md) | Centralized Error Catalog, structured JSONL logging, redaction, diagnostic ZIP reports, and High-DPI launcher guide |
| [diagnostics/ERROR_CATALOG.md](./diagnostics/ERROR_CATALOG.md) | Authoritative REKA Error Catalog reference (`REKA-*-xxx`) |
| [updates/README.md](./updates/README.md) | GitHub Release Update Manager, Stable/Preview channels, signature verification, and release workflow |
| [QA_REPORT.md](./QA_REPORT.md) | Verified test/build/packaging results, commands, environment, and unverified areas |
| [RELEASE_NOTES_0.2.0-alpha.2.md](./RELEASE_NOTES_0.2.0-alpha.2.md) | Public pre-release notes for `v0.2.0-alpha.2` (latest) |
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
| Product Brand (UI display) | **REKA** |
| Product Descriptor | **BIM Project Intelligence Platform** |
| Lockup Tagline | `BIM PROJECT INTELLIGENCE PLATFORM` |
| Positioning Tagline | Understand your building. Transform your project data. |
| GitHub Repository | `bim-project-intelligence` |
| Core Backend Package | `reka_core` |

## Key Architectural Decisions

1. **Product identity is separate from repository name** — REKA in the UI, `bim-project-intelligence` on GitHub.
2. **Complete workspace-based frontend** — Overview, Projects, Model Explorer, Quantity Takeoff, Quality & Validation, Model Versions, Analytics.
3. **REKA Design System** — Next.js, TypeScript, Tailwind CSS, shadcn/ui (owned code), Lucide React, TanStack Query/Table, semantic CSS variable tokens, dark-first theme.
4. **Backend is Modular Monolith + Clean Architecture** — not literal MVC; `APIRouter` acts as controller, with clear separation of IFC entities, Domain entities, SQLAlchemy ORM models, and Pydantic schemas.
5. **Shared core logic (`src/reka_core`)** — used by both FastAPI (`apps/api`) and background worker (`apps/worker`).

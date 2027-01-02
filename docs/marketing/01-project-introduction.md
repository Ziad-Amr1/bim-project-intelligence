# Draft 1 — Open-Source Project Introduction

**Channel suggestion:** GitHub Discussions (`Show and tell`), dev.to, personal engineering blog.
**Audience:** developers interested in open BIM / AEC software, Python + TypeScript full-stack engineering.

---

<p align="center">
  <img src="../../github/README-banner.svg" alt="REKA — BIM Project Intelligence Platform" width="1280" height="320" />
</p>

## Title

Show & tell: REKA (BIM Project Intelligence) — an open-source IFC ingestion, model quality, and revision-diffing platform in pre-release testing

Hi everyone — I built an open-source BIM data platform and I'm looking for a small group of external testers and collaborators to break it on real workflows.

**What it is:** REKA — **BIM Project Intelligence Platform** (repository `bim-project-intelligence`) is a web platform that ingests open **IFC** models (IFC2x3 and IFC4), turns them into versioned canonical BIM data in PostgreSQL or SQLite, and gives you tools to explore elements, review quantities, run deterministic quality checks, and compare revisions.

- **Repo:** https://github.com/Ziad-Amr1/bim-project-intelligence
- **License:** Apache-2.0
- **Status:** Public pre-release MVP (`0.2.0-alpha.2`). This is not production-hardened multi-tenant SaaS — I'm explicitly looking for feedback before calling it ready.

**What works end to end today:**
- Upload IFC files (with per-model idempotency keys and SHA-256 hashing) and track processing through `queued → processing → processed/failed`.
- Explore elements by category, level, and search; inspect property sets with traceability back to model version and GlobalId.
- Quantity takeoff from IFC `Qto_*` Base Quantities normalized to canonical units (`m`, `m2`, `m3`) with quantity-set provenance. (If your export omits Base Quantities, REKA reports that honestly instead of inventing numbers.)
- Four deterministic quality rules with persisted findings and on-demand re-runs.
- Revision comparison matched by IFC `GlobalId` (`added`, `removed`, `changed`, `unchanged` with changed-field lists).
- Seven Next.js workspaces (Overview, Projects, Model Explorer, Quantities, Quality, Model Versions, Analytics).

**Stack:** Python 3.12 / FastAPI / SQLAlchemy 2 / Alembic / IfcOpenShell on the backend; Next.js 15 (App Router), React 19, TanStack Query/Table, Tailwind on the frontend. Clean Architecture core (`reka_core`) with enforced dependency boundaries.

**Ways to run it:**
- **Windows portable package** (`REKA-Portable-...-win-x64.zip` on the Releases page): self-contained `reka-api.exe`, `REKA-Launcher.exe`, and bundled Node runtime — no Python or Node installation needed. Unzip and double-click the launcher. (I tested extraction into an isolated directory, uploading an IFC through the bundled API, verifying elements were extracted, and clean shutdown.)
- **Source (zero Docker):** SQLite + in-process job threads out of the box.
- **Docker Compose:** PostgreSQL 16, Redis 7, separate worker container, API with Alembic migrations, and Next.js standalone.

**Known limitations I'm not hiding:**
- No authentication or multi-tenancy yet — run it locally only.
- REKA is the product brand (official brand kit applied across the web app and Windows launcher), not a trademark-cleared or registered trademark — formal trademark clearance is still pending before commercial adoption.
- Large IFC models are memory-hungry (a 115 MB IFC2x3 test model peaked around ~834 MB RAM in isolated parsing).
- Worker crash/lease recovery for jobs stuck mid-parse isn't implemented yet.

**How you can help:**
1. Try uploading an IFC export from Revit, ArchiCAD, or a public buildingSMART sample model and tell me where extraction, units, or revision comparison breaks.
2. Tell me which quality checks matter most in your real model reviews (and whether IDS rules would be more useful than the current built-in rules).
3. If you work on IFC tooling (IfcOpenShell, IDS, BCF), I'd love contributors interested in worker lease recovery, streaming upload-to-disk, or IFC4x3 coverage.

Thanks for reading — brutal, specific feedback is welcome.

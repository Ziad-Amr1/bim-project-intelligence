# Roadmap

> REKA is the official product brand (trademark clearance not yet completed — see `docs/PRODUCT_IDENTITY.md`). This roadmap reflects engineering priorities, not committed commercial dates.

For the original design baseline, see [docs/roadmap-and-mvp.md](./docs/roadmap-and-mvp.md).

## Shipped in the MVP vertical slice

- Canonical domain model for projects, models, model versions, elements, properties, quantities, and quality findings.
- IFC2x3 and IFC4 ingestion via IfcOpenShell with SI unit normalization (`m`, `m2`, `m3`) and `Qto_*` quantity provenance.
- Deterministic quality rules (`IDS-REQUIRED-PROPERTY` including `IfcWallStandardCase`, `MODEL-MISSING-TYPE`, `MODEL-MISSING-LEVEL`, `QTO-MISSING-QUANTITIES`) with unfiltered severity counts.
- Revision comparison by IFC `GlobalId` (`added`, `removed`, `changed`, `unchanged`) with inline before/after `field_diffs`.
- Seven responsive Next.js workspaces with slide-over Element Inspector, cross-workspace Inspect drill-down, CSV export, drag-and-drop IFC upload with progress bar, Docker Compose stack, Alembic migrations, SQLite WAL + bulk inserts, fault-tolerant worker, and branded Windows launcher (`v0.2.0-alpha.2`).

## Next up: reliability and ingestion robustness (in progress)

- **Bounded streaming persistence:** stream multipart uploads to storage in bounded chunks instead of buffering the file bytes in memory before storage save (HTTP boundary now enforces max size with `413`).
- **Worker lease / heartbeat recovery:** reclaim jobs from crashed workers, bounded retry with backoff, graceful shutdown handling, and Redis reconnect resilience.
- **Streaming IFC / memory profiling:** reduce peak resident memory (~834 MB measured on a 115 MB IFC2x3 benchmark) and verify behavior under concurrent uploads before raising default worker concurrency.
- **Content-level idempotency cleanup:** remove orphaned storage blobs if a version insert fails repeatedly after write.
- **IFC4x3 and export guidance:** explicit IFC4x3_ADD2 validation, documentation for exporting Base Quantities from Revit/ArchiCAD (without Base Quantities, `Qto_*` results are empty and `QTO-MISSING-QUANTITIES` flags all elements).
- **Broader test coverage:** automated frontend component tests, Playwright end-to-end browser tests in CI, and larger sanitized public IFC corpus tests.

## Medium term: open BIM workflows

- IDS (Information Delivery Specification) rule authoring and validation beyond built-in rules.
- BCF (BIM Collaboration Format) issue import/export so quality findings can round-trip into authoring tools like Revit via companion integrations.
- Richer quantity takeoff formulas and classification mappings.
- Optional S3/MinIO object storage adapter behind the existing `FileStorage` port (MinIO service is already present in Docker Compose).

## Non-goals for the current phase

- Replacing authoring tools (Revit, ArchiCAD, etc.). REKA consumes open BIM exports; companion authoring automation belongs in separate tools (such as RevitAI Studio) communicating over IFC/REST/contracts.
- Claiming production multi-tenant security before authentication/authorization, rate limiting, and tenant isolation are designed and audited.

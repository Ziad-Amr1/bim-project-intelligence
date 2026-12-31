# Draft 4 — Contributor Invitation

**Channel suggestion:** GitHub Discussions, good-first-issue labels, university open-source BIM / software engineering groups, IFC developer mailing lists.

---

## Title

Looking for contributors: open-source BIM data platform (Python/FastAPI + Next.js, IfcOpenShell) — IDS, worker reliability, IFC4x3

**REKA** (`bim-project-intelligence`, Apache-2.0) is an open-source platform for IFC model ingestion, quantity takeoff from Base Quantities, model quality rules, and GlobalId-based revision comparison. It has a working end-to-end MVP, CI, Alembic migrations, a Windows launcher, and a clean-architecture Python core — and it's at the stage where outside contributors can shape real subsystems instead of fighting boilerplate.

**Repo:** https://github.com/Ziad-Amr1/bim-project-intelligence
**Contributing guide:** `CONTRIBUTING.md` (local setup in minutes with SQLite — no Docker needed)

### High-value contribution areas

**1. Worker reliability (Python, SQLAlchemy, Redis) — high impact**
- Implement lease/heartbeat-based recovery so model versions stuck in `PROCESSING` after a worker crash are retried or marked failed after a timeout.
- Bounded retries with backoff, graceful shutdown of in-flight jobs, and Redis connection retry handling.
- Good fit for someone comfortable with distributed job queues.

**2. IDS (Information Delivery Specification) rule engine — domain + IFC**
- Add an IDS-driven validation adapter alongside existing deterministic rules (`Pset` existence, cardinality, value constraints), mapping findings into the existing `QualityFinding` model with provenance.
- Open questions to design together: IDS version support (IDS 1.0), where rules are stored, and how rule schemas map onto API contracts.

**3. BCF issue export (Python)**
- Export quality findings to BCF (ZIP of `project.bcfp` + `<uuid>/markup.bcf`) so issues can be opened in Revit, ArchiCAD, or BCF Managers.
- Pure-Python XML + ZIP work with clear fixtures to test against.

**4. IFC4x3 and classification support**
- Expand schema fixtures and verification tests for IFC4x3_ADD2, classification references (`IfcRelAssociatesClassification`), and richer spatial structures.

**5. Frontend automated tests and E2E browser tests (TypeScript)**
- `apps/web` currently has typecheck, ESLint, and production build in CI, but no component test runner yet. Setting up Vitest + Testing Library (or Playwright smoke tests against Docker Compose) is a well-scoped first PR.

### What you'll find in the codebase

- Clear boundaries: `domain` and `application` are pure Python, enforced by AST architecture tests — you won't be untangling business logic from FastAPI decorators.
- Real tests: unit + integration suite runs in ~25 s locally and in GitHub Actions, plus Alembic migration and drift checks.
- A maintainer responsive to design questions — open an issue first for anything non-trivial so we agree on scope before you write code.

If one of these matches your interests, comment on an issue or open a Discussion with what you'd like to pick up. First-time open-source contributors are welcome — happy to review incrementally.

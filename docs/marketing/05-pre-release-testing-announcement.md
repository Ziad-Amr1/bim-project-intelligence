# Draft 5 — Pre-Release Testing Announcement Template

**Channel suggestion:** GitHub Release notes summary / Discussions announcement. Do not post as a "stable release".

---

## Title

[Pre-release] REKA (BIM Project Intelligence) 0.2.0-alpha.1 — Windows portable package and public tester call

Hi — we've tagged the first public-testing pre-release of **REKA (BIM Project Intelligence Platform)**, repository `bim-project-intelligence`.

> Pre-release software: this is an alpha testing build, **not** a production release. REKA is a codename pending trademark clearance. Runs locally without authentication — do not expose ports to the internet.

### Try it on Windows (no Python, Node, or Docker required)

1. Download **`REKA-Portable-0.2.0-alpha.1-win-x64.zip`** from the assets below.
2. Extract the whole folder (for example to `C:\Apps\REKA`).
3. Double-click **`REKA-Launcher.exe`**, leave ports at `8000` and `3000`, and click **Start**.
4. When both cards show **Running & healthy**, the browser opens automatically with the seeded demo project (`Horizon Business Park - Tower B`).

To run tests against your own models: upload IFC files with **Base Quantities enabled** so quantity takeoff has data to read.

### What's in this pre-release

- End-to-end IFC upload → background processing → elements/quantities/quality/revision comparison.
- Idempotent uploads per model (`409` on key reuse with different content; no duplicate jobs on replay).
- Upload size enforcement at HTTP boundary (`413`), hardened local file storage (containment, symlink checks, atomic writes).
- Windows launcher (GUI + CLI) with real HTTP health checks, port-conflict protection, and tracked-only shutdown.
- GitHub Actions CI for backend tests, Alembic migration/drift check, and frontend typecheck/lint/build.
- Clean-architecture audit fixes from Steps 1–6A.

### Checksums

See the `.sha256` asset attached to this release:
`c1e8a619c0195dbbc7d8c212c67b63ad951599405baaad63d8a8aab76aa0271c  REKA-Portable-0.2.0-alpha.1-win-x64.zip`

### Full documentation

- Tester guide: `docs/TESTER_GUIDE.md` in the repo
- Known limitations: README "Known Limitations (Public Pre-Release)" and `SECURITY.md`
- Report bugs via GitHub Issues (**Bug report** form) — please sanitize local paths and do not attach confidential BIM models.

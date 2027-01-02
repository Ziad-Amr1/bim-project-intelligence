# Draft 5 — Pre-Release Testing Announcement Template

**Channel suggestion:** GitHub Release notes summary / Discussions announcement. Do not post as a "stable release".

---

<p align="center">
  <img src="../../github/README-banner.svg" alt="REKA — BIM Project Intelligence Platform" width="1280" height="320" />
</p>

## Title

[Pre-release] REKA (BIM Project Intelligence) 0.2.0-alpha.2 — Windows portable package and public tester call

Hi — we've tagged the first public-testing pre-release of **REKA (BIM Project Intelligence Platform)**, repository `bim-project-intelligence`.

> Pre-release software: this is an alpha testing build, **not** a production release. REKA is the official product brand (not a trademark-cleared or registered trademark; formal clearance pending). Runs locally without authentication — do not expose ports to the internet.

### Try it on Windows (no Python, Node, or Docker required)

1. Download **`REKA-Portable-0.2.0-alpha.2-win-x64.zip`** from the assets below.
2. Extract the whole folder (for example to `C:\Apps\REKA`).
3. Double-click **`REKA-Launcher.exe`**, leave ports at `8000` and `3000`, and click **Start**.
4. When both cards show **Running & healthy**, the browser opens automatically with the seeded demo project (`Horizon Business Park - Tower B`).

To run tests against your own models: upload IFC files with **Base Quantities enabled** so quantity takeoff has data to read.

### What's in this pre-release

- End-to-end IFC upload → background processing → elements/quantities/quality/revision comparison.
- Idempotent uploads per model (`409` on key reuse with different content; no duplicate jobs on replay).
- Upload size enforcement at HTTP boundary (`413`), hardened local file storage (containment, symlink checks, atomic writes).
- Windows launcher (GUI + CLI) with real HTTP health checks, port-conflict protection, and tracked-only shutdown.
- Official REKA brand across the web app and launcher: official `REKA` lockups/monogram/favicons/manifest, purple palette with WCAG AA primary button contrast, official background art, standalone `/login` Workspace Access brand screen, branded loading/error/404 states, dark branded launcher GUI with native Windows dark title bar, branded dark modal dialogs, non-blocking status polling, upgraded log console, startup splash, and official exe icons + Windows version metadata (`REKA`, `0.2.0-alpha.2`).
- `docs/BRAND_ASSETS.md` documents the full asset inventory, integration map, missing variants, and contrast checks.
- GitHub Actions CI for backend tests, Alembic migration/drift check, and frontend typecheck/lint/build.
- Clean-architecture audit fixes from Steps 1–6A.

### Checksums

See the `.sha256` asset attached to this release:
`5ac7fc453734e3e8d305727dc5bc14c1dcf8be8ae5dbf3c85d4176dbb23dbcd3  REKA-Portable-0.2.0-alpha.2-win-x64.zip`

### Full documentation

- Tester guide: `docs/TESTER_GUIDE.md` in the repo
- Known limitations: README "Known Limitations (Public Pre-Release)" and `SECURITY.md`
- Report bugs via GitHub Issues (**Bug report** form) — please sanitize local paths and do not attach confidential BIM models.

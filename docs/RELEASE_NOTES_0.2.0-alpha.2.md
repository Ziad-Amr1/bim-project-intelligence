<p align="center">
  <img src="https://raw.githubusercontent.com/Ziad-Amr1/bim-project-intelligence/main/github/README-banner.svg" alt="REKA — BIM Project Intelligence Platform" width="1280" height="320" />
</p>

# REKA (BIM Project Intelligence Platform) — v0.2.0-alpha.2 Pre-release Notes

**Tag:** `v0.2.0-alpha.2` · **Status:** Public testing pre-release (**pre-release software, not for production**) · **License:** Apache-2.0

![REKA Social Preview](https://raw.githubusercontent.com/Ziad-Amr1/bim-project-intelligence/main/github/social-preview.png)

> **Brand & legal notice:** REKA is the official product brand supplied by the project owner. It is **not a trademark-cleared or registered trademark** (formal clearance required before commercial adoption). This build has **no authentication** and must only be run locally — never expose ports `8000` or `3000` to the internet.

## Download (Windows x64 Portable)

Asset on the release page: **`REKA-Portable-0.2.0-alpha.2-win-x64.zip`**

- Size: **168,706,932 bytes (160.89 MiB)**
- SHA-256: `5ac7fc453734e3e8d305727dc5bc14c1dcf8be8ae5dbf3c85d4176dbb23dbcd3`
- Sidecar asset `REKA-Portable-0.2.0-alpha.2-win-x64.zip.sha256` contains the same digest.

Verify your download before running:

```powershell
(Get-FileHash .\REKA-Portable-0.2.0-alpha.2-win-x64.zip -Algorithm SHA256).Hash.ToLower()
# Must print: 5ac7fc453734e3e8d305727dc5bc14c1dcf8be8ae5dbf3c85d4176dbb23dbcd3
```

## Quick start (Windows — no Python, Node, or Docker needed)

1. Extract the **entire** zip somewhere writable (for example `C:\Apps\REKA`). Do not run from inside the zip viewer.
2. Double-click **`REKA-Launcher.exe`** (Windows SmartScreen may show a notice because the exe is not code-signed; choose *More info → Run anyway* only if your downloaded SHA-256 matches above).
3. Keep default ports (**API 8000**, **Web 3000**) and click **Start**.
4. When both services show **Running & healthy**, the browser opens to `http://127.0.0.1:3000` with seeded demo data (`Horizon Business Park - Tower B`). Swagger API docs are at `http://127.0.0.1:8000/docs`.
5. To stop cleanly, click **Stop** in the launcher (or close the launcher and choose **Stop & Exit** in the dark confirmation dialog).

The package includes `START-HERE.txt` and `TESTER_GUIDE.md` for offline reading, plus `SHA256SUMS.txt` for every file inside the package.

---

## What's New in v0.2.0-alpha.2

### Backend, Worker & Persistence Hardening

- **Fault-tolerant background worker (`apps/worker`):** Each IFC processing job is isolated in `try/except` with structured logging so a single corrupt IFC file no longer terminates the worker loop. Redis connections are pooled and reused instead of opening a new client on every poll, `run_forever` uses `BLPOP`, and `build_container()` now respects `REKA_CREATE_TABLES_ON_STARTUP` from environment settings instead of hardcoding `True`.
- **Bounded local job queue:** `LocalThreadJobQueue` now uses a bounded `ThreadPoolExecutor(max_workers=2)` instead of spawning unlimited daemon threads during concurrent local uploads.
- **SQLite concurrency & bulk performance:** Enabled `PRAGMA journal_mode=WAL`, `busy_timeout=15000`, and `foreign_keys=ON` for SQLite; switched element/quantity/finding persistence (`replace_for_version`) to SQLAlchemy bulk inserts; and pushed `GET /elements` category, level, search, sort, and pagination into SQL queries.
- **Zero-copy local IFC parsing:** `LocalFileStorage.resolve_local_path` lets `ProcessModelVersionUseCase` pass stored local IFC paths directly to IfcOpenShell (preserving all containment/symlink checks) without duplicating file bytes in RAM and temp files.
- **Read-only `GET /overview` & lightweight `/ready`:** Removed the hidden `run_quality_checks` write side-effect on `GET /projects/{id}/overview` and made `/ready` lightweight without exposing raw exception details.
- **Richer Quality & Revision Comparison:**
  - Added `IfcWallStandardCase` (IFC2x3) to `IDS-REQUIRED-PROPERTY` checks.
  - Filtered quality queries (`?severity=warning`, etc.) now preserve unfiltered `by_severity` totals so dashboard KPI cards stay accurate.
  - Revision comparison (`GET /compare`) now includes `field_diffs` (`old_value` → `new_value`) alongside `changed_fields`.

### Web UI / UX Overhaul

- **Consistent version context across all workspaces:** `Model Explorer`, `Quantity Takeoff`, and `Quality & Validation` now pass `selectedVersionId` from the header switcher into overview queries, eliminating stale-version KPI and filter mismatches.
- **Responsive navigation & accurate API health:** Added a mobile/tablet slide-over sidebar drawer, wired the header status badge to `GET /health`, and renamed `"Quantities & Cost"` → `"Quantity Takeoff"` to accurately match implemented capabilities.
- **Unclipped DataTables + CSV export:** Removed the fixed `max-h-[28rem]` cap that previously sliced the bottom row in half; added a page-size selector (`10 / 15 / 25 / 50`), active-row highlighting, one-click `GlobalId` copy buttons, and **Export CSV** across Model Explorer, Quantity Takeoff, Quality Findings, and Revision Comparison.
- **Slide-over Element Inspector Drawer & cross-workspace drill-down:** Clicking an element in Model Explorer opens a right-hand slide-over inspector drawer instead of rendering off-screen below the table. Quality Findings and Revision Comparison rows now include direct **Inspect** links (`/models?element=<GlobalId>`) that jump straight to and open that element's properties.
- **Model Explorer server-side search & pagination:** Debounced server-side search and pagination let users search across the entire model rather than only the first 500 rows.
- **Upgraded IFC Upload experience:** Replaced the raw browser file input with a branded drag-and-drop dropzone showing file size and clear button, added a real XHR upload progress bar, styled success vs. error feedback distinctly, and removed internal developer jargon from UI copy.
- **Quantity Takeoff, Quality, Versions & Analytics polish:**
  - Quantity Takeoff adds a **By Element / By Category** summary view, category filter, and consistent KPI icons.
  - Quality & Validation shows live count badges on severity tabs and humanized category labels (`Missing Data`, `Consistency`, `Spatial Assignment`, `Quantities`).
  - Revision Comparison renders inline `old_value → new_value` diffs for modified elements.
  - Overview fixes distorted Top Materials progress bar scaling and removes the duplicate version dropdown; Analytics adds an empty state and **Elements by Building Level** chart.

### Windows Launcher UI / UX Upgrade

- **Native Windows 10/11 dark title bar & border:** Enhanced `apply_native_title_bar_colors()` with `DWMWA_BORDER_COLOR` and forced `SetWindowPos(..., SWP_FRAMECHANGED)` repaints so the dark title bar applies reliably.
- **Branded dark modal dialogs:** Replaced bright-white native `tk.messagebox` popups with centered `#110F1C` REKA modal dialogs (including a 3-button **Stop & Exit / Keep Running / Cancel** close prompt with async shutdown).
- **Non-blocking status polling:** Moved `manager.status()` off the Tkinter UI thread into a guarded background thread so the launcher never freezes during 3-second health polls.
- **Live custom port accuracy & state-aware controls:** Status cards and `--cli status` now reflect custom ports entered in the UI, invalid port inputs show a branded error dialog, portable builds warn if `API port != 8000`, the progress bar hides when idle, action buttons enable/disable based on service state, and healthy URLs are clickable links.
- **Upgraded Log Console & DPI-friendly sizing:** Added dark vertical/horizontal scrollbars, `All | API | Web` filter tabs, **Copy Logs**, an **Auto-scroll** toggle that preserves scroll position when reading earlier lines, dark checkboxes, and compact `900×680` default sizing (`minsize 780×560`).

---

## Verification Summary

- **Backend tests (`pytest`):** `112 passed`, `0 failed` (including 5 new regression tests in `tests/unit/test_audit_fixes.py`).
- **Frontend checks (`apps/web`):** `pnpm typecheck` (`0` errors), `pnpm lint` (`0` warnings/errors), `pnpm build` (`12/12` static pages compiled cleanly).
- **Windows portable package (`REKA-Portable-0.2.0-alpha.2-win-x64.zip`):** Built cleanly (`2,118` payload files + `SHA256SUMS.txt`); verified `REKA-Launcher.exe` and `reka-api.exe` Windows version metadata (`ProductName: REKA`, `ProductVersion: 0.2.0-alpha.2`); verified launcher CLI `doctor`, `status`, and dark title bar helper.

## Known Limitations

1. **No authentication or multi-tenancy.** Local use only. See `SECURITY.md`.
2. **Unsigned executables.** Windows SmartScreen may warn on unsigned binaries; verify SHA-256 above.
3. **Upload bytes buffered in memory before save.** HTTP size limit (`413`) is enforced during chunked read, while accepted bytes are buffered before storage write.
4. **IFC Base Quantities required for QTO.** Enable **Base Quantities** (`Qto_*`) in your BIM authoring tool's IFC export settings.
5. **Prebuilt portable web requires API port `8000`.** Keep API port at `8000` in the portable package (`NEXT_PUBLIC_API_URL` is inlined at build time).

## Feedback

Please file reports using the repository's **Bug report** issue form: https://github.com/Ziad-Amr1/bim-project-intelligence/issues
Do not attach confidential BIM models; include anonymized logs and clear reproduction steps.

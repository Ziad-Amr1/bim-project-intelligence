# Media Assets (Real Application Captures)

All images and video in this directory are captured from the **actual running REKA application** — not mockups, Figma renders, or fabricated UI.

## How they were produced

1. Built the Windows portable package (`REKA-Portable-0.2.0-alpha.1-win-x64.zip`) using `scripts/build-windows-package.ps1`.
2. Launched the extracted package via `REKA-Launcher.exe` on `127.0.0.1:8000` (FastAPI backend binary `reka-api.exe` with bundled Python + IfcOpenShell) and `127.0.0.1:3000` (Next.js standalone `server.js` on bundled Node), using an isolated temporary SQLite database and storage directory.
3. Allowed first-run demo seeding (`Horizon Business Park - Tower B`, code `REKA-DEMO`, revisions `Rev 01 - 2026-11-15` and `Rev 02 - 2026-12-22`, 148 elements on Rev 02). No real client BIM models are shown.
4. Captured screenshots using Microsoft Edge in headless mode (`--headless=new --window-size=1600x1000 --screenshot=...`) after warming up each route, with a fresh browser profile per screenshot so localStorage selection state did not interfere.
5. Verified content programmatically by re-running Edge with `--dump-dom` (UTF-8 decoded) and checking visible text on every route:
   - `/` contains project KPIs (148 elements, 1,872.3 m² area, 143.4 m³ volume, completeness, quality findings) and no API error text.
   - `/models` contains the filterable element table (`148 rows`, category filters, levels, `GlobalId` values).
   - `/quantities` contains `NetVolume` and `m2`; `/quality` contains `MODEL-` rule codes; `/versions` and `/analytics` contain revision labels.
   - None of the 7 routes rendered an application error boundary, `Something went wrong`, or "Failed to fetch" text. All PNGs are 1600x1000.
6. Built `reka-walkthrough.mp4` and `reka-walkthrough.gif` from those **captured live-app screenshots** using FFmpeg with fade crossfades (`xfade`). It is a UI walkthrough montage of real application states, **not** a live mouse-click session recording.

> Note on verification method: the authoring model in the build session did not support image input, so captures were verified by rendered DOM inspection and image dimension/size checks rather than human eyeballing. Reviewers can inspect the PNGs directly below.

## Files

| File | Workspace / route |
|---|---|
| `dashboard.png` | Overview (`/`) |
| `projects.png` | Projects (`/projects`) |
| `models.png` | Model Explorer (`/models`) |
| `quantities.png` | Quantity Takeoff (`/quantities`) |
| `quality.png` | Model Quality Report (`/quality`) |
| `versions.png` | Model Versions & Comparison (`/versions`) |
| `analytics.png` | Analytics (`/analytics`) |
| `reka-walkthrough.mp4` | 18.2 s crossfade walkthrough of the 7 captured screens (1280x800) |
| `reka-walkthrough.gif` | Animated GIF version of the walkthrough |

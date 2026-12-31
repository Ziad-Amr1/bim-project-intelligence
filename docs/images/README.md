# Media Assets (Real Application & Launcher Captures)

All images and video in this directory are captured from the **actual running REKA application and Windows launcher** with the official REKA brand kit — not mockups, Figma renders, recolored logos, or fabricated UI.

## How they were produced

1. Built the Windows portable package (`REKA-Portable-0.2.0-alpha.1-win-x64.zip`) from source using `scripts/build-windows-package.ps1` (PyInstaller `--icon` and `--version-file` on both exes, `--add-data` brand assets on launcher, `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000` Next.js standalone build).
2. Extracted the zip to an isolated temporary folder **outside the repository**, then launched via `REKA-Launcher.exe --cli start` on `127.0.0.1:8000` (FastAPI backend binary `reka-api.exe` with bundled Python + IfcOpenShell) and `127.0.0.1:3000` (Next.js standalone `server.js` on bundled Node), using an isolated temporary SQLite database and storage directory under `%LOCALAPPDATA%` test paths.
3. Allowed first-run demo seeding (`Horizon Business Park - Tower B`, code `REKA-DEMO`, revisions `Rev 01 - 2026-11-15` and `Rev 02 - 2026-12-22`, 148 elements on Rev 02). No real client BIM models are shown.
4. Captured browser screenshots from the running packaged app using Microsoft Edge (`1600x1000` viewport, fresh profile or CDP-controlled localStorage) after warming routes and verifying DOM content:
   - Dark default theme (7 workspaces): `dashboard.png`, `projects.png`, `models.png`, `quantities.png`, `quality.png`, `versions.png`, `analytics.png`.
   - Light theme Overview: `dashboard-light.png` (set `localStorage['reka-theme'] = 'light'` before load).
   - Standalone Workspace Access screen: `login.png` (`/login` with no workspace sidebar/header).
5. Captured **real native Windows launcher screens** from the packaged `REKA-Launcher.exe` process:
   - `launcher.png` — main branded launcher window (`#110F1C` background, `#8B5CF6` top bar, official lockup header, `v0.2.0-alpha.1 · ALPHA` badge, purple Start button, deep-purple progress track, dark log console), captured via Win32 window enumeration and `PrintWindow` (`PW_RENDERFULLCONTENT`) window-surface capture.
   - `launcher-splash.png` — startup splash window (`880x495` borderless window with `bg-minimal-no-logo` frame and `logo-primary-400.png`), captured from the real `REKA-Launcher.exe` process during its startup splash phase (`--splash-ms` holds the splash deterministically so capture is not racy).
6. Verified content programmatically (the authoring model has no image input — no human/vision eyeballing is claimed):
   - Edge `--dump-dom` / CDP DOM text checks on all 7 workspace routes and `/login`: expected project KPIs and strings present (`Horizon Business Park`, `148`, `1,872.3`, `Rev`, plus `REKA Workspace Access` and `"Authentication is not enabled in this local development build. Open the workspace directly."` on `/login`); none of the normal routes contain `Application error`, `Something went wrong`, or `Failed to fetch` error-banner text.
   - HTTP 200 checks on `/manifest.webmanifest`, `/favicon.ico`, `/branding/social-preview.png`, and every `/branding/...` URL referenced by `<link>`/`<img>` tags and rendered pages.
   - Pillow dimension checks (web PNGs `1600x1000`; splash PNG aspect 16:9 with size ~880x495) and non-uniformity pixel variance checks (no blank/black-only frames).
   - Windows native OCR (`winsdk` `Windows.Media.Ocr`) on `launcher.png` and `launcher-splash.png` to verify visible rendered text (`REKA`, tagline, version, Start/Stop buttons on launcher).
   - Reviewers should still eyeball the PNGs directly below for final aesthetic sign-off.
7. Built `reka-walkthrough.mp4` and `reka-walkthrough.gif` from the **captured live-app screenshots** (the seven workspace views listed first below) using FFmpeg with fade crossfades (`xfade`). They are UI walkthrough montages of real captured screens, **not** live mouse-click session recordings.

## Files

| File | Workspace / screen |
|---|---|
| `dashboard.png` | Overview (`/`, dark default theme) |
| `projects.png` | Projects (`/projects`) |
| `models.png` | Model Explorer (`/models`) |
| `quantities.png` | Quantity Takeoff (`/quantities`) |
| `quality.png` | Model Quality Report (`/quality`) |
| `versions.png` | Model Versions & Comparison (`/versions`) |
| `analytics.png` | Analytics (`/analytics`) |
| `dashboard-light.png` | Overview in official light theme (`/`, `reka-theme = light`) |
| `login.png` | Workspace Access brand screen (`/login`, standalone layout) |
| `launcher.png` | Native Windows `REKA-Launcher.exe` main window |
| `launcher-splash.png` | Native Windows `REKA-Launcher.exe` startup splash screen |
| `reka-walkthrough.mp4` | Crossfade walkthrough montage of captured branded screens (1280x800) |
| `reka-walkthrough.gif` | Animated GIF version of the walkthrough montage |

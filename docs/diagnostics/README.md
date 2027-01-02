# REKA Diagnostics, Logging & Error Management

## Overview

REKA uses a centralized Diagnostics & Error Management architecture shared across the Windows Launcher, FastAPI backend, Next.js frontend, and Updater:

- **Single Source of Truth Error Catalog:** [shared/diagnostics/error-catalog.json](../../shared/diagnostics/error-catalog.json) (imported directly by Python `reka_core.diagnostics` and TypeScript `apps/web/lib/diagnostics/catalog.ts`).
- **Unified Error Object (`RekaDiagnosticError`):** Attaches a permanent `error_code`, unique UUID4 `diagnostic_id`, timestamp, component, severity, plain-language `user_message`, `recovery_action`, and redacted technical details.
- **Cross-Boundary Correlation:** `X-REKA-Diagnostic-ID` is generated and propagated across browser requests, the Next.js runtime proxy, and FastAPI responses.

## Structured Logging & Storage Locations

- **Default Windows location:** `%LOCALAPPDATA%\REKA\logs\`
- **Portable / read-only fallback:** If a configured log directory is read-only or unwritable, `resolve_writable_log_dir()` automatically falls back to `%LOCALAPPDATA%\REKA\logs\` (and finally the OS temp directory) without crashing the application.
- **Format:** JSON Lines (`.log`), with UTC ISO-8601 timestamps, level, component, `app_version`, PID, event name, `error_code`, `diagnostic_id`, and redacted context.
- **Rotation & Retention:** Each log file rotates at **5 MB** into gzip-compressed archives under `logs/archives/`, retaining the **5 most recent archives** per stream. Lock errors on Windows never crash the host application.
- **Privacy & Redaction:** Passwords, Bearer/Basic tokens, API keys, cookies, database URL credentials, and personal user-home paths (`C:\Users\<name>\`) are automatically redacted before writing logs or exporting reports. Project databases and IFC model files are never included in diagnostic exports.

## Diagnostic Report Export & Optional Submission

- **Offline Export:** Available from both the Web **Diagnostics** workspace (`/diagnostics`) and the Launcher **Diagnostics** button (or any user-friendly error dialog). Produces `REKA-Diagnostic-Report-<timestamp>.zip` containing `manifest.json`, `report-summary.json`, `system-information.json`, `application-version.json`, `system-health.json`, `recent-errors.json`, and redacted `logs/`.
- **Consent-Gated Submission:** Remote submission is **disabled by default** and never sends data automatically. To enable an optional support receiver, set:
  ```powershell
  $env:REKA_ERROR_REPORT_URL = "https://your-support-endpoint.example/api/reports"
  ```
  Only `https://` URLs are accepted, and submission requires explicit user approval after reviewing the file preview.

## Launcher Terminal & High-DPI Controls

- **Line Wrapping:** Horizontal scrolling is disabled (`wrap="char"`); long paths, URLs, JSON payloads, and tracebacks wrap cleanly inside the viewport.
- **Font Zoom:** Hover over the Service Logs terminal and use **`Ctrl + Mouse Wheel`** to zoom (`7pt`–`22pt`), or **`Ctrl + 0`** to reset to `10pt`. Font size persists in `%LOCALAPPDATA%\REKA\launcher-settings.json`.
- **High-DPI Rendering:** `REKA-Launcher.exe` embeds a Per-Monitor V2 DPI-aware manifest and enables `SetProcessDpiAwarenessContext(-4)` + `tk scaling` synchronization for crisp rendering at 100%–200% Windows scaling.

# REKA Error Catalog Reference

> **Single Source of Truth:** [`shared/diagnostics/error-catalog.json`](../../shared/diagnostics/error-catalog.json)  
> **Schema Version:** `1` · **Catalog Version:** `0.3.1`

Every user-facing and operational error in REKA is mapped to a permanent, stable error code. Error codes never change meaning between releases and retired codes are never reused. Each individual occurrence receives its own unique UUID **Diagnostic ID** (`X-REKA-Diagnostic-ID`) for correlation across logs, UI dialogs, and diagnostic reports.

---

## Namespaces

| Prefix | Scope |
|---|---|
| `REKA-LAUNCH-xxx` | Windows Launcher startup, shutdown, runtime checks, manifest/junction security, unhandled crashes |
| `REKA-UPD-xxx` | Incremental & full updater (manifest fetch, archive security, SHA-256, Ed25519 signatures, rollback) |
| `REKA-API-xxx` | FastAPI backend availability, validation, domain conflicts, not-found, unexpected server errors |
| `REKA-NET-xxx` | Local port allocation, Next.js runtime API proxy connection & timeout failures |
| `REKA-DATA-xxx` | Database persistence transactions and IFC STEP parsing |
| `REKA-FS-xxx` | Local file storage containment security and filesystem permissions |
| `REKA-IMPORT-xxx` | IFC upload validation (size, empty file, ISO-10303-21 header) |
| `REKA-EXPORT-xxx` | Diagnostic ZIP report creation and optional HTTPS submission |
| `REKA-UI-xxx` | Next.js / React rendering and runtime Error Boundary failures |
| `REKA-CONFIG-xxx` | Invalid ports, URLs, or environment variable settings |

---

## Error Definitions (26 Active Codes)

| Code | Component | Severity | Title | Retryable | Support | Recommended Recovery |
|---|---|---|---|---|---|---|
| `REKA-LAUNCH-001` | `launcher` | `error` | Launcher startup failure | Yes | No | Check the Service Logs panel for details, ensure no firewall blocks localhost, and try clicking Start again. |
| `REKA-LAUNCH-002` | `launcher` | `error` | Unsafe internal file link | No | Yes | Re-extract a clean copy of the REKA Portable archive or download the latest verified release. |
| `REKA-LAUNCH-003` | `launcher` | `error` | Missing local runtime | No | No | Ensure you extracted the entire REKA Portable zip folder (do not run from inside the zip viewer). |
| `REKA-LAUNCH-004` | `launcher` | `warning` | Service shutdown warning | Yes | No | Refresh service status and verify whether any REKA service is still running. |
| `REKA-LAUNCH-005` | `launcher` | `critical` | Unexpected launcher error | Yes | Yes | Export a Diagnostic Report and restart the REKA Launcher. |
| `REKA-UPD-001` | `updater` | `error` | Invalid or unreachable update manifest | Yes | No | Check your internet connection and click Check Again, or use Apply Local Patch for offline updates. |
| `REKA-UPD-002` | `updater` | `error` | Unsafe update archive path | No | Yes | Do not install this archive. Download the official release directly from GitHub Releases. |
| `REKA-UPD-003` | `updater` | `error` | Update integrity check failed | Yes | No | Retry the download. If the error repeats, download the full release package manually. |
| `REKA-UPD-004` | `updater` | `error` | Digital signature verification failed | No | Yes | Verify you are using an official REKA release channel before retrying. |
| `REKA-UPD-005` | `updater` | `error` | Update installation failed (rolled back) | Yes | No | Close any open REKA windows or services, then run the update again. |
| `REKA-API-001` | `api` | `error` | Backend API unavailable | Yes | No | Open the REKA Launcher and verify that API Service shows Running & healthy. |
| `REKA-API-002` | `api` | `warning` | Invalid request data | Yes | No | Review the highlighted fields and try submitting again. |
| `REKA-API-003` | `api` | `warning` | Requested item not found | No | No | Refresh the page or select an active project from the header switcher. |
| `REKA-API-004` | `api` | `warning` | Conflicting operation or state | Yes | No | Wait for any active processing job to finish or use a new identifier/version label. |
| `REKA-API-005` | `api` | `error` | Unexpected backend error | Yes | Yes | Retry the operation. If it persists, export a Diagnostic Report from the Diagnostics Center. |
| `REKA-NET-001` | `network` | `error` | No available local port found | Yes | No | Close other local development servers or choose a different starting port in the Launcher. |
| `REKA-NET-002` | `network` | `error` | API proxy connection failed | Yes | No | Check the Launcher to ensure the API Service is running, then refresh the page. |
| `REKA-NET-003` | `network` | `warning` | API request timed out | Yes | No | Retry the operation. For very large IFC files, allow background processing to finish. |
| `REKA-DATA-001` | `database` | `error` | Database operation failed | Yes | Yes | Ensure the database file is not locked by another program and retry. |
| `REKA-DATA-002` | `ifc_parser` | `error` | IFC model parsing failed | No | No | Verify the file is a valid IFC2x3 or IFC4 export with unique element GlobalIds and re-upload. |
| `REKA-FS-001` | `storage` | `error` | Storage path security violation | No | No | Use standard filenames without directory traversal characters. |
| `REKA-FS-002` | `storage` | `error` | File system permission error | Yes | No | Move REKA to a user-writable folder or check folder permissions. |
| `REKA-IMPORT-001` | `ingestion` | `warning` | IFC upload rejected | Yes | No | Verify the file is a non-empty .ifc export within the configured size limit and try again. |
| `REKA-EXPORT-001` | `diagnostics` | `error` | Diagnostic report export failed | Yes | No | Try exporting the report locally to a writable folder such as your Desktop or Documents. |
| `REKA-UI-001` | `frontend` | `error` | Workspace display error | Yes | No | Click Try Again to reload the workspace, or export a Diagnostic Report if the issue persists. |
| `REKA-CONFIG-001` | `config` | `error` | Invalid configuration | Yes | No | Verify your port numbers and environment settings, then try again. |

---

## Retired Codes

None yet (`retired_codes: []`).

---

## Governance Rules

1. Add new codes only in `shared/diagnostics/error-catalog.json` — both Python (`src/reka_core/diagnostics/catalog.py`) and TypeScript (`apps/web/lib/diagnostics/catalog.ts`) load this file directly.
2. Never change the semantic meaning of an existing code.
3. If an error condition is removed, move its code to `retired_codes` so automated tests (`tests/unit/test_diagnostics_and_symlinks.py`) enforce that it is never reused.
4. Keep `user_message` free of raw stack traces, local file paths, or secrets.

# REKA GitHub Release Update Manager

REKA includes an integrated, consent-first GitHub Release Update Manager inside the Windows Launcher (`launcher/reka_updater.py` and `launcher/reka_launcher.py`).

---

## 1. Repository & API Discovery

- **Official Repository:** `Ziad-Amr1/bim-project-intelligence` (discovered from `git remote -v`).
- **API Endpoints (GitHub REST API `2022-11-28`):**
  - **Stable Channel (default):** `GET https://api.github.com/repos/Ziad-Amr1/bim-project-intelligence/releases/latest` (automatically excludes drafts and prereleases).
  - **Preview Channel (optional):** `GET https://api.github.com/repos/Ziad-Amr1/bim-project-intelligence/releases?per_page=20` (filters out drafts, selects highest SemVer including prereleases).
- **No Embedded Credentials:** Public repositories use unauthenticated read-only requests. No GitHub Personal Access Token or private signing key is ever embedded in `REKA-Launcher.exe`. For a private repository, releases would need a dedicated authenticated release proxy or user-provided OAuth flow.
- **Caching & Rate Limits:** Conditional `If-None-Match` (ETag) requests are cached in `%LOCALAPPDATA%\REKA\github-release-cache.json`. HTTP `304 Not Modified` reuses cached metadata without consuming rate-limit quota. HTTP `403`/`429` surfaces a clear wait time. Offline conditions never block REKA from starting.

---

## 2. Update State Machine

Explicit states tracked in `UpdateState` and reflected in the Launcher UI:

`IDLE` → `CHECKING` → `UP_TO_DATE` | `UPDATE_AVAILABLE` → `DOWNLOADING` → `VERIFYING` → `READY_TO_INSTALL` → `INSTALLING` → `RESTART_REQUIRED` (plus `FAILED` and `CANCELLED`).

---

## 3. Incremental Patch Selection & Fallback

Asset naming conventions (`win-x64` / `win-arm64`):
- **Preferred Incremental Patch:** `REKA-Patch-<installed>-to-<target>-win-x64.zip`
- **Full Package Fallback:** `REKA-Portable-<target>-win-x64.zip`
- **Optional Signed Manifest:** `update-manifest.json`

The updater matches the exact installed source version, verifies target version and Windows architecture, compares sizes, and chooses the smallest compatible verified package. It never applies a patch built for a different source version.

---

## 4. Security & Integrity Verification

1. **HTTPS & Allowed Hosts:** Remote downloads enforce HTTPS and validate that both the initial URL and any redirect target belong to allowed GitHub release hosts (`github.com`, `api.github.com`, `objects.githubusercontent.com`, `release-assets.githubusercontent.com`, `github-releases.githubusercontent.com`, `codeload.github.com`).
2. **SHA-256 Verification:** Verified against `update-manifest.json` or GitHub's release asset `digest` (`sha256:...`) field. Corrupted or incomplete files are deleted immediately.
3. **Ed25519 Manifest Signatures:** Supported via `verify_manifest_signature()`. The private signing key is stored **only** in CI secrets (`REKA_UPDATE_SIGNING_KEY_B64` in `.github/workflows/release.yml`), never in the repository or executable. *Deployment prerequisite:* provision `REKA_UPDATE_SIGNING_KEY_B64` in GitHub Actions secrets and distribute the corresponding public key (`REKA_UPDATE_PUBLIC_KEY_B64`) before enforcing `require_signature=True` in production.
4. **Archive & Path Safety:** Every ZIP entry is validated with `safe_relative_path()` (blocking `..` traversal, absolute/UNC paths, and protected user paths: `Archive/`, `data/`, `logs/`, `storage/`, `reka.db`, `state.json`, `launcher-settings.json`).
5. **Disk Space & Atomic Rollback:** Checks free disk space (`>= max(2 × size, 100 MB)`) before downloading. Backups are created before replacement and automatically restored on any failure. Running `REKA-Launcher.exe` uses a detached deferred-swap helper after exit.

---

## 5. User Consent & Settings

Persisted in `launcher-settings.json`:
- `auto_check_updates` (default `true`): checks asynchronously on startup after the UI is usable, never downloads or installs automatically.
- `update_channel` (default `"stable"`): `"stable"` or `"preview"`.
- `postponed_version` & `postpone_until`: set when the user clicks **Remind Me Later** (24-hour quiet window).

---

## 6. Release Publishing Workflow

See [`.github/workflows/release.yml`](../../.github/workflows/release.yml). Triggered explicitly via `workflow_dispatch` with `version`, optional `from_version`, and `prerelease` flag. It builds via `.\scripts\build-windows-package.ps1 -Mode Release`, optionally signs `update-manifest.json`, and uploads all release artifacts to GitHub Releases.

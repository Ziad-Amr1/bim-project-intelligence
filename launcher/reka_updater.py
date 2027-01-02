"""REKA Safe Incremental Updater Engine.

Provides:
- SemVer + pre-release version comparison
- Update manifest fetching & optional Ed25519 digital signature verification
- Streaming downloads with progress reporting & strict SHA-256 verification
- Path-traversal protection & user-data protection (never touches %LOCALAPPDATA%\\REKA)
- Atomic file replacement with automatic rollback on any failure
- Safe deferred self-swap for a running REKA-Launcher.exe on Windows
"""

from __future__ import annotations

import base64
import enum
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

DEFAULT_REPO = "Ziad-Amr1/bim-project-intelligence"
DEFAULT_MANIFEST_URL = (
    f"https://github.com/{DEFAULT_REPO}/releases/latest/download/update-manifest.json"
)
GITHUB_API_BASE = "https://api.github.com"
ALLOWED_GITHUB_HOSTS = frozenset(
    {
        "github.com",
        "api.github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
        "github-releases.githubusercontent.com",
        "codeload.github.com",
    }
)
CHUNK_SIZE = 65536
MIN_DISK_HEADROOM_BYTES = 100 * 1024 * 1024  # 100 MB minimum free space headroom
PROTECTED_USER_NAMES = frozenset({"reka.db", "reka.db-wal", "reka.db-shm", "state.json", "launcher-settings.json"})
PROTECTED_TOP_DIRS = frozenset({"storage", "logs", "archive", "data", ".reka-update-staging", ".reka-update-backup"})

_SEMVER_RE = re.compile(
    r"^v?(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)"
    r"(?:-(?P<pre>[0-9A-Za-z.-]+))?"
    r"(?:\+[0-9A-Za-z.-]+)?$"
)
_PATCH_ASSET_RE = re.compile(
    r"^REKA-Patch-(?P<from>[^/\\]+)-to-(?P<to>[^/\\]+)-win-(?P<arch>x64|arm64)\.zip$",
    re.IGNORECASE,
)
_FULL_ASSET_RE = re.compile(
    r"^REKA-Portable-(?P<to>[^/\\]+)-win-(?P<arch>x64|arm64)\.zip$",
    re.IGNORECASE,
)


class UpdateState(str, enum.Enum):
    IDLE = "IDLE"
    CHECKING = "CHECKING"
    UP_TO_DATE = "UP_TO_DATE"
    UPDATE_AVAILABLE = "UPDATE_AVAILABLE"
    DOWNLOADING = "DOWNLOADING"
    VERIFYING = "VERIFYING"
    READY_TO_INSTALL = "READY_TO_INSTALL"
    INSTALLING = "INSTALLING"
    RESTART_REQUIRED = "RESTART_REQUIRED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class UpdateError(RuntimeError):
    """Base error for update check, download, or installation failures."""


class UpdateSecurityError(UpdateError):
    """Raised on SHA-256 mismatch, signature failure, insecure URL, or path traversal."""


class UpdateApplyError(UpdateError):
    """Raised when applying an update fails (after automatic rollback)."""


class UpdateCancelledError(UpdateError):
    """Raised when the user cancels an in-flight download."""


class UpdateRateLimitError(UpdateError):
    """Raised when GitHub API rate limiting blocks a release check."""


class UpdateInsufficientSpaceError(UpdateError):
    """Raised when target drive lacks sufficient free disk space."""


@dataclass(frozen=True)
class UpdateArtifact:
    kind: str  # "patch" | "full"
    filename: str
    url: str
    size_bytes: int
    sha256: str
    from_version: str | None = None
    to_version: str = ""
    file_count: int | None = None
    deleted_files: tuple[str, ...] = ()
    arch: str = "x64"


@dataclass(frozen=True)
class UpdateCheckResult:
    current_version: str
    latest_version: str
    update_available: bool
    release_date: str
    release_notes: str
    release_notes_url: str
    signature_status: str  # "verified" | "unsigned" | "unverified_no_crypto"
    artifact: UpdateArtifact | None = None
    full_size_bytes: int = 0
    release_title: str = ""
    channel: str = "stable"
    is_prerelease: bool = False
    from_cache: bool = False
    state: UpdateState = UpdateState.UP_TO_DATE

    @property
    def savings_percent(self) -> int:
        if (
            self.artifact is None
            or self.artifact.kind != "patch"
            or self.full_size_bytes <= 0
            or self.artifact.size_bytes >= self.full_size_bytes
        ):
            return 0
        return max(0, min(99, round((1.0 - self.artifact.size_bytes / self.full_size_bytes) * 100)))


@dataclass
class UpdateApplyResult:
    from_version: str
    to_version: str
    files_updated: int
    files_deleted: int
    backup_dir: Path
    deferred_launcher_swap: Path | None = None
    rolled_back: bool = False


# ------------------------------------------------------------ version compare


def parse_version(raw: str) -> tuple[int, int, int, int, tuple[tuple[int, int | str], ...]]:
    """Parse SemVer with pre-release into a comparable tuple.

    Final releases (flag=1) sort higher than pre-releases (flag=0) of the same major.minor.patch.
    """
    m = _SEMVER_RE.match((raw or "").strip())
    if not m:
        raise ValueError(f"Invalid semantic version string: {raw!r}")
    major = int(m.group("major"))
    minor = int(m.group("minor"))
    patch = int(m.group("patch"))
    pre = m.group("pre")
    if not pre:
        return (major, minor, patch, 1, ())
    parts: list[tuple[int, int | str]] = []
    for token in pre.split("."):
        if token.isdigit():
            parts.append((0, int(token)))
        else:
            parts.append((1, token.lower()))
    return (major, minor, patch, 0, tuple(parts))


def compare_versions(a: str, b: str) -> int:
    pa, pb = parse_version(a), parse_version(b)
    return -1 if pa < pb else (1 if pa > pb else 0)


def is_newer_version(candidate: str, current: str) -> bool:
    return compare_versions(candidate, current) > 0


# ----------------------------------------------------------- hashing & safety


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(CHUNK_SIZE)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def canonical_manifest_bytes(manifest: dict) -> bytes:
    """Deterministic UTF-8 JSON representation excluding the 'signature' field."""
    payload = {k: v for k, v in manifest.items() if k != "signature"}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def verify_manifest_signature(
    manifest: dict,
    *,
    public_key_b64: str | None = None,
    require_signature: bool = False,
) -> str:
    """Verify optional Ed25519 manifest signature.

    Returns: 'verified', 'unsigned', or 'unverified_no_crypto'.
    Raises UpdateSecurityError on invalid signature or missing required signature.
    """
    sig_block = manifest.get("signature")
    if not sig_block or not isinstance(sig_block, dict) or not sig_block.get("signature_b64"):
        if require_signature:
            raise UpdateSecurityError("Update manifest is unsigned, but signature verification is required.")
        return "unsigned"

    pub_b64 = public_key_b64 or os.environ.get("REKA_UPDATE_PUBLIC_KEY_B64") or ""
    if not pub_b64:
        if require_signature:
            raise UpdateSecurityError("No trusted public key configured to verify manifest signature.")
        return "unsigned"

    algo = str(sig_block.get("algorithm") or "").lower()
    if algo != "ed25519":
        raise UpdateSecurityError(f"Unsupported manifest signature algorithm: {algo!r}")

    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError:
        if require_signature:
            raise UpdateSecurityError(
                "Manifest signature verification requires the 'cryptography' package."
            )
        return "unverified_no_crypto"

    try:
        pub_bytes = base64.b64decode(pub_b64)
        sig_bytes = base64.b64decode(str(sig_block["signature_b64"]))
        pub = Ed25519PublicKey.from_public_bytes(pub_bytes)
        pub.verify(sig_bytes, canonical_manifest_bytes(manifest))
        return "verified"
    except Exception as exc:
        raise UpdateSecurityError(f"Manifest digital signature verification failed: {exc}") from exc


def safe_relative_path(raw: str) -> str:
    """Normalize and validate an update file path; block traversal and user-data overwrites."""
    if not raw or not str(raw).strip():
        raise UpdateSecurityError("Empty path in update archive")
    norm = str(raw).strip().replace("\\", "/")
    if norm.startswith("/") or (len(norm) >= 2 and norm[1] == ":" and norm[0].isalpha()):
        raise UpdateSecurityError(f"Absolute path not allowed in update: {raw!r}")
    if "\x00" in norm:
        raise UpdateSecurityError("NUL byte not allowed in update path")

    pure = PurePosixPath(norm)
    parts = [p for p in pure.parts if p not in {"", "."}]
    if not parts or any(p == ".." for p in parts):
        raise UpdateSecurityError(f"Path traversal blocked in update: {raw!r}")

    top = parts[0].lower()
    if top in PROTECTED_TOP_DIRS or parts[-1].lower() in PROTECTED_USER_NAMES:
        raise UpdateSecurityError(f"Refusing to modify protected user/runtime path: {raw!r}")
    return "/".join(parts)


def _validate_source_url(source: str, *, allow_any_https: bool = True) -> tuple[bool, str]:
    """Return (is_local_file, resolved_source). Enforces HTTPS for remote URLs and optional GitHub host allowlist."""
    parsed = urllib.parse.urlparse(source)
    if parsed.scheme in ("", "file") or (len(source) >= 2 and source[1] == ":"):
        if parsed.scheme == "file":
            local_path = urllib.request.url2pathname(parsed.path)
        else:
            local_path = source
        return True, local_path
    if parsed.scheme.lower() != "https":
        raise UpdateSecurityError(f"Only HTTPS update URLs are allowed (got {parsed.scheme!r})")
    host = (parsed.hostname or "").lower()
    if not allow_any_https and host not in ALLOWED_GITHUB_HOSTS:
        raise UpdateSecurityError(f"Download host {host!r} is not in allowed GitHub release hosts.")
    return False, source


def current_windows_arch() -> str:
    machine = (platform.machine() or "AMD64").lower()
    if "arm" in machine or "aarch64" in machine:
        return "arm64"
    return "x64"


def check_disk_space(dest_dir: Path, required_bytes: int) -> None:
    """Verify target drive has sufficient free space before downloading."""
    probe = dest_dir
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    usage = shutil.disk_usage(probe)
    needed = max(int(required_bytes) * 2, MIN_DISK_HEADROOM_BYTES)
    if usage.free < needed:
        raise UpdateInsufficientSpaceError(
            f"Insufficient disk space: need {needed / (1024 * 1024):.1f} MB free, "
            f"only {usage.free / (1024 * 1024):.1f} MB available."
        )


def _extract_github_digest(asset: dict) -> str:
    raw = str(asset.get("digest") or "").strip()
    if raw.lower().startswith("sha256:"):
        digest = raw.split(":", 1)[1].strip().lower()
        if len(digest) == 64 and all(c in "0123456789abcdef" for c in digest):
            return digest
    return ""


def _normalize_tag_version(tag: str) -> str:
    s = (tag or "").strip()
    return s[1:] if s.lower().startswith("v") else s


def _select_best_artifact_from_github_assets(
    assets: list[dict],
    *,
    current_version: str,
    target_version: str,
    arch: str = "x64",
    manifest: dict | None = None,
    manifest_source: str = "",
) -> tuple[UpdateArtifact | None, int]:
    """Select the smallest compatible update artifact (exact incremental patch preferred over full package)."""
    candidates: list[UpdateArtifact] = []
    full_size = 0

    # 1. Inspect manifest entries if a verified update-manifest.json was attached
    if manifest:
        full_pkg = manifest.get("full_package") or {}
        if full_pkg.get("url") and full_pkg.get("sha256"):
            fname = str(full_pkg.get("filename") or "")
            m_full = _FULL_ASSET_RE.match(fname)
            if not m_full or m_full.group("arch").lower() == arch.lower():
                full_size = int(full_pkg.get("size_bytes") or 0)
                candidates.append(
                    UpdateArtifact(
                        kind="full",
                        filename=fname,
                        url=_resolve_artifact_url(str(full_pkg["url"]), manifest_source),
                        size_bytes=full_size,
                        sha256=str(full_pkg["sha256"]).lower().strip(),
                        from_version=current_version,
                        to_version=target_version,
                        arch=arch,
                    )
                )
        for patch in manifest.get("patches") or []:
            p_from = _normalize_tag_version(str(patch.get("from_version") or ""))
            p_to = _normalize_tag_version(str(patch.get("to_version") or target_version))
            fname = str(patch.get("filename") or "")
            m_patch = _PATCH_ASSET_RE.match(fname)
            if m_patch and m_patch.group("arch").lower() != arch.lower():
                continue
            if p_from == _normalize_tag_version(current_version) and p_to == _normalize_tag_version(target_version):
                if patch.get("url") and patch.get("sha256"):
                    candidates.append(
                        UpdateArtifact(
                            kind="patch",
                            filename=fname,
                            url=_resolve_artifact_url(str(patch["url"]), manifest_source),
                            size_bytes=int(patch.get("size_bytes") or 0),
                            sha256=str(patch["sha256"]).lower().strip(),
                            from_version=current_version,
                            to_version=target_version,
                            file_count=int(patch["file_count"]) if patch.get("file_count") is not None else None,
                            deleted_files=tuple(patch.get("deleted_files") or ()),
                            arch=arch,
                        )
                    )

    # 2. Inspect GitHub release assets directly (uses GitHub's sha256 digest when available)
    by_name = {str(a.get("name") or ""): a for a in assets if isinstance(a, dict)}
    for name, asset in by_name.items():
        dl_url = str(asset.get("browser_download_url") or "")
        if not dl_url:
            continue
        size = int(asset.get("size") or 0)
        digest = _extract_github_digest(asset)

        m_patch = _PATCH_ASSET_RE.match(name)
        if m_patch:
            if (
                m_patch.group("arch").lower() == arch.lower()
                and _normalize_tag_version(m_patch.group("from")) == _normalize_tag_version(current_version)
                and _normalize_tag_version(m_patch.group("to")) == _normalize_tag_version(target_version)
            ):
                if not any(c.kind == "patch" and c.filename == name for c in candidates):
                    candidates.append(
                        UpdateArtifact(
                            kind="patch",
                            filename=name,
                            url=dl_url,
                            size_bytes=size,
                            sha256=digest,
                            from_version=current_version,
                            to_version=target_version,
                            arch=arch,
                        )
                    )
            continue

        m_full = _FULL_ASSET_RE.match(name)
        if m_full and m_full.group("arch").lower() == arch.lower():
            if _normalize_tag_version(m_full.group("to")) == _normalize_tag_version(target_version):
                full_size = max(full_size, size)
                if not any(c.kind == "full" and c.filename == name for c in candidates):
                    candidates.append(
                        UpdateArtifact(
                            kind="full",
                            filename=name,
                            url=dl_url,
                            size_bytes=size,
                            sha256=digest,
                            from_version=current_version,
                            to_version=target_version,
                            arch=arch,
                        )
                    )

    if not candidates:
        return None, full_size

    # Prefer compatible verified-digest patch; if both patch & full exist, pick smallest compatible
    patches = [c for c in candidates if c.kind == "patch"]
    fulls = [c for c in candidates if c.kind == "full"]
    if patches:
        best_patch = min(patches, key=lambda c: (0 if c.sha256 else 1, c.size_bytes or 10**12))
        if not fulls or best_patch.size_bytes == 0 or best_patch.size_bytes <= min(f.size_bytes or 10**12 for f in fulls):
            return best_patch, full_size
    if fulls:
        best_full = min(fulls, key=lambda c: (0 if c.sha256 else 1, c.size_bytes or 10**12))
        return best_full, full_size
    return candidates[0], full_size


def discover_github_release(
    current_version: str,
    *,
    repo: str = DEFAULT_REPO,
    channel: str = "stable",
    arch: str | None = None,
    cache_path: Path | None = None,
    public_key_b64: str | None = None,
    require_signature: bool = False,
    timeout: float = 12.0,
    http_get_fn: Callable[[str, dict[str, str], float], tuple[int, dict[str, str], bytes]] | None = None,
) -> UpdateCheckResult:
    """Discover published GitHub Releases via the official GitHub REST API.

    - Stable channel (default): /repos/{repo}/releases/latest (excludes drafts & prereleases).
    - Preview channel: /repos/{repo}/releases?per_page=20 (excludes drafts, picks highest SemVer).
    - Supports ETag conditional requests (304 Not Modified) and local metadata caching.
    - Never embeds or requires private GitHub tokens for public repositories.
    """
    chan = "preview" if (channel or "stable").lower() == "preview" else "stable"
    target_arch = arch or current_windows_arch()
    endpoint = (
        f"{GITHUB_API_BASE}/repos/{repo}/releases/latest"
        if chan == "stable"
        else f"{GITHUB_API_BASE}/repos/{repo}/releases?per_page=20"
    )

    cached_data: dict = {}
    if cache_path and cache_path.is_file():
        try:
            cached_data = json.loads(cache_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cached_data = {}

    cache_key = f"{repo}:{chan}"
    prev_entry = cached_data.get(cache_key) if isinstance(cached_data, dict) else None
    headers = {
        "User-Agent": "REKA-Launcher-Updater/1.0",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if isinstance(prev_entry, dict) and prev_entry.get("etag"):
        headers["If-None-Match"] = str(prev_entry["etag"])

    def _default_get(url: str, req_headers: dict[str, str], t: float) -> tuple[int, dict[str, str], bytes]:
        _validate_source_url(url, allow_any_https=False)
        req = urllib.request.Request(url, headers=req_headers)
        try:
            with urllib.request.urlopen(req, timeout=t) as resp:
                return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
        except urllib.error.HTTPError as he:
            return he.code, {k.lower(): v for k, v in (he.headers.items() if he.headers else [])}, he.read()

    getter = http_get_fn or _default_get
    from_cache = False
    try:
        status_code, resp_headers, raw_body = getter(endpoint, headers, timeout)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpdateError(f"Could not reach GitHub Releases (offline or timed out): {exc}") from exc

    if status_code == 304 and isinstance(prev_entry, dict) and "payload" in prev_entry:
        payload_obj = prev_entry["payload"]
        from_cache = True
    elif status_code == 404:
        return UpdateCheckResult(
            current_version=current_version,
            latest_version=current_version,
            update_available=False,
            release_date="",
            release_notes="No published GitHub Releases found for this channel yet.",
            release_notes_url=f"https://github.com/{repo}/releases",
            signature_status="unsigned",
            artifact=None,
            full_size_bytes=0,
            release_title="No releases published",
            channel=chan,
            is_prerelease=False,
            from_cache=False,
            state=UpdateState.UP_TO_DATE,
        )
    elif status_code in (403, 429):
        reset_ts = resp_headers.get("x-ratelimit-reset")
        msg = "GitHub API rate limit exceeded. Please try again later."
        if reset_ts and reset_ts.isdigit():
            wait_min = max(1, int((int(reset_ts) - time.time()) / 60))
            msg = f"GitHub API rate limit exceeded. Try again in ~{wait_min} minute(s)."
        raise UpdateRateLimitError(msg)
    elif status_code != 200:
        raise UpdateError(f"GitHub Releases API returned HTTP {status_code}.")
    else:
        try:
            payload_obj = json.loads(raw_body.decode("utf-8"))
        except ValueError as exc:
            raise UpdateError(f"Invalid JSON from GitHub Releases API: {exc}") from exc
        if cache_path:
            try:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cached_data[cache_key] = {
                    "etag": resp_headers.get("etag", ""),
                    "checked_at": time.time(),
                    "payload": payload_obj,
                }
                cache_path.write_text(json.dumps(cached_data, indent=2), encoding="utf-8")
            except OSError:
                pass

    # Pick the best published release according to channel & SemVer
    selected_rel: dict | None = None
    if chan == "stable":
        if isinstance(payload_obj, dict) and not payload_obj.get("draft") and not payload_obj.get("prerelease"):
            selected_rel = payload_obj
    else:
        releases = payload_obj if isinstance(payload_obj, list) else []
        valid: list[tuple[tuple, dict]] = []
        for rel in releases:
            if not isinstance(rel, dict) or rel.get("draft"):
                continue
            tag = _normalize_tag_version(str(rel.get("tag_name") or ""))
            try:
                parsed = parse_version(tag)
            except ValueError:
                continue
            valid.append((parsed, rel))
        if valid:
            valid.sort(key=lambda pair: pair[0], reverse=True)
            selected_rel = valid[0][1]

    if selected_rel is None:
        return UpdateCheckResult(
            current_version=current_version,
            latest_version=current_version,
            update_available=False,
            release_date="",
            release_notes="No compatible published release found.",
            release_notes_url=f"https://github.com/{repo}/releases",
            signature_status="unsigned",
            artifact=None,
            full_size_bytes=0,
            release_title="Up to date",
            channel=chan,
            is_prerelease=False,
            from_cache=from_cache,
            state=UpdateState.UP_TO_DATE,
        )

    latest_ver = _normalize_tag_version(str(selected_rel.get("tag_name") or ""))
    try:
        available = is_newer_version(latest_ver, current_version)
    except ValueError as exc:
        raise UpdateError(f"Release tag {selected_rel.get('tag_name')!r} is not a valid SemVer version.") from exc

    assets = selected_rel.get("assets") or []
    release_title = str(selected_rel.get("name") or f"REKA v{latest_ver}")
    release_date = str(selected_rel.get("published_at") or "")[:10]
    release_notes = str(selected_rel.get("body") or "")
    release_url = str(selected_rel.get("html_url") or f"https://github.com/{repo}/releases/tag/v{latest_ver}")
    is_pre = bool(selected_rel.get("prerelease"))

    # Fetch update-manifest.json if attached to the release
    manifest_obj: dict | None = None
    manifest_url = ""
    sig_status = "unsigned"
    for asset in assets:
        if isinstance(asset, dict) and str(asset.get("name") or "").lower() == "update-manifest.json":
            manifest_url = str(asset.get("browser_download_url") or "")
            break

    if available and manifest_url:
        try:
            m_status, _, m_body = getter(
                manifest_url,
                {"User-Agent": "REKA-Launcher-Updater/1.0", "Accept": "application/json"},
                timeout,
            )
            if m_status == 200:
                manifest_obj = json.loads(m_body.decode("utf-8"))
                sig_status = verify_manifest_signature(
                    manifest_obj,
                    public_key_b64=public_key_b64,
                    require_signature=require_signature,
                )
        except UpdateSecurityError:
            raise
        except Exception:
            manifest_obj = None
    elif available and require_signature:
        raise UpdateSecurityError(
            "Release does not include a signed update-manifest.json, and signature verification is required."
        )

    artifact: UpdateArtifact | None = None
    full_size = 0
    if available:
        artifact, full_size = _select_best_artifact_from_github_assets(
            assets,
            current_version=current_version,
            target_version=latest_ver,
            arch=target_arch,
            manifest=manifest_obj,
            manifest_source=manifest_url,
        )

    return UpdateCheckResult(
        current_version=current_version,
        latest_version=latest_ver,
        update_available=available,
        release_date=release_date,
        release_notes=release_notes or (manifest_obj.get("release_notes_summary", "") if manifest_obj else ""),
        release_notes_url=release_url,
        signature_status=sig_status,
        artifact=artifact,
        full_size_bytes=full_size,
        release_title=release_title,
        channel=chan,
        is_prerelease=is_pre,
        from_cache=from_cache,
        state=UpdateState.UPDATE_AVAILABLE if available else UpdateState.UP_TO_DATE,
    )


def _resolve_artifact_url(artifact_url: str, manifest_source: str) -> str:
    parsed = urllib.parse.urlparse(artifact_url)
    if parsed.scheme in ("https", "http", "file") or (len(artifact_url) >= 2 and artifact_url[1] == ":"):
        return artifact_url
    is_local, local_manifest = _validate_source_url(manifest_source)
    if is_local:
        return str((Path(local_manifest).resolve().parent / artifact_url).resolve())
    return urllib.parse.urljoin(manifest_source, artifact_url)


# ------------------------------------------------------------ manifest & check


def fetch_manifest(manifest_source: str | None = None, timeout: float = 15.0) -> tuple[dict, str]:
    source = manifest_source or os.environ.get("REKA_UPDATE_MANIFEST_URL") or DEFAULT_MANIFEST_URL
    is_local, resolved = _validate_source_url(source)
    try:
        if is_local:
            raw = Path(resolved).read_text(encoding="utf-8")
        else:
            req = urllib.request.Request(
                resolved,
                headers={"User-Agent": "REKA-Updater/1.0", "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status != 200:
                    raise UpdateError(f"Update manifest returned HTTP {resp.status}")
                raw = resp.read().decode("utf-8")
        data = json.loads(raw)
    except UpdateError:
        raise
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise UpdateError(f"Could not fetch update manifest: {exc}") from exc

    if not isinstance(data, dict) or "latest_version" not in data:
        raise UpdateError("Malformed update-manifest.json: missing 'latest_version'")
    return data, source


def check_for_updates(
    current_version: str,
    manifest_source: str | None = None,
    *,
    public_key_b64: str | None = None,
    require_signature: bool = False,
) -> UpdateCheckResult:
    manifest, source = fetch_manifest(manifest_source)
    sig_status = verify_manifest_signature(
        manifest,
        public_key_b64=public_key_b64,
        require_signature=require_signature,
    )

    latest = str(manifest["latest_version"]).strip()
    available = is_newer_version(latest, current_version)
    release_date = str(manifest.get("release_date") or "")
    release_notes = str(manifest.get("release_notes_summary") or manifest.get("release_notes") or "")
    release_notes_url = str(manifest.get("release_notes_url") or "")

    full_pkg = manifest.get("full_package") or {}
    full_size = int(full_pkg.get("size_bytes") or 0)

    selected: UpdateArtifact | None = None
    if available:
        for patch in manifest.get("patches") or []:
            if str(patch.get("from_version") or "").strip() == current_version.strip():
                selected = UpdateArtifact(
                    kind="patch",
                    filename=str(patch["filename"]),
                    url=_resolve_artifact_url(str(patch["url"]), source),
                    size_bytes=int(patch.get("size_bytes") or 0),
                    sha256=str(patch["sha256"]).lower().strip(),
                    from_version=current_version,
                    to_version=latest,
                    file_count=int(patch["file_count"]) if patch.get("file_count") is not None else None,
                    deleted_files=tuple(patch.get("deleted_files") or ()),
                )
                break
        if selected is None and full_pkg.get("url") and full_pkg.get("sha256"):
            selected = UpdateArtifact(
                kind="full",
                filename=str(full_pkg["filename"]),
                url=_resolve_artifact_url(str(full_pkg["url"]), source),
                size_bytes=full_size,
                sha256=str(full_pkg["sha256"]).lower().strip(),
                from_version=current_version,
                to_version=latest,
            )

    return UpdateCheckResult(
        current_version=current_version,
        latest_version=latest,
        update_available=available,
        release_date=release_date,
        release_notes=release_notes,
        release_notes_url=release_notes_url,
        signature_status=sig_status,
        artifact=selected,
        full_size_bytes=full_size,
    )


# --------------------------------------------------- download, apply, rollback


ProgressCallback = Callable[[str, int, str], None]


def download_artifact(
    artifact: UpdateArtifact,
    dest_path: Path,
    on_progress: ProgressCallback | None = None,
    timeout: float = 60.0,
    *,
    cancel_event: threading.Event | None = None,
    enforce_github_hosts: bool = False,
    require_sha256: bool = False,
) -> Path:
    if require_sha256 and not artifact.sha256:
        raise UpdateSecurityError(
            f"Refusing to download {artifact.filename}: no trusted SHA-256 digest is available."
        )
    is_local, resolved = _validate_source_url(artifact.url, allow_any_https=not enforce_github_hosts)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if artifact.size_bytes > 0:
        check_disk_space(dest_path.parent, artifact.size_bytes)

    tmp_path = dest_path.with_suffix(dest_path.suffix + ".part")
    started_at = time.monotonic()

    def _check_cancel() -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise UpdateCancelledError("Download cancelled by user.")

    def _emit(pct: int, detail: str) -> None:
        if on_progress:
            on_progress("Downloading", pct, detail)

    def _fmt_speed(done_bytes: int) -> str:
        elapsed = max(0.05, time.monotonic() - started_at)
        mb_s = (done_bytes / (1024 * 1024)) / elapsed
        return f"{mb_s:.1f} MB/s"

    try:
        if is_local:
            src = Path(resolved)
            total = src.stat().st_size
            copied = 0
            with open(src, "rb") as fin, open(tmp_path, "wb") as fout:
                while True:
                    _check_cancel()
                    chunk = fin.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    fout.write(chunk)
                    copied += len(chunk)
                    pct = min(100, int((copied / total) * 100)) if total else 100
                    _emit(pct, f"{copied / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} MB · {_fmt_speed(copied)}")
        else:
            req = urllib.request.Request(resolved, headers={"User-Agent": "REKA-Launcher-Updater/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp_path, "wb") as fout:
                # Validate final redirect destination as well
                final_url = resp.geturl() or resolved
                _validate_source_url(final_url, allow_any_https=not enforce_github_hosts)
                if resp.status != 200:
                    raise UpdateError(f"Artifact download failed with HTTP {resp.status}")
                raw_len = resp.headers.get("Content-Length")
                total = int(raw_len) if (raw_len and raw_len.isdigit()) else int(artifact.size_bytes or 0)
                downloaded = 0
                while True:
                    _check_cancel()
                    chunk = resp.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    fout.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = min(100, int((downloaded / total) * 100))
                        _emit(pct, f"{downloaded / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} MB · {_fmt_speed(downloaded)}")
                    else:
                        # -1 signals unknown content length (indeterminate bar, never fake %)
                        _emit(-1, f"{downloaded / (1024 * 1024):.1f} MB downloaded · {_fmt_speed(downloaded)}")

        os.replace(tmp_path, dest_path)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise

    if on_progress:
        on_progress("Verifying", 100, "Verifying SHA-256 and package integrity…")

    actual_hash = sha256_file(dest_path)
    if artifact.sha256 and actual_hash != artifact.sha256.lower():
        try:
            dest_path.unlink()
        except OSError:
            pass
        raise UpdateSecurityError(
            f"SHA-256 verification failed for {artifact.filename} "
            f"(expected {artifact.sha256[:16]}…, got {actual_hash[:16]}…)"
        )
    verify_downloaded_archive(dest_path, current_version=artifact.from_version or "")
    return dest_path


def verify_downloaded_archive(archive_path: Path, *, current_version: str = "") -> dict:
    """Validate ZIP integrity, safe archive entry paths, and patch-manifest compatibility."""
    try:
        with zipfile.ZipFile(archive_path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise UpdateSecurityError(f"Corrupted ZIP entry detected: {bad}")
            patch_meta: dict = {}
            if "patch-manifest.json" in zf.namelist():
                patch_meta = json.loads(zf.read("patch-manifest.json").decode("utf-8"))
                from_ver = str(patch_meta.get("from_version") or "").strip()
                if current_version and from_ver and _normalize_tag_version(from_ver) != _normalize_tag_version(current_version):
                    raise UpdateSecurityError(
                        f"Incompatible patch base version: patch requires v{from_ver}, installed is v{current_version}."
                    )
            for info in zf.infolist():
                if info.is_dir() or info.filename == "patch-manifest.json":
                    continue
                safe_relative_path(info.filename)
            return patch_meta
    except UpdateError:
        raise
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        raise UpdateSecurityError(f"Malformed or invalid update archive: {exc}") from exc


def apply_patch_archive(
    archive_path: Path,
    install_dir: Path,
    *,
    current_version: str,
    expected_to_version: str = "",
    stop_services_fn: Callable[[], None] | None = None,
    running_exe_path: Path | None = None,
    on_progress: ProgressCallback | None = None,
) -> UpdateApplyResult:
    """Atomically extract, verify, back up, and apply a REKA patch zip with full rollback."""
    install_root = install_dir.resolve()
    staging_root = install_root / ".reka-update-staging"
    backup_root = install_root / ".reka-update-backup" / time.strftime("%Y%m%d-%H%M%S")

    if staging_root.exists():
        shutil.rmtree(staging_root, ignore_errors=True)
    staging_root.mkdir(parents=True, exist_ok=True)

    def _emit(phase: str, pct: int, detail: str) -> None:
        if on_progress:
            on_progress(phase, pct, detail)

    overwritten_backups: list[tuple[str, Path]] = []
    newly_added_files: list[Path] = []
    deferred_swap: Path | None = None
    running_exe_resolved = running_exe_path.resolve() if running_exe_path else None

    try:
        _emit("Extracting", 10, "Validating patch archive contents…")
        with zipfile.ZipFile(archive_path, "r") as zf:
            names = zf.namelist()
            patch_meta: dict = {}
            if "patch-manifest.json" in names:
                patch_meta = json.loads(zf.read("patch-manifest.json").decode("utf-8"))

            file_hashes: dict[str, str] = {
                k.replace("\\", "/"): str(v).lower()
                for k, v in (patch_meta.get("files") or {}).items()
            }
            deleted_files: list[str] = [
                safe_relative_path(p) for p in (patch_meta.get("deleted_files") or [])
            ]
            to_version = str(patch_meta.get("to_version") or expected_to_version or "")

            staged_files: list[tuple[str, Path]] = []
            for info in zf.infolist():
                if info.is_dir():
                    continue
                if info.filename == "patch-manifest.json":
                    continue
                rel = safe_relative_path(info.filename)
                staged_target = (staging_root / Path(*rel.split("/"))).resolve()
                if staging_root.resolve() not in staged_target.parents:
                    raise UpdateSecurityError(f"Staging escape blocked: {info.filename!r}")
                staged_target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src_f, open(staged_target, "wb") as dst_f:
                    shutil.copyfileobj(src_f, dst_f, CHUNK_SIZE)

                if file_hashes:
                    expected_h = file_hashes.get(rel)
                    if expected_h is None:
                        raise UpdateSecurityError(f"Unexpected unindexed file in patch: {rel}")
                    actual_h = sha256_file(staged_target)
                    if actual_h != expected_h:
                        raise UpdateSecurityError(f"Per-file SHA-256 mismatch for {rel}")
                staged_files.append((rel, staged_target))

        if stop_services_fn is not None:
            _emit("Stopping", 35, "Stopping running REKA services cleanly…")
            stop_services_fn()

        _emit("Backing up", 50, "Creating rollback snapshot of existing files…")
        backup_root.mkdir(parents=True, exist_ok=True)

        total_ops = max(1, len(staged_files) + len(deleted_files))
        done_ops = 0

        for rel, staged_file in staged_files:
            target = (install_root / Path(*rel.split("/"))).resolve()
            if install_root not in target.parents:
                raise UpdateSecurityError(f"Install path escape blocked: {rel}")
            target.parent.mkdir(parents=True, exist_ok=True)

            # Windows cannot overwrite a running .exe in place; stage .new for post-exit swap.
            if (
                running_exe_resolved is not None
                and target == running_exe_resolved
                and sys.platform.startswith("win")
            ):
                swap_target = target.with_name(target.name + ".new")
                shutil.copy2(staged_file, swap_target)
                newly_added_files.append(swap_target)
                deferred_swap = swap_target
            else:
                if target.exists():
                    bkp = backup_root / Path(*rel.split("/"))
                    bkp.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(target, bkp)
                    overwritten_backups.append((rel, bkp))
                else:
                    newly_added_files.append(target)
                os.replace(staged_file, target)

            done_ops += 1
            pct = 55 + int((done_ops / total_ops) * 40)
            _emit("Installing", min(95, pct), f"Updating {rel}")

        for rel in deleted_files:
            target = (install_root / Path(*rel.split("/"))).resolve()
            if install_root not in target.parents:
                raise UpdateSecurityError(f"Delete path escape blocked: {rel}")
            if target.is_file():
                bkp = backup_root / Path(*rel.split("/"))
                bkp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, bkp)
                overwritten_backups.append((rel, bkp))
                target.unlink()
            done_ops += 1

        _emit("Complete", 100, f"Updated to v{to_version or expected_to_version}")
        return UpdateApplyResult(
            from_version=current_version,
            to_version=to_version or expected_to_version,
            files_updated=len(staged_files),
            files_deleted=len(deleted_files),
            backup_dir=backup_root,
            deferred_launcher_swap=deferred_swap,
            rolled_back=False,
        )

    except Exception as exc:
        # Automatic atomic rollback
        _emit("Rolling back", 90, "Update failed — restoring previous version…")
        for added in reversed(newly_added_files):
            try:
                if added.exists():
                    added.unlink()
            except OSError:
                pass
        for rel, bkp in reversed(overwritten_backups):
            try:
                target = install_root / Path(*rel.split("/"))
                target.parent.mkdir(parents=True, exist_ok=True)
                if bkp.exists():
                    shutil.copy2(bkp, target)
            except OSError:
                pass
        raise UpdateApplyError(f"Update failed and was automatically rolled back: {exc}") from exc
    finally:
        if staging_root.exists():
            shutil.rmtree(staging_root, ignore_errors=True)


def spawn_deferred_launcher_swap(
    current_exe: Path,
    new_exe: Path,
    wait_pid: int,
) -> None:
    """Spawn a detached Windows helper that swaps REKA-Launcher.exe after exit and relaunches it."""
    if not sys.platform.startswith("win"):
        return
    script = tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".cmd",
        prefix="reka-swap-",
        delete=False,
        encoding="utf-8",
    )
    exe_str = str(current_exe.resolve())
    new_str = str(new_exe.resolve())
    bak_str = exe_str + ".bak"
    script.write(
        "@echo off\n"
        "setlocal\n"
        f":waitloop\n"
        f'tasklist /FI "PID eq {int(wait_pid)}" /NH | findstr /C:"{int(wait_pid)}" >nul\n'
        "if not errorlevel 1 (\n"
        "  timeout /t 1 /nobreak >nul\n"
        "  goto waitloop\n"
        ")\n"
        f'copy /Y "{exe_str}" "{bak_str}" >nul 2>&1\n'
        f'move /Y "{new_str}" "{exe_str}" >nul 2>&1\n'
        "if errorlevel 1 (\n"
        f'  copy /Y "{bak_str}" "{exe_str}" >nul 2>&1\n'
        ") else (\n"
        f'  del /F /Q "{bak_str}" >nul 2>&1\n'
        ")\n"
        f'start "" "{exe_str}"\n'
        'del /F /Q "%~f0"\n'
    )
    script.close()
    subprocess.Popen(
        ["cmd.exe", "/d", "/c", script.name],
        creationflags=0x08000000 | 0x00000200,  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

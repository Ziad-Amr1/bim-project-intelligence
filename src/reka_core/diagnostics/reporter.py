"""Diagnostic Report ZIP generation, preview, and consent-gated HTTPS submission."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any
from uuid import uuid4
import zipfile

from reka_core.diagnostics.logging_setup import read_recent_errors, resolve_writable_log_dir
from reka_core.diagnostics.redaction import redact_mapping, redact_text, safe_environment_snapshot

ALLOWED_LOG_FILES = (
    "application.log",
    "errors.log",
    "updater.log",
    "backend.log",
    "frontend.log",
    "launcher.log",
    "crash.log",
    "api.log",
    "web.log",
)
MAX_LOG_TAIL_BYTES = 256 * 1024  # 256 KB per log file in exported report


class DiagnosticSubmissionError(RuntimeError):
    """Raised when report submission is rejected, unconfigured, or fails."""


def _system_information() -> dict[str, Any]:
    return {
        "os": platform.system(),
        "os_release": platform.release(),
        "os_version": platform.version(),
        "architecture": platform.machine(),
        "python_version": sys.version.split()[0],
        "frozen_executable": getattr(sys, "frozen", False),
        "safe_environment": safe_environment_snapshot(dict(os.environ)),
    }


def _read_redacted_log_tail(path: Path) -> bytes:
    size = path.stat().st_size
    with open(path, "rb") as fh:
        fh.seek(max(0, size - MAX_LOG_TAIL_BYTES))
        raw = fh.read().decode("utf-8", errors="replace")
    return redact_text(raw).encode("utf-8")


def preview_diagnostic_report(
    *,
    app_version: str = "0.3.1",
    log_dir: Path | None = None,
    health_snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a transparent preview of everything that will be included in the ZIP report."""
    resolved_logs = resolve_writable_log_dir(log_dir)
    included_logs: list[dict[str, Any]] = []
    for name in ALLOWED_LOG_FILES:
        p = resolved_logs / name
        if p.is_file():
            included_logs.append(
                {
                    "archive_path": f"logs/{name}",
                    "size_bytes": min(p.stat().st_size, MAX_LOG_TAIL_BYTES),
                }
            )
    recent_errors = read_recent_errors(log_dir=resolved_logs, limit=50)
    endpoint = os.environ.get("REKA_ERROR_REPORT_URL", "").strip()
    return {
        "app_version": app_version,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "files": [
            "report-summary.json",
            "system-information.json",
            "application-version.json",
            "system-health.json",
            "recent-errors.json",
            "manifest.json",
            *[item["archive_path"] for item in included_logs],
        ],
        "recent_errors_count": len(recent_errors),
        "log_files_count": len(included_logs),
        "privacy_notice": (
            "Project databases, IFC models, passwords, tokens, and personal user paths are "
            "automatically excluded or redacted."
        ),
        "submission_configured": bool(endpoint),
        "health_summary": redact_mapping(health_snapshot or {}),
    }


def export_diagnostic_report(
    output_zip_path: Path,
    *,
    app_version: str = "0.3.1",
    log_dir: Path | None = None,
    health_snapshot: dict[str, Any] | None = None,
    extra_context: dict[str, Any] | None = None,
) -> tuple[Path, dict[str, Any]]:
    """Build a redacted REKA-Diagnostic-Report ZIP containing only safe diagnostic metadata & logs."""
    resolved_logs = resolve_writable_log_dir(log_dir)
    report_id = str(uuid4())
    generated_at = datetime.now(timezone.utc).isoformat()
    recent_errors = read_recent_errors(log_dir=resolved_logs, limit=100)

    json_entries: dict[str, bytes] = {
        "report-summary.json": json.dumps(
            {
                "report_id": report_id,
                "generated_at": generated_at,
                "application": "REKA",
                "application_version": app_version,
                "recent_errors_count": len(recent_errors),
                "extra_context": redact_mapping(extra_context or {}),
            },
            indent=2,
        ).encode("utf-8"),
        "system-information.json": json.dumps(_system_information(), indent=2).encode("utf-8"),
        "application-version.json": json.dumps(
            {"product": "REKA", "version": app_version, "generated_at": generated_at},
            indent=2,
        ).encode("utf-8"),
        "system-health.json": json.dumps(
            redact_mapping(health_snapshot or {"status": "not_collected"}),
            indent=2,
        ).encode("utf-8"),
        "recent-errors.json": json.dumps(redact_mapping(recent_errors), indent=2).encode("utf-8"),
    }

    log_entries: dict[str, bytes] = {}
    for name in ALLOWED_LOG_FILES:
        p = resolved_logs / name
        if p.is_file():
            try:
                log_entries[f"logs/{name}"] = _read_redacted_log_tail(p)
            except OSError:
                continue

    all_payload = {**json_entries, **log_entries}
    manifest = {
        "schema_version": 1,
        "report_id": report_id,
        "generated_at": generated_at,
        "files": {
            arcname: {
                "size_bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
            for arcname, content in sorted(all_payload.items())
        },
    }
    all_payload["manifest.json"] = json.dumps(manifest, indent=2).encode("utf-8")

    out_path = Path(output_zip_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for arcname, content in sorted(all_payload.items()):
            zf.writestr(f"REKA-Diagnostic-Report/{arcname}", content)
    os.replace(tmp_path, out_path)

    return out_path, manifest


def submit_diagnostic_report(
    zip_path: Path,
    *,
    user_approved: bool,
    endpoint_url: str | None = None,
    timeout: float = 20.0,
) -> dict[str, Any]:
    """Consent-gated HTTPS submission to REKA_ERROR_REPORT_URL. Never sends without user_approved=True."""
    if not user_approved:
        raise DiagnosticSubmissionError(
            "Diagnostic report submission requires explicit user approval."
        )
    url = (endpoint_url or os.environ.get("REKA_ERROR_REPORT_URL") or "").strip()
    if not url:
        raise DiagnosticSubmissionError(
            "Remote error reporting is not configured (REKA_ERROR_REPORT_URL is unset). "
            "Export the diagnostic report locally instead."
        )
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() != "https":
        raise DiagnosticSubmissionError(
            f"Remote error reporting requires HTTPS (got {parsed.scheme!r})."
        )
    if not zip_path.is_file():
        raise DiagnosticSubmissionError(f"Diagnostic report archive not found: {zip_path}")

    body = zip_path.read_bytes()
    report_hash = hashlib.sha256(body).hexdigest()
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/zip",
            "User-Agent": "REKA-Diagnostics/0.3.1",
            "X-REKA-Report-SHA256": report_hash,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            resp_text = resp.read().decode("utf-8", errors="replace")[:500]
            if not (200 <= status < 300):
                raise DiagnosticSubmissionError(
                    f"Support endpoint rejected report with HTTP {status}."
                )
            return {
                "submitted": True,
                "status_code": status,
                "sha256": report_hash,
                "response_preview": redact_text(resp_text),
            }
    except DiagnosticSubmissionError:
        raise
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise DiagnosticSubmissionError(f"Failed to submit diagnostic report: {exc}") from exc

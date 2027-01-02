"""Centralized privacy and secret redaction for REKA logs and diagnostic reports."""

from __future__ import annotations

import re
import urllib.parse
from typing import Any

REDACTED = "[REDACTED]"

_SENSITIVE_KEY_RE = re.compile(
    r"(password|passwd|pwd|secret|token|api[_-]?key|auth|cookie|session|credential|private[_-]?key|access[_-]?key)",
    re.IGNORECASE,
)

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # Database / URL credentials: scheme://user:pass@host -> scheme://[REDACTED]@host
    (re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://)([^/\s:@]+):([^/\s@]+)@"), r"\1[REDACTED]@"),
    # Bearer / Basic auth tokens
    (re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{6,}"), r"\1 [REDACTED]"),
    # Key=Value / JSON style secrets
    (
        re.compile(
            r'(?i)(["\']?(?:password|passwd|pwd|secret|token|api[_-]?key|authorization|cookie|session[_-]?id|private[_-]?key)["\']?\s*[:=]\s*)(["\']?)([^"\'\s,;}{]+)\2'
        ),
        r"\1\2[REDACTED]\2",
    ),
    # Windows user profile paths: C:\Users\Username\ -> <USER_HOME>\
    (re.compile(r"(?i)[A-Z]:\\Users\\[^\\/\s\"']+\\"), "<USER_HOME>\\\\"),
    (re.compile(r"(?i)[A-Z]:/Users/[^/\s\"']+/"), "<USER_HOME>/"),
    # Unix home paths: /home/username/ or /Users/username/
    (re.compile(r"/(?:home|Users)/[^/\s\"']+/"), "<USER_HOME>/"),
]

_SAFE_ENV_KEYS = frozenset(
    {
        "REKA_ENVIRONMENT",
        "REKA_API_PORT",
        "REKA_HOST",
        "REKA_MAX_UPLOAD_SIZE_MB",
        "REKA_CREATE_TABLES_ON_STARTUP",
        "REKA_SEED_DEMO_DATA",
        "PORT",
        "HOSTNAME",
        "NEXT_TELEMETRY_DISABLED",
    }
)


def redact_text(value: str | None) -> str:
    if not value:
        return ""
    out = str(value)
    for pattern, repl in _PATTERNS:
        out = pattern.sub(repl, out)
    return out


def sanitize_url(url: str | None) -> str:
    if not url:
        return ""
    raw = str(url).strip()
    try:
        parsed = urllib.parse.urlparse(raw)
        if not parsed.scheme:
            return redact_text(raw)
        host = parsed.hostname or ""
        port = f":{parsed.port}" if parsed.port else ""
        # Strip userinfo and redact sensitive query params
        qs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        clean_qs = [
            (k, REDACTED if _SENSITIVE_KEY_RE.search(k) else redact_text(v))
            for k, v in qs
        ]
        rebuilt = urllib.parse.urlunparse(
            (
                parsed.scheme,
                f"{host}{port}",
                parsed.path,
                "",
                urllib.parse.urlencode(clean_qs),
                "",
            )
        )
        return rebuilt
    except Exception:
        return redact_text(raw)


def sanitize_headers(headers: dict[str, Any] | None) -> dict[str, str]:
    if not headers:
        return {}
    clean: dict[str, str] = {}
    for k, v in headers.items():
        key = str(k)
        if _SENSITIVE_KEY_RE.search(key):
            clean[key] = REDACTED
        else:
            clean[key] = redact_text(str(v))
    return clean


def redact_mapping(data: Any, *, _depth: int = 0) -> Any:
    if _depth > 8:
        return "[TRUNCATED]"
    if data is None or isinstance(data, (bool, int, float)):
        return data
    if isinstance(data, str):
        return redact_text(data)
    if isinstance(data, dict):
        out: dict[str, Any] = {}
        for k, v in data.items():
            key = str(k)
            if _SENSITIVE_KEY_RE.search(key):
                out[key] = REDACTED
            else:
                out[key] = redact_mapping(v, _depth=_depth + 1)
        return out
    if isinstance(data, (list, tuple, set)):
        return [redact_mapping(item, _depth=_depth + 1) for item in data]
    return redact_text(str(data))


def safe_environment_snapshot(environ: dict[str, str]) -> dict[str, str]:
    """Return an allowlisted, sanitized subset of runtime environment variables."""
    out: dict[str, str] = {}
    for k in sorted(_SAFE_ENV_KEYS):
        if k in environ:
            out[k] = redact_text(environ[k])
    if "REKA_DATABASE_URL" in environ:
        url = environ["REKA_DATABASE_URL"]
        out["REKA_DATABASE_SCHEME"] = url.split("://", 1)[0] if "://" in url else "unknown"
    if "REKA_API_URL" in environ:
        out["REKA_API_URL"] = sanitize_url(environ["REKA_API_URL"])
    out["REKA_ERROR_REPORT_CONFIGURED"] = str(bool(environ.get("REKA_ERROR_REPORT_URL", "").strip())).lower()
    return out

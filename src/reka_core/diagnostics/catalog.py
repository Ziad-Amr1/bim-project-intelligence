"""Centralized Error Catalog loader and Unified Error Object."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
import json
import os
from pathlib import Path
import sys
from typing import Any
from uuid import uuid4

from reka_core.diagnostics.redaction import redact_mapping, redact_text

REQUIRED_DEFINITION_FIELDS = (
    "code",
    "component",
    "category",
    "severity",
    "title",
    "user_message",
    "technical_description",
    "recovery_action",
    "retryable",
    "recoverable",
    "support_required",
)
VALID_SEVERITIES = frozenset({"debug", "info", "warning", "error", "critical"})


@dataclass(frozen=True)
class ErrorDefinition:
    code: str
    component: str
    category: str
    severity: str
    title: str
    user_message: str
    technical_description: str
    recovery_action: str
    retryable: bool
    recoverable: bool
    support_required: bool


@dataclass
class RekaDiagnosticError:
    """Unified REKA Error Object shared across Launcher, API, Updater, and Diagnostics."""

    error_code: str
    diagnostic_id: str
    timestamp: str
    component: str
    category: str
    severity: str
    title: str
    user_message: str
    technical_message: str
    recovery_action: str
    retryable: bool
    recoverable: bool
    support_required: bool
    application_version: str
    environment: str = "local"
    exception_type: str | None = None
    context: dict[str, Any] = field(default_factory=dict)

    def to_user_dict(self) -> dict[str, Any]:
        """Safe user-facing payload without stack traces or sensitive paths."""
        return {
            "error_code": self.error_code,
            "diagnostic_id": self.diagnostic_id,
            "timestamp": self.timestamp,
            "component": self.component,
            "category": self.category,
            "severity": self.severity,
            "title": self.title,
            "user_message": self.user_message,
            "recovery_action": self.recovery_action,
            "retryable": self.retryable,
            "recoverable": self.recoverable,
            "support_required": self.support_required,
            "application_version": self.application_version,
        }

    def to_log_dict(self) -> dict[str, Any]:
        """Redacted internal structured log record."""
        payload = self.to_user_dict()
        payload.update(
            {
                "technical_message": redact_text(self.technical_message),
                "environment": self.environment,
                "exception_type": self.exception_type,
                "context": redact_mapping(self.context),
            }
        )
        return payload


class ErrorCatalog:
    def __init__(
        self,
        definitions: dict[str, ErrorDefinition],
        retired_codes: frozenset[str],
        catalog_version: str,
    ) -> None:
        self._definitions = definitions
        self._retired_codes = retired_codes
        self.catalog_version = catalog_version

    @classmethod
    def load(cls, path: Path | None = None) -> "ErrorCatalog":
        catalog_path = path or _discover_catalog_path()
        raw = json.loads(catalog_path.read_text(encoding="utf-8"))
        retired = frozenset(str(c) for c in (raw.get("retired_codes") or []))
        defs: dict[str, ErrorDefinition] = {}
        for item in raw.get("errors") or []:
            for req in REQUIRED_DEFINITION_FIELDS:
                if req not in item:
                    raise ValueError(f"Error catalog entry missing required field {req!r}: {item}")
            code = str(item["code"]).strip()
            if code in defs:
                raise ValueError(f"Duplicate error code in catalog: {code}")
            if code in retired:
                raise ValueError(f"Retired error code reused in catalog: {code}")
            sev = str(item["severity"]).lower()
            if sev not in VALID_SEVERITIES:
                raise ValueError(f"Invalid severity {sev!r} for error code {code}")
            defs[code] = ErrorDefinition(
                code=code,
                component=str(item["component"]),
                category=str(item["category"]),
                severity=sev,
                title=str(item["title"]),
                user_message=str(item["user_message"]),
                technical_description=str(item["technical_description"]),
                recovery_action=str(item["recovery_action"]),
                retryable=bool(item["retryable"]),
                recoverable=bool(item["recoverable"]),
                support_required=bool(item["support_required"]),
            )
        return cls(defs, retired, str(raw.get("catalog_version") or "0.0.0"))

    def get(self, code: str) -> ErrorDefinition | None:
        return self._definitions.get(code)

    def all_definitions(self) -> list[ErrorDefinition]:
        return list(self._definitions.values())

    @property
    def retired_codes(self) -> frozenset[str]:
        return self._retired_codes


def _discover_catalog_path() -> Path:
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "diagnostics" / "error-catalog.json")
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidates.append(exe_dir / "diagnostics" / "error-catalog.json")
    here = Path(__file__).resolve()
    # Repo root: src/reka_core/diagnostics/catalog.py -> parents[3]
    for parent in here.parents:
        cand = parent / "shared" / "diagnostics" / "error-catalog.json"
        if cand.is_file():
            candidates.append(cand)
            break
    for c in candidates:
        if c.is_file():
            return c
    raise FileNotFoundError(
        "Could not locate shared/diagnostics/error-catalog.json in repository or bundle"
    )


@lru_cache(maxsize=1)
def get_error_catalog() -> ErrorCatalog:
    return ErrorCatalog.load()


def make_diagnostic_error(
    error_code: str,
    *,
    technical_message: str = "",
    application_version: str = "0.3.1",
    environment: str | None = None,
    diagnostic_id: str | None = None,
    exc: BaseException | None = None,
    context: dict[str, Any] | None = None,
) -> RekaDiagnosticError:
    catalog = get_error_catalog()
    defn = catalog.get(error_code)
    diag_id = diagnostic_id or str(uuid4())
    ts = datetime.now(timezone.utc).isoformat()
    env = environment or os.environ.get("REKA_ENVIRONMENT", "local")
    tech = technical_message or (str(exc) if exc is not None else "")

    if defn is None:
        return RekaDiagnosticError(
            error_code=error_code or "REKA-UNKNOWN-001",
            diagnostic_id=diag_id,
            timestamp=ts,
            component="unknown",
            category="internal",
            severity="error",
            title="Unexpected application error",
            user_message="REKA encountered an unexpected error while completing this action.",
            technical_message=redact_text(tech),
            recovery_action="Try the operation again. If it continues, export a Diagnostic Report.",
            retryable=True,
            recoverable=True,
            support_required=True,
            application_version=application_version,
            environment=env,
            exception_type=type(exc).__name__ if exc is not None else None,
            context=redact_mapping(context or {}),
        )

    return RekaDiagnosticError(
        error_code=defn.code,
        diagnostic_id=diag_id,
        timestamp=ts,
        component=defn.component,
        category=defn.category,
        severity=defn.severity,
        title=defn.title,
        user_message=defn.user_message,
        technical_message=redact_text(tech or defn.technical_description),
        recovery_action=defn.recovery_action,
        retryable=defn.retryable,
        recoverable=defn.recoverable,
        support_required=defn.support_required,
        application_version=application_version,
        environment=env,
        exception_type=type(exc).__name__ if exc is not None else None,
        context=redact_mapping(context or {}),
    )

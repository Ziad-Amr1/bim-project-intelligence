from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core.dependencies import AppContainer, get_container
from reka_core.diagnostics import (
    DiagnosticSubmissionError,
    export_diagnostic_report,
    get_error_catalog,
    make_diagnostic_error,
    preview_diagnostic_report,
    read_recent_errors,
    record_diagnostic_error,
    resolve_writable_log_dir,
    submit_diagnostic_report,
)

router = APIRouter(prefix="/diagnostics", tags=["Diagnostics"])

APP_VERSION = "0.3.1"


def _collect_health_snapshot(container: AppContainer) -> dict:
    db_ok = False
    db_detail = "ok"
    try:
        with container.uow_factory() as uow:
            uow.projects.get_by_code("__reka_healthcheck__")
        db_ok = True
    except Exception:
        db_detail = "Database connectivity check failed"

    storage_ok = False
    try:
        base = getattr(container.storage, "base_dir", None)
        if base is not None:
            Path(base).mkdir(parents=True, exist_ok=True)
            storage_ok = os.access(str(base), os.W_OK)
        else:
            storage_ok = True
    except OSError:
        storage_ok = False

    log_dir = resolve_writable_log_dir()
    recent = read_recent_errors(log_dir=log_dir, limit=50)
    return {
        "status": "healthy" if (db_ok and storage_ok) else "degraded",
        "version": APP_VERSION,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "components": {
            "api": {"status": "healthy", "detail": "FastAPI service responding"},
            "database": {"status": "healthy" if db_ok else "error", "detail": db_detail},
            "storage": {
                "status": "healthy" if storage_ok else "error",
                "detail": "Writable local storage" if storage_ok else "Storage directory is not writable",
            },
            "logging": {
                "status": "healthy",
                "detail": "Structured JSONL logging active",
            },
            "error_reporting": {
                "status": "configured" if os.environ.get("REKA_ERROR_REPORT_URL", "").strip() else "local_only",
                "detail": (
                    "Remote HTTPS reporting endpoint configured"
                    if os.environ.get("REKA_ERROR_REPORT_URL", "").strip()
                    else "Offline export only (REKA_ERROR_REPORT_URL not set)"
                ),
            },
        },
        "recent_error_count": len(recent),
    }


@router.get("/health")
def diagnostics_health(container: AppContainer = Depends(get_container)) -> dict:
    return _collect_health_snapshot(container)


@router.get("/errors")
def diagnostics_errors(
    component: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict:
    items = read_recent_errors(
        component=component,
        severity=severity,
        search=search,
        limit=limit,
    )
    return {"total": len(items), "items": items}


@router.get("/catalog")
def diagnostics_catalog() -> dict:
    catalog = get_error_catalog()
    return {
        "catalog_version": catalog.catalog_version,
        "total": len(catalog.all_definitions()),
        "errors": [d.__dict__ for d in catalog.all_definitions()],
    }


@router.get("/report/preview")
def diagnostics_report_preview(container: AppContainer = Depends(get_container)) -> dict:
    health = _collect_health_snapshot(container)
    return preview_diagnostic_report(app_version=APP_VERSION, health_snapshot=health)


@router.post("/report/export")
def diagnostics_report_export(container: AppContainer = Depends(get_container)):
    health = _collect_health_snapshot(container)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    tmp_dir = Path(tempfile.gettempdir()) / "reka-diag-exports"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    zip_path = tmp_dir / f"REKA-Diagnostic-Report-{stamp}.zip"
    try:
        out_path, _manifest = export_diagnostic_report(
            zip_path,
            app_version=APP_VERSION,
            health_snapshot=health,
        )
    except Exception as exc:
        diag = make_diagnostic_error("REKA-EXPORT-001", exc=exc, application_version=APP_VERSION)
        record_diagnostic_error(diag)
        raise HTTPException(status_code=500, detail=diag.user_message) from exc

    return FileResponse(
        path=str(out_path),
        media_type="application/zip",
        filename=out_path.name,
    )


class ReportSubmitPayload(BaseModel):
    approved: bool = False
    note: str | None = None


@router.post("/report/submit")
def diagnostics_report_submit(
    payload: ReportSubmitPayload,
    container: AppContainer = Depends(get_container),
) -> dict:
    if not payload.approved:
        raise HTTPException(
            status_code=400,
            detail="Explicit user consent (approved=true) is required before submitting a diagnostic report.",
        )
    health = _collect_health_snapshot(container)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    tmp_dir = Path(tempfile.gettempdir()) / "reka-diag-exports"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    zip_path = tmp_dir / f"REKA-Diagnostic-Report-{stamp}.zip"
    try:
        out_path, _manifest = export_diagnostic_report(
            zip_path,
            app_version=APP_VERSION,
            health_snapshot=health,
            extra_context={"user_note": payload.note} if payload.note else None,
        )
        return submit_diagnostic_report(out_path, user_approved=True)
    except DiagnosticSubmissionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        zip_path.unlink(missing_ok=True)

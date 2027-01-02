"""Structured JSON Lines logging, rotation, gzip archiving, and safe writable-dir fallback."""

from __future__ import annotations

from datetime import datetime, timezone
import gzip
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any

from reka_core.diagnostics.catalog import RekaDiagnosticError
from reka_core.diagnostics.redaction import redact_mapping, redact_text

DEFAULT_MAX_BYTES = 5 * 1024 * 1024  # 5 MB per log file
DEFAULT_BACKUP_COUNT = 5
IS_WINDOWS = sys.platform.startswith("win")


def _default_user_data_dir() -> Path:
    if IS_WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "REKA"
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "reka"


def _is_writable_dir(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / f".reka-write-probe-{os.getpid()}"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def resolve_writable_log_dir(preferred_dir: Path | None = None) -> Path:
    """Resolve a guaranteed-writable log directory, falling back safely if portable dir is read-only."""
    candidates: list[Path] = []
    if preferred_dir is not None:
        candidates.append(Path(preferred_dir))
    env_dir = os.environ.get("REKA_LOG_DIR", "").strip()
    if env_dir:
        candidates.append(Path(env_dir))
    candidates.append(_default_user_data_dir() / "logs")
    candidates.append(Path(tempfile.gettempdir()) / "REKA" / "logs")

    for cand in candidates:
        if _is_writable_dir(cand):
            return cand.resolve()
    return (Path(tempfile.gettempdir()) / "REKA" / "logs").resolve()


class JsonLineFormatter(logging.Formatter):
    def __init__(self, component: str, app_version: str) -> None:
        super().__init__()
        self._component = component
        self._app_version = app_version

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "component": getattr(record, "component", self._component),
            "app_version": getattr(record, "app_version", self._app_version),
            "pid": os.getpid(),
            "event": getattr(record, "event", record.name),
            "message": redact_text(record.getMessage()),
        }
        error_code = getattr(record, "error_code", None)
        if error_code:
            payload["error_code"] = str(error_code)
        diagnostic_id = getattr(record, "diagnostic_id", None)
        if diagnostic_id:
            payload["diagnostic_id"] = str(diagnostic_id)
        details = getattr(record, "details", None)
        if details:
            payload["details"] = redact_mapping(details)
        if record.exc_info and record.exc_info[0] is not None:
            payload["exception"] = redact_text(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


class CompressingRotatingFileHandler(RotatingFileHandler):
    """RotatingFileHandler that compresses rotated logs into logs/archives/ and never crashes on lock errors."""

    def __init__(
        self,
        filename: str | os.PathLike[str],
        *,
        maxBytes: int = DEFAULT_MAX_BYTES,
        backupCount: int = DEFAULT_BACKUP_COUNT,
        encoding: str = "utf-8",
    ) -> None:
        self._archive_dir = Path(filename).resolve().parent / "archives"
        super().__init__(
            filename,
            mode="a",
            maxBytes=maxBytes,
            backupCount=backupCount,
            encoding=encoding,
            delay=True,
        )

    def emit(self, record: logging.LogRecord) -> None:
        try:
            super().emit(record)
        except OSError:
            # Never crash the host application if a log file is transiently locked
            pass

    def doRollover(self) -> None:
        try:
            if self.stream:
                self.stream.close()
                self.stream = None  # type: ignore[assignment]
            src = Path(self.baseFilename)
            if src.is_file() and src.stat().st_size > 0:
                self._archive_dir.mkdir(parents=True, exist_ok=True)
                stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
                gz_path = self._archive_dir / f"{src.stem}-{stamp}.log.gz"
                with open(src, "rb") as fin, gzip.open(gz_path, "wb") as fout:
                    shutil.copyfileobj(fin, fout)
                src.write_text("", encoding="utf-8")
                self._prune_archives(src.stem)
        except OSError:
            # Safe fallback on locked file
            pass
        finally:
            if not self.delay:
                try:
                    self.stream = self._open()
                except OSError:
                    self.stream = None  # type: ignore[assignment]

    def _prune_archives(self, stem: str) -> None:
        if self.backupCount <= 0 or not self._archive_dir.is_dir():
            return
        archives = sorted(self._archive_dir.glob(f"{stem}-*.log.gz"))
        excess = len(archives) - self.backupCount
        for old in archives[: max(0, excess)]:
            try:
                old.unlink(missing_ok=True)
            except OSError:
                pass


def configure_structured_logging(
    component: str,
    *,
    app_version: str = "0.3.1",
    log_dir: Path | None = None,
    level: int = logging.INFO,
    max_bytes: int = DEFAULT_MAX_BYTES,
    backup_count: int = DEFAULT_BACKUP_COUNT,
) -> tuple[logging.Logger, Path]:
    """Attach structured JSONL rotating handlers for application.log, component log, and errors.log."""
    resolved_dir = resolve_writable_log_dir(log_dir)
    logger = logging.getLogger(f"reka.{component}")
    logger.setLevel(level)

    # Avoid duplicate handlers if called more than once for the same component + dir
    marker = f"{component}:{resolved_dir}"
    if getattr(logger, "_reka_configured", None) == marker:
        return logger, resolved_dir

    for existing in list(logger.handlers):
        logger.removeHandler(existing)
        try:
            existing.close()
        except Exception:
            pass

    formatter = JsonLineFormatter(component=component, app_version=app_version)

    app_handler = CompressingRotatingFileHandler(
        resolved_dir / "application.log",
        maxBytes=max_bytes,
        backupCount=backup_count,
    )
    app_handler.setLevel(level)
    app_handler.setFormatter(formatter)
    logger.addHandler(app_handler)

    comp_log_name = {
        "api": "backend.log",
        "backend": "backend.log",
        "updater": "updater.log",
        "launcher": "launcher.log",
        "frontend": "frontend.log",
    }.get(component, f"{component}.log")
    comp_handler = CompressingRotatingFileHandler(
        resolved_dir / comp_log_name,
        maxBytes=max_bytes,
        backupCount=backup_count,
    )
    comp_handler.setLevel(level)
    comp_handler.setFormatter(formatter)
    logger.addHandler(comp_handler)

    err_handler = CompressingRotatingFileHandler(
        resolved_dir / "errors.log",
        maxBytes=max_bytes,
        backupCount=backup_count,
    )
    err_handler.setLevel(logging.ERROR)
    err_handler.setFormatter(formatter)
    logger.addHandler(err_handler)

    logger._reka_configured = marker  # type: ignore[attr-defined]
    return logger, resolved_dir


def record_diagnostic_error(
    error: RekaDiagnosticError,
    *,
    log_dir: Path | None = None,
    crash: bool = False,
) -> None:
    """Persist a structured, redacted diagnostic error record into errors.log (and crash.log if critical)."""
    try:
        resolved = resolve_writable_log_dir(log_dir)
        line = json.dumps(error.to_log_dict(), ensure_ascii=False) + "\n"
        with open(resolved / "errors.log", "a", encoding="utf-8") as fh:
            fh.write(line)
        if crash or error.severity == "critical":
            with open(resolved / "crash.log", "a", encoding="utf-8") as fh:
                fh.write(line)
    except OSError:
        pass


def read_recent_errors(
    *,
    log_dir: Path | None = None,
    limit: int = 100,
    component: str | None = None,
    severity: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    """Read recent structured error records from errors.log, newest first."""
    resolved = resolve_writable_log_dir(log_dir)
    err_file = resolved / "errors.log"
    if not err_file.is_file():
        return []
    records: list[dict[str, Any]] = []
    try:
        with open(err_file, "rb") as fh:
            size = err_file.stat().st_size
            fh.seek(max(0, size - 256 * 1024))
            raw = fh.read().decode("utf-8", errors="replace")
        for line in raw.splitlines():
            line = line.strip()
            if not line or not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if not isinstance(obj, dict):
                continue
            # Only surface entries that have an error_code or ERROR/CRITICAL level
            if not obj.get("error_code") and str(obj.get("level", "")).upper() not in ("ERROR", "CRITICAL"):
                continue
            records.append(obj)
    except OSError:
        return []

    records.reverse()
    out: list[dict[str, Any]] = []
    needle = (search or "").strip().lower()
    for rec in records:
        if component and str(rec.get("component", "")).lower() != component.lower():
            continue
        if severity and str(rec.get("severity") or rec.get("level", "")).lower() != severity.lower():
            continue
        if needle:
            hay = " ".join(
                str(rec.get(k) or "")
                for k in ("error_code", "diagnostic_id", "title", "user_message", "message", "component")
            ).lower()
            if needle not in hay:
                continue
        out.append(rec)
        if len(out) >= limit:
            break
    return out

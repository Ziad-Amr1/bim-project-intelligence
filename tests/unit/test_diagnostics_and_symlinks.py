"""Comprehensive tests for Part 1 (web link manifest security/stale junction fix)
and Parts 2–7 (Error Catalog, Unified Error Object, JSONL logging, rotation, redaction,
diagnostic report export/consent, API diagnostics endpoints, and launcher terminal/DPI helpers).
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "launcher") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "launcher"))

import reka_launcher as rl
from reka_core.diagnostics import (
    DiagnosticSubmissionError,
    ErrorCatalog,
    configure_structured_logging,
    export_diagnostic_report,
    get_error_catalog,
    make_diagnostic_error,
    preview_diagnostic_report,
    read_recent_errors,
    record_diagnostic_error,
    redact_mapping,
    redact_text,
    resolve_writable_log_dir,
    sanitize_url,
    submit_diagnostic_report,
)


# ------------------------------------------------ Part 1: Web link manifest fix


def test_ensure_web_junctions_handles_exact_failing_entry_and_relocated_stale_junction(tmp_path: Path):
    """Regression test for the exact v0.3.0 failing manifest entry + stale relocated junction."""
    web_root = tmp_path / "web"
    old_root = tmp_path / "old_relocated_pkg" / "web"

    exact_link = "node_modules/.pnpm/next@15.5.31_@types+node@22_cda4a4b47bd7bab6459d9be6c9910bfa/node_modules/@next/env"
    exact_target = "node_modules/.pnpm/@next+env@15.5.31/node_modules/@next/env"

    target_dir = web_root / Path(*exact_target.split("/"))
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / "index.js").write_text("module.exports = {};", encoding="utf-8")

    # Also create an old external target and a STALE junction at link_path pointing to it
    old_target = old_root / Path(*exact_target.split("/"))
    old_target.mkdir(parents=True, exist_ok=True)
    link_path = web_root / Path(*exact_link.split("/"))
    link_path.parent.mkdir(parents=True, exist_ok=True)

    if sys.platform.startswith("win"):
        res = subprocess.run(
            ["cmd.exe", "/d", "/c", "mklink", "/J", str(link_path), str(old_target)],
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0, res.stderr or res.stdout
    else:
        os.symlink(str(old_target), str(link_path), target_is_directory=True)

    # Write manifest with Windows backslashes (just like v0.3.0)
    manifest = [{"link": exact_link.replace("/", "\\"), "target": exact_target.replace("/", "\\")}]
    (web_root / "node_modules-links.json").write_text(json.dumps(manifest), encoding="utf-8")

    # Must NOT raise "Unsafe web link path in manifest" — must repair the stale junction!
    rl.ensure_web_junctions(web_root)

    assert link_path.is_dir()
    assert (link_path / "index.js").is_file()
    repaired_target = Path(os.readlink(str(link_path)).removeprefix("\\\\?\\"))
    assert os.path.normcase(os.path.abspath(str(repaired_target))) == os.path.normcase(
        os.path.abspath(str(target_dir.resolve()))
    )

    # Idempotent second run
    rl.ensure_web_junctions(web_root)


@pytest.mark.parametrize(
    "bad_entry",
    [
        {"link": "../escape", "target": "node_modules/pkg"},
        {"link": "node_modules/a", "target": "../../outside"},
        {"link": "C:\\Windows\\System32\\evil", "target": "node_modules/pkg"},
        {"link": "node_modules/a", "target": "C:\\Windows"},
        {"link": "\\\\server\\share\\x", "target": "node_modules/pkg"},
        {"link": "node_modules/missing_target", "target": "node_modules/does_not_exist"},
        {"link": "", "target": "node_modules/pkg"},
    ],
)
def test_ensure_web_junctions_rejects_malicious_and_broken_entries(tmp_path: Path, bad_entry: dict):
    web_root = tmp_path / "web"
    (web_root / "node_modules" / "pkg").mkdir(parents=True, exist_ok=True)
    (web_root / "node_modules-links.json").write_text(json.dumps([bad_entry]), encoding="utf-8")

    with pytest.raises(rl.ManifestLinkSecurityError):
        rl.ensure_web_junctions(web_root)


# ----------------------------------------- Part 2: Error Catalog & Unified Error


def test_error_catalog_valid_unique_and_consistent():
    catalog = get_error_catalog()
    defs = catalog.all_definitions()
    assert len(defs) >= 20
    codes = [d.code for d in defs]
    assert len(codes) == len(set(codes))
    assert not (set(codes) & catalog.retired_codes)

    # Verify unknown code handled safely with unique Diagnostic IDs
    e1 = make_diagnostic_error("REKA-NONEXISTENT-999", technical_message="secret=abc")
    e2 = make_diagnostic_error("REKA-NONEXISTENT-999", technical_message="secret=xyz")
    assert e1.diagnostic_id != e2.diagnostic_id
    assert "abc" not in e1.to_log_dict()["technical_message"]
    assert "trace" not in e1.to_user_dict()


def test_catalog_rejects_duplicate_or_retired_codes(tmp_path: Path):
    bad = {
        "schema_version": 1,
        "catalog_version": "0.1.0",
        "retired_codes": ["REKA-OLD-001"],
        "errors": [
            {
                "code": "REKA-OLD-001",
                "component": "api",
                "category": "test",
                "severity": "error",
                "title": "t",
                "user_message": "u",
                "technical_description": "td",
                "recovery_action": "ra",
                "retryable": False,
                "recoverable": True,
                "support_required": False,
            }
        ],
    }
    p = tmp_path / "bad-catalog.json"
    p.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError, match="Retired"):
        ErrorCatalog.load(p)


# ----------------------------------------- Part 3: Logging, Rotation, Redaction


def test_redaction_strips_secrets_credentials_and_user_paths():
    raw = (
        "Failed connecting postgresql://admin:SuperSecret99@db.local:5432/reka "
        "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.payload "
        "at C:\\Users\\Tarek\\Documents\\secret.ifc"
    )
    clean = redact_text(raw)
    assert "SuperSecret99" not in clean
    assert "eyJhbGciOiJIUzI1NiJ9" not in clean
    assert "Tarek" not in clean
    assert "[REDACTED]" in clean
    assert "<USER_HOME>" in clean

    assert "s3cr3t" not in sanitize_url("https://user:s3cr3t@host.example/path?token=abc123&ok=1")
    assert "abc123" not in sanitize_url("https://user:s3cr3t@host.example/path?token=abc123&ok=1")

    mapped = redact_mapping({"api_key": "k-999", "nested": {"password": "p-1", "safe": "ok"}})
    assert mapped["api_key"] == "[REDACTED]"
    assert mapped["nested"]["password"] == "[REDACTED]"
    assert mapped["nested"]["safe"] == "ok"


def test_structured_logging_rotation_archiving_and_read_recent_errors(tmp_path: Path):
    log_dir = tmp_path / "logs"
    logger, resolved = configure_structured_logging(
        "testcomp",
        app_version="0.3.1",
        log_dir=log_dir,
        max_bytes=512,
        backup_count=2,
    )
    assert resolved == log_dir.resolve()

    for i in range(25):
        logger.info("Event %d with password=topsecret%d", i, i)
    for h in logger.handlers:
        h.flush()

    app_log = log_dir / "application.log"
    assert app_log.is_file()
    archives = list((log_dir / "archives").glob("application-*.log.gz"))
    assert len(archives) <= 2

    # Record a diagnostic error and read it back
    diag = make_diagnostic_error("REKA-LAUNCH-002", technical_message="token=xyz123")
    record_diagnostic_error(diag, log_dir=log_dir)
    recent = read_recent_errors(log_dir=log_dir, limit=10)
    assert any(r.get("diagnostic_id") == diag.diagnostic_id for r in recent)
    assert "xyz123" not in json.dumps(recent)


# ----------------------------------------- Part 5: Diagnostic Report & Consent


def test_diagnostic_report_export_and_consent_enforcement(tmp_path: Path):
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    (log_dir / "application.log").write_text('{"message":"password=leakme"}\n', encoding="utf-8")
    # Put a fake .ifc file beside logs to verify it is NEVER included
    (tmp_path / "confidential.ifc").write_text("ISO-10303-21;SECRET_BIM_DATA", encoding="utf-8")

    preview = preview_diagnostic_report(app_version="0.3.1", log_dir=log_dir)
    assert "report-summary.json" in preview["files"]
    assert "logs/application.log" in preview["files"]

    out_zip = tmp_path / "out" / "report.zip"
    zip_path, manifest = export_diagnostic_report(out_zip, app_version="0.3.1", log_dir=log_dir)
    assert zip_path.is_file()
    assert "report-summary.json" in manifest["files"]

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        assert "REKA-Diagnostic-Report/manifest.json" in names
        assert "REKA-Diagnostic-Report/logs/application.log" in names
        assert not any(n.endswith(".ifc") or n.endswith(".db") for n in names)
        log_content = zf.read("REKA-Diagnostic-Report/logs/application.log").decode("utf-8")
        assert "leakme" not in log_content

    # Consent enforcement
    with pytest.raises(DiagnosticSubmissionError, match="approval"):
        submit_diagnostic_report(zip_path, user_approved=False, endpoint_url="https://example.com/upload")

    # Unconfigured endpoint fails gracefully
    with pytest.raises(DiagnosticSubmissionError, match="not configured"):
        submit_diagnostic_report(zip_path, user_approved=True, endpoint_url="")

    # Non-HTTPS rejected
    with pytest.raises(DiagnosticSubmissionError, match="HTTPS"):
        submit_diagnostic_report(zip_path, user_approved=True, endpoint_url="http://example.com/upload")


# ----------------------------------------- API Diagnostics Endpoints & Header


def test_api_diagnostics_endpoints_and_correlation_header(seeded_client):
    health = seeded_client.get("/api/v1/diagnostics/health")
    assert health.status_code == 200
    assert "X-REKA-Diagnostic-ID" in health.headers
    assert health.json()["components"]["database"]["status"] == "healthy"

    cat = seeded_client.get("/api/v1/diagnostics/catalog")
    assert cat.status_code == 200
    assert cat.json()["total"] >= 20

    prev = seeded_client.get("/api/v1/diagnostics/report/preview")
    assert prev.status_code == 200
    assert "report-summary.json" in prev.json()["files"]

    exp = seeded_client.post("/api/v1/diagnostics/report/export")
    assert exp.status_code == 200
    assert exp.headers["content-type"] == "application/zip"
    assert len(exp.content) > 100

    # Consent required on submit
    sub_no = seeded_client.post("/api/v1/diagnostics/report/submit", json={"approved": False})
    assert sub_no.status_code == 400

    # 404 still preserves backward-compatible "detail" AND adds structured error_code + diagnostic_id
    not_found = seeded_client.get("/api/v1/projects/00000000-0000-0000-0000-000000000000/overview")
    assert not_found.status_code == 404
    body = not_found.json()
    assert "detail" in body
    assert body["error_code"] == "REKA-API-003"
    assert body["diagnostic_id"] == not_found.headers["X-REKA-Diagnostic-ID"]


# ----------------------------------------- Part 6 & 7: Terminal Zoom & Settings


def test_launcher_terminal_font_clamping_and_persistence(tmp_path: Path):
    assert rl.clamp_terminal_font_size(2) == rl.MIN_TERMINAL_FONT_SIZE
    assert rl.clamp_terminal_font_size(99) == rl.MAX_TERMINAL_FONT_SIZE
    assert rl.clamp_terminal_font_size(14) == 14

    rl.save_launcher_settings(tmp_path, {"terminal_font_size": 15})
    loaded = rl.load_launcher_settings(tmp_path)
    assert loaded["terminal_font_size"] == 15

    diag = rl.classify_launcher_exception(
        rl.ManifestLinkSecurityError("Unsafe web link path in manifest"),
        log_dir=tmp_path / "logs",
    )
    assert diag.error_code == "REKA-LAUNCH-002"

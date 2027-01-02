"""Unit tests for component-aware incremental builds, transactional deployment,
patch validation, and Launcher UI consistency (styles, scrollbars, icons, single root).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "launcher"))

import incremental_build as ib  # noqa: E402
import reka_launcher as rl  # noqa: E402


def _make_fake_repo(tmp_path: Path) -> Path:
    """Create a minimal synthetic REKA repo tree to test component dependency detection."""
    repo = tmp_path / "repo"
    files = {
        "launcher/reka_launcher.py": "# launcher v1\n",
        "launcher/reka_updater.py": "# updater v1\n",
        "launcher/api_entry.py": "# api entry v1\n",
        "launcher/assets/reka-icon.ico": "ICO",
        "scripts/reka-launcher.manifest": "<manifest/>",
        "scripts/generate_version_info.py": "# ver\n",
        "shared/diagnostics/error-catalog.json": '{"errors": []}\n',
        "src/reka_core/diagnostics/catalog.py": "# diag\n",
        "src/reka_core/domain/model.py": "# domain\n",
        "apps/api/app/main.py": "# api main\n",
        "apps/web/app/page.tsx": "export default function Page() { return null; }\n",
        "pyproject.toml": "[project]\nname='reka'\n",
        "README.md": "# REKA\n",
        "LICENSE": "Apache-2.0\n",
        "docs/TESTER_GUIDE.md": "# Guide\n",
        # Prebuilt outputs so require_outputs=True sees them as present
        "dist/bin/REKA-Launcher.exe": "EXE-LAUNCHER",
        "dist/bin/reka-api.exe": "EXE-API",
        "apps/web/.next/standalone/server.js": "// next server\n",
    }
    for rel, content in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return repo


def _seed_state(repo: Path, cache: Path) -> None:
    plan = ib.compute_build_plan(repo, cache, require_outputs=True)
    ib.save_build_state(
        cache,
        {
            "schema_version": 1,
            "version": "0.3.1",
            "component_hashes": plan.input_hashes,
            "file_hashes": plan.file_hashes,
        },
    )


# ── PART 1: INCREMENTAL BUILD DETECTION TESTS ─────────────────────────────────


def test_noop_when_nothing_changed(tmp_path: Path) -> None:
    repo = _make_fake_repo(tmp_path)
    cache = tmp_path / "cache"
    _seed_state(repo, cache)

    plan = ib.compute_build_plan(repo, cache, require_outputs=True)
    assert plan.is_noop is True
    assert plan.affected == []
    assert set(plan.skipped) == set(ib.ALL_COMPONENTS)


def test_launcher_only_change_rebuilds_launcher_only(tmp_path: Path) -> None:
    repo = _make_fake_repo(tmp_path)
    cache = tmp_path / "cache"
    _seed_state(repo, cache)

    (repo / "launcher/reka_launcher.py").write_text("# launcher v2\n", encoding="utf-8")
    plan = ib.compute_build_plan(repo, cache, require_outputs=True)
    assert plan.affected == ["launcher"]
    assert set(plan.skipped) == {"api", "web", "assets", "docs"}
    assert plan.clean_caches == []  # reuses PyInstaller cache!


def test_api_only_change_rebuilds_api_only(tmp_path: Path) -> None:
    repo = _make_fake_repo(tmp_path)
    cache = tmp_path / "cache"
    _seed_state(repo, cache)

    (repo / "apps/api/app/main.py").write_text("# api main v2\n", encoding="utf-8")
    plan = ib.compute_build_plan(repo, cache, require_outputs=True)
    assert plan.affected == ["api"]
    assert set(plan.skipped) == {"launcher", "web", "assets", "docs"}


def test_frontend_only_change_rebuilds_web_only(tmp_path: Path) -> None:
    repo = _make_fake_repo(tmp_path)
    cache = tmp_path / "cache"
    _seed_state(repo, cache)

    (repo / "apps/web/app/page.tsx").write_text("export default function Page() { return 1; }\n", encoding="utf-8")
    plan = ib.compute_build_plan(repo, cache, require_outputs=True)
    assert plan.affected == ["web"]
    assert set(plan.skipped) == {"launcher", "api", "assets", "docs"}


def test_docs_only_change_copies_docs_only(tmp_path: Path) -> None:
    repo = _make_fake_repo(tmp_path)
    cache = tmp_path / "cache"
    _seed_state(repo, cache)

    (repo / "README.md").write_text("# REKA updated\n", encoding="utf-8")
    plan = ib.compute_build_plan(repo, cache, require_outputs=True)
    assert plan.affected == ["docs"]
    assert set(plan.skipped) == {"launcher", "api", "web", "assets"}


def test_shared_error_catalog_rebuilds_exact_consumers(tmp_path: Path) -> None:
    repo = _make_fake_repo(tmp_path)
    cache = tmp_path / "cache"
    _seed_state(repo, cache)

    (repo / "shared/diagnostics/error-catalog.json").write_text('{"errors": [1]}\n', encoding="utf-8")
    plan = ib.compute_build_plan(repo, cache, require_outputs=True)
    assert set(plan.affected) == {"launcher", "api", "web"}
    assert set(plan.skipped) == {"assets", "docs"}


def test_python_diagnostics_change_does_not_rebuild_web(tmp_path: Path) -> None:
    repo = _make_fake_repo(tmp_path)
    cache = tmp_path / "cache"
    _seed_state(repo, cache)

    (repo / "src/reka_core/diagnostics/catalog.py").write_text("# diag v2\n", encoding="utf-8")
    plan = ib.compute_build_plan(repo, cache, require_outputs=True)
    assert set(plan.affected) == {"launcher", "api"}
    assert "web" in plan.skipped


# ── PART 2: INCREMENTAL DEPLOYMENT & ROLLBACK TESTS ───────────────────────────


def test_incremental_deploy_replaces_only_changed_and_preserves_archive_and_settings(tmp_path: Path) -> None:
    target = tmp_path / "REKA-Testing"
    target.mkdir()
    # Pre-existing installation + Archive + user settings
    (target / "REKA-Launcher.exe").write_bytes(b"OLD-LAUNCHER")
    (target / "reka-api.exe").write_bytes(b"SAME-API")
    (target / "obsolete.txt").write_text("remove me", encoding="utf-8")
    (target / "launcher-settings.json").write_text('{"terminal_font_size": 12}', encoding="utf-8")
    (target / "Archive" / "REKA-Portable-0.3.0-win-x64").mkdir(parents=True)
    (target / "Archive" / "REKA-Portable-0.3.0-win-x64" / "marker.txt").write_text("immutable", encoding="utf-8")

    # New payload
    staging = tmp_path / "src"
    staging.mkdir()
    new_launcher = staging / "REKA-Launcher.exe"
    same_api = staging / "reka-api.exe"
    new_doc = staging / "README.md"
    new_launcher.write_bytes(b"NEW-LAUNCHER")
    same_api.write_bytes(b"SAME-API")
    new_doc.write_text("# Updated README", encoding="utf-8")

    res = ib.deploy_incremental(
        target,
        {
            "REKA-Launcher.exe": new_launcher,
            "reka-api.exe": same_api,
            "README.md": new_doc,
        },
        version="0.3.1",
        rebuilt_components=["launcher", "docs"],
        skipped_components=["api", "web", "assets"],
        delete_rel_paths=["obsolete.txt"],
        stop_services=False,
    )

    assert res.verified is True
    assert res.added == ["README.md"]
    assert res.modified == ["REKA-Launcher.exe"]
    assert res.deleted == ["obsolete.txt"]
    assert res.unchanged_count == 1
    assert (target / "REKA-Launcher.exe").read_bytes() == b"NEW-LAUNCHER"
    assert not (target / "obsolete.txt").exists()
    # User settings and Archive untouched
    assert json.loads((target / "launcher-settings.json").read_text(encoding="utf-8"))["terminal_font_size"] == 12
    assert (target / "Archive" / "REKA-Portable-0.3.0-win-x64" / "marker.txt").read_text(encoding="utf-8") == "immutable"
    # Manifest written with valid hashes
    manifest = json.loads(res.manifest_path.read_text(encoding="utf-8"))
    assert manifest["file_hashes"]["REKA-Launcher.exe"] == ib.sha256_file(new_launcher)


def test_incremental_deploy_rolls_back_on_verification_failure(tmp_path: Path) -> None:
    target = tmp_path / "REKA-Testing"
    target.mkdir()
    (target / "REKA-Launcher.exe").write_bytes(b"GOOD-OLD-EXE")
    (target / "keep.txt").write_text("keep-content", encoding="utf-8")

    staging = tmp_path / "src"
    staging.mkdir()
    bad_launcher = staging / "REKA-Launcher.exe"
    extra = staging / "extra.txt"
    bad_launcher.write_bytes(b"BROKEN-NEW-EXE")
    extra.write_text("should-be-removed-on-rollback", encoding="utf-8")

    def failing_verify(_dir: Path) -> None:
        raise RuntimeError("Simulated health check failure")

    with pytest.raises(RuntimeError, match="Simulated health check failure"):
        ib.deploy_incremental(
            target,
            {"REKA-Launcher.exe": bad_launcher, "extra.txt": extra},
            version="0.3.1",
            rebuilt_components=["launcher"],
            skipped_components=["api", "web", "assets", "docs"],
            delete_rel_paths=["keep.txt"],
            stop_services=False,
            verify_hook=failing_verify,
        )

    # Full rollback verified
    assert (target / "REKA-Launcher.exe").read_bytes() == b"GOOD-OLD-EXE"
    assert (target / "keep.txt").read_text(encoding="utf-8") == "keep-content"
    assert not (target / "extra.txt").exists()


def test_deploy_refuses_protected_paths(tmp_path: Path) -> None:
    target = tmp_path / "REKA-Testing"
    target.mkdir()
    dummy = tmp_path / "dummy.txt"
    dummy.write_text("x", encoding="utf-8")

    for protected in ("Archive/foo.txt", "launcher-settings.json", "data/reka.db", "logs/api.log"):
        with pytest.raises(RuntimeError, match="protected path"):
            ib.deploy_incremental(
                target,
                {protected: dummy},
                version="0.3.1",
                rebuilt_components=[],
                skipped_components=[],
                stop_services=False,
            )


def test_patch_builder_rejects_identical_or_empty_base(tmp_path: Path) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("build_update_patch", REPO_ROOT / "scripts" / "build-update-patch.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    base = tmp_path / "base"
    target = tmp_path / "target"
    base.mkdir()
    target.mkdir()
    (target / "a.txt").write_text("ok", encoding="utf-8")

    # Empty base dir rejected
    with pytest.raises(ValueError, match="empty"):
        mod.build_patch(base_dir=base, target_dir=target, from_version="0.3.0", to_version="0.3.1", out_dir=tmp_path / "out")

    # Identical version rejected
    (base / "a.txt").write_text("old", encoding="utf-8")
    with pytest.raises(ValueError, match="must differ"):
        mod.build_patch(base_dir=base, target_dir=target, from_version="0.3.1", to_version="0.3.1", out_dir=tmp_path / "out")


# ── PART 4: LAUNCHER UI CONSISTENCY TESTS ─────────────────────────────────────


def test_launcher_single_root_no_unstyled_controls_and_all_toplevels_owned() -> None:
    src = (REPO_ROOT / "launcher" / "reka_launcher.py").read_text(encoding="utf-8")
    # Exactly one tk.Tk() root across the entire Launcher
    assert src.count("tk.Tk()") == 1
    # Zero unstyled native tk.Button or tk.Scrollbar widgets (ttk.Button / ttk.Scrollbar only)
    assert re.search(r"\btk\.Button\(", src) is None
    assert re.search(r"\btk\.Scrollbar\(", src) is None
    # Explicit AppUserModelID for unified Windows taskbar grouping
    assert "SetCurrentProcessExplicitAppUserModelID" in src
    assert rl.APP_USER_MODEL_ID == "REKA.BIMProjectIntelligence.Launcher"
    # Every Toplevel has transient() ownership and branded window icon
    toplevel_count = src.count("tk.Toplevel(")
    assert toplevel_count >= 5
    assert src.count(".transient(") >= toplevel_count
    assert src.count("apply_window_brand_icon(") >= toplevel_count + 1


def test_configure_reka_styles_applies_dark_theme_and_scrollbars() -> None:
    import tkinter as tk

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No graphical display available for Tk in headless CI")
    try:
        root.withdraw()
        style = rl.configure_reka_styles(root)
        assert style.theme_use() == "clam"
        assert style.lookup("TButton", "background") == rl.BRAND_ELEVATED
        assert style.lookup("Accent.TButton", "background") == rl.BRAND_DEEP_PURPLE
        assert style.lookup("Vertical.TScrollbar", "troughcolor") == rl.BRAND_CHARCOAL
        assert style.lookup("Vertical.TScrollbar", "background") == rl.BRAND_ELEVATED
        assert style.lookup("Reka.TEntry", "fieldbackground") == rl.BRAND_CHARCOAL
    finally:
        root.destroy()

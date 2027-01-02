import importlib.util
import json
import sys
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "launcher") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "launcher"))

import reka_updater as upd


def _load_build_patch():
    spec = importlib.util.spec_from_file_location(
        "build_update_patch", REPO_ROOT / "scripts" / "build-update-patch.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.build_patch


def test_semver_prerelease_comparison():
    assert upd.is_newer_version("0.2.0-alpha.2", "0.2.0-alpha.1")
    assert upd.is_newer_version("0.2.0-alpha.10", "0.2.0-alpha.2")
    assert upd.is_newer_version("0.2.0-beta.1", "0.2.0-alpha.9")
    assert upd.is_newer_version("0.2.0", "0.2.0-rc.1")
    assert upd.is_newer_version("0.2.1", "0.2.0")
    assert not upd.is_newer_version("0.2.0-alpha.2", "0.2.0-alpha.2")
    assert not upd.is_newer_version("0.2.0-alpha.1", "0.2.0-alpha.2")


def test_build_patch_and_atomic_apply_skips_unchanged_runtime(tmp_path: Path):
    build_patch = _load_build_patch()
    base_dir = tmp_path / "base"
    target_dir = tmp_path / "target"
    install_dir = tmp_path / "install"
    out_dir = tmp_path / "out"

    # Unchanged large runtime file
    for d in (base_dir, target_dir, install_dir):
        (d / "node").mkdir(parents=True, exist_ok=True)
        (d / "node" / "node.exe").write_bytes(b"UNCHANGED_NODE_BINARY" * 100)
        (d / "web").mkdir(parents=True, exist_ok=True)

    # Changed file, deleted file, added file
    (base_dir / "web" / "server.js").write_text("console.log('v1');", encoding="utf-8")
    (base_dir / "web" / "old_unused.js").write_text("old", encoding="utf-8")
    (install_dir / "web" / "server.js").write_text("console.log('v1');", encoding="utf-8")
    (install_dir / "web" / "old_unused.js").write_text("old", encoding="utf-8")

    (target_dir / "web" / "server.js").write_text("console.log('v2');", encoding="utf-8")
    (target_dir / "web" / "viewer.js").write_text("console.log('3d');", encoding="utf-8")

    patch_path, manifest_path = build_patch(
        base_dir=base_dir,
        target_dir=target_dir,
        from_version="0.2.0-alpha.1",
        to_version="0.2.0-alpha.2",
        out_dir=out_dir,
        release_notes_summary="Added 3D viewer and bug fixes",
    )

    # Verify patch only contains changed/added files, NOT unchanged node.exe
    with zipfile.ZipFile(patch_path, "r") as zf:
        names = set(zf.namelist())
        assert "web/server.js" in names
        assert "web/viewer.js" in names
        assert "node/node.exe" not in names

    # Check update via local manifest
    # Point patch url to local filename for offline test
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["patches"][0]["url"] = patch_path.name
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    check = upd.check_for_updates("0.2.0-alpha.1", manifest_source=str(manifest_path))
    assert check.update_available is True
    assert check.latest_version == "0.2.0-alpha.2"
    assert check.artifact is not None
    assert check.artifact.kind == "patch"
    assert check.signature_status == "unsigned"

    # Download & verify SHA-256
    downloaded = upd.download_artifact(check.artifact, tmp_path / "dl" / patch_path.name)
    assert downloaded.is_file()

    # Apply atomically
    stopped = {"called": False}
    res = upd.apply_patch_archive(
        downloaded,
        install_dir,
        current_version="0.2.0-alpha.1",
        expected_to_version="0.2.0-alpha.2",
        stop_services_fn=lambda: stopped.__setitem__("called", True),
    )
    assert stopped["called"] is True
    assert res.files_updated == 2
    assert res.files_deleted == 1
    assert (install_dir / "web" / "server.js").read_text(encoding="utf-8") == "console.log('v2');"
    assert (install_dir / "web" / "viewer.js").read_text(encoding="utf-8") == "console.log('3d');"
    assert not (install_dir / "web" / "old_unused.js").exists()
    assert (install_dir / "node" / "node.exe").read_bytes() == b"UNCHANGED_NODE_BINARY" * 100


def test_sha256_mismatch_rejects_tampered_download(tmp_path: Path):
    fake_zip = tmp_path / "patch.zip"
    fake_zip.write_bytes(b"tampered bytes")
    artifact = upd.UpdateArtifact(
        kind="patch",
        filename="patch.zip",
        url=str(fake_zip),
        size_bytes=fake_zip.stat().st_size,
        sha256="0" * 64,
    )
    with pytest.raises(upd.UpdateSecurityError, match="SHA-256"):
        upd.download_artifact(artifact, tmp_path / "dest" / "patch.zip")


def test_path_traversal_and_user_data_protection():
    for bad in ("../outside.txt", "/etc/passwd", "C:\\Windows\\system.ini", "reka.db", "storage/model.ifc", "logs/api.log"):
        with pytest.raises(upd.UpdateSecurityError):
            upd.safe_relative_path(bad)


def test_rollback_restores_original_files_on_mid_update_failure(tmp_path: Path):
    build_patch = _load_build_patch()
    base_dir = tmp_path / "base"
    target_dir = tmp_path / "target"
    install_dir = tmp_path / "install"
    out_dir = tmp_path / "out"

    for d in (base_dir, target_dir, install_dir):
        d.mkdir(parents=True, exist_ok=True)
    (base_dir / "a.txt").write_text("orig-a", encoding="utf-8")
    (base_dir / "b.txt").write_text("orig-b", encoding="utf-8")
    (install_dir / "a.txt").write_text("orig-a", encoding="utf-8")
    (install_dir / "b.txt").write_text("orig-b", encoding="utf-8")

    (target_dir / "a.txt").write_text("new-a", encoding="utf-8")
    (target_dir / "b.txt").write_text("new-b", encoding="utf-8")
    (target_dir / "c_new.txt").write_text("brand-new", encoding="utf-8")

    patch_path, _ = build_patch(
        base_dir=base_dir,
        target_dir=target_dir,
        from_version="0.2.0-alpha.1",
        to_version="0.2.0-alpha.2",
        out_dir=out_dir,
    )

    real_replace = upd.os.replace
    calls = {"n": 0}

    def flaky_replace(src, dst):
        calls["n"] += 1
        if calls["n"] == 2:
            raise PermissionError("Simulated locked file on 2nd replacement")
        return real_replace(src, dst)

    with patch.object(upd.os, "replace", side_effect=flaky_replace):
        with pytest.raises(upd.UpdateApplyError, match="rolled back"):
            upd.apply_patch_archive(
                patch_path,
                install_dir,
                current_version="0.2.0-alpha.1",
                expected_to_version="0.2.0-alpha.2",
            )

    # Verify automatic rollback restored a.txt and b.txt and left no partial c_new.txt
    assert (install_dir / "a.txt").read_text(encoding="utf-8") == "orig-a"
    assert (install_dir / "b.txt").read_text(encoding="utf-8") == "orig-b"
    assert not (install_dir / "c_new.txt").exists()


def test_insecure_http_url_and_required_signature_blocked(tmp_path: Path):
    with pytest.raises(upd.UpdateSecurityError, match="HTTPS"):
        upd.fetch_manifest("http://example.com/update-manifest.json")

    manifest_file = tmp_path / "update-manifest.json"
    manifest_file.write_text(json.dumps({"latest_version": "0.2.0-alpha.3"}), encoding="utf-8")
    with pytest.raises(upd.UpdateSecurityError, match="unsigned"):
        upd.check_for_updates(
            "0.2.0-alpha.2",
            manifest_source=str(manifest_file),
            require_signature=True,
        )

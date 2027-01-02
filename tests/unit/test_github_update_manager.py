"""Unit tests for the REKA GitHub Release Update Manager (Workstream A).

Uses mocked GitHub REST API responses for deterministic CI execution.
"""

from __future__ import annotations

import hashlib
import json
import sys
import threading
import zipfile
from pathlib import Path
from unittest import mock

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "launcher"))

import reka_updater as upd  # noqa: E402


def _make_release(
    tag: str,
    *,
    draft: bool = False,
    prerelease: bool = False,
    assets: list[dict] | None = None,
    body: str = "Release notes",
) -> dict:
    return {
        "tag_name": tag,
        "name": f"REKA {tag}",
        "draft": draft,
        "prerelease": prerelease,
        "published_at": "2027-01-02T10:00:00Z",
        "html_url": f"https://github.com/Ziad-Amr1/bim-project-intelligence/releases/tag/{tag}",
        "body": body,
        "assets": assets or [],
    }


def _make_asset(name: str, size: int, sha256: str = "") -> dict:
    return {
        "name": name,
        "size": size,
        "browser_download_url": f"https://github.com/Ziad-Amr1/bim-project-intelligence/releases/download/v0.3.2/{name}",
        "digest": f"sha256:{sha256}" if sha256 else "",
    }


# ── RELEASE DISCOVERY & CHANNELS ──────────────────────────────────────────────


def test_stable_release_discovery_prefers_exact_incremental_patch(tmp_path: Path) -> None:
    patch_sha = "a" * 64
    full_sha = "b" * 64
    rel = _make_release(
        "v0.3.2",
        assets=[
            _make_asset("REKA-Portable-0.3.2-win-x64.zip", 160_000_000, full_sha),
            _make_asset("REKA-Patch-0.3.1-to-0.3.2-win-x64.zip", 12_000_000, patch_sha),
            _make_asset("REKA-Patch-0.3.0-to-0.3.2-win-x64.zip", 14_000_000, "c" * 64),
        ],
    )

    def fake_get(url: str, headers: dict, timeout: float):
        assert url.endswith("/releases/latest")
        return 200, {"etag": '"etag-v032"'}, json.dumps(rel).encode("utf-8")

    cache = tmp_path / "cache.json"
    res = upd.discover_github_release("0.3.1", channel="stable", arch="x64", cache_path=cache, http_get_fn=fake_get)
    assert res.update_available is True
    assert res.state == upd.UpdateState.UPDATE_AVAILABLE
    assert res.latest_version == "0.3.2"
    assert res.artifact is not None
    assert res.artifact.kind == "patch"
    assert res.artifact.filename == "REKA-Patch-0.3.1-to-0.3.2-win-x64.zip"
    assert res.artifact.sha256 == patch_sha
    assert res.savings_percent > 90


def test_etag_304_uses_cached_release(tmp_path: Path) -> None:
    rel = _make_release("v0.3.2", assets=[_make_asset("REKA-Portable-0.3.2-win-x64.zip", 150_000_000, "d" * 64)])
    calls: list[dict] = []

    def fake_get(url: str, headers: dict, timeout: float):
        calls.append(dict(headers))
        if headers.get("If-None-Match") == '"etag-1"':
            return 304, {}, b""
        return 200, {"etag": '"etag-1"'}, json.dumps(rel).encode("utf-8")

    cache = tmp_path / "cache.json"
    r1 = upd.discover_github_release("0.3.1", cache_path=cache, http_get_fn=fake_get)
    r2 = upd.discover_github_release("0.3.1", cache_path=cache, http_get_fn=fake_get)
    assert r1.from_cache is False
    assert r2.from_cache is True
    assert r2.latest_version == "0.3.2"
    assert calls[1].get("If-None-Match") == '"etag-1"'


def test_preview_channel_picks_highest_semver_and_excludes_drafts() -> None:
    releases = [
        _make_release("v0.3.9"),
        _make_release("v0.3.10"),
        _make_release("v0.4.0-beta.1", prerelease=True, assets=[_make_asset("REKA-Portable-0.4.0-beta.1-win-x64.zip", 100_000, "e" * 64)]),
        _make_release("v9.9.9", draft=True),
    ]

    def fake_get(url: str, headers: dict, timeout: float):
        assert "/releases?per_page=" in url
        return 200, {}, json.dumps(releases).encode("utf-8")

    res = upd.discover_github_release("0.3.9", channel="preview", arch="x64", http_get_fn=fake_get)
    assert res.update_available is True
    assert res.latest_version == "0.4.0-beta.1"
    assert res.is_prerelease is True


def test_semver_0_3_10_is_newer_than_0_3_9() -> None:
    assert upd.is_newer_version("0.3.10", "0.3.9") is True
    assert upd.is_newer_version("0.3.9", "0.3.10") is False


def test_fallback_to_full_package_when_patch_for_wrong_source_version() -> None:
    rel = _make_release(
        "v0.3.2",
        assets=[
            _make_asset("REKA-Patch-0.3.0-to-0.3.2-win-x64.zip", 10_000_000, "1" * 64),
            _make_asset("REKA-Portable-0.3.2-win-x64.zip", 160_000_000, "2" * 64),
        ],
    )
    res = upd.discover_github_release(
        "0.3.1",
        arch="x64",
        http_get_fn=lambda u, h, t: (200, {}, json.dumps(rel).encode("utf-8")),
    )
    assert res.artifact is not None
    assert res.artifact.kind == "full"
    assert res.artifact.filename == "REKA-Portable-0.3.2-win-x64.zip"


def test_incompatible_architecture_yields_no_artifact() -> None:
    rel = _make_release("v0.3.2", assets=[_make_asset("REKA-Portable-0.3.2-win-arm64.zip", 100_000, "3" * 64)])
    res = upd.discover_github_release(
        "0.3.1",
        arch="x64",
        http_get_fn=lambda u, h, t: (200, {}, json.dumps(rel).encode("utf-8")),
    )
    assert res.update_available is True
    assert res.artifact is None


def test_no_releases_404_returns_up_to_date() -> None:
    res = upd.discover_github_release(
        "0.3.1",
        http_get_fn=lambda u, h, t: (404, {}, b'{"message":"Not Found"}'),
    )
    assert res.update_available is False
    assert res.state == upd.UpdateState.UP_TO_DATE


def test_rate_limit_403_raises_rate_limit_error() -> None:
    with pytest.raises(upd.UpdateRateLimitError, match="rate limit"):
        upd.discover_github_release(
            "0.3.1",
            http_get_fn=lambda u, h, t: (403, {"x-ratelimit-remaining": "0"}, b"{}"),
        )


def test_offline_error_raises_update_error() -> None:
    def offline(u, h, t):
        raise OSError("Network unreachable")

    with pytest.raises(upd.UpdateError, match="offline or timed out"):
        upd.discover_github_release("0.3.1", http_get_fn=offline)


def test_invalid_tag_raises_update_error() -> None:
    rel = _make_release("not-a-semver-tag")
    with pytest.raises(upd.UpdateError, match="valid SemVer"):
        upd.discover_github_release(
            "0.3.1",
            http_get_fn=lambda u, h, t: (200, {}, json.dumps(rel).encode("utf-8")),
        )


# ── DOWNLOAD, CANCELLATION, SPACE, AND ARCHIVE VERIFICATION ───────────────────


def test_download_rejects_untrusted_host_when_github_enforced(tmp_path: Path) -> None:
    art = upd.UpdateArtifact(
        kind="patch",
        filename="REKA-Patch-0.3.1-to-0.3.2-win-x64.zip",
        url="https://evil.example.com/patch.zip",
        size_bytes=1024,
        sha256="a" * 64,
    )
    with pytest.raises(upd.UpdateSecurityError, match="not in allowed GitHub"):
        upd.download_artifact(art, tmp_path / "out.zip", enforce_github_hosts=True)


def test_download_cancellation_cleans_part_file(tmp_path: Path) -> None:
    src = tmp_path / "src.zip"
    with zipfile.ZipFile(src, "w") as zf:
        zf.writestr("hello.txt", "x" * 200_000)
    art = upd.UpdateArtifact(
        kind="patch",
        filename="src.zip",
        url=str(src),
        size_bytes=src.stat().st_size,
        sha256=upd.sha256_file(src),
    )
    cancel = threading.Event()
    cancel.set()
    dest = tmp_path / "dest.zip"
    with pytest.raises(upd.UpdateCancelledError):
        upd.download_artifact(art, dest, cancel_event=cancel)
    assert not dest.exists()
    assert not dest.with_suffix(".zip.part").exists()


def test_insufficient_disk_space_blocks_download(tmp_path: Path) -> None:
    art = upd.UpdateArtifact(
        kind="full",
        filename="big.zip",
        url=str(tmp_path / "missing.zip"),
        size_bytes=500_000_000,
        sha256="a" * 64,
    )
    fake_usage = mock.Mock(free=50 * 1024 * 1024)
    with mock.patch("shutil.disk_usage", return_value=fake_usage):
        with pytest.raises(upd.UpdateInsufficientSpaceError):
            upd.download_artifact(art, tmp_path / "out.zip")


def test_verify_downloaded_archive_blocks_wrong_patch_from_version_and_traversal(tmp_path: Path) -> None:
    bad_ver = tmp_path / "wrong_base.zip"
    with zipfile.ZipFile(bad_ver, "w") as zf:
        zf.writestr("patch-manifest.json", json.dumps({"from_version": "0.2.5", "to_version": "0.3.2"}))
        zf.writestr("README.md", "hi")
    with pytest.raises(upd.UpdateSecurityError, match="Incompatible patch base"):
        upd.verify_downloaded_archive(bad_ver, current_version="0.3.1")

    trav = tmp_path / "traversal.zip"
    with zipfile.ZipFile(trav, "w") as zf:
        zf.writestr("../escape.txt", "bad")
    with pytest.raises(upd.UpdateSecurityError, match="Path traversal"):
        upd.verify_downloaded_archive(trav, current_version="0.3.1")

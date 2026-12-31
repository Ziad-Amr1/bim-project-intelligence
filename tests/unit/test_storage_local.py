import os
from pathlib import Path

import pytest

from reka_core.infrastructure.storage.local import (
    LocalFileStorage,
    StorageObjectNotFoundError,
    StorageSecurityError,
)


def test_save_returns_relative_key_and_roundtrips(tmp_path):
    storage = LocalFileStorage(str(tmp_path / "store"))
    key = storage.save("projects/p1/models/m1/a.ifc", b"ISO-10303-21;")
    assert key == "projects/p1/models/m1/a.ifc"
    assert storage.read(key) == b"ISO-10303-21;"
    assert (tmp_path / "store" / "projects" / "p1" / "models" / "m1" / "a.ifc").is_file()


def test_read_supports_legacy_absolute_uri_inside_base(tmp_path):
    storage = LocalFileStorage(str(tmp_path / "store"))
    key = storage.save("legacy.ifc", b"hello")
    legacy_abs = str((storage.base_dir / key).resolve())
    assert storage.read(legacy_abs) == b"hello"


@pytest.mark.parametrize(
    "bad_key",
    [
        "",
        "   ",
        "../escape.ifc",
        "..\\escape.ifc",
        "a/../../escape.ifc",
        "/abs/path.ifc",
        "\\abs\\path.ifc",
        "C:/evil.ifc",
        "C:\\evil.ifc",
        "a/./b/../../c.ifc",
        "a/\x00b.ifc",
    ],
)
def test_save_rejects_unsafe_keys(tmp_path, bad_key):
    storage = LocalFileStorage(str(tmp_path / "store"))
    with pytest.raises(StorageSecurityError):
        storage.save(bad_key, b"x")


def test_read_rejects_absolute_path_outside_base(tmp_path):
    storage = LocalFileStorage(str(tmp_path / "store"))
    outside = tmp_path / "outside.ifc"
    outside.write_bytes(b"secret")
    with pytest.raises(StorageSecurityError):
        storage.read(str(outside.resolve()))


def test_read_rejects_relative_traversal(tmp_path):
    storage = LocalFileStorage(str(tmp_path / "store"))
    with pytest.raises(StorageSecurityError):
        storage.read("../../etc/passwd")


def test_read_missing_object_raises_not_found(tmp_path):
    storage = LocalFileStorage(str(tmp_path / "store"))
    with pytest.raises(StorageObjectNotFoundError):
        storage.read("missing/file.ifc")


def test_save_is_atomic_no_temp_files_left(tmp_path):
    storage = LocalFileStorage(str(tmp_path / "store"))
    storage.save("a.ifc", b"one")
    storage.save("a.ifc", b"two")
    assert storage.read("a.ifc") == b"two"
    leftovers = list((tmp_path / "store").glob(".tmp-*"))
    assert leftovers == []


def test_save_rejects_when_target_parent_is_symlink_outside_base(tmp_path):
    storage = LocalFileStorage(str(tmp_path / "store"))
    outside = tmp_path / "outside"
    outside.mkdir()
    link = storage.base_dir / "linked"
    try:
        os.symlink(outside, link, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlink not supported: {exc}")
    with pytest.raises(StorageSecurityError):
        storage.save("linked/escape.ifc", b"x")
    assert not (outside / "escape.ifc").exists()


def test_read_rejects_symlinked_file_pointing_outside_base(tmp_path):
    storage = LocalFileStorage(str(tmp_path / "store"))
    outside = tmp_path / "outside.ifc"
    outside.write_bytes(b"secret")
    link = storage.base_dir / "leak.ifc"
    try:
        os.symlink(outside, link)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlink not supported: {exc}")
    with pytest.raises(StorageSecurityError):
        storage.read("leak.ifc")

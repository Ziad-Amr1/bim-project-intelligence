from __future__ import annotations

import os
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath


class StorageObjectNotFoundError(FileNotFoundError):
    """Raised when a stored object cannot be found within the configured storage root."""


class StorageSecurityError(ValueError):
    """Raised when a storage key or URI attempts to escape the configured storage root."""


class LocalFileStorage:
    def __init__(self, base_dir: str = "storage") -> None:
        self._base_dir = Path(base_dir).resolve()
        self._base_dir.mkdir(parents=True, exist_ok=True)

    @property
    def base_dir(self) -> Path:
        return self._base_dir

    def save(self, object_key: str, content: bytes) -> str:
        relative_key = self._normalize_key(object_key)
        target = self._resolve_under_base(relative_key)
        self._ensure_no_symlink_escape(target)
        target.parent.mkdir(parents=True, exist_ok=True)

        fd, tmp_name = tempfile.mkstemp(prefix=".tmp-", dir=str(target.parent))
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, target)
        except Exception:
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except OSError:
                pass
            raise

        # Store a portable relative key; read() keeps legacy absolute-path compatibility.
        return relative_key

    def read(self, object_uri: str) -> bytes:
        target = self._resolve_read_target(object_uri)
        self._ensure_no_symlink_escape(target)
        try:
            return target.read_bytes()
        except FileNotFoundError as exc:
            raise StorageObjectNotFoundError(f"Stored object not found: {object_uri}") from exc

    def resolve_local_path(self, object_uri: str) -> str:
        target = self._resolve_read_target(object_uri)
        self._ensure_no_symlink_escape(target)
        if not target.exists():
            raise StorageObjectNotFoundError(f"Stored object not found: {object_uri}")
        return str(target)

    def _normalize_key(self, object_key: str) -> str:
        if object_key is None or not str(object_key).strip():
            raise StorageSecurityError("Storage key must not be empty")
        raw = str(object_key).strip().replace("\\", "/")
        if raw.startswith("/"):
            raise StorageSecurityError("Absolute storage keys are not allowed")
        if len(raw) >= 2 and raw[1] == ":" and raw[0].isalpha():
            raise StorageSecurityError("Absolute storage keys are not allowed")

        pure = PurePosixPath(raw)
        if pure.is_absolute() or any(part in {"..", ""} for part in pure.parts):
            # PureWindowsPath catches edge cases like drive-less rooted forms.
            win = PureWindowsPath(raw)
            if win.is_absolute() or win.drive or win.root:
                raise StorageSecurityError("Absolute storage keys are not allowed")
            raise StorageSecurityError("Storage key contains an invalid path segment")

        parts = [part for part in pure.parts if part not in {".", ""}]
        if not parts:
            raise StorageSecurityError("Storage key must not be empty")
        if any(part == ".." for part in parts):
            raise StorageSecurityError("Storage key traversal is not allowed")
        # Disallow NUL/control characters that can break filesystem semantics.
        for part in parts:
            if "\x00" in part or any(ord(ch) < 32 for ch in part):
                raise StorageSecurityError("Storage key contains invalid characters")
        return "/".join(parts)

    def _resolve_under_base(self, relative_key: str) -> Path:
        candidate = (self._base_dir / Path(*relative_key.split("/"))).resolve()
        if not self._is_within_base(candidate):
            raise StorageSecurityError("Storage key escapes the configured storage root")
        return candidate

    def _resolve_read_target(self, object_uri: str) -> Path:
        if object_uri is None or not str(object_uri).strip():
            raise StorageSecurityError("Storage URI must not be empty")
        raw = str(object_uri).strip()

        path = Path(raw)
        if path.is_absolute() or self._looks_like_windows_absolute(raw):
            candidate = path.resolve()
            if not self._is_within_base(candidate):
                raise StorageSecurityError("Storage URI escapes the configured storage root")
            return candidate

        relative_key = self._normalize_key(raw)
        return self._resolve_under_base(relative_key)

    def _ensure_no_symlink_escape(self, candidate: Path) -> None:
        # Reject if any existing ancestor under base is a symlink/junction pointing outside base.
        try:
            base = self._base_dir
            rel = candidate.relative_to(base)
        except ValueError as exc:
            raise StorageSecurityError("Storage path escapes the configured storage root") from exc

        current = base
        for part in rel.parts:
            current = current / part
            try:
                if current.exists() and current.is_symlink():
                    resolved = current.resolve()
                    if not self._is_within_base(resolved):
                        raise StorageSecurityError("Storage path escapes the configured storage root via symlink")
                    # Also disallow symlinks inside storage root to avoid surprising aliasing.
                    raise StorageSecurityError("Symlinked storage paths are not allowed")
            except OSError as exc:
                raise StorageSecurityError("Unable to validate storage path safely") from exc

    def _is_within_base(self, candidate: Path) -> bool:
        try:
            candidate.relative_to(self._base_dir)
            return True
        except ValueError:
            return False

    @staticmethod
    def _looks_like_windows_absolute(raw: str) -> bool:
        return len(raw) >= 2 and raw[1] == ":" and raw[0].isalpha()

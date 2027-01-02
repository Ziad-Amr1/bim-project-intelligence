"""Generate incremental REKA update patch zips and update-manifest.json.

Compares a previous staged portable release (--base-dir) against a new staged
portable release (--target-dir), packages ONLY changed/added files into
REKA-Patch-<from>-to-<to>-win-x64.zip with per-file SHA-256 checksums and
deleted file list, and writes/updates update-manifest.json for GitHub Releases.

Optional Ed25519 manifest signing is supported via --sign-key-b64 (requires
the 'cryptography' package at release-signing time).
"""

from __future__ import annotations

import argparse
import base64
import datetime
import json
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "launcher"))

from reka_updater import (  # noqa: E402
    DEFAULT_REPO,
    canonical_manifest_bytes,
    safe_relative_path,
    sha256_file,
)


def _walk_files(root: Path) -> dict[str, tuple[Path, str]]:
    """Return {posix_rel_path: (abs_path, sha256)} for all files under root."""
    out: dict[str, tuple[Path, str]] = {}
    base = root.resolve()
    for p in sorted(base.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(base).as_posix()
        # Skip update staging/backup or user data files if ever present
        try:
            safe_rel = safe_relative_path(rel)
        except Exception:
            continue
        out[safe_rel] = (p, sha256_file(p))
    return out


def _sign_manifest_if_requested(manifest: dict, sign_key_b64: str | None, key_id: str) -> None:
    if not sign_key_b64:
        return
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    except ImportError as exc:
        raise RuntimeError(
            "Signing requires the 'cryptography' package: pip install cryptography"
        ) from exc
    priv = Ed25519PrivateKey.from_private_bytes(base64.b64decode(sign_key_b64))
    sig = priv.sign(canonical_manifest_bytes(manifest))
    manifest["signature"] = {
        "algorithm": "ed25519",
        "key_id": key_id,
        "signature_b64": base64.b64encode(sig).decode("ascii"),
    }


def _validate_patch_inputs(base_dir: Path, target_dir: Path, from_version: str, to_version: str) -> None:
    if not from_version or not to_version:
        raise ValueError("Both from_version and to_version must be non-empty.")
    if from_version.strip() == to_version.strip():
        raise ValueError(f"from_version and to_version must differ (both are '{from_version}').")
    if not base_dir.is_dir():
        raise FileNotFoundError(f"Patch base directory does not exist: {base_dir}")
    if not target_dir.is_dir():
        raise FileNotFoundError(f"Patch target directory does not exist: {target_dir}")
    if base_dir.resolve() == target_dir.resolve():
        raise ValueError("base_dir and target_dir must be distinct directories.")
    # Guard against incompatible / empty base directories
    for label, d in (("base_dir", base_dir), ("target_dir", target_dir)):
        if not any(d.iterdir()):
            raise ValueError(f"Incompatible patch {label}: directory is empty ({d}).")


def build_patch(
    *,
    base_dir: Path,
    target_dir: Path,
    from_version: str,
    to_version: str,
    out_dir: Path,
    full_zip: Path | None = None,
    repo: str = DEFAULT_REPO,
    release_notes_summary: str = "",
    sign_key_b64: str | None = None,
    key_id: str = "reka-release-key-1",
) -> tuple[Path, Path]:
    _validate_patch_inputs(base_dir, target_dir, from_version, to_version)
    base_files = _walk_files(base_dir)
    target_files = _walk_files(target_dir)

    changed_or_added: dict[str, tuple[Path, str]] = {}
    added_files: list[str] = []
    modified_files: list[str] = []
    for rel, (abs_path, digest) in target_files.items():
        old = base_files.get(rel)
        if old is None:
            changed_or_added[rel] = (abs_path, digest)
            added_files.append(rel)
        elif old[1] != digest:
            changed_or_added[rel] = (abs_path, digest)
            modified_files.append(rel)

    deleted_files = sorted(set(base_files.keys()) - set(target_files.keys()))

    out_dir.mkdir(parents=True, exist_ok=True)
    patch_name = f"REKA-Patch-{from_version}-to-{to_version}-win-x64.zip"
    patch_path = out_dir / patch_name

    patch_manifest = {
        "schema_version": 1,
        "from_version": from_version,
        "to_version": to_version,
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "files": {rel: digest for rel, (_, digest) in sorted(changed_or_added.items())},
        "file_metadata": {
            rel: {"size_bytes": abs_path.stat().st_size}
            for rel, (abs_path, _) in sorted(changed_or_added.items())
        },
        "added_files": sorted(added_files),
        "modified_files": sorted(modified_files),
        "deleted_files": deleted_files,
    }

    with zipfile.ZipFile(patch_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("patch-manifest.json", json.dumps(patch_manifest, indent=2))
        for rel, (abs_path, _digest) in sorted(changed_or_added.items()):
            zf.write(abs_path, arcname=rel)

    patch_sha256 = sha256_file(patch_path)
    patch_size = patch_path.stat().st_size
    (out_dir / f"{patch_name}.sha256").write_text(
        f"{patch_sha256}  {patch_name}\n", encoding="utf-8"
    )

    tag = f"v{to_version}"
    release_base_url = f"https://github.com/{repo}/releases/download/{tag}"

    full_pkg_entry: dict = {}
    if full_zip is not None and full_zip.is_file():
        full_pkg_entry = {
            "filename": full_zip.name,
            "url": f"{release_base_url}/{full_zip.name}",
            "size_bytes": full_zip.stat().st_size,
            "sha256": sha256_file(full_zip),
        }

    manifest_path = out_dir / "update-manifest.json"
    existing_patches: list[dict] = []
    if manifest_path.is_file():
        try:
            prev = json.loads(manifest_path.read_text(encoding="utf-8"))
            if prev.get("latest_version") == to_version:
                existing_patches = [
                    p
                    for p in (prev.get("patches") or [])
                    if p.get("from_version") != from_version
                ]
        except (OSError, ValueError):
            existing_patches = []

    patch_entry = {
        "from_version": from_version,
        "to_version": to_version,
        "filename": patch_name,
        "url": f"{release_base_url}/{patch_name}",
        "size_bytes": patch_size,
        "sha256": patch_sha256,
        "file_count": len(changed_or_added),
        "deleted_files": deleted_files,
    }

    update_manifest: dict = {
        "schema_version": 1,
        "latest_version": to_version,
        "release_date": datetime.date.today().isoformat(),
        "release_notes_url": f"https://github.com/{repo}/releases/tag/{tag}",
        "release_notes_summary": release_notes_summary
        or f"REKA v{to_version} incremental update ({len(changed_or_added)} updated files, {len(deleted_files)} removed).",
        "full_package": full_pkg_entry,
        "patches": [*existing_patches, patch_entry],
    }

    _sign_manifest_if_requested(update_manifest, sign_key_b64, key_id)
    manifest_path.write_text(json.dumps(update_manifest, indent=2) + "\n", encoding="utf-8")

    print(f"Created patch: {patch_path} ({patch_size / (1024 * 1024):.2f} MB)")
    print(f"Changed/added files: {len(changed_or_added)} | Deleted files: {len(deleted_files)}")
    print(f"Patch SHA-256: {patch_sha256}")
    print(f"Updated manifest: {manifest_path}")
    return patch_path, manifest_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build an incremental REKA update patch zip and update-manifest.json"
    )
    parser.add_argument("--base-dir", required=True, help="Previous staged portable release directory")
    parser.add_argument("--target-dir", required=True, help="New staged portable release directory")
    parser.add_argument("--from-version", required=True, help="Previous version (e.g. 0.2.0-alpha.1)")
    parser.add_argument("--to-version", required=True, help="New version (e.g. 0.2.0-alpha.2)")
    parser.add_argument("--out-dir", default=str(REPO_ROOT / "dist"), help="Output directory")
    parser.add_argument("--full-zip", default=None, help="Optional path to full target release zip")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="GitHub owner/repo")
    parser.add_argument("--notes", default="", help="Short release notes summary")
    parser.add_argument("--notes-file", default=None, help="Path to markdown release notes file")
    parser.add_argument("--sign-key-b64", default=None, help="Optional base64 Ed25519 private key")
    parser.add_argument("--key-id", default="reka-release-key-1")
    args = parser.parse_args(argv)

    notes = args.notes
    if not notes and args.notes_file:
        notes = Path(args.notes_file).read_text(encoding="utf-8")[:4000]

    build_patch(
        base_dir=Path(args.base_dir),
        target_dir=Path(args.target_dir),
        from_version=args.from_version,
        to_version=args.to_version,
        out_dir=Path(args.out_dir),
        full_zip=Path(args.full_zip) if args.full_zip else None,
        repo=args.repo,
        release_notes_summary=notes,
        sign_key_b64=args.sign_key_b64,
        key_id=args.key_id,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

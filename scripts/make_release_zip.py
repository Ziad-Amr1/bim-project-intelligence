"""Create a deterministic release zip from a staged directory and write SHA-256 manifests."""

from __future__ import annotations

import argparse
import hashlib
import zipfile
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage-dir", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    stage = Path(args.stage_dir).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if not stage.is_dir():
        raise SystemExit(f"Stage directory not found: {stage}")

    manifest_lines: list[str] = []
    files = sorted(p for p in stage.rglob("*") if p.is_file())
    for f in files:
        if f.name == "SHA256SUMS.txt":
            continue
        rel = f.relative_to(stage).as_posix()
        manifest_lines.append(f"{sha256_file(f)}  {rel}")

    manifest_path = stage / "SHA256SUMS.txt"
    manifest_path.write_text("\n".join(manifest_lines) + "\n", encoding="utf-8", newline="\n")

    zip_path = out_dir / f"{stage.name}.zip"
    if zip_path.exists():
        zip_path.unlink()

    root_name = stage.name
    with zipfile.ZipFile(
        zip_path, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True
    ) as zf:
        for f in sorted(p for p in stage.rglob("*") if p.is_file()):
            rel = f.relative_to(stage).as_posix()
            info = zipfile.ZipInfo.from_file(f, arcname=f"{root_name}/{rel}")
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, f.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)

    zip_hash = sha256_file(zip_path)
    sha_sidecar = Path(str(zip_path) + ".sha256")
    sha_sidecar.write_text(f"{zip_hash}  {zip_path.name}\n", encoding="utf-8", newline="\n")

    size_mb = zip_path.stat().st_size / (1024 * 1024)
    print(f"Created: {zip_path}")
    print(f"Size: {size_mb:.2f} MB")
    print(f"SHA256: {zip_hash}")
    print(f"Payload files: {len(files)} (+ SHA256SUMS.txt)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

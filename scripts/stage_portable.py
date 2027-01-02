"""Stage a REKA portable Windows folder from prebuilt binaries and Next standalone output.

Copies standalone files without following symlinks and writes node_modules-links.json so
the launcher can recreate local directory junctions on the target machine at first run
(Next standalone links on Windows are file-flagged and junctions store absolute paths).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
from pathlib import Path


def safe_rmtree(path: Path) -> None:
    if path.exists():
        # shutil.rmtree unlinks symlinks/junctions themselves rather than recursing into them.
        shutil.rmtree(path, ignore_errors=False)


def stage(
    repo_root: Path,
    stage_dir: Path,
    version: str,
    skip_web: bool = False,
) -> Path:
    stage_dir = stage_dir.resolve()
    repo_root = repo_root.resolve()
    # Never allow staging over source folders
    forbidden = [
        repo_root / "apps",
        repo_root / "src",
        repo_root / "apps" / "web" / ".next",
        repo_root / "node_modules",
    ]
    if stage_dir == repo_root or any(f == stage_dir or f in stage_dir.parents for f in forbidden):
        raise SystemExit(f"Unsafe stage directory: {stage_dir}")
    safe_rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    bin_dir = repo_root / "dist" / "bin"
    for exe in ("reka-api.exe", "REKA-Launcher.exe"):
        src = bin_dir / exe
        if not src.is_file():
            raise SystemExit(f"Missing built executable: {src}")
        shutil.copy2(src, stage_dir / exe)

    standalone_root = repo_root / "apps" / "web" / ".next" / "standalone"
    server_candidates = list(standalone_root.rglob("server.js"))
    if not server_candidates:
        raise SystemExit(f"server.js not found under {standalone_root}")
    server_js = server_candidates[0]
    server_rel_parent = server_js.parent.relative_to(standalone_root)

    # Copy standalone tree WITHOUT following symlinks; record link manifest so the
    # launcher can recreate real directory junctions on the target machine at first run
    # (absolute paths inside junctions must be local to the user's install folder).
    temp_standalone = stage_dir / "_standalone_tmp"
    src_root_abs = os.path.abspath(str(standalone_root))
    links_manifest: list[dict[str, str]] = []

    def copy_real_tree(src_dir: str, dst_dir: str) -> None:
        os.makedirs(dst_dir, exist_ok=True)
        for name in os.listdir(src_dir):
            if name == "__pycache__" or name.endswith(".pyc"):
                continue
            s = os.path.join(src_dir, name)
            d = os.path.join(dst_dir, name)
            st = os.lstat(s)
            attrs = getattr(st, "st_file_attributes", 0)
            is_link = stat.S_ISLNK(st.st_mode) or bool(attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT)
            if is_link:
                raw = os.readlink(s)
                if raw.startswith("\\\\?\\"):
                    raw = raw[4:]
                target = raw if os.path.isabs(raw) else os.path.normpath(os.path.join(src_dir, raw))
                rel_target = os.path.relpath(os.path.abspath(target), src_root_abs).replace("\\", "/")
                rel_link = os.path.relpath(s, src_root_abs).replace("\\", "/")
                if rel_target.startswith("..") or rel_link.startswith(".."):
                    raise RuntimeError(f"Standalone symlink points outside package: {s} -> {target}")
                links_manifest.append({"link": rel_link, "target": rel_target})
                continue
            if stat.S_ISDIR(st.st_mode):
                copy_real_tree(s, d)
            elif stat.S_ISREG(st.st_mode):
                shutil.copyfile(s, d)

    copy_real_tree(src_root_abs, str(temp_standalone))

    src_web_root = temp_standalone / server_rel_parent
    web_dest = stage_dir / "web"
    shutil.move(str(src_web_root), str(web_dest))
    safe_rmtree(temp_standalone)

    (web_dest / "node_modules-links.json").write_text(
        json.dumps(links_manifest, indent=2), encoding="utf-8"
    )

    static_src = repo_root / "apps" / "web" / ".next" / "static"
    if static_src.is_dir():
        shutil.copytree(static_src, web_dest / ".next" / "static", symlinks=False, dirs_exist_ok=True)

    public_src = repo_root / "apps" / "web" / "public"
    if public_src.is_dir():
        shutil.copytree(public_src, web_dest / "public", symlinks=False, dirs_exist_ok=True)

    node_src = shutil.which("node")
    if not node_src:
        raise SystemExit("node executable not found on PATH")
    node_dest = stage_dir / "node"
    node_dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(node_src, node_dest / "node.exe")

    brand_assets_src = repo_root / "launcher" / "assets"
    if brand_assets_src.is_dir():
        shutil.copytree(brand_assets_src, stage_dir / "assets", dirs_exist_ok=True)

    for doc in ("README.md", "LICENSE"):
        src = repo_root / doc
        if src.is_file():
            shutil.copy2(src, stage_dir / doc)
    tester_guide = repo_root / "docs" / "TESTER_GUIDE.md"
    if tester_guide.is_file():
        shutil.copy2(tester_guide, stage_dir / "TESTER_GUIDE.md")
    for doc_rel in ("docs/BRAND_ASSETS.md", "docs/PRODUCT_IDENTITY.md", "docs/DESIGN_SYSTEM.md"):
        src = repo_root / doc_rel
        if src.is_file():
            dest = stage_dir / doc_rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)

    github_assets = repo_root / "github"
    for name in ("README-banner.svg", "README-banner.png", "section-divider.svg"):
        src = github_assets / name
        if src.is_file():
            dest = stage_dir / "github" / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
    images_src = repo_root / "docs" / "images"
    if images_src.is_dir():
        for pattern in ("*.png", "*.gif", "*.mp4", "*.md"):
            for img in images_src.glob(pattern):
                dest = stage_dir / "docs" / "images" / img.name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(img, dest)

    quick_start = (
        f"REKA — BIM Project Intelligence Platform - Portable Pre-release ({version})\n"
        + "=" * 62
        + "\n\n"
        "1. Double-click REKA-Launcher.exe\n"
        "2. Keep default ports (API 8000, Web 3000) for prebuilt mode and click Start.\n"
        "3. Wait until both services show Running & healthy; your browser opens automatically.\n"
        "4. Open http://127.0.0.1:8000/docs for the REST API reference.\n\n"
        "Notes:\n"
        "- No Python or Node installation is required for this package.\n"
        "- Data, uploaded IFC files, and logs are stored in %LOCALAPPDATA%\\REKA.\n"
        "- Local single-user pre-release: runs without authentication. Do not expose ports.\n"
        "- For quantity takeoff on your own models, export IFC with Base Quantities enabled.\n"
    )
    (stage_dir / "START-HERE.txt").write_text(quick_start, encoding="utf-8")

    return stage_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--stage-dir", required=True)
    parser.add_argument("--version", default="0.2.0-alpha.1")
    args = parser.parse_args()
    result = stage(Path(args.repo_root), Path(args.stage_dir), args.version)
    print(f"Staged portable package at: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

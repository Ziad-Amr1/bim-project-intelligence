"""REKA Component-Aware Incremental Build & Transactional Deployment Engine.

Default development workflow:
  1. Hash source inputs per component using a real dependency graph.
  2. Rebuild ONLY affected components while reusing PyInstaller & Next.js caches.
  3. Deploy ONLY changed/added/deleted managed files directly into the permanent
     testing root (default: E:\\REKA-Testing) with automatic rollback on failure.
  4. Perform a fast no-op when nothing relevant changed.

Full production releases remain explicit via:
  .\\scripts\\build-windows-package.ps1 -Mode Release
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Callable

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEPLOY_DIR = Path(r"E:\REKA-Testing")
DEFAULT_CACHE_DIR = REPO_ROOT / ".build-cache"

# Protected paths in the testing root that incremental deployment MUST NEVER overwrite or delete
PROTECTED_TOP_LEVEL = frozenset(
    {
        "archive",
        "data",
        "logs",
        "launcher-settings.json",
        "state.json",
        ".env",
        ".reka-deploy-backup",
    }
)
PROTECTED_EXTENSIONS = frozenset({".db", ".sqlite", ".sqlite3", ".db-wal", ".db-shm"})

# Ordered components
ALL_COMPONENTS = ("launcher", "api", "web", "assets", "docs")


@dataclasses.dataclass
class BuildPlan:
    affected: list[str]
    skipped: list[str]
    clean_caches: list[str]
    changed_inputs: dict[str, list[str]]
    input_hashes: dict[str, str]
    file_hashes: dict[str, str]

    @property
    def is_noop(self) -> bool:
        return len(self.affected) == 0


@dataclasses.dataclass
class DeployResult:
    target_dir: Path
    version: str
    added: list[str]
    modified: list[str]
    deleted: list[str]
    unchanged_count: int
    duration_seconds: float
    verified: bool
    manifest_path: Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def is_protected_rel_path(rel_posix: str) -> bool:
    """Return True if rel_posix refers to user data, Archive, logs, or settings."""
    norm = rel_posix.replace("\\", "/").lstrip("/")
    if not norm:
        return True
    first = norm.split("/", 1)[0].lower()
    if first in PROTECTED_TOP_LEVEL or first.startswith(".reka-deploy-backup"):
        return True
    if Path(norm).suffix.lower() in PROTECTED_EXTENSIONS:
        return True
    return False


def _iter_files(root: Path, rel_patterns: list[str], exclude_dirs: set[str] | None = None) -> list[Path]:
    exclude = exclude_dirs or {"__pycache__", ".git", ".venv", "node_modules", ".next", "dist", ".build-cache"}
    found: set[Path] = set()
    for pat in rel_patterns:
        target = root / pat
        if target.is_file():
            found.add(target)
        elif target.is_dir():
            for dirpath, dirnames, filenames in os.walk(target):
                dirnames[:] = sorted(d for d in dirnames if d not in exclude)
                for fn in sorted(filenames):
                    if fn.endswith((".pyc", ".pyo")):
                        continue
                    found.add(Path(dirpath) / fn)
    return sorted(found)


def component_input_files(repo_root: Path) -> dict[str, list[Path]]:
    """Explicit component dependency graph mapping each component to its true source inputs."""
    return {
        "launcher": _iter_files(
            repo_root,
            [
                "launcher/reka_launcher.py",
                "launcher/reka_updater.py",
                "launcher/assets",
                "scripts/reka-launcher.manifest",
                "scripts/generate_version_info.py",
                "shared/diagnostics/error-catalog.json",
                "src/reka_core/diagnostics",
            ],
        ),
        "api": _iter_files(
            repo_root,
            [
                "launcher/api_entry.py",
                "apps/api",
                "src/reka_core",
                "shared/diagnostics/error-catalog.json",
                "scripts/generate_version_info.py",
                "pyproject.toml",
            ],
        ),
        "web": _iter_files(
            repo_root,
            [
                "apps/web",
                "shared/diagnostics/error-catalog.json",
            ],
            exclude_dirs={"node_modules", ".next", ".turbo", "out", "coverage", "__pycache__"},
        ),
        "assets": _iter_files(
            repo_root,
            [
                "launcher/assets",
            ],
        ),
        "docs": _iter_files(
            repo_root,
            [
                "README.md",
                "LICENSE",
                "docs/TESTER_GUIDE.md",
                "docs/BRAND_ASSETS.md",
                "docs/PRODUCT_IDENTITY.md",
                "docs/DESIGN_SYSTEM.md",
                "docs/ASSETS_DISTRIBUTION_POLICY.md",
                "docs/diagnostics",
                "github/README-banner.svg",
                "github/README-banner.png",
                "github/section-divider.svg",
            ],
        ),
    }


def _hash_component_inputs(repo_root: Path, files: list[Path]) -> tuple[str, dict[str, str]]:
    h = hashlib.sha256()
    per_file: dict[str, str] = {}
    for p in files:
        rel = p.relative_to(repo_root).as_posix()
        digest = sha256_file(p)
        per_file[rel] = digest
        h.update(f"{rel}:{digest}\n".encode("utf-8"))
    return h.hexdigest(), per_file


def load_build_state(cache_dir: Path) -> dict:
    state_file = cache_dir / "build-state.json"
    if not state_file.is_file():
        return {}
    try:
        return json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_build_state(cache_dir: Path, state: dict) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp = cache_dir / "build-state.json.tmp"
    tmp.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, cache_dir / "build-state.json")


def compute_build_plan(
    repo_root: Path,
    cache_dir: Path,
    *,
    force_components: list[str] | None = None,
    require_outputs: bool = True,
) -> BuildPlan:
    """Determine which components genuinely need rebuilding based on input content hashes."""
    prev_state = load_build_state(cache_dir)
    prev_comp_hashes: dict[str, str] = prev_state.get("component_hashes", {})
    prev_file_hashes: dict[str, str] = prev_state.get("file_hashes", {})

    comp_inputs = component_input_files(repo_root)
    new_comp_hashes: dict[str, str] = {}
    all_file_hashes: dict[str, str] = {}
    changed_inputs: dict[str, list[str]] = {}
    affected: list[str] = []
    skipped: list[str] = []
    clean_caches: list[str] = []

    forced = set(force_components or [])
    bin_dir = repo_root / "dist" / "bin"

    for comp in ALL_COMPONENTS:
        comp_hash, per_file = _hash_component_inputs(repo_root, comp_inputs[comp])
        new_comp_hashes[comp] = comp_hash
        all_file_hashes.update(per_file)

        # Find specific changed files for this component
        changed = [
            rel
            for rel, digest in per_file.items()
            if prev_file_hashes.get(rel) != digest
        ]
        # Also detect removed inputs
        prev_prefix_missing = prev_comp_hashes.get(comp) != comp_hash

        output_missing = False
        if require_outputs:
            if comp == "launcher" and not (bin_dir / "REKA-Launcher.exe").is_file():
                output_missing = True
            elif comp == "api" and not (bin_dir / "reka-api.exe").is_file():
                output_missing = True
            elif comp == "web" and not list((repo_root / "apps" / "web" / ".next" / "standalone").rglob("server.js")):
                output_missing = True

        if comp in forced or prev_prefix_missing or output_missing:
            affected.append(comp)
            changed_inputs[comp] = changed or (["<output-missing>"] if output_missing else ["<forced>"])
            # Only invalidate PyInstaller cache when manifest or pyproject.toml changed
            if comp == "launcher" and any(
                c in ("scripts/reka-launcher.manifest", "pyproject.toml") for c in changed
            ):
                clean_caches.append("launcher")
            if comp == "api" and "pyproject.toml" in changed:
                clean_caches.append("api")
        else:
            skipped.append(comp)

    return BuildPlan(
        affected=affected,
        skipped=skipped,
        clean_caches=clean_caches,
        changed_inputs=changed_inputs,
        input_hashes=new_comp_hashes,
        file_hashes=all_file_hashes,
    )


def _run_cmd(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> None:
    res = subprocess.run(cmd, cwd=str(cwd), env=env)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed (exit {res.returncode}): {' '.join(cmd)}")


def build_affected_components(
    repo_root: Path,
    cache_dir: Path,
    plan: BuildPlan,
    version: str,
    api_origin: str = "http://127.0.0.1:8000",
) -> dict[str, float]:
    """Rebuild ONLY the components listed in plan.affected, reusing build caches."""
    timings: dict[str, float] = {}
    python_exe = repo_root / ".venv" / "Scripts" / "python.exe"
    if not python_exe.is_file():
        python_exe = Path(sys.executable)

    bin_dir = repo_root / "dist" / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    ver_dir = cache_dir / "pyinstaller-version"
    brand_icon = repo_root / "launcher" / "assets" / "reka-icon.ico"
    brand_assets_dir = repo_root / "launcher" / "assets"
    error_catalog = repo_root / "shared" / "diagnostics" / "error-catalog.json"
    launcher_manifest = repo_root / "scripts" / "reka-launcher.manifest"

    if "launcher" in plan.affected or "api" in plan.affected:
        _run_cmd(
            [
                str(python_exe),
                str(repo_root / "scripts" / "generate_version_info.py"),
                "--version",
                version,
                "--out-dir",
                str(ver_dir),
            ],
            cwd=repo_root,
        )

    if "api" in plan.affected:
        t0 = time.perf_counter()
        work_dir = cache_dir / "pyinstaller-api-work"
        spec_dir = cache_dir / "pyinstaller-spec"
        cmd = [
            str(python_exe),
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--onefile",
            "--distpath",
            str(bin_dir),
            "--workpath",
            str(work_dir),
            "--specpath",
            str(spec_dir),
            "--name",
            "reka-api",
            "--icon",
            str(brand_icon),
            "--version-file",
            str(ver_dir / "reka-api-version.txt"),
            "--paths",
            str(repo_root / "apps" / "api"),
            "--paths",
            str(repo_root / "src"),
            "--add-data",
            f"{error_catalog};diagnostics",
            "--collect-all",
            "ifcopenshell",
            "--collect-submodules",
            "uvicorn",
            "--collect-submodules",
            "reka_core",
            "--collect-submodules",
            "app",
            "--exclude-module",
            "pytest",
            str(repo_root / "launcher" / "api_entry.py"),
        ]
        if "api" in plan.clean_caches:
            cmd.insert(4, "--clean")
        print("==> [Incremental] Rebuilding reka-api.exe (cache reused)" if "api" not in plan.clean_caches else "==> [Incremental] Rebuilding reka-api.exe (clean cache)")
        _run_cmd(cmd, cwd=repo_root)
        timings["api"] = round(time.perf_counter() - t0, 2)

    if "launcher" in plan.affected:
        t0 = time.perf_counter()
        work_dir = cache_dir / "pyinstaller-launcher-work"
        spec_dir = cache_dir / "pyinstaller-spec"
        cmd = [
            str(python_exe),
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--onefile",
            "--windowed",
            "--distpath",
            str(bin_dir),
            "--workpath",
            str(work_dir),
            "--specpath",
            str(spec_dir),
            "--name",
            "REKA-Launcher",
            "--icon",
            str(brand_icon),
            "--manifest",
            str(launcher_manifest),
            "--version-file",
            str(ver_dir / "REKA-Launcher-version.txt"),
            "--paths",
            str(repo_root / "launcher"),
            "--paths",
            str(repo_root / "src"),
            "--add-data",
            f"{brand_assets_dir};assets",
            "--add-data",
            f"{error_catalog};diagnostics",
            "--collect-submodules",
            "reka_core.diagnostics",
            str(repo_root / "launcher" / "reka_launcher.py"),
        ]
        if "launcher" in plan.clean_caches:
            cmd.insert(4, "--clean")
        print("==> [Incremental] Rebuilding REKA-Launcher.exe (cache reused)" if "launcher" not in plan.clean_caches else "==> [Incremental] Rebuilding REKA-Launcher.exe (clean cache)")
        _run_cmd(cmd, cwd=repo_root)
        timings["launcher"] = round(time.perf_counter() - t0, 2)

    if "web" in plan.affected:
        t0 = time.perf_counter()
        print("==> [Incremental] Rebuilding Next.js standalone output (reusing .next/cache & node_modules)")
        env = os.environ.copy()
        env["NEXT_PUBLIC_API_URL"] = api_origin
        env["NEXT_TELEMETRY_DISABLED"] = "1"
        env["CI"] = "true"
        pnpm_bin = shutil.which("pnpm.cmd") or shutil.which("pnpm") or "pnpm"
        _run_cmd([pnpm_bin, "run", "build"], cwd=repo_root / "apps" / "web", env=env)
        timings["web"] = round(time.perf_counter() - t0, 2)

    return timings


def collect_component_payload(
    repo_root: Path,
    components: list[str],
    cache_dir: Path,
    version: str,
) -> dict[str, Path]:
    """Build a mapping {target_rel_posix: source_abs_path} for the specified components."""
    payload: dict[str, Path] = {}
    bin_dir = repo_root / "dist" / "bin"

    if "launcher" in components:
        exe = bin_dir / "REKA-Launcher.exe"
        if exe.is_file():
            payload["REKA-Launcher.exe"] = exe

    if "api" in components:
        exe = bin_dir / "reka-api.exe"
        if exe.is_file():
            payload["reka-api.exe"] = exe

    if "assets" in components:
        assets_dir = repo_root / "launcher" / "assets"
        if assets_dir.is_dir():
            for p in sorted(assets_dir.rglob("*")):
                if p.is_file():
                    payload[f"assets/{p.relative_to(assets_dir).as_posix()}"] = p

    if "docs" in components:
        for name in ("README.md", "LICENSE"):
            src = repo_root / name
            if src.is_file():
                payload[name] = src
        tg = repo_root / "docs" / "TESTER_GUIDE.md"
        if tg.is_file():
            payload["TESTER_GUIDE.md"] = tg
        for rel in (
            "docs/BRAND_ASSETS.md",
            "docs/PRODUCT_IDENTITY.md",
            "docs/DESIGN_SYSTEM.md",
            "docs/ASSETS_DISTRIBUTION_POLICY.md",
            "docs/diagnostics/README.md",
            "docs/diagnostics/ERROR_CATALOG.md",
        ):
            src = repo_root / rel
            if src.is_file():
                payload[rel] = src
        for name in ("README-banner.svg", "README-banner.png", "section-divider.svg"):
            src = repo_root / "github" / name
            if src.is_file():
                payload[f"github/{name}"] = src

    if "web" in components:
        # Stage web/ cleanly into a reusable cache subdir using stage_portable helpers
        web_stage = cache_dir / "web-stage"
        if web_stage.exists():
            shutil.rmtree(web_stage)
        web_stage.mkdir(parents=True, exist_ok=True)
        standalone_root = repo_root / "apps" / "web" / ".next" / "standalone"
        server_candidates = list(standalone_root.rglob("server.js"))
        if not server_candidates:
            raise RuntimeError(f"server.js not found under {standalone_root}")
        server_rel_parent = server_candidates[0].parent.relative_to(standalone_root)

        import stat as _stat
        src_root_abs = os.path.abspath(str(standalone_root))
        links_manifest: list[dict[str, str]] = []
        temp_standalone = web_stage / "_tmp"

        def _copy_real(s_dir: str, d_dir: str) -> None:
            os.makedirs(d_dir, exist_ok=True)
            for name in os.listdir(s_dir):
                if name == "__pycache__" or name.endswith(".pyc"):
                    continue
                s = os.path.join(s_dir, name)
                d = os.path.join(d_dir, name)
                st = os.lstat(s)
                attrs = getattr(st, "st_file_attributes", 0)
                is_link = _stat.S_ISLNK(st.st_mode) or bool(attrs & _stat.FILE_ATTRIBUTE_REPARSE_POINT)
                if is_link:
                    raw = os.readlink(s)
                    if raw.startswith("\\\\?\\"):
                        raw = raw[4:]
                    target = raw if os.path.isabs(raw) else os.path.normpath(os.path.join(s_dir, raw))
                    rel_target = os.path.relpath(os.path.abspath(target), src_root_abs).replace("\\", "/")
                    rel_link = os.path.relpath(s, src_root_abs).replace("\\", "/")
                    if rel_target.startswith("..") or rel_link.startswith(".."):
                        raise RuntimeError(f"Standalone symlink points outside package: {s} -> {target}")
                    links_manifest.append({"link": rel_link, "target": rel_target})
                    continue
                if _stat.S_ISDIR(st.st_mode):
                    _copy_real(s, d)
                elif _stat.S_ISREG(st.st_mode):
                    shutil.copyfile(s, d)

        _copy_real(src_root_abs, str(temp_standalone))
        web_dest = web_stage / "web"
        shutil.move(str(temp_standalone / server_rel_parent), str(web_dest))
        shutil.rmtree(temp_standalone, ignore_errors=True)
        (web_dest / "node_modules-links.json").write_text(json.dumps(links_manifest, indent=2), encoding="utf-8")

        static_src = repo_root / "apps" / "web" / ".next" / "static"
        if static_src.is_dir():
            shutil.copytree(static_src, web_dest / ".next" / "static", symlinks=False, dirs_exist_ok=True)
        public_src = repo_root / "apps" / "web" / "public"
        if public_src.is_dir():
            shutil.copytree(public_src, web_dest / "public", symlinks=False, dirs_exist_ok=True)

        for p in sorted(web_dest.rglob("*")):
            if p.is_file():
                payload[f"web/{p.relative_to(web_dest).as_posix()}"] = p

    return payload


def _stop_managed_reka_if_running(target_dir: Path) -> None:
    """Stop ONLY positively identified REKA-managed processes; never touch external processes."""
    sys.path.insert(0, str(REPO_ROOT / "launcher"))
    try:
        import reka_launcher as rl
        mgr = rl.ServiceManager(None)
        status = mgr.status()
        if any(status[k].get("ownership") == "managed" for k in ("api", "web")):
            print("==> Stopping REKA-managed services before deployment (external processes untouched)...")
            mgr.stop_all()
            time.sleep(0.5)
    except Exception as exc:
        print(f"    Warning: could not check running REKA services: {exc}")


def deploy_incremental(
    target_dir: Path,
    payload: dict[str, Path],
    *,
    version: str,
    rebuilt_components: list[str],
    skipped_components: list[str],
    delete_rel_paths: list[str] | None = None,
    stop_services: bool = True,
    verify_hook: Callable[[Path], None] | None = None,
) -> DeployResult:
    """Transactionally deploy ONLY changed/added/deleted managed files into target_dir.

    - Never touches Archive/, logs/, data/, launcher-settings.json, state.json, or *.db.
    - Backs up every replaced/deleted file to a transaction backup folder.
    - Verifies SHA-256 of every deployed file.
    - Automatically rolls back all changes if any copy, hash check, or verify_hook fails.
    """
    t0 = time.perf_counter()
    target_dir = target_dir.resolve()
    target_dir.mkdir(parents=True, exist_ok=True)

    if stop_services:
        _stop_managed_reka_if_running(target_dir)

    added: list[str] = []
    modified: list[str] = []
    deleted: list[str] = []
    unchanged_count = 0
    expected_hashes: dict[str, str] = {}

    for rel, src in sorted(payload.items()):
        if is_protected_rel_path(rel):
            raise RuntimeError(f"Refusing to deploy over protected path: {rel}")
        src_hash = sha256_file(src)
        expected_hashes[rel] = src_hash
        dst = target_dir / rel
        if not dst.exists():
            added.append(rel)
        elif sha256_file(dst) != src_hash:
            modified.append(rel)
        else:
            unchanged_count += 1

    for rel in sorted(delete_rel_paths or []):
        if is_protected_rel_path(rel):
            raise RuntimeError(f"Refusing to delete protected path: {rel}")
        if (target_dir / rel).is_file():
            deleted.append(rel)

    tx_id = uuid.uuid4().hex[:10]
    backup_dir = target_dir / f".reka-deploy-backup-{tx_id}"
    backed_up: list[str] = []
    created_new: list[str] = []

    try:
        if added or modified or deleted:
            backup_dir.mkdir(parents=True, exist_ok=True)

        # 1. Backup files that will be modified or deleted
        for rel in modified + deleted:
            src_existing = target_dir / rel
            bkp_dst = backup_dir / rel
            bkp_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_existing, bkp_dst)
            backed_up.append(rel)

        # 2. Apply additions and modifications atomically
        for rel in added + modified:
            src = payload[rel]
            dst = target_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp_dst = dst.with_name(f".{dst.name}.reka-tmp-{tx_id}")
            shutil.copy2(src, tmp_dst)
            os.replace(tmp_dst, dst)
            if rel in added:
                created_new.append(rel)

        # 3. Apply deletions
        for rel in deleted:
            p = target_dir / rel
            if p.is_file():
                p.unlink()

        # 4. Verify SHA-256 of every added/modified file
        for rel in added + modified:
            actual_hash = sha256_file(target_dir / rel)
            if actual_hash != expected_hashes[rel]:
                raise RuntimeError(
                    f"Hash verification failed for {rel}: expected {expected_hashes[rel]}, got {actual_hash}"
                )

        # 5. Optional post-deploy verification hook (e.g., health/junction check)
        if verify_hook is not None:
            verify_hook(target_dir)

        # 6. Write deployment-manifest.json
        manifest_path = target_dir / "deployment-manifest.json"
        existing_hashes: dict[str, str] = {}
        if manifest_path.is_file():
            try:
                existing_hashes = json.loads(manifest_path.read_text(encoding="utf-8")).get("file_hashes", {})
            except (OSError, ValueError):
                existing_hashes = {}
        existing_hashes.update(expected_hashes)
        for rel in deleted:
            existing_hashes.pop(rel, None)

        manifest = {
            "schema_version": 1,
            "version": version,
            "mode": "incremental",
            "deployed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "target_dir": str(target_dir),
            "rebuilt_components": rebuilt_components,
            "skipped_components": skipped_components,
            "added": added,
            "modified": modified,
            "deleted": deleted,
            "unchanged_count": unchanged_count,
            "file_hashes": existing_hashes,
        }
        tmp_manifest = target_dir / f".deployment-manifest.{tx_id}.tmp"
        tmp_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp_manifest, manifest_path)

    except Exception:
        # Roll back all modified/deleted files and remove newly added files
        for rel in created_new:
            p = target_dir / rel
            if p.is_file():
                try:
                    p.unlink()
                except OSError:
                    pass
        for rel in backed_up:
            bkp_src = backup_dir / rel
            dst = target_dir / rel
            if bkp_src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(bkp_src, dst)
        raise
    finally:
        if backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)

    return DeployResult(
        target_dir=target_dir,
        version=version,
        added=added,
        modified=modified,
        deleted=deleted,
        unchanged_count=unchanged_count,
        duration_seconds=round(time.perf_counter() - t0, 2),
        verified=True,
        manifest_path=manifest_path,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="REKA component-aware incremental build and deployment into permanent testing root."
    )
    parser.add_argument("--version", default="0.3.1", help="Version label for built executables & manifest")
    parser.add_argument("--target-dir", default=str(DEFAULT_DEPLOY_DIR), help="Permanent testing root (default: E:\\REKA-Testing)")
    parser.add_argument("--cache-dir", default=str(DEFAULT_CACHE_DIR), help="Persistent build cache directory")
    parser.add_argument("--api-origin", default="http://127.0.0.1:8000", help="Fallback API origin for Next build")
    parser.add_argument("--force", nargs="*", choices=ALL_COMPONENTS, default=None, help="Force rebuild of specific component(s)")
    parser.add_argument("--dry-run", action="store_true", help="Print build plan without building or deploying")
    parser.add_argument("--no-deploy", action="store_true", help="Build affected components without deploying")
    args = parser.parse_args(argv)

    t_total = time.perf_counter()
    cache_dir = Path(args.cache_dir)
    target_dir = Path(args.target_dir)

    plan = compute_build_plan(REPO_ROOT, cache_dir, force_components=args.force)
    print("=== REKA Incremental Build Plan ===")
    print(f"Affected components : {plan.affected or ['(none — up to date)']}")
    print(f"Skipped components  : {plan.skipped}")
    if plan.changed_inputs:
        for comp, files in plan.changed_inputs.items():
            preview = files[:5]
            suffix = f" (+{len(files) - 5} more)" if len(files) > 5 else ""
            print(f"  {comp}: {', '.join(preview)}{suffix}")

    if args.dry_run:
        return 0

    if plan.is_noop:
        # Fast true no-op if target_dir already has a deployment-manifest.json
        manifest_file = target_dir / "deployment-manifest.json"
        if args.no_deploy or manifest_file.is_file():
            print(f"No-op: all components and {target_dir} are already current ({round(time.perf_counter() - t_total, 2)}s).")
            return 0
        payload = collect_component_payload(REPO_ROOT, list(ALL_COMPONENTS), cache_dir, args.version)
        res = deploy_incremental(
            target_dir,
            payload,
            version=args.version,
            rebuilt_components=[],
            skipped_components=plan.skipped,
        )
        print(
            f"Synced {len(res.added)} added, {len(res.modified)} modified, {len(res.deleted)} deleted "
            f"into {target_dir} ({res.duration_seconds}s)."
        )
        return 0

    timings = build_affected_components(
        REPO_ROOT,
        cache_dir,
        plan,
        version=args.version,
        api_origin=args.api_origin,
    )

    save_build_state(
        cache_dir,
        {
            "schema_version": 1,
            "version": args.version,
            "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "component_hashes": plan.input_hashes,
            "file_hashes": plan.file_hashes,
        },
    )

    if not args.no_deploy:
        payload = collect_component_payload(REPO_ROOT, plan.affected, cache_dir, args.version)
        res = deploy_incremental(
            target_dir,
            payload,
            version=args.version,
            rebuilt_components=plan.affected,
            skipped_components=plan.skipped,
        )
        print(
            f"Deployed to {res.target_dir}: +{len(res.added)} added, ~{len(res.modified)} modified, "
            f"-{len(res.deleted)} deleted, ={res.unchanged_count} unchanged ({res.duration_seconds}s)"
        )

    print(
        f"Incremental run complete in {round(time.perf_counter() - t_total, 2)}s "
        f"(component timings: {timings})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

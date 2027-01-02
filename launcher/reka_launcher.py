"""REKA Windows Launcher (GUI + CLI).

Manages the REKA FastAPI service and Next.js web service as tracked child processes.
Never terminates a process unless it is recorded in REKA's own state file AND its
command line matches what REKA launched.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

try:
    import reka_updater
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import reka_updater

try:
    from reka_core.diagnostics import (
        RekaDiagnosticError,
        configure_structured_logging,
        export_diagnostic_report,
        make_diagnostic_error,
        read_recent_errors,
        record_diagnostic_error,
        resolve_writable_log_dir,
    )
except ImportError:
    _repo_src = Path(__file__).resolve().parents[1] / "src"
    if _repo_src.is_dir() and str(_repo_src) not in sys.path:
        sys.path.insert(0, str(_repo_src))
    from reka_core.diagnostics import (
        RekaDiagnosticError,
        configure_structured_logging,
        export_diagnostic_report,
        make_diagnostic_error,
        read_recent_errors,
        record_diagnostic_error,
        resolve_writable_log_dir,
    )

APP_NAME = "REKA"
APP_SUBTITLE = "BIM Project Intelligence"
APP_TAGLINE = "BIM Project Intelligence Platform"
VERSION = "0.3.1"
DEFAULT_API_PORT = 8000
DEFAULT_WEB_PORT = 3000
DEFAULT_PORT_SEARCH_LIMIT = 50
MIN_TERMINAL_FONT_SIZE = 7
MAX_TERMINAL_FONT_SIZE = 22
DEFAULT_TERMINAL_FONT_SIZE = 10

BRAND_BG = "#110F1C"
BRAND_SURFACE = "#16122A"
BRAND_ELEVATED = "#1F183D"
BRAND_SELECTED = "#2A2148"
BRAND_BORDER = "#2E2948"
BRAND_PURPLE = "#8B5CF6"
BRAND_DEEP_PURPLE = "#6D28D9"
BRAND_HOVER_PURPLE = "#5B21B6"
BRAND_LAVENDER = "#A78BFA"
BRAND_OFFWHITE = "#F3F1ED"
BRAND_MUTED = "#A4A0BA"
BRAND_CHARCOAL = "#0E0E14"
BRAND_STATUS_OK = "#4ADE80"
BRAND_STATUS_WARN = "#FBBF24"
BRAND_STATUS_ERR = "#F87171"

IS_WINDOWS = sys.platform.startswith("win")
CREATE_NO_WINDOW = 0x08000000 if IS_WINDOWS else 0
CREATE_NEW_PROCESS_GROUP = 0x00000200 if IS_WINDOWS else 0


def default_data_dir() -> Path:
    if IS_WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "REKA"
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "reka"


def app_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def brand_assets_dirs() -> list[Path]:
    dirs: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        dirs.append(Path(meipass) / "assets")
    dirs.append(app_base_dir() / "assets")
    dirs.append(Path(__file__).resolve().parent / "assets")
    unique: list[Path] = []
    for d in dirs:
        if d not in unique:
            unique.append(d)
    return unique


def brand_asset_path(filename: str) -> Path | None:
    for folder in brand_assets_dirs():
        candidate = folder / filename
        if candidate.is_file():
            return candidate
    return None


def brand_assets_status() -> dict[str, object]:
    expected = {
        "icon_ico": "reka-icon.ico",
        "icon_png": "icon-256.png",
        "header_logo_png": "logo-header-320.png",
        "splash_bg_png": "splash-bg-880.png",
        "splash_logo_png": "logo-primary-400.png",
    }
    found = {key: brand_asset_path(filename) for key, filename in expected.items()}
    return {
        "all_present": all(p is not None for p in found.values()),
        **{key: str(p) if p is not None else None for key, p in found.items()},
    }


def find_repo_root() -> Path | None:
    env_root = os.environ.get("REKA_HOME")
    candidates: list[Path] = []
    if env_root:
        candidates.append(Path(env_root))
    here = app_base_dir()
    candidates.extend([here, here.parent, Path.cwd()])
    for candidate in candidates:
        if (candidate / "apps" / "api" / "app" / "main.py").is_file() and (
            candidate / "pyproject.toml"
        ).is_file():
            return candidate.resolve()
    return None


def port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.35)
        if sock.connect_ex((host, port)) == 0:
            return True
    # Also verify bindability so listening/TIME_WAIT sockets on 0.0.0.0 or 127.0.0.1 are detected.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind((host, port))
            return False
        except OSError:
            return True


def find_available_port(
    preferred_port: int,
    *,
    host: str = "127.0.0.1",
    exclude_ports: set[int] | tuple[int, ...] = (),
    max_attempts: int = DEFAULT_PORT_SEARCH_LIMIT,
) -> int:
    """Return preferred_port if available, otherwise the next free port within max_attempts."""
    if not (1024 <= preferred_port <= 65535):
        raise RuntimeError(f"Preferred port {preferred_port} must be between 1024 and 65535.")
    attempts = max(1, int(max_attempts))
    excluded = set(exclude_ports)
    upper = min(65535, preferred_port + attempts - 1)
    for candidate in range(preferred_port, upper + 1):
        if candidate in excluded:
            continue
        if not port_in_use(host, candidate):
            return candidate
    raise RuntimeError(
        f"No available port found in range {preferred_port}-{upper} "
        f"(checked {upper - preferred_port + 1} ports). Close an occupied port or choose a different starting port."
    )


def get_process_identity(pid: int) -> dict[str, object] | None:
    """Return OS-level process identity (creation_time + executable) for strict PID-reuse defense."""
    if pid <= 0:
        return None
    if not IS_WINDOWS:
        stat_path = Path(f"/proc/{pid}/stat")
        if not stat_path.is_file():
            return None
        try:
            stat_text = stat_path.read_text(encoding="utf-8", errors="replace")
            rparen = stat_text.rfind(")")
            fields = stat_text[rparen + 2 :].split()
            starttime = int(fields[19]) if len(fields) > 19 else 0
            try:
                exe = str(os.readlink(f"/proc/{pid}/exe"))
            except OSError:
                exe = ""
            return {"pid": pid, "creation_time": starttime, "executable": exe}
        except (OSError, ValueError):
            return None

    try:
        import ctypes
        from ctypes import wintypes

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            return None
        try:
            exit_code = wintypes.DWORD()
            if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                STILL_ACTIVE = 259
                if exit_code.value != STILL_ACTIVE:
                    return None
            creation = wintypes.FILETIME()
            exit_t = wintypes.FILETIME()
            kernel_t = wintypes.FILETIME()
            user_t = wintypes.FILETIME()
            if not kernel32.GetProcessTimes(
                handle,
                ctypes.byref(creation),
                ctypes.byref(exit_t),
                ctypes.byref(kernel_t),
                ctypes.byref(user_t),
            ):
                return None
            creation_ticks = (int(creation.dwHighDateTime) << 32) | int(creation.dwLowDateTime)

            buf_len = wintypes.DWORD(1024)
            buf = ctypes.create_unicode_buffer(1024)
            exe = ""
            if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(buf_len)):
                exe = buf.value
            return {"pid": pid, "creation_time": creation_ticks, "executable": exe}
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        return None


def http_ok(url: str, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, OSError, ValueError):
        return False


def api_healthy(port: int) -> bool:
    url = f"http://127.0.0.1:{port}/health"
    try:
        with urllib.request.urlopen(url, timeout=2.0) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("status") == "ok"
    except (urllib.error.URLError, OSError, ValueError):
        return False


def process_command_line(pid: int) -> str:
    if not IS_WINDOWS:
        try:
            return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\x00", b" ").decode(
                "utf-8", errors="replace"
            )
        except OSError:
            return ""
    cmd = [
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine",
    ]
    try:
        out = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=CREATE_NO_WINDOW,
        )
        return (out.stdout or "").strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if not IS_WINDOWS:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    out = subprocess.run(
        ["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True,
        timeout=10,
        creationflags=CREATE_NO_WINDOW,
    ).stdout
    return str(int(pid)) in out and "No tasks" not in out


def terminate_tree(pid: int) -> None:
    if not IS_WINDOWS:
        try:
            os.killpg(pid, signal.SIGTERM)
        except OSError:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        return
    subprocess.run(
        ["taskkill", "/PID", str(int(pid)), "/T", "/F"],
        capture_output=True,
        timeout=20,
        creationflags=CREATE_NO_WINDOW,
    )


class ManifestLinkSecurityError(RuntimeError):
    """Raised when a web link manifest entry is malformed, traverses outside web_root, or is unsafe."""


def _validate_manifest_rel_parts(raw: object, field_name: str) -> list[str]:
    """Lexically validate a manifest relative path without following existing filesystem links."""
    if not isinstance(raw, str) or not raw.strip():
        raise ManifestLinkSecurityError(f"Empty or non-string '{field_name}' path in web link manifest")
    norm = raw.strip().replace("\\", "/")
    if "\x00" in norm:
        raise ManifestLinkSecurityError(f"NUL byte in '{field_name}' path: {raw!r}")
    if norm.startswith("/") or norm.startswith("//") or norm.startswith("?"):
        raise ManifestLinkSecurityError(f"Absolute or UNC path not allowed in '{field_name}': {raw!r}")
    if len(norm) >= 2 and norm[1] == ":" and norm[0].isalpha():
        raise ManifestLinkSecurityError(f"Drive-letter path not allowed in '{field_name}': {raw!r}")
    parts = [p for p in norm.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise ManifestLinkSecurityError(f"Path traversal blocked in '{field_name}': {raw!r}")
    return parts


def _is_path_within_root(candidate: Path, root_abs: Path) -> bool:
    try:
        root_norm = os.path.normcase(os.path.abspath(str(root_abs)))
        cand_norm = os.path.normcase(os.path.abspath(str(candidate)))
        if cand_norm == root_norm:
            return False
        return os.path.commonpath([root_norm, cand_norm]) == root_norm
    except ValueError:
        return False


def _ensure_ancestors_safe(root_abs: Path, target_parent: Path) -> None:
    """Verify no existing ancestor between root_abs and target_parent is a link escaping root_abs."""
    rel = os.path.relpath(str(target_parent), str(root_abs))
    if rel == "." or rel.startswith(".."):
        return
    cur = root_abs
    for part in Path(rel).parts:
        cur = cur / part
        if os.path.lexists(str(cur)):
            st = os.lstat(str(cur))
            attrs = getattr(st, "st_file_attributes", 0)
            is_reparse = bool(attrs & 0x0400) or os.path.islink(str(cur))
            if is_reparse:
                resolved = cur.resolve()
                if not _is_path_within_root(resolved, root_abs):
                    raise ManifestLinkSecurityError(
                        f"Ancestor symlink/junction escapes package root: {cur} -> {resolved}"
                    )


def _same_canonical_dir(a: Path, b: Path) -> bool:
    sa = str(a).removeprefix("\\\\?\\")
    sb = str(b).removeprefix("\\\\?\\")
    return os.path.normcase(os.path.abspath(sa)) == os.path.normcase(os.path.abspath(sb))


def ensure_web_junctions(web_root: Path) -> None:
    """Materialize pnpm-style links as Windows directory junctions on the target machine.

    Validates link and target paths lexically and canonically under web_root without
    calling .resolve() on an already-existing stale junction (which would follow an old
    absolute path after moving/renaming a Portable folder and falsely fail containment).
    """
    manifest_path = web_root / "node_modules-links.json"
    if not manifest_path.is_file():
        return
    try:
        entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ManifestLinkSecurityError(f"Invalid web link manifest {manifest_path}: {exc}") from exc
    if not isinstance(entries, list):
        raise ManifestLinkSecurityError("Web link manifest must be a JSON array")

    root_abs = web_root.resolve()
    for entry in entries:
        if not isinstance(entry, dict) or "link" not in entry or "target" not in entry:
            raise ManifestLinkSecurityError(f"Malformed web link manifest entry: {entry!r}")

        link_parts = _validate_manifest_rel_parts(entry["link"], "link")
        target_parts = _validate_manifest_rel_parts(entry["target"], "target")

        # Link path is validated lexically (do NOT .resolve() before checking stale junctions!)
        link_path = Path(os.path.normpath(os.path.join(str(root_abs), *link_parts)))
        if not _is_path_within_root(link_path, root_abs):
            raise ManifestLinkSecurityError(f"Unsafe web link path in manifest: {entry}")
        _ensure_ancestors_safe(root_abs, link_path.parent)

        # Target path MUST resolve canonically inside web_root and exist as a real directory
        target_lexical = Path(os.path.normpath(os.path.join(str(root_abs), *target_parts)))
        if not _is_path_within_root(target_lexical, root_abs):
            raise ManifestLinkSecurityError(f"Unsafe web target path in manifest: {entry}")
        target_path = target_lexical.resolve()
        if not _is_path_within_root(target_path, root_abs):
            raise ManifestLinkSecurityError(f"Web link target resolves outside package root: {entry}")
        if not target_path.is_dir():
            raise ManifestLinkSecurityError(f"Missing web link target directory: {target_path}")

        # Inspect existing link_path without falsely trusting a relocated/stale junction
        if os.path.lexists(str(link_path)):
            st = os.lstat(str(link_path))
            attrs = getattr(st, "st_file_attributes", 0)
            is_reparse = bool(attrs & 0x0400) or os.path.islink(str(link_path))
            if is_reparse:
                try:
                    raw_existing = os.readlink(str(link_path)).removeprefix("\\\\?\\")
                    existing_target = Path(raw_existing)
                    if not existing_target.is_absolute():
                        existing_target = (link_path.parent / existing_target).resolve()
                    if _same_canonical_dir(existing_target, target_path) and link_path.is_dir():
                        continue
                except OSError:
                    pass
                # Stale, broken, or relocated junction — remove safely before recreating
                try:
                    os.rmdir(str(link_path))
                except OSError:
                    try:
                        link_path.unlink()
                    except OSError as exc:
                        raise RuntimeError(f"Cannot replace stale link {link_path}: {exc}") from exc
            elif link_path.is_dir():
                # Already a real directory
                continue
            else:
                link_path.unlink()

        link_path.parent.mkdir(parents=True, exist_ok=True)

        if IS_WINDOWS:
            res = subprocess.run(
                ["cmd.exe", "/d", "/c", "mklink", "/J", str(link_path), str(target_path)],
                capture_output=True,
                text=True,
                timeout=30,
                creationflags=CREATE_NO_WINDOW,
            )
            if res.returncode != 0:
                raise RuntimeError(
                    f"Failed to create junction {link_path} -> {target_path}: {res.stderr or res.stdout}"
                )
        else:
            os.symlink(str(target_path), str(link_path), target_is_directory=True)


class ServiceManager:
    """Owns API and Web child processes using a persisted state file."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir else default_data_dir()
        self.logs_dir = self.data_dir / "logs"
        self.storage_dir = self.data_dir / "storage"
        self.db_path = self.data_dir / "reka.db"
        self.state_path = self.data_dir / "state.json"
        self.base_dir = app_base_dir()

    # ------------------------------------------------------------------ state
    def _read_state(self) -> dict:
        if not self.state_path.is_file():
            return {}
        try:
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _write_state(self, state: dict) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.replace(tmp, self.state_path)

    def _state_matches(self, key: str, record: dict) -> bool:
        """Positively verify that a recorded PID is still the exact REKA-managed process.

        Checks:
        1. PID is alive.
        2. OS process creation timestamp matches recorded creation_time (defeats PID reuse).
        3. Executable path/basename matches recorded executable (if present).
        4. Live command line contains all expected launch markers.
        Uncertain ownership is always treated as unmanaged (False).
        """
        if not isinstance(record, dict):
            return False
        pid = int(record.get("pid") or 0)
        if not pid or not pid_alive(pid):
            return False

        recorded_ct = record.get("creation_time")
        recorded_exe = str(record.get("executable") or "").strip().lower()
        identity = get_process_identity(pid)
        if recorded_ct is not None:
            if identity is None or identity.get("creation_time") != recorded_ct:
                return False
        if recorded_exe and identity is not None:
            live_exe = str(identity.get("executable") or "").strip().lower()
            if live_exe and Path(live_exe).name != Path(recorded_exe).name:
                return False

        markers = record.get("markers", [])
        if not markers:
            return False
        cmdline = process_command_line(pid).lower()
        if not cmdline:
            return False
        return all(m.lower() in cmdline for m in markers)

    # --------------------------------------------------------------- resolve
    def resolve_backend(self, api_port: int, seed_demo: bool, cors_origins: str) -> tuple[list[str], Path | None, dict, list[str]]:
        db_url = "sqlite:///" + str(self.db_path.resolve()).replace("\\", "/")
        env = {
            "REKA_DATABASE_URL": db_url,
            "REKA_STORAGE_DIR": str(self.storage_dir.resolve()),
            "REKA_CREATE_TABLES_ON_STARTUP": "true",
            "REKA_SEED_DEMO_DATA": "true" if seed_demo else "false",
            "REKA_CORS_ORIGINS": cors_origins,
            "REKA_API_PORT": str(api_port),
            "REKA_HOST": "127.0.0.1",
        }

        for candidate in (
            self.base_dir / "reka-api.exe",
            self.base_dir / "runtime" / "reka-api.exe",
            self.base_dir / "reka-api",
        ):
            if candidate.is_file():
                return (
                    [str(candidate)],
                    self.base_dir,
                    env,
                    ["reka-api"],
                )

        repo = find_repo_root()
        if repo is None:
            raise RuntimeError(
                "Could not find reka-api binary next to the launcher or a REKA source checkout. "
                "Set REKA_HOME to the repository root, or place reka-api.exe beside the launcher."
            )
        venv_py = repo / ".venv" / "Scripts" / "python.exe"
        python_exe = str(venv_py) if venv_py.is_file() else sys.executable
        if getattr(sys, "frozen", False) and python_exe == sys.executable:
            raise RuntimeError(
                "Source checkout found but no .venv Python exists and launcher is frozen. "
                "Create .venv and install '.[dev]' first, or use the portable package with reka-api.exe."
            )
        src_dir = str(repo / "src")
        existing_pp = os.environ.get("PYTHONPATH", "")
        env["PYTHONPATH"] = src_dir + (os.pathsep + existing_pp if existing_pp else "")
        # Force local in-process queue unless user explicitly overrides after launch.
        env.pop("REKA_REDIS_URL", None)
        env["REKA_REDIS_URL"] = ""
        cmd = [
            python_exe,
            "-m",
            "uvicorn",
            "app.main:app",
            "--app-dir",
            str(repo / "apps" / "api"),
            "--host",
            "127.0.0.1",
            "--port",
            str(api_port),
        ]
        return cmd, repo, env, ["uvicorn", f"--port {api_port}"]

    def resolve_frontend(self, web_port: int, api_port: int) -> tuple[list[str], Path | None, dict, list[str]]:
        api_origin = f"http://127.0.0.1:{api_port}"
        env = {
            "REKA_API_URL": api_origin,
            "NEXT_PUBLIC_API_URL": api_origin,
            "PORT": str(web_port),
            "HOSTNAME": "127.0.0.1",
            "NEXT_TELEMETRY_DISABLED": "1",
        }

        # Standalone prebuilt web next to launcher: web/server.js with bundled node/node.exe
        web_server = self.base_dir / "web" / "server.js"
        bundled_node = self.base_dir / "node" / "node.exe"
        if web_server.is_file() and bundled_node.is_file():
            ensure_web_junctions(web_server.parent)
            return [str(bundled_node), str(web_server)], web_server.parent, env, ["node", "server.js"]

        # Source checkout web
        repo = find_repo_root()
        if repo is None:
            raise RuntimeError(
                "Could not find web/server.js bundle or a REKA source checkout with apps/web. "
                "Set REKA_HOME to the repository root."
            )
        web_dir = repo / "apps" / "web"
        if not (web_dir / "node_modules").is_dir():
            raise RuntimeError(
                f"Frontend dependencies are not installed in {web_dir}. "
                f"Run 'cd apps/web && pnpm install --frozen-lockfile' first."
            )
        pnpm = shutil.which("pnpm") or shutil.which("pnpm.cmd")
        if IS_WINDOWS and pnpm and not pnpm.lower().endswith(".cmd"):
            pnpm_cmd = shutil.which("pnpm.cmd")
            if pnpm_cmd:
                pnpm = pnpm_cmd

        build_id = web_dir / ".next" / "BUILD_ID"
        if build_id.is_file():
            # Prefer production server if built; note NEXT_PUBLIC_API_URL is inlined at build time.
            node = shutil.which("node")
            if node and (web_dir / "node_modules" / "next" / "dist" / "bin" / "next").is_file():
                next_bin = str(web_dir / "node_modules" / "next" / "dist" / "bin" / "next")
                return (
                    [node, next_bin, "start", "-H", "127.0.0.1", "-p", str(web_port)],
                    web_dir,
                    env,
                    ["next", f"{web_port}"],
                )

        if not pnpm:
            raise RuntimeError("pnpm was not found on PATH. Install Node 20+ and pnpm to run from source.")
        cmd = [pnpm, "exec", "next", "dev", "-H", "127.0.0.1", "-p", str(web_port)]
        if IS_WINDOWS and pnpm.lower().endswith((".cmd", ".bat")):
            cmd = ["cmd.exe", "/d", "/s", "/c", pnpm] + cmd[1:]
        return cmd, web_dir, env, ["next", f"{web_port}"]

    # ------------------------------------------------------------------ spawn
    def _spawn(self, key: str, cmd: list[str], cwd: Path | None, extra_env: dict, markers: list[str], drop_env: tuple[str, ...] = ()) -> int:
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        log_path = self.logs_dir / f"{key}.log"
        log_file = open(log_path, "a", encoding="utf-8", buffering=1)
        log_file.write(f"\n--- Starting {key} at {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
        log_file.write("Command: " + " ".join(cmd) + "\n")
        log_file.flush()

        env = os.environ.copy()
        for name in drop_env:
            env.pop(name, None)
        env.update(extra_env)
        env["PYTHONUNBUFFERED"] = "1"

        creationflags = 0
        if IS_WINDOWS:
            creationflags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP

        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd) if cwd else None,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            creationflags=creationflags,
        )
        return proc.pid

    def start(
        self,
        api_port: int = DEFAULT_API_PORT,
        web_port: int = DEFAULT_WEB_PORT,
        seed_demo: bool = True,
        timeout: float = 120.0,
        auto_port: bool = True,
        max_port_attempts: int = DEFAULT_PORT_SEARCH_LIMIT,
    ) -> dict:
        if api_port == web_port:
            raise RuntimeError("API port and Web port must be different.")

        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        state = self._read_state()

        # Prune stale/mismatched entries (NEVER terminate or interfere with external PIDs).
        state_dirty = False
        for key in ("api", "web"):
            rec = state.get(key)
            if rec and self._state_matches(key, rec):
                continue
            if rec is not None:
                state.pop(key, None)
                state_dirty = True
        if state_dirty:
            self._write_state(state)

        # ── API Service ──────────────────────────────────────────────────────
        if self._state_matches("api", state.get("api", {})):
            actual_api_port = int(state["api"]["port"])
        else:
            if auto_port:
                actual_api_port = find_available_port(
                    api_port,
                    max_attempts=max_port_attempts,
                )
            elif port_in_use("127.0.0.1", api_port):
                raise RuntimeError(
                    f"API port {api_port} is already in use by an external process. "
                    f"REKA will not terminate unknown processes."
                )
            else:
                actual_api_port = api_port

            # Reserve web port early so CORS includes the exact selected web port
            if self._state_matches("web", state.get("web", {})):
                planned_web_port = int(state["web"]["port"])
            elif auto_port:
                planned_web_port = find_available_port(
                    web_port,
                    exclude_ports={actual_api_port},
                    max_attempts=max_port_attempts,
                )
            else:
                planned_web_port = web_port

            api_cors = f"http://localhost:{planned_web_port},http://127.0.0.1:{planned_web_port}"
            cmd, cwd, env, markers = self.resolve_backend(actual_api_port, seed_demo, api_cors)
            drop = ("REKA_REDIS_URL",) if not os.environ.get("REKA_REDIS_URL") else ()
            pid = self._spawn("api", cmd, cwd, env, markers, drop_env=drop)
            ident = get_process_identity(pid) or {}
            state["api"] = {
                "pid": pid,
                "creation_time": ident.get("creation_time"),
                "executable": ident.get("executable") or cmd[0],
                "port": actual_api_port,
                "preferred_port": api_port,
                "auto_selected": actual_api_port != api_port,
                "markers": markers,
                "started_at": time.time(),
            }
            self._write_state(state)

        # Wait for API health before starting web
        deadline = time.time() + min(timeout, 90)
        while time.time() < deadline:
            rec = state["api"]
            if not pid_alive(rec["pid"]):
                raise RuntimeError(
                    f"API process exited before becoming healthy. See {self.logs_dir / 'api.log'}"
                )
            if api_healthy(actual_api_port):
                break
            time.sleep(1.0)
        else:
            raise RuntimeError(
                f"API did not become healthy on port {actual_api_port} within timeout. See {self.logs_dir / 'api.log'}"
            )

        # ── Web Service ──────────────────────────────────────────────────────
        if self._state_matches("web", state.get("web", {})):
            actual_web_port = int(state["web"]["port"])
        else:
            if auto_port:
                actual_web_port = find_available_port(
                    web_port,
                    exclude_ports={actual_api_port},
                    max_attempts=max_port_attempts,
                )
            elif port_in_use("127.0.0.1", web_port):
                raise RuntimeError(
                    f"API started on port {actual_api_port}, but Web port {web_port} is already in use "
                    f"by an external process. REKA will not terminate unknown processes."
                )
            else:
                actual_web_port = web_port

            cmd, cwd, env, markers = self.resolve_frontend(actual_web_port, actual_api_port)
            pid = self._spawn("web", cmd, cwd, env, markers)
            ident = get_process_identity(pid) or {}
            state["web"] = {
                "pid": pid,
                "creation_time": ident.get("creation_time"),
                "executable": ident.get("executable") or cmd[0],
                "port": actual_web_port,
                "preferred_port": web_port,
                "auto_selected": actual_web_port != web_port,
                "markers": markers,
                "started_at": time.time(),
            }
            self._write_state(state)

        deadline = time.time() + timeout
        while time.time() < deadline:
            rec = state["web"]
            if not pid_alive(rec["pid"]):
                raise RuntimeError(
                    f"Web process exited before becoming ready. See {self.logs_dir / 'web.log'}"
                )
            if http_ok(f"http://127.0.0.1:{actual_web_port}/", timeout=5.0):
                return self.status(api_port=actual_api_port, web_port=actual_web_port)
            time.sleep(1.5)

        raise RuntimeError(
            f"Web did not respond on port {actual_web_port} within timeout. See {self.logs_dir / 'web.log'}"
        )

    def stop(self) -> dict:
        state = self._read_state()
        results: dict[str, str] = {}
        for key in ("web", "api"):
            rec = state.get(key)
            if not rec:
                results[key] = "not running (untracked)"
                continue
            pid = int(rec.get("pid") or 0)
            if not pid_alive(pid):
                results[key] = "already exited"
            elif self._state_matches(key, rec):
                terminate_tree(pid)
                for _ in range(20):
                    if not pid_alive(pid):
                        break
                    time.sleep(0.25)
                results[key] = "stopped"
            else:
                results[key] = "skipped: PID reused by another process (left untouched)"
            state.pop(key, None)
        self._write_state(state)
        return results

    def status(
        self,
        api_port: int | None = None,
        web_port: int | None = None,
    ) -> dict:
        state = self._read_state()
        out: dict[str, dict] = {}
        for key, default_port, health_fn in (
            ("api", api_port or DEFAULT_API_PORT, api_healthy),
            ("web", web_port or DEFAULT_WEB_PORT, lambda p: http_ok(f"http://127.0.0.1:{p}/", timeout=3.0)),
        ):
            rec = state.get(key)
            tracked = bool(rec and self._state_matches(key, rec))
            pid = int(rec.get("pid") or 0) if tracked else 0
            port = int(rec.get("port") or default_port) if tracked else default_port
            in_use = port_in_use("127.0.0.1", port)
            healthy = health_fn(port) if tracked else False
            ownership = "managed" if tracked else ("external" if in_use else "stopped")
            out[key] = {
                "ownership": ownership,
                "tracked": tracked,
                "pid": pid if tracked else None,
                "port": port,
                "preferred_port": int(rec.get("preferred_port") or port) if tracked else default_port,
                "auto_selected": bool(rec.get("auto_selected")) if tracked else False,
                "port_in_use": in_use,
                "healthy": healthy,
            }
        return out


# ------------------------------------------------------------------- doctor


def run_doctor() -> dict:
    repo = find_repo_root()
    checks: dict[str, object] = {
        "platform": sys.platform,
        "python": sys.version.split()[0],
        "frozen_executable": getattr(sys, "frozen", False),
        "base_dir": str(app_base_dir()),
        "repo_root": str(repo) if repo else None,
        "node_on_path": shutil.which("node"),
        "pnpm_on_path": shutil.which("pnpm") or shutil.which("pnpm.cmd"),
        "bundled_api_binary": (app_base_dir() / "reka-api.exe").is_file(),
        "bundled_web_standalone": (app_base_dir() / "web" / "server.js").is_file(),
        "bundled_node": (app_base_dir() / "node" / "node.exe").is_file(),
        "brand_assets": brand_assets_status(),
    }
    if repo is not None:
        checks["repo_venv_python"] = (repo / ".venv" / "Scripts" / "python.exe").is_file()
        checks["repo_web_node_modules"] = (repo / "apps" / "web" / "node_modules").is_dir()
    return checks


# ---------------------------------------------------------------------- GUI


def apply_window_brand_icon(window) -> list:
    import tkinter as tk

    refs: list = []
    ico = brand_asset_path("reka-icon.ico")
    if ico is not None and IS_WINDOWS:
        try:
            window.iconbitmap(default=str(ico))
        except tk.TclError:
            pass
    png = brand_asset_path("icon-256.png") or brand_asset_path("icon-64.png")
    if png is not None:
        try:
            photo = tk.PhotoImage(file=str(png))
            refs.append(photo)
            window.iconphoto(True, photo)
        except tk.TclError:
            pass
    window._brand_icon_refs = refs
    return refs


def apply_native_title_bar_colors(window) -> bool:
    """Apply Windows 10/11 dark title bar & border using DWM attributes and force frame repaint."""
    if not IS_WINDOWS:
        return False
    try:
        import ctypes
        from ctypes import wintypes
    except Exception:
        return False

    try:
        window.update_idletasks()
        raw_hwnd = int(window.winfo_id())
    except Exception:
        return False
    if not raw_hwnd:
        return False

    user32 = ctypes.windll.user32
    candidates: list[int] = []
    for getter in (
        lambda h: int(user32.GetParent(wintypes.HWND(h))),
        lambda h: int(user32.GetAncestor(wintypes.HWND(h), 2)),  # GA_ROOT
        lambda h: int(h),
    ):
        try:
            value = getter(raw_hwnd)
        except Exception:
            value = 0
        if value and value not in candidates:
            candidates.append(value)
    if not candidates:
        return False

    caption_color = 0x001C0F11  # #110F1C (COLORREF 0x00BBGGRR)
    text_color = 0x00EDF1F3     # #F3F1ED (COLORREF 0x00BBGGRR)
    border_color = 0x0048292E   # #2E2948 (COLORREF 0x00BBGGRR)
    dwmwa_use_immersive_dark_mode = 20
    dwmwa_use_immersive_dark_mode_before_20h1 = 19
    dwmwa_border_color = 34
    dwmwa_caption_color = 35
    dwmwa_text_color = 36

    try:
        build = sys.getwindowsversion().build
    except Exception:
        build = 0

    try:
        dwm = ctypes.WinDLL("dwmapi", use_last_error=True)
        set_attr = dwm.DwmSetWindowAttribute
        set_attr.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        set_attr.restype = ctypes.c_int
    except Exception:
        return False

    def _set(hwnd: int, attribute: int, value: int) -> bool:
        data = wintypes.DWORD(value)
        try:
            hr = set_attr(wintypes.HWND(hwnd), wintypes.DWORD(attribute), ctypes.byref(data), ctypes.sizeof(data))
        except Exception:
            return False
        return int(hr) == 0

    swp_flags = 0x0001 | 0x0002 | 0x0004 | 0x0020  # SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER | SWP_FRAMECHANGED
    applied = False
    for hwnd in candidates:
        changed = False
        for attr in (dwmwa_use_immersive_dark_mode, dwmwa_use_immersive_dark_mode_before_20h1):
            if _set(hwnd, attr, 1):
                applied = True
                changed = True
        if build >= 22000:
            for attr, value in (
                (dwmwa_caption_color, caption_color),
                (dwmwa_text_color, text_color),
                (dwmwa_border_color, border_color),
            ):
                if _set(hwnd, attr, value):
                    applied = True
                    changed = True
        if changed:
            try:
                user32.SetWindowPos(wintypes.HWND(hwnd), None, 0, 0, 0, 0, swp_flags)
            except Exception:
                pass
    return applied


def show_branded_dialog(
    parent,
    title: str,
    message: str,
    *,
    tone: str = "info",
    buttons: list[tuple[str, str, bool]] | None = None,
) -> str | None:
    """Dark-themed REKA modal dialog replacing native white Win32 message boxes.

    buttons: list of (value, label, is_primary). Returns selected value or None on dismiss.
    """
    import tkinter as tk
    from tkinter import ttk

    if buttons is None:
        buttons = [("ok", "OK", True)]

    accent_map = {
        "error": BRAND_STATUS_ERR,
        "warning": BRAND_STATUS_WARN,
        "info": BRAND_PURPLE,
    }
    accent = accent_map.get(tone, BRAND_PURPLE)
    result: dict[str, str | None] = {"value": None}

    configure_reka_styles(parent)
    dlg = tk.Toplevel(parent)
    dlg.withdraw()
    dlg.title(title if title.startswith("REKA") else f"REKA — {title}")
    dlg.configure(bg=BRAND_BG)
    dlg.resizable(False, False)
    dlg.transient(parent)
    apply_window_brand_icon(dlg)

    tk.Frame(dlg, bg=accent, height=3).pack(fill="x")

    body = tk.Frame(dlg, bg=BRAND_BG, padx=22, pady=18)
    body.pack(fill="both", expand=True)

    tk.Label(
        body,
        text=title,
        bg=BRAND_BG,
        fg=BRAND_OFFWHITE,
        font=("Segoe UI", 12, "bold"),
        anchor="w",
        justify="left",
    ).pack(fill="x")

    tk.Label(
        body,
        text=message,
        bg=BRAND_BG,
        fg=BRAND_MUTED,
        font=("Segoe UI", 10),
        anchor="w",
        justify="left",
        wraplength=420,
    ).pack(fill="x", pady=(10, 18))

    btn_row = tk.Frame(body, bg=BRAND_BG)
    btn_row.pack(fill="x")

    def choose(val: str | None) -> None:
        result["value"] = val
        try:
            dlg.grab_release()
        except tk.TclError:
            pass
        dlg.destroy()

    primary_val = next((v for v, _lbl, primary in buttons if primary), buttons[0][0])
    for val, lbl, is_primary in reversed(buttons):
        btn = ttk.Button(
            btn_row,
            text=lbl,
            style="Accent.TButton" if is_primary else "TButton",
            command=lambda v=val: choose(v),
        )
        btn.pack(side="right", padx=(8, 0))
        if is_primary:
            btn.focus_set()

    dlg.bind("<Escape>", lambda _e: choose(None))
    dlg.bind("<Return>", lambda _e: choose(primary_val))
    dlg.protocol("WM_DELETE_WINDOW", lambda: choose(None))

    dlg.update_idletasks()
    w = max(420, dlg.winfo_reqwidth())
    h = max(165, dlg.winfo_reqheight())
    try:
        px = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - h) // 2
    except tk.TclError:
        px = (dlg.winfo_screenwidth() - w) // 2
        py = (dlg.winfo_screenheight() - h) // 2
    dlg.geometry(f"{w}x{h}+{max(0, px)}+{max(0, py)}")
    dlg.deiconify()
    apply_native_title_bar_colors(dlg)
    dlg.after(30, lambda: apply_native_title_bar_colors(dlg))
    dlg.grab_set()
    parent.wait_window(dlg)
    return result["value"]


def show_update_dialog(
    parent,
    manager: ServiceManager,
    *,
    current_version: str,
    initial_check: reka_updater.UpdateCheckResult | None = None,
    initial_state_override: str | None = None,
) -> None:
    """Branded REKA GitHub Release Update Manager (11-state machine, explicit consent, rollback)."""
    import tkinter as tk
    from tkinter import filedialog, ttk

    configure_reka_styles(parent)
    dlg = tk.Toplevel(parent)
    dlg.withdraw()
    dlg.title("REKA — Software Updates")
    dlg.configure(bg=BRAND_BG)
    dpi_scale = max(1.0, min(1.35, get_system_dpi(parent) / 96.0))
    init_w = int(round(680 * dpi_scale))
    init_h = int(round(560 * dpi_scale))
    dlg.geometry(f"{init_w}x{init_h}")
    dlg.minsize(600, 480)
    dlg.transient(parent)
    apply_window_brand_icon(dlg)

    tk.Frame(dlg, bg=BRAND_PURPLE, height=3).pack(fill="x")

    settings = load_launcher_settings(manager.data_dir)
    channel_var = tk.StringVar(value=str(settings.get("update_channel", "stable")))
    auto_check_var = tk.BooleanVar(value=bool(settings.get("auto_check_updates", True)))

    upd_queue: queue.Queue = queue.Queue()
    cancel_evt = threading.Event()
    state: dict[str, object] = {
        "phase": reka_updater.UpdateState.IDLE,
        "check": initial_check,
        "downloaded_path": None,
        "busy": False,
        "closed": False,
        "last_diag": None,
    }

    # Footer buttons packed side="bottom" first so they are never clipped
    footer = tk.Frame(dlg, bg=BRAND_BG, padx=20, pady=12)
    footer.pack(side="bottom", fill="x")

    close_btn = ttk.Button(footer, text="Close", command=lambda: _close())
    close_btn.pack(side="right")

    primary_btn = ttk.Button(footer, text="Download Update", style="Accent.TButton", state="disabled")
    primary_btn.pack(side="right", padx=(0, 8))

    later_btn = ttk.Button(footer, text="Remind Me Later")
    later_btn.pack(side="right", padx=(0, 8))
    later_btn.pack_forget()

    cancel_dl_btn = ttk.Button(footer, text="Cancel Download")
    cancel_dl_btn.pack(side="right", padx=(0, 8))
    cancel_dl_btn.pack_forget()

    recheck_btn = ttk.Button(footer, text="Check Again")
    recheck_btn.pack(side="left")

    local_btn = ttk.Button(footer, text="Apply Local Patch…")
    local_btn.pack(side="left", padx=(8, 0))

    body = tk.Frame(dlg, bg=BRAND_BG, padx=20, pady=14)
    body.pack(fill="both", expand=True)

    # Title + channel/auto-check row
    hdr_row = tk.Frame(body, bg=BRAND_BG)
    hdr_row.pack(fill="x")
    tk.Label(
        hdr_row,
        text="REKA Software Updates",
        bg=BRAND_BG,
        fg=BRAND_OFFWHITE,
        font=("Segoe UI", 13, "bold"),
        anchor="w",
    ).pack(side="left")

    chan_row = tk.Frame(hdr_row, bg=BRAND_BG)
    chan_row.pack(side="right")
    tk.Label(chan_row, text="Channel:", bg=BRAND_BG, fg=BRAND_MUTED, font=("Segoe UI", 8)).pack(side="left", padx=(0, 4))
    stable_btn = ttk.Button(chan_row, text="Stable", style="FilterActive.TButton")
    preview_btn = ttk.Button(chan_row, text="Preview", style="Filter.TButton")
    stable_btn.pack(side="left", padx=(0, 4))
    preview_btn.pack(side="left")

    def _sync_channel_buttons() -> None:
        ch = channel_var.get()
        stable_btn.configure(style="FilterActive.TButton" if ch == "stable" else "Filter.TButton")
        preview_btn.configure(style="FilterActive.TButton" if ch == "preview" else "Filter.TButton")

    def _set_channel(ch: str) -> None:
        if state["busy"]:
            return
        channel_var.set(ch)
        _sync_channel_buttons()
        s = load_launcher_settings(manager.data_dir)
        s["update_channel"] = ch
        save_launcher_settings(manager.data_dir, s)
        _run_check()

    stable_btn.configure(command=lambda: _set_channel("stable"))
    preview_btn.configure(command=lambda: _set_channel("preview"))
    _sync_channel_buttons()

    def _on_auto_check_toggle() -> None:
        s = load_launcher_settings(manager.data_dir)
        s["auto_check_updates"] = bool(auto_check_var.get())
        save_launcher_settings(manager.data_dir, s)

    tk.Checkbutton(
        body,
        text="Check for updates automatically on startup (never downloads or installs without approval)",
        variable=auto_check_var,
        command=_on_auto_check_toggle,
        bg=BRAND_BG,
        fg=BRAND_MUTED,
        selectcolor=BRAND_DEEP_PURPLE,
        activebackground=BRAND_BG,
        activeforeground=BRAND_OFFWHITE,
        highlightthickness=0,
        bd=0,
        font=("Segoe UI", 8),
        cursor="hand2",
    ).pack(anchor="w", pady=(4, 0))

    # Version & Status Card (dark bordered surface)
    ver_card = tk.Frame(
        body,
        bg=BRAND_SURFACE,
        padx=12,
        pady=10,
        highlightthickness=1,
        highlightbackground=BRAND_BORDER,
    )
    ver_card.pack(fill="x", pady=(8, 8))

    ver_row = tk.Frame(ver_card, bg=BRAND_SURFACE)
    ver_row.pack(fill="x")

    left_col = tk.Frame(ver_row, bg=BRAND_SURFACE)
    left_col.pack(side="left", fill="x", expand=True)
    tk.Label(left_col, text="Current Version", bg=BRAND_SURFACE, fg=BRAND_MUTED, font=("Segoe UI", 8)).pack(anchor="w")
    tk.Label(left_col, text=f"v{current_version}", bg=BRAND_SURFACE, fg=BRAND_OFFWHITE, font=("Consolas", 11, "bold")).pack(anchor="w")

    mid_col = tk.Frame(ver_row, bg=BRAND_SURFACE)
    mid_col.pack(side="left", fill="x", expand=True)
    tk.Label(mid_col, text="Latest Release", bg=BRAND_SURFACE, fg=BRAND_MUTED, font=("Segoe UI", 8)).pack(anchor="w")
    latest_lbl = tk.Label(mid_col, text="Checking…", bg=BRAND_SURFACE, fg=BRAND_LAVENDER, font=("Consolas", 11, "bold"))
    latest_lbl.pack(anchor="w")

    right_col = tk.Frame(ver_row, bg=BRAND_SURFACE)
    right_col.pack(side="right")
    state_badge = tk.Label(
        right_col,
        text="CHECKING",
        bg=BRAND_ELEVATED,
        fg=BRAND_LAVENDER,
        font=("Consolas", 8, "bold"),
        padx=8,
        pady=3,
    )
    state_badge.pack(anchor="e")

    summary_lbl = tk.Label(
        ver_card,
        text="Checking for updates…",
        bg=BRAND_SURFACE,
        fg=BRAND_MUTED,
        font=("Segoe UI", 9),
        anchor="w",
        justify="left",
        wraplength=600,
    )
    summary_lbl.pack(fill="x", pady=(8, 2))

    security_lbl = tk.Label(
        ver_card,
        text="HTTPS · SHA-256 verification · Atomic swap with automatic rollback · User data protected",
        bg=BRAND_SURFACE,
        fg=BRAND_MUTED,
        font=("Segoe UI", 8),
        anchor="w",
    )
    security_lbl.pack(fill="x")

    # Release notes viewer
    notes_header = tk.Frame(body, bg=BRAND_BG)
    notes_header.pack(fill="x", pady=(4, 3))
    tk.Label(notes_header, text="Release Notes & Details", bg=BRAND_BG, fg=BRAND_LAVENDER, font=("Segoe UI", 9, "bold")).pack(side="left")
    notes_link = tk.Label(notes_header, text="", bg=BRAND_BG, fg=BRAND_LAVENDER, font=("Segoe UI", 8, "underline"), cursor="hand2")
    notes_link.pack(side="right")

    notes_wrap = tk.Frame(body, bg=BRAND_BG)
    notes_wrap.pack(fill="both", expand=True)
    notes_wrap.rowconfigure(0, weight=1)
    notes_wrap.columnconfigure(0, weight=1)

    notes_box = tk.Text(
        notes_wrap,
        height=7,
        bg=BRAND_CHARCOAL,
        fg=BRAND_OFFWHITE,
        insertbackground=BRAND_OFFWHITE,
        selectbackground=BRAND_SELECTED,
        highlightthickness=1,
        highlightbackground=BRAND_BORDER,
        font=("Segoe UI", 9),
        relief="flat",
        wrap="word",
        padx=8,
        pady=6,
        state="disabled",
    )
    notes_scroll = ttk.Scrollbar(notes_wrap, orient="vertical", command=notes_box.yview, style="Vertical.TScrollbar")
    notes_box.configure(yscrollcommand=notes_scroll.set)
    notes_box.grid(row=0, column=0, sticky="nsew")
    notes_scroll.grid(row=0, column=1, sticky="ns")

    # Progress bar + status line
    prog_wrap = tk.Frame(body, bg=BRAND_BG)
    prog_wrap.pack(fill="x", pady=(10, 0))
    prog_var = tk.IntVar(value=0)
    prog_bar = ttk.Progressbar(prog_wrap, mode="determinate", maximum=100, variable=prog_var)
    prog_bar.pack(fill="x")
    prog_lbl = tk.Label(prog_wrap, text="Ready", bg=BRAND_BG, fg=BRAND_MUTED, font=("Segoe UI", 8), anchor="w")
    prog_lbl.pack(fill="x", pady=(3, 0))

    def _set_state(new_state: reka_updater.UpdateState) -> None:
        state["phase"] = new_state
        badge_colors = {
            reka_updater.UpdateState.IDLE: (BRAND_ELEVATED, BRAND_MUTED),
            reka_updater.UpdateState.CHECKING: (BRAND_ELEVATED, BRAND_LAVENDER),
            reka_updater.UpdateState.UP_TO_DATE: ("#17332A", BRAND_STATUS_OK),
            reka_updater.UpdateState.UPDATE_AVAILABLE: (BRAND_DEEP_PURPLE, BRAND_OFFWHITE),
            reka_updater.UpdateState.DOWNLOADING: (BRAND_ELEVATED, BRAND_LAVENDER),
            reka_updater.UpdateState.VERIFYING: (BRAND_ELEVATED, BRAND_LAVENDER),
            reka_updater.UpdateState.READY_TO_INSTALL: ("#17332A", BRAND_STATUS_OK),
            reka_updater.UpdateState.INSTALLING: (BRAND_DEEP_PURPLE, BRAND_OFFWHITE),
            reka_updater.UpdateState.RESTART_REQUIRED: ("#17332A", BRAND_STATUS_OK),
            reka_updater.UpdateState.FAILED: ("#3B1622", BRAND_STATUS_ERR),
            reka_updater.UpdateState.CANCELLED: ("#3A2C16", BRAND_STATUS_WARN),
        }
        bg_c, fg_c = badge_colors.get(new_state, (BRAND_ELEVATED, BRAND_MUTED))
        state_badge.configure(text=new_state.value.replace("_", " "), bg=bg_c, fg=fg_c)

    def _set_notes(text: str, url: str = "") -> None:
        notes_box.configure(state="normal")
        notes_box.delete("1.0", "end")
        notes_box.insert("end", text or "No release notes available.")
        notes_box.configure(state="disabled")
        if url:
            notes_link.configure(text="View on GitHub ↗")
            notes_link.bind("<Button-1>", lambda _e, u=url: webbrowser.open(u))
        else:
            notes_link.configure(text="")

    def _set_busy(flag: bool) -> None:
        state["busy"] = flag
        bstate = "disabled" if flag else "normal"
        recheck_btn.configure(state=bstate)
        local_btn.configure(state=bstate)
        close_btn.configure(state=bstate)
        stable_btn.configure(state=bstate)
        preview_btn.configure(state=bstate)

    def _sync_action_buttons() -> None:
        ph = state["phase"]
        chk = state["check"]
        later_btn.pack_forget()
        cancel_dl_btn.pack_forget()

        if ph == reka_updater.UpdateState.DOWNLOADING:
            primary_btn.configure(text="Downloading…", state="disabled")
            cancel_dl_btn.configure(state="normal")
            cancel_dl_btn.pack(side="right", padx=(0, 8))
        elif ph == reka_updater.UpdateState.VERIFYING:
            primary_btn.configure(text="Verifying…", state="disabled")
        elif ph == reka_updater.UpdateState.INSTALLING:
            primary_btn.configure(text="Installing…", state="disabled")
        elif ph == reka_updater.UpdateState.READY_TO_INSTALL:
            primary_btn.configure(text="Install and Restart", state="normal", command=_on_install_ready)
            later_btn.configure(text="Install Later", command=_close)
            later_btn.pack(side="right", padx=(0, 8))
        elif ph == reka_updater.UpdateState.UPDATE_AVAILABLE and isinstance(chk, reka_updater.UpdateCheckResult) and chk.artifact is not None:
            primary_btn.configure(text="Download Update", state="normal", command=_on_download_click)
            later_btn.configure(text="Remind Me Later", command=_on_remind_later)
            later_btn.pack(side="right", padx=(0, 8))
        else:
            primary_btn.configure(text="Download Update", state="disabled")

    def _apply_check_result(res: reka_updater.UpdateCheckResult) -> None:
        state["check"] = res
        state["downloaded_path"] = None
        _set_busy(False)
        prog_bar.stop()
        prog_bar.configure(mode="determinate")
        prog_var.set(0)

        latest_lbl.configure(
            text=f"v{res.latest_version}" + (" (preview)" if res.is_prerelease else ""),
            fg=BRAND_STATUS_OK if not res.update_available else BRAND_LAVENDER,
        )
        sig_text = (
            "Signature: Verified (Ed25519)"
            if res.signature_status == "verified"
            else "Signature: Unsigned (SHA-256 verified)"
        )
        date_txt = f" · Published {res.release_date}" if res.release_date else ""
        security_lbl.configure(text=f"{sig_text}{date_txt} · User data protected")
        header_notes = f"{res.release_title}\n{'─' * 40}\n\n" if res.release_title else ""
        _set_notes(header_notes + (res.release_notes or "No release notes provided."), res.release_notes_url)

        if res.update_available and res.artifact is not None:
            _set_state(reka_updater.UpdateState.UPDATE_AVAILABLE)
            mb = res.artifact.size_bytes / (1024 * 1024) if res.artifact.size_bytes else 0.0
            kind_label = "Incremental Patch" if res.artifact.kind == "patch" else "Full Portable Package"
            save = f" (saves {res.savings_percent}% vs full)" if res.savings_percent else ""
            size_txt = f"{mb:.2f} MB" if mb > 0 else "size unknown"
            summary_lbl.configure(
                text=f"{kind_label}: {res.artifact.filename} ({size_txt}){save}",
                fg=BRAND_STATUS_OK if res.artifact.kind == "patch" else BRAND_LAVENDER,
            )
            prog_lbl.configure(text="Click 'Download Update' to download and verify (no files are modified yet).")
        elif res.update_available and res.artifact is None:
            _set_state(reka_updater.UpdateState.UPDATE_AVAILABLE)
            summary_lbl.configure(
                text=f"v{res.latest_version} is published on GitHub, but no compatible win-{reka_updater.current_windows_arch()} package is attached yet.",
                fg=BRAND_STATUS_WARN,
            )
            prog_lbl.configure(text="Open the GitHub Release page to inspect available assets.")
        else:
            _set_state(reka_updater.UpdateState.UP_TO_DATE)
            summary_lbl.configure(
                text=f"You're using the latest version of REKA (v{current_version}).",
                fg=BRAND_STATUS_OK,
            )
            prog_lbl.configure(text="Up to date")
        _sync_action_buttons()

    def _run_check(manifest_source: str | None = None) -> None:
        if state["busy"]:
            return
        _set_busy(True)
        _set_state(reka_updater.UpdateState.CHECKING)
        _sync_action_buttons()
        latest_lbl.configure(text="Checking…", fg=BRAND_LAVENDER)
        summary_lbl.configure(text="Checking for updates…", fg=BRAND_MUTED)
        prog_bar.configure(mode="indeterminate")
        prog_bar.start(14)
        prog_lbl.configure(text=f"Contacting GitHub Releases ({channel_var.get()} channel)…")

        def worker() -> None:
            try:
                if manifest_source:
                    res = reka_updater.check_for_updates(current_version, manifest_source=manifest_source)
                else:
                    cache_file = manager.data_dir / "github-release-cache.json"
                    res = reka_updater.discover_github_release(
                        current_version,
                        channel=channel_var.get(),
                        cache_path=cache_file,
                    )
                upd_queue.put(("checked", res, None))
            except Exception as exc:
                upd_queue.put(("checked", None, exc))

        threading.Thread(target=worker, daemon=True).start()

    def _on_download_click() -> None:
        chk = state["check"]
        if state["busy"] or not isinstance(chk, reka_updater.UpdateCheckResult) or chk.artifact is None:
            return
        cancel_evt.clear()
        _set_busy(True)
        _set_state(reka_updater.UpdateState.DOWNLOADING)
        _sync_action_buttons()
        prog_bar.stop()
        prog_bar.configure(mode="determinate")
        prog_var.set(0)
        prog_lbl.configure(text=f"Starting download: {chk.artifact.filename}…")

        def on_progress(phase: str, pct: int, detail: str) -> None:
            upd_queue.put(("progress", (phase, pct, detail), None))

        def worker() -> None:
            try:
                install_dir = app_base_dir()
                dest = install_dir / ".reka-update-staging" / chk.artifact.filename
                downloaded = reka_updater.download_artifact(
                    chk.artifact,
                    dest,
                    on_progress=on_progress,
                    cancel_event=cancel_evt,
                    enforce_github_hosts=not Path(chk.artifact.url).exists(),
                    require_sha256=bool(chk.artifact.sha256),
                )
                upd_queue.put(("downloaded", downloaded, None))
            except Exception as exc:
                upd_queue.put(("downloaded", None, exc))

        threading.Thread(target=worker, daemon=True).start()

    def _on_cancel_download() -> None:
        cancel_evt.set()
        cancel_dl_btn.configure(state="disabled", text="Cancelling…")

    cancel_dl_btn.configure(command=_on_cancel_download)

    def _on_remind_later() -> None:
        chk = state["check"]
        if isinstance(chk, reka_updater.UpdateCheckResult):
            s = load_launcher_settings(manager.data_dir)
            s["postponed_version"] = chk.latest_version
            s["postpone_until"] = time.time() + 24 * 3600
            save_launcher_settings(manager.data_dir, s)
        _close()

    def _start_install(archive_path: Path, target_ver: str) -> None:
        if state["busy"]:
            return
        _set_busy(True)
        _set_state(reka_updater.UpdateState.INSTALLING)
        _sync_action_buttons()
        prog_bar.stop()
        prog_bar.configure(mode="determinate")

        def on_progress(phase: str, pct: int, detail: str) -> None:
            upd_queue.put(("progress", (phase, pct, detail), None))

        def worker() -> None:
            try:
                install_dir = app_base_dir()
                running_exe = Path(sys.executable) if getattr(sys, "frozen", False) else None
                apply_res = reka_updater.apply_patch_archive(
                    archive_path,
                    install_dir,
                    current_version=current_version,
                    expected_to_version=target_ver,
                    stop_services_fn=lambda: manager.stop(),
                    running_exe_path=running_exe,
                    on_progress=on_progress,
                )
                upd_queue.put(("installed", apply_res, None))
            except Exception as exc:
                upd_queue.put(("installed", None, exc))

        threading.Thread(target=worker, daemon=True).start()

    def _on_install_ready() -> None:
        dl = state["downloaded_path"]
        chk = state["check"]
        if not isinstance(dl, Path) or not dl.is_file():
            return
        target_ver = chk.latest_version if isinstance(chk, reka_updater.UpdateCheckResult) else ""
        _start_install(dl, target_ver)

    def _on_local_patch() -> None:
        picked = filedialog.askopenfilename(
            parent=dlg,
            title="Select REKA Update Patch (.zip) or update-manifest.json",
            filetypes=[
                ("REKA Update Files", "*.zip;*.json"),
                ("Patch Archive", "*.zip"),
                ("Update Manifest", "*.json"),
            ],
        )
        if not picked:
            return
        p = Path(picked)
        if p.suffix.lower() == ".json":
            _run_check(manifest_source=str(p))
        else:
            try:
                _set_state(reka_updater.UpdateState.VERIFYING)
                reka_updater.verify_downloaded_archive(p, current_version=current_version)
                state["downloaded_path"] = p
                _set_state(reka_updater.UpdateState.READY_TO_INSTALL)
                summary_lbl.configure(text=f"Local patch verified: {p.name}. Ready to install.", fg=BRAND_STATUS_OK)
                prog_lbl.configure(text="The update is ready to install. REKA will restart to apply it.")
                _sync_action_buttons()
            except Exception as exc:
                diag = classify_launcher_exception(exc, log_dir=manager.logs_dir)
                _set_state(reka_updater.UpdateState.FAILED)
                summary_lbl.configure(text=f"{diag.error_code}: {diag.user_message}", fg=BRAND_STATUS_ERR)
                show_error_dialog(dlg, diag, manager)

    def _close() -> None:
        if state["busy"] and state["phase"] != reka_updater.UpdateState.DOWNLOADING:
            return
        cancel_evt.set()
        state["closed"] = True
        try:
            dlg.grab_release()
        except tk.TclError:
            pass
        dlg.destroy()

    def _poll() -> None:
        if state["closed"]:
            return
        try:
            while True:
                kind, payload, err = upd_queue.get_nowait()
                if kind == "progress":
                    phase, pct, detail = payload
                    if phase.lower().startswith("verif"):
                        _set_state(reka_updater.UpdateState.VERIFYING)
                        _sync_action_buttons()
                    if pct < 0:
                        if str(prog_bar.cget("mode")) != "indeterminate":
                            prog_bar.configure(mode="indeterminate")
                            prog_bar.start(14)
                        prog_lbl.configure(text=f"{phase}: {detail}")
                    else:
                        if str(prog_bar.cget("mode")) != "determinate":
                            prog_bar.stop()
                            prog_bar.configure(mode="determinate")
                        prog_var.set(pct)
                        prog_lbl.configure(text=f"{phase}: {detail} ({pct}%)")
                elif kind == "checked":
                    _set_busy(False)
                    prog_bar.stop()
                    prog_bar.configure(mode="determinate")
                    if err is not None:
                        _set_state(reka_updater.UpdateState.FAILED)
                        diag = classify_launcher_exception(err, log_dir=manager.logs_dir)
                        state["last_diag"] = diag
                        latest_lbl.configure(text="Unavailable", fg=BRAND_STATUS_WARN)
                        summary_lbl.configure(
                            text=f"{diag.error_code} ({diag.diagnostic_id[:8]}): {diag.user_message}",
                            fg=BRAND_STATUS_ERR,
                        )
                        prog_lbl.configure(text=f"{diag.recovery_action}")
                        _set_notes(
                            f"Error Code: {diag.error_code}\n"
                            f"Diagnostic ID: {diag.diagnostic_id}\n\n"
                            f"{diag.user_message}\n\n"
                            f"Details: {err}\n\n"
                            "You can still use 'Apply Local Patch…' to install a downloaded update offline."
                        )
                        _sync_action_buttons()
                    else:
                        _apply_check_result(payload)
                elif kind == "downloaded":
                    _set_busy(False)
                    prog_bar.stop()
                    prog_bar.configure(mode="determinate")
                    cancel_dl_btn.configure(text="Cancel Download")
                    if isinstance(err, reka_updater.UpdateCancelledError):
                        _set_state(reka_updater.UpdateState.CANCELLED)
                        prog_var.set(0)
                        prog_lbl.configure(text="Download cancelled. No files were changed.")
                        _sync_action_buttons()
                    elif err is not None:
                        _set_state(reka_updater.UpdateState.FAILED)
                        diag = classify_launcher_exception(err, log_dir=manager.logs_dir)
                        state["last_diag"] = diag
                        prog_var.set(0)
                        summary_lbl.configure(text=f"{diag.error_code}: {diag.user_message}", fg=BRAND_STATUS_ERR)
                        prog_lbl.configure(text=f"Verification/download failed (ID: {diag.diagnostic_id}).")
                        _sync_action_buttons()
                        show_error_dialog(dlg, diag, manager)
                    else:
                        state["downloaded_path"] = payload
                        _set_state(reka_updater.UpdateState.READY_TO_INSTALL)
                        prog_var.set(100)
                        summary_lbl.configure(
                            text="The update is verified and ready to install. REKA will stop local services and restart.",
                            fg=BRAND_STATUS_OK,
                        )
                        prog_lbl.configure(text="Verified (SHA-256 & archive integrity passed). Click 'Install and Restart'.")
                        _sync_action_buttons()
                elif kind == "installed":
                    _set_busy(False)
                    if err is not None:
                        _set_state(reka_updater.UpdateState.FAILED)
                        diag = classify_launcher_exception(err, log_dir=manager.logs_dir)
                        prog_var.set(0)
                        prog_lbl.configure(text="Update failed — previous files restored automatically.")
                        _sync_action_buttons()
                        show_error_dialog(dlg, diag, manager)
                    else:
                        res_apply: reka_updater.UpdateApplyResult = payload
                        _set_state(reka_updater.UpdateState.RESTART_REQUIRED)
                        prog_var.set(100)
                        prog_lbl.configure(
                            text=f"Updated {res_apply.files_updated} file(s). Restarting REKA Launcher…"
                        )
                        show_branded_dialog(
                            dlg,
                            "Update Installed",
                            f"REKA has been updated to v{res_apply.to_version or 'latest'} "
                            f"({res_apply.files_updated} files updated, {res_apply.files_deleted} removed).\n\n"
                            "Your database, settings, and uploaded IFC models were preserved.\n"
                            "REKA Launcher will now restart.",
                            tone="info",
                        )
                        if res_apply.deferred_launcher_swap is not None and getattr(sys, "frozen", False):
                            reka_updater.spawn_deferred_launcher_swap(
                                Path(sys.executable),
                                res_apply.deferred_launcher_swap,
                                os.getpid(),
                            )
                        state["closed"] = True
                        try:
                            dlg.destroy()
                        except tk.TclError:
                            pass
                        parent.after(100, parent.destroy)
                        return
        except queue.Empty:
            pass
        dlg.after(100, _poll)

    recheck_btn.configure(command=lambda: _run_check())
    local_btn.configure(command=_on_local_patch)
    dlg.protocol("WM_DELETE_WINDOW", _close)
    dlg.bind("<Escape>", lambda _e: _close())

    dlg.update_idletasks()
    try:
        px = parent.winfo_rootx() + (parent.winfo_width() - init_w) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - init_h) // 2
    except tk.TclError:
        px = (dlg.winfo_screenwidth() - init_w) // 2
        py = (dlg.winfo_screenheight() - init_h) // 2
    dlg.geometry(f"{init_w}x{init_h}+{max(0, px)}+{max(0, py)}")
    dlg.deiconify()
    apply_native_title_bar_colors(dlg)
    dlg.after(40, lambda: apply_native_title_bar_colors(dlg))
    dlg.grab_set()
    dlg.after(80, _poll)
    if initial_check is not None:
        _apply_check_result(initial_check)
        if initial_state_override == "DOWNLOADING":
            _set_state(reka_updater.UpdateState.DOWNLOADING)
            prog_var.set(64)
            prog_lbl.configure(text="Downloading: 7.5 / 11.8 MB · 4.2 MB/s (64%)")
            _sync_action_buttons()
        elif initial_state_override == "VERIFYING":
            _set_state(reka_updater.UpdateState.VERIFYING)
            prog_var.set(100)
            prog_lbl.configure(text="Verifying downloaded update… (SHA-256 & manifest signature)")
            _sync_action_buttons()
        elif initial_state_override == "READY_TO_INSTALL":
            _set_state(reka_updater.UpdateState.READY_TO_INSTALL)
            prog_var.set(100)
            summary_lbl.configure(text="The update is ready to install. REKA will restart to apply it.", fg=BRAND_STATUS_OK)
            prog_lbl.configure(text="Verified (SHA-256 & archive integrity passed). Click 'Install and Restart'.")
            _sync_action_buttons()
        elif initial_state_override == "FAILED":
            _set_state(reka_updater.UpdateState.FAILED)
            latest_lbl.configure(text="Unavailable", fg=BRAND_STATUS_WARN)
            summary_lbl.configure(text="REKA-UPD-001: Could not reach GitHub Releases.", fg=BRAND_STATUS_ERR)
            prog_lbl.configure(text="Check your internet connection or use 'Apply Local Patch…'.")
            _sync_action_buttons()
    else:
        dlg.after(120, _run_check)
    parent.wait_window(dlg)


def create_brand_splash(root, on_close=None, min_duration_ms: int = 700):
    import tkinter as tk

    w, h = 880, 495
    splash = tk.Toplevel(root)
    splash.withdraw()
    splash.transient(root)
    apply_window_brand_icon(splash)
    splash.title(f"{APP_NAME} — {APP_TAGLINE}")
    splash.overrideredirect(True)
    splash.configure(bg=BRAND_BG)
    splash.resizable(False, False)
    sw = splash.winfo_screenwidth()
    sh = splash.winfo_screenheight()
    x = max(0, (sw - w) // 2)
    y = max(0, (sh - h) // 2)
    splash.geometry(f"{w}x{h}+{x}+{y}")

    canvas = tk.Canvas(splash, width=w, height=h, bg=BRAND_BG, highlightthickness=0, bd=0)
    canvas.pack(fill="both", expand=True)
    refs: list = []
    bg_path = brand_asset_path("splash-bg-880.png")
    if bg_path is not None:
        try:
            bg_img = tk.PhotoImage(file=str(bg_path))
            refs.append(bg_img)
            canvas.create_image(0, 0, anchor="nw", image=bg_img)
        except tk.TclError:
            pass
    logo_path = brand_asset_path("logo-primary-400.png")
    logo_drawn = False
    if logo_path is not None:
        try:
            logo_img = tk.PhotoImage(file=str(logo_path))
            refs.append(logo_img)
            canvas.create_image(w // 2, 205, image=logo_img)
            logo_drawn = True
        except tk.TclError:
            pass
    if not logo_drawn:
        canvas.create_text(w // 2, 205, text=APP_NAME, fill=BRAND_OFFWHITE, font=("Segoe UI", 40, "bold"))

    canvas.create_text(w // 2, 336, text=APP_TAGLINE, fill=BRAND_OFFWHITE, font=("Segoe UI", 14, "bold"))
    canvas.create_text(w // 2, 364, text="Starting local launcher…", fill=BRAND_MUTED, font=("Segoe UI", 10))
    canvas.create_text(w - 112, h - 64, text=f"v{VERSION}", fill=BRAND_LAVENDER, font=("Segoe UI", 10, "bold"))

    root._brand_splash_images = refs
    closed = {"done": False}

    def close() -> None:
        if closed["done"]:
            return
        closed["done"] = True
        root._brand_splash_images = []
        try:
            splash.destroy()
        except tk.TclError:
            pass
        if on_close is not None:
            on_close()

    splash.bind("<Button-1>", lambda _event: close())
    splash.bind("<Escape>", lambda _event: close())
    splash.protocol("WM_DELETE_WINDOW", close)
    splash.update_idletasks()
    splash.deiconify()
    splash.lift()
    splash.attributes("-topmost", True)
    splash.update_idletasks()
    root.after(max(0, min_duration_ms), close)
    return splash, close


APP_USER_MODEL_ID = "REKA.BIMProjectIntelligence.Launcher"


def set_windows_app_user_model_id(app_id: str = APP_USER_MODEL_ID) -> bool:
    """Assign a single explicit Windows AppUserModelID so all owned dialogs group under one taskbar icon."""
    if not IS_WINDOWS:
        return False
    try:
        import ctypes

        rc = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(str(app_id))
        return rc == 0
    except Exception:
        return False


def configure_reka_styles(window) -> object:
    """Apply the unified REKA dark ttk theme (buttons, cards, entries, scrollbars, progress) to a Tk hierarchy."""
    import tkinter as tk
    from tkinter import ttk

    root = window.winfo_toplevel()
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure("TFrame", background=BRAND_BG)
    style.configure("Card.TFrame", background=BRAND_SURFACE, bordercolor=BRAND_BORDER, borderwidth=1, relief="solid")
    style.configure("Surface.TFrame", background=BRAND_SURFACE)
    style.configure("TLabel", background=BRAND_BG, foreground=BRAND_OFFWHITE, font=("Segoe UI", 10))
    style.configure("Title.TLabel", background=BRAND_BG, foreground=BRAND_OFFWHITE, font=("Segoe UI", 16, "bold"))
    style.configure("Muted.TLabel", background=BRAND_BG, foreground=BRAND_MUTED, font=("Segoe UI", 9))
    style.configure("Card.TLabel", background=BRAND_SURFACE, foreground=BRAND_MUTED, font=("Segoe UI", 9))
    style.configure("CardHead.TLabel", background=BRAND_SURFACE, foreground=BRAND_LAVENDER, font=("Segoe UI", 10, "bold"))
    style.configure(
        "TButton",
        font=("Segoe UI", 9),
        padding=(11, 6),
        background=BRAND_ELEVATED,
        foreground=BRAND_OFFWHITE,
        bordercolor=BRAND_BORDER,
        darkcolor=BRAND_BORDER,
        lightcolor=BRAND_BORDER,
        focuscolor=BRAND_PURPLE,
    )
    style.map(
        "TButton",
        background=[("disabled", BRAND_SURFACE), ("pressed", BRAND_HOVER_PURPLE), ("active", BRAND_SELECTED)],
        foreground=[("disabled", "#625D78"), ("active", BRAND_OFFWHITE)],
        bordercolor=[("disabled", BRAND_SURFACE), ("active", BRAND_PURPLE)],
    )
    style.configure(
        "Accent.TButton",
        font=("Segoe UI", 9, "bold"),
        padding=(14, 6),
        background=BRAND_DEEP_PURPLE,
        foreground=BRAND_OFFWHITE,
        bordercolor=BRAND_DEEP_PURPLE,
        darkcolor=BRAND_DEEP_PURPLE,
        lightcolor=BRAND_DEEP_PURPLE,
        focuscolor=BRAND_LAVENDER,
    )
    style.map(
        "Accent.TButton",
        background=[("disabled", "#2D2150"), ("pressed", BRAND_HOVER_PURPLE), ("active", BRAND_HOVER_PURPLE)],
        foreground=[("disabled", "#7C7499"), ("active", BRAND_OFFWHITE)],
    )
    style.configure(
        "Filter.TButton",
        font=("Segoe UI", 8, "bold"),
        padding=(8, 3),
        background=BRAND_ELEVATED,
        foreground=BRAND_MUTED,
        bordercolor=BRAND_BORDER,
        darkcolor=BRAND_BORDER,
        lightcolor=BRAND_BORDER,
    )
    style.map(
        "Filter.TButton",
        background=[("active", BRAND_SELECTED)],
        foreground=[("active", BRAND_OFFWHITE)],
    )
    style.configure(
        "FilterActive.TButton",
        font=("Segoe UI", 8, "bold"),
        padding=(8, 3),
        background=BRAND_DEEP_PURPLE,
        foreground=BRAND_OFFWHITE,
        bordercolor=BRAND_PURPLE,
        darkcolor=BRAND_PURPLE,
        lightcolor=BRAND_PURPLE,
    )
    style.configure(
        "Reka.TEntry",
        fieldbackground=BRAND_CHARCOAL,
        foreground=BRAND_OFFWHITE,
        insertcolor=BRAND_OFFWHITE,
        bordercolor=BRAND_BORDER,
        lightcolor=BRAND_BORDER,
        darkcolor=BRAND_BORDER,
        padding=(8, 4),
    )
    style.map(
        "Reka.TEntry",
        bordercolor=[("focus", BRAND_PURPLE)],
        lightcolor=[("focus", BRAND_PURPLE)],
    )
    style.configure(
        "Horizontal.TProgressbar",
        troughcolor=BRAND_SURFACE,
        background=BRAND_PURPLE,
        bordercolor=BRAND_BORDER,
        lightcolor=BRAND_PURPLE,
        darkcolor=BRAND_PURPLE,
        thickness=5,
    )
    for orient in ("Vertical", "Horizontal"):
        style.configure(
            f"{orient}.TScrollbar",
            background=BRAND_ELEVATED,
            troughcolor=BRAND_CHARCOAL,
            bordercolor=BRAND_CHARCOAL,
            arrowcolor=BRAND_MUTED,
            darkcolor=BRAND_ELEVATED,
            lightcolor=BRAND_ELEVATED,
            gripcount=0,
            width=11,
        )
        style.map(
            f"{orient}.TScrollbar",
            background=[("pressed", BRAND_DEEP_PURPLE), ("active", BRAND_PURPLE)],
            arrowcolor=[("active", BRAND_OFFWHITE), ("pressed", BRAND_OFFWHITE)],
        )
    return style


def enable_windows_high_dpi() -> str:
    """Enable native Per-Monitor V2 DPI awareness and explicit AppUserModelID BEFORE creating Tk root.

    Prevents DWM bitmap stretching that causes blurry/pixelated text at 125%–200% scaling.
    """
    if not IS_WINDOWS:
        return "non-windows"
    set_windows_app_user_model_id()
    try:
        import ctypes

        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        try:
            user32 = ctypes.windll.user32
            user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
            user32.SetProcessDpiAwarenessContext.restype = ctypes.c_bool
            if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
                return "per_monitor_v2"
        except Exception:
            pass
        try:
            shcore = ctypes.windll.shcore
            # PROCESS_PER_MONITOR_DPI_AWARE = 2
            if shcore.SetProcessDpiAwareness(2) == 0:
                return "per_monitor_v1"
        except Exception:
            pass
        try:
            ctypes.windll.user32.SetProcessDPIAware()
            return "system_aware"
        except Exception:
            pass
    except Exception:
        pass
    return "unaware"


def get_system_dpi(window=None) -> int:
    if not IS_WINDOWS:
        return 96
    try:
        import ctypes

        user32 = ctypes.windll.user32
        if window is not None:
            try:
                hwnd = int(window.winfo_id())
                dpi = int(user32.GetDpiForWindow(hwnd))
                if 72 <= dpi <= 480:
                    return dpi
            except Exception:
                pass
        try:
            dpi = int(user32.GetDpiForSystem())
            if 72 <= dpi <= 480:
                return dpi
        except Exception:
            pass
    except Exception:
        pass
    return 96


def apply_tk_dpi_scaling(root) -> float:
    """Sync Tkinter scaling with native Windows monitor DPI so text & borders render crisply."""
    dpi = get_system_dpi(root)
    scale = dpi / 72.0
    try:
        root.tk.call("tk", "scaling", scale)
    except Exception:
        pass
    return dpi / 96.0


def clamp_terminal_font_size(size: int) -> int:
    return max(MIN_TERMINAL_FONT_SIZE, min(MAX_TERMINAL_FONT_SIZE, int(size)))


def load_launcher_settings(data_dir: Path) -> dict:
    path = data_dir / "launcher-settings.json"
    if not path.is_file():
        return {"terminal_font_size": DEFAULT_TERMINAL_FONT_SIZE}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        size = clamp_terminal_font_size(raw.get("terminal_font_size", DEFAULT_TERMINAL_FONT_SIZE))
        return {"terminal_font_size": size}
    except (OSError, ValueError, TypeError):
        return {"terminal_font_size": DEFAULT_TERMINAL_FONT_SIZE}


def save_launcher_settings(data_dir: Path, settings: dict) -> None:
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        path = data_dir / "launcher-settings.json"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass


def classify_launcher_exception(exc: BaseException, *, log_dir: Path | None = None, crash: bool = False) -> RekaDiagnosticError:
    """Map any Launcher/Updater exception to a permanent Error Catalog code & record it safely."""
    msg = str(exc)
    low = msg.lower()
    if isinstance(exc, ManifestLinkSecurityError) or "web link" in low or "symlink" in low:
        code = "REKA-LAUNCH-002"
    elif isinstance(exc, reka_updater.UpdateSecurityError):
        if "sha-256" in low:
            code = "REKA-UPD-003"
        elif "signature" in low:
            code = "REKA-UPD-004"
        else:
            code = "REKA-UPD-002"
    elif isinstance(exc, reka_updater.UpdateApplyError):
        code = "REKA-UPD-005"
    elif isinstance(exc, reka_updater.UpdateError):
        code = "REKA-UPD-001"
    elif "no available port" in low or "port" in low and "in use" in low:
        code = "REKA-NET-001"
    elif "ports must be" in low or "must be different" in low:
        code = "REKA-CONFIG-001"
    elif "could not find" in low or "not installed" in low or "not found on path" in low:
        code = "REKA-LAUNCH-003"
    elif isinstance(exc, PermissionError):
        code = "REKA-FS-002"
    elif crash:
        code = "REKA-LAUNCH-005"
    else:
        code = "REKA-LAUNCH-001"

    diag = make_diagnostic_error(
        code,
        technical_message=msg,
        application_version=VERSION,
        exc=exc,
    )
    record_diagnostic_error(diag, log_dir=log_dir, crash=crash)
    return diag


def show_error_dialog(
    parent,
    diag: RekaDiagnosticError,
    manager: ServiceManager,
    *,
    on_retry=None,
) -> None:
    """User-friendly REKA error dialog with Error Code, Diagnostic ID, expandable details, and Export Report."""
    import tkinter as tk
    from tkinter import filedialog, ttk

    configure_reka_styles(parent)
    dlg = tk.Toplevel(parent)
    dlg.withdraw()
    dlg.title(f"REKA — {diag.title}")
    dlg.configure(bg=BRAND_BG)
    dlg.resizable(False, False)
    dlg.transient(parent)
    apply_window_brand_icon(dlg)

    accent = BRAND_STATUS_WARN if diag.severity == "warning" else BRAND_STATUS_ERR
    tk.Frame(dlg, bg=accent, height=3).pack(fill="x")

    body = tk.Frame(dlg, bg=BRAND_BG, padx=22, pady=16)
    body.pack(fill="both", expand=True)

    tk.Label(
        body,
        text="REKA couldn't complete this operation",
        bg=BRAND_BG,
        fg=BRAND_OFFWHITE,
        font=("Segoe UI", 12, "bold"),
        anchor="w",
    ).pack(fill="x")

    tk.Label(
        body,
        text=diag.user_message,
        bg=BRAND_BG,
        fg=BRAND_OFFWHITE,
        font=("Segoe UI", 10),
        anchor="w",
        justify="left",
        wraplength=480,
    ).pack(fill="x", pady=(8, 4))

    tk.Label(
        body,
        text=f"Recommended action: {diag.recovery_action}",
        bg=BRAND_BG,
        fg=BRAND_MUTED,
        font=("Segoe UI", 9),
        anchor="w",
        justify="left",
        wraplength=480,
    ).pack(fill="x", pady=(0, 10))

    meta = tk.Frame(body, bg=BRAND_SURFACE, padx=12, pady=8, highlightthickness=1, highlightbackground=BRAND_BORDER)
    meta.pack(fill="x", pady=(0, 8))
    tk.Label(
        meta,
        text=f"Error Code: {diag.error_code}   ·   Component: {diag.component}",
        bg=BRAND_SURFACE,
        fg=BRAND_LAVENDER,
        font=("Consolas", 9, "bold"),
        anchor="w",
    ).pack(fill="x")
    tk.Label(
        meta,
        text=f"Diagnostic ID: {diag.diagnostic_id}",
        bg=BRAND_SURFACE,
        fg=BRAND_MUTED,
        font=("Consolas", 8),
        anchor="w",
    ).pack(fill="x", pady=(2, 0))

    tech_visible = {"open": False}
    tech_frame = tk.Frame(body, bg=BRAND_BG)
    tech_text = tk.Text(
        tech_frame,
        height=4,
        bg=BRAND_CHARCOAL,
        fg=BRAND_MUTED,
        font=("Consolas", 8),
        relief="flat",
        wrap="char",
        highlightthickness=1,
        highlightbackground=BRAND_BORDER,
    )
    tech_text.insert("end", diag.technical_message or "No additional technical details.")
    tech_text.configure(state="disabled")
    tech_text.pack(fill="x")

    toggle_lbl = tk.Label(
        body,
        text="▸ Show technical details",
        bg=BRAND_BG,
        fg=BRAND_LAVENDER,
        font=("Segoe UI", 8, "underline"),
        cursor="hand2",
        anchor="w",
    )
    toggle_lbl.pack(fill="x", pady=(0, 8))

    def _toggle_tech(_e=None) -> None:
        tech_visible["open"] = not tech_visible["open"]
        if tech_visible["open"]:
            toggle_lbl.configure(text="▾ Hide technical details")
            tech_frame.pack(fill="x", pady=(0, 10), before=btn_row)
        else:
            toggle_lbl.configure(text="▸ Show technical details")
            tech_frame.pack_forget()
        dlg.update_idletasks()
        dlg.geometry("")

    toggle_lbl.bind("<Button-1>", _toggle_tech)

    btn_row = tk.Frame(body, bg=BRAND_BG)
    btn_row.pack(fill="x", pady=(4, 0))

    def _close() -> None:
        try:
            dlg.grab_release()
        except tk.TclError:
            pass
        dlg.destroy()

    def _copy() -> None:
        txt = (
            f"REKA v{diag.application_version}\n"
            f"Error Code: {diag.error_code}\n"
            f"Diagnostic ID: {diag.diagnostic_id}\n"
            f"Title: {diag.title}\n"
            f"Message: {diag.user_message}\n"
            f"Recovery: {diag.recovery_action}"
        )
        parent.clipboard_clear()
        parent.clipboard_append(txt)
        copy_b.configure(text="Copied!")
        dlg.after(1200, lambda: copy_b.configure(text="Copy Details"))

    def _export() -> None:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        dest = filedialog.asksaveasfilename(
            parent=dlg,
            title="Export REKA Diagnostic Report",
            initialfile=f"REKA-Diagnostic-Report-{stamp}.zip",
            defaultextension=".zip",
            filetypes=[("ZIP archive", "*.zip")],
        )
        if not dest:
            return
        try:
            export_diagnostic_report(
                Path(dest),
                app_version=VERSION,
                log_dir=manager.logs_dir,
                extra_context={"triggered_by_error": diag.error_code, "diagnostic_id": diag.diagnostic_id},
            )
            show_branded_dialog(dlg, "Diagnostic Report Saved", f"Saved redacted report to:\n{dest}", tone="info")
        except Exception as ex:
            show_branded_dialog(dlg, "Export Failed", str(ex), tone="error")

    def _open_logs() -> None:
        log_dir = resolve_writable_log_dir(manager.logs_dir)
        if IS_WINDOWS and hasattr(os, "startfile"):
            os.startfile(str(log_dir))
        else:
            webbrowser.open(log_dir.as_uri())

    ttk.Button(btn_row, text="Close", command=_close).pack(side="right", padx=(6, 0))
    if diag.retryable and callable(on_retry):
        ttk.Button(
            btn_row,
            text="Retry",
            style="Accent.TButton",
            command=lambda: (_close(), on_retry()),
        ).pack(side="right", padx=(6, 0))
    ttk.Button(btn_row, text="Export Report", command=_export).pack(side="left", padx=(0, 6))
    copy_b = ttk.Button(btn_row, text="Copy Details", command=_copy)
    copy_b.pack(side="left", padx=(0, 6))
    ttk.Button(btn_row, text="Open Logs", command=_open_logs).pack(side="left")

    dlg.bind("<Escape>", lambda _e: _close())
    dlg.protocol("WM_DELETE_WINDOW", _close)
    dlg.update_idletasks()
    w = max(540, dlg.winfo_reqwidth())
    h = max(250, dlg.winfo_reqheight())
    try:
        px = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - h) // 2
    except tk.TclError:
        px = (dlg.winfo_screenwidth() - w) // 2
        py = (dlg.winfo_screenheight() - h) // 2
    dlg.geometry(f"{w}x{h}+{max(0, px)}+{max(0, py)}")
    dlg.deiconify()
    apply_native_title_bar_colors(dlg)
    dlg.after(30, lambda: apply_native_title_bar_colors(dlg))
    dlg.grab_set()
    parent.wait_window(dlg)


def show_diagnostics_dialog(parent, manager: ServiceManager, last_status: dict) -> None:
    """Launcher Diagnostics & Error Center (System Status, Searchable Recent Errors, Export/Send Report)."""
    import tkinter as tk
    from tkinter import filedialog, ttk
    from reka_core.diagnostics.reporter import (
        preview_diagnostic_report,
        submit_diagnostic_report,
    )

    configure_reka_styles(parent)
    dlg = tk.Toplevel(parent)
    dlg.withdraw()
    dlg.title("REKA — Diagnostics & Error Center")
    dlg.configure(bg=BRAND_BG)
    dpi_scale = max(1.0, min(1.35, get_system_dpi(parent) / 96.0))
    init_w = int(round(720 * dpi_scale))
    init_h = int(round(560 * dpi_scale))
    dlg.geometry(f"{init_w}x{init_h}")
    dlg.minsize(620, 480)
    dlg.transient(parent)
    apply_window_brand_icon(dlg)

    tk.Frame(dlg, bg=BRAND_PURPLE, height=3).pack(fill="x")

    footer = tk.Frame(dlg, bg=BRAND_BG, padx=20, pady=12)
    footer.pack(side="bottom", fill="x")

    current_status: dict = dict(last_status or {})
    report_url = os.environ.get("REKA_ERROR_REPORT_URL", "").strip()

    def _close() -> None:
        try:
            dlg.grab_release()
        except tk.TclError:
            pass
        dlg.destroy()

    def _export() -> None:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        dest = filedialog.asksaveasfilename(
            parent=dlg,
            title="Export REKA Diagnostic Report",
            initialfile=f"REKA-Diagnostic-Report-{stamp}.zip",
            defaultextension=".zip",
            filetypes=[("ZIP archive", "*.zip")],
        )
        if not dest:
            return
        try:
            export_diagnostic_report(
                Path(dest),
                app_version=VERSION,
                log_dir=manager.logs_dir,
                health_snapshot=current_status,
            )
            show_branded_dialog(
                dlg,
                "Diagnostic Report Exported",
                f"Redacted ZIP report saved to:\n{dest}\n\nNo project files, IFC models, or credentials were included.",
                tone="info",
            )
        except Exception as ex:
            show_branded_dialog(dlg, "Export Failed", str(ex), tone="error")

    def _send_report() -> None:
        if not report_url:
            return
        preview = preview_diagnostic_report(
            app_version=VERSION,
            log_dir=manager.logs_dir,
            health_snapshot=current_status,
        )
        included = ", ".join(preview.get("included_files", [])[:8])
        choice = show_branded_dialog(
            dlg,
            "Confirm Diagnostic Report Submission",
            f"Upload a redacted diagnostic ZIP to:\n{report_url}\n\n"
            f"Included files ({len(preview.get('included_files', []))}): {included}\n"
            "No project files, IFC models, or credentials will be sent.",
            tone="warning",
            buttons=[("cancel", "Cancel", False), ("send", "Send Report", True)],
        )
        if choice != "send":
            return
        try:
            res = submit_diagnostic_report(
                endpoint_url=report_url,
                user_consent=True,
                app_version=VERSION,
                log_dir=manager.logs_dir,
                health_snapshot=current_status,
            )
            show_branded_dialog(
                dlg,
                "Diagnostic Report Sent",
                f"Report uploaded successfully (HTTP {res.get('status_code', 200)}).",
                tone="info",
            )
        except Exception as ex:
            show_branded_dialog(dlg, "Submission Failed", str(ex), tone="error")

    def _copy_info() -> None:
        log_dir = resolve_writable_log_dir(manager.logs_dir)
        info = (
            f"REKA v{VERSION}\n"
            f"Platform: {sys.platform}\n"
            f"DPI: {get_system_dpi(parent)} ({round(get_system_dpi(parent) / 96 * 100)}%)\n"
            f"Logs: {log_dir}\n"
            f"API: {current_status.get('api', {})}\n"
            f"Web: {current_status.get('web', {})}"
        )
        parent.clipboard_clear()
        parent.clipboard_append(info)
        copy_btn.configure(text="Copied!")
        dlg.after(1200, lambda: copy_btn.configure(text="Copy Diagnostic Info"))

    def _open_logs() -> None:
        log_dir = resolve_writable_log_dir(manager.logs_dir)
        if IS_WINDOWS and hasattr(os, "startfile"):
            os.startfile(str(log_dir))
        else:
            webbrowser.open(log_dir.as_uri())

    ttk.Button(footer, text="Close", command=_close).pack(side="right")
    ttk.Button(footer, text="Export Diagnostic Report", style="Accent.TButton", command=_export).pack(side="right", padx=(0, 8))
    if report_url:
        ttk.Button(footer, text="Send Report…", command=_send_report).pack(side="right", padx=(0, 8))
    copy_btn = ttk.Button(footer, text="Copy Diagnostic Info", command=_copy_info)
    copy_btn.pack(side="left")
    ttk.Button(footer, text="Open Log Folder", command=_open_logs).pack(side="left", padx=(8, 0))

    body = tk.Frame(dlg, bg=BRAND_BG, padx=20, pady=14)
    body.pack(fill="both", expand=True)

    header_row = tk.Frame(body, bg=BRAND_BG)
    header_row.pack(fill="x")
    tk.Label(
        header_row,
        text="Diagnostics & Error Center",
        bg=BRAND_BG,
        fg=BRAND_OFFWHITE,
        font=("Segoe UI", 13, "bold"),
        anchor="w",
    ).pack(side="left")

    # System Status Card (dark bordered surface — zero native white frame)
    status_card = tk.Frame(
        body,
        bg=BRAND_SURFACE,
        padx=12,
        pady=10,
        highlightthickness=1,
        highlightbackground=BRAND_BORDER,
    )
    status_card.pack(fill="x", pady=(10, 10))

    status_labels: list[tk.Label] = []
    for _ in range(5):
        lbl = tk.Label(status_card, text="", bg=BRAND_SURFACE, fg=BRAND_OFFWHITE, font=("Consolas", 9), anchor="w")
        lbl.pack(fill="x")
        status_labels.append(lbl)

    def _render_status() -> None:
        api_s = current_status.get("api", {})
        web_s = current_status.get("web", {})
        dpi = get_system_dpi(parent)
        log_dir = resolve_writable_log_dir(manager.logs_dir)
        upload_line = (
            f"Remote Upload: Configured ({report_url})"
            if report_url
            else "Remote Upload: Not configured (offline ZIP export ready)"
        )
        lines = [
            f"Launcher: v{VERSION} · High-DPI {dpi} DPI ({round(dpi / 96 * 100)}%)",
            f"API Service: {api_s.get('ownership', 'stopped')} · port {api_s.get('port', DEFAULT_API_PORT)} · healthy={api_s.get('healthy', False)}",
            f"Web Runtime: {web_s.get('ownership', 'stopped')} · port {web_s.get('port', DEFAULT_WEB_PORT)} · healthy={web_s.get('healthy', False)}",
            f"Structured Logs: {log_dir}",
            upload_line,
        ]
        for lbl, txt in zip(status_labels, lines):
            lbl.configure(text=txt)

    def _refresh_health() -> None:
        refresh_btn.configure(state="disabled", text="Checking…")

        def _worker() -> None:
            fresh = manager.status()
            def _apply() -> None:
                if dlg.winfo_exists():
                    current_status.clear()
                    current_status.update(fresh)
                    _render_status()
                    refresh_btn.configure(state="normal", text="Refresh Health")
            dlg.after(0, _apply)

        threading.Thread(target=_worker, daemon=True).start()

    refresh_btn = ttk.Button(header_row, text="Refresh Health", style="Filter.TButton", command=_refresh_health)
    refresh_btn.pack(side="right")
    _render_status()

    # Searchable Recent Errors header + search box
    err_hdr = tk.Frame(body, bg=BRAND_BG)
    err_hdr.pack(fill="x", pady=(2, 6))
    tk.Label(
        err_hdr,
        text="Recent Errors (errors.log — redacted)",
        bg=BRAND_BG,
        fg=BRAND_LAVENDER,
        font=("Segoe UI", 9, "bold"),
        anchor="w",
    ).pack(side="left")

    search_var = tk.StringVar(value="")
    search_entry = ttk.Entry(err_hdr, textvariable=search_var, style="Reka.TEntry", width=28)
    search_entry.pack(side="right")
    tk.Label(
        err_hdr,
        text="Filter:",
        bg=BRAND_BG,
        fg=BRAND_MUTED,
        font=("Segoe UI", 8),
    ).pack(side="right", padx=(0, 6))

    err_wrap = tk.Frame(body, bg=BRAND_BG)
    err_wrap.pack(fill="both", expand=True)
    err_wrap.rowconfigure(0, weight=1)
    err_wrap.columnconfigure(0, weight=1)

    err_box = tk.Text(
        err_wrap,
        bg=BRAND_CHARCOAL,
        fg=BRAND_OFFWHITE,
        insertbackground=BRAND_OFFWHITE,
        selectbackground=BRAND_SELECTED,
        font=("Consolas", 9),
        relief="flat",
        wrap="char",
        padx=8,
        pady=6,
        highlightthickness=1,
        highlightbackground=BRAND_BORDER,
    )
    err_scroll = ttk.Scrollbar(err_wrap, orient="vertical", command=err_box.yview, style="Vertical.TScrollbar")
    err_box.configure(yscrollcommand=err_scroll.set)
    err_box.grid(row=0, column=0, sticky="nsew")
    err_scroll.grid(row=0, column=1, sticky="ns")

    all_recent = read_recent_errors(log_dir=manager.logs_dir, limit=60)

    def _render_errors(*_args) -> None:
        q = search_var.get().strip().lower()
        err_box.configure(state="normal")
        err_box.delete("1.0", "end")
        if not all_recent:
            err_box.insert("end", "No recent errors recorded.\n")
        else:
            matched = []
            for rec in all_recent:
                hay = " ".join(
                    str(rec.get(k, ""))
                    for k in ("error_code", "component", "diagnostic_id", "user_message", "message", "timestamp")
                ).lower()
                if not q or q in hay:
                    matched.append(rec)
            if not matched:
                err_box.insert("end", f"No error records match '{search_var.get().strip()}'.\n")
            else:
                for rec in matched:
                    err_box.insert(
                        "end",
                        f"[{rec.get('timestamp', '')}] {rec.get('error_code', 'REKA-ERR')} ({rec.get('component', '')})\n"
                        f"  ID: {rec.get('diagnostic_id', '—')}\n"
                        f"  {rec.get('user_message') or rec.get('message', '')}\n\n",
                    )
        err_box.configure(state="disabled")

    search_var.trace_add("write", _render_errors)
    _render_errors()

    dlg.bind("<Escape>", lambda _e: _close())
    dlg.protocol("WM_DELETE_WINDOW", _close)
    dlg.update_idletasks()
    try:
        px = parent.winfo_rootx() + (parent.winfo_width() - init_w) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - init_h) // 2
    except tk.TclError:
        px = (dlg.winfo_screenwidth() - init_w) // 2
        py = (dlg.winfo_screenheight() - init_h) // 2
    dlg.geometry(f"{init_w}x{init_h}+{max(0, px)}+{max(0, py)}")
    dlg.deiconify()
    apply_native_title_bar_colors(dlg)
    dlg.after(30, lambda: apply_native_title_bar_colors(dlg))
    dlg.grab_set()
    parent.wait_window(dlg)


def run_gui(args: argparse.Namespace) -> int:
    enable_windows_high_dpi()
    import tkinter as tk
    from tkinter import font as tkfont, ttk

    manager = ServiceManager(Path(args.data_dir) if args.data_dir else None)
    configure_structured_logging("launcher", app_version=VERSION, log_dir=manager.logs_dir)
    ui_queue: queue.Queue = queue.Queue()
    launcher_settings = load_launcher_settings(manager.data_dir)

    root = tk.Tk()
    root.withdraw()
    dpi_scale = apply_tk_dpi_scaling(root)
    init_w = int(round(940 * max(1.0, min(1.35, dpi_scale))))
    init_h = int(round(680 * max(1.0, min(1.35, dpi_scale))))
    root.title(f"REKA — {APP_SUBTITLE} Launcher")
    root.geometry(f"{init_w}x{init_h}")
    root.minsize(740, 520)
    root.configure(bg=BRAND_BG)
    apply_window_brand_icon(root)

    def _on_tk_crash(exc_type, exc_val, _exc_tb) -> None:
        diag = classify_launcher_exception(exc_val or exc_type("Unexpected UI crash"), log_dir=manager.logs_dir, crash=True)
        try:
            show_error_dialog(root, diag, manager)
        except Exception:
            pass

    root.report_callback_exception = _on_tk_crash

    style = configure_reka_styles(root)

    top_bar = tk.Frame(root, bg=BRAND_PURPLE, height=3)
    top_bar.pack(fill="x")
    top_bar.pack_propagate(False)

    busy = {"flag": False}
    polling = {"active": False}
    last_status: dict[str, dict] = {}
    last_log_snapshot = {"text": ""}
    log_filter = {"mode": "all"}  # "all" | "api" | "web"
    status_labels: dict[str, tk.Label] = {}
    url_labels: dict[str, tk.Label] = {}
    ports_entry: dict[str, tk.Entry] = {}
    seed_var = tk.BooleanVar(value=True)
    open_browser_var = tk.BooleanVar(value=True)
    autoscroll_var = tk.BooleanVar(value=True)
    prebuilt_web = (manager.base_dir / "web" / "server.js").is_file()

    # ── Header ───────────────────────────────────────────────────────────────
    header = tk.Frame(root, bg=BRAND_BG)
    header.pack(fill="x", padx=20, pady=(12, 4))

    logo_path = brand_asset_path("logo-header-320.png")
    logo_img_ref = None
    if logo_path is not None:
        try:
            logo_img_ref = tk.PhotoImage(file=str(logo_path))
        except tk.TclError:
            logo_img_ref = None
    if logo_img_ref is not None:
        root._brand_header_image = logo_img_ref
        tk.Label(header, image=logo_img_ref, bg=BRAND_BG, bd=0, highlightthickness=0).pack(side="left")
    else:
        ttk.Label(header, text=f"{APP_NAME}  ·  {APP_SUBTITLE}", style="Title.TLabel").pack(side="left", anchor="w")

    header_meta = tk.Frame(header, bg=BRAND_BG)
    header_meta.pack(side="right", anchor="n")
    tk.Label(
        header_meta,
        text=f"v{VERSION}  ·  ALPHA",
        bg=BRAND_ELEVATED,
        fg=BRAND_LAVENDER,
        font=("Segoe UI", 8, "bold"),
        padx=9,
        pady=3,
    ).pack(anchor="e")
    ttk.Label(header_meta, text=APP_TAGLINE, style="TLabel").pack(anchor="e", pady=(6, 1))
    ttk.Label(
        header_meta,
        text="Local single-user mode (no authentication) — do not expose ports.",
        style="Muted.TLabel",
    ).pack(anchor="e")

    # ── Service Status Cards ─────────────────────────────────────────────────
    cards = ttk.Frame(root)
    cards.pack(fill="x", padx=20, pady=(6, 8))

    def _open_card_url(key: str) -> None:
        info = last_status.get(key)
        if not info or not info.get("healthy"):
            return
        port = info["port"]
        target = f"http://127.0.0.1:{port}/docs" if key == "api" else f"http://127.0.0.1:{port}/"
        webbrowser.open(target)

    for col, (key, title) in enumerate((("api", "API Service (FastAPI)"), ("web", "Web App (Next.js)"))):
        card = ttk.Frame(cards, style="Card.TFrame", padding=12)
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 6 if col == 0 else 0))
        cards.columnconfigure(col, weight=1)
        tk.Frame(card, bg=BRAND_PURPLE, height=2, width=28).pack(anchor="w", pady=(0, 5))
        ttk.Label(card, text=title, style="CardHead.TLabel").pack(anchor="w")
        lbl = tk.Label(
            card,
            text="● Checking…",
            bg=BRAND_SURFACE,
            fg=BRAND_MUTED,
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        )
        lbl.pack(anchor="w", pady=(4, 1))
        status_labels[key] = lbl
        url_lbl = tk.Label(
            card,
            text="",
            bg=BRAND_SURFACE,
            fg=BRAND_MUTED,
            font=("Consolas", 9),
            anchor="w",
        )
        url_lbl.pack(anchor="w")
        url_lbl.bind("<Button-1>", lambda _e, k=key: _open_card_url(k))
        url_labels[key] = url_lbl

    # ── Configuration Row ────────────────────────────────────────────────────
    cfg = tk.Frame(root, bg=BRAND_BG)
    cfg.pack(fill="x", padx=20, pady=(2, 4))
    ttk.Label(cfg, text="API port:").grid(row=0, column=0, sticky="w")
    entry_opts = dict(
        bg=BRAND_ELEVATED,
        fg=BRAND_OFFWHITE,
        insertbackground=BRAND_OFFWHITE,
        relief="flat",
        highlightthickness=1,
        highlightbackground=BRAND_BORDER,
        highlightcolor=BRAND_PURPLE,
        font=("Consolas", 10),
    )
    api_port_entry = tk.Entry(cfg, width=7, **entry_opts)
    api_port_entry.insert(0, str(args.api_port or DEFAULT_API_PORT))
    api_port_entry.grid(row=0, column=1, sticky="w", padx=(6, 18), ipady=2)
    ports_entry["api"] = api_port_entry

    ttk.Label(cfg, text="Web port:").grid(row=0, column=2, sticky="w")
    web_port_entry = tk.Entry(cfg, width=7, **entry_opts)
    web_port_entry.insert(0, str(args.web_port or DEFAULT_WEB_PORT))
    web_port_entry.grid(row=0, column=3, sticky="w", padx=(6, 18), ipady=2)
    ports_entry["web"] = web_port_entry

    chk_opts = dict(
        bg=BRAND_BG,
        fg=BRAND_OFFWHITE,
        selectcolor=BRAND_DEEP_PURPLE,
        activebackground=BRAND_BG,
        activeforeground=BRAND_OFFWHITE,
        highlightthickness=0,
        bd=0,
        font=("Segoe UI", 9),
        cursor="hand2",
    )
    tk.Checkbutton(cfg, text="Seed demo project", variable=seed_var, **chk_opts).grid(row=0, column=4, padx=(0, 14))
    tk.Checkbutton(cfg, text="Open browser when ready", variable=open_browser_var, **chk_opts).grid(row=0, column=5)

    port_warn_label = tk.Label(
        root,
        text="",
        bg=BRAND_BG,
        fg=BRAND_STATUS_WARN,
        font=("Segoe UI", 8),
        anchor="w",
    )

    def check_prebuilt_port_hint(*_args) -> None:
        # Runtime API proxy (/api/v1/* -> REKA_API_URL) supports any API port in Portable mode.
        if port_warn_label.winfo_ismapped():
            port_warn_label.pack_forget()

    api_port_entry.bind("<KeyRelease>", check_prebuilt_port_hint)

    # ── Action Buttons ───────────────────────────────────────────────────────
    buttons = ttk.Frame(root)
    buttons.pack(fill="x", padx=20, pady=(6, 4))

    btn_map: dict[str, ttk.Button] = {}

    progress_frame = tk.Frame(root, bg=BRAND_BG, height=22)
    progress_frame.pack(fill="x", padx=20, pady=(2, 4))
    progress_bar = ttk.Progressbar(progress_frame, mode="indeterminate", length=200)
    busy_label = ttk.Label(progress_frame, text="Ready", style="Muted.TLabel")
    busy_label.pack(side="left")

    bg_update_result: dict[str, object] = {"check": None}
    update_status_lbl = tk.Label(
        progress_frame,
        text="Updates: ready",
        bg=BRAND_BG,
        fg=BRAND_MUTED,
        font=("Segoe UI", 8),
        cursor="hand2",
    )
    update_status_lbl.pack(side="right")
    update_status_lbl.bind(
        "<Button-1>",
        lambda _e: show_update_dialog(
            root,
            manager,
            current_version=VERSION,
            initial_check=bg_update_result.get("check") if isinstance(bg_update_result.get("check"), reka_updater.UpdateCheckResult) else None,
        ),
    )

    def _run_startup_update_check() -> None:
        if not bool(launcher_settings.get("auto_check_updates", True)):
            return
        update_status_lbl.configure(text="Checking for updates…", fg=BRAND_MUTED)

        def _worker() -> None:
            try:
                ch = str(launcher_settings.get("update_channel", "stable"))
                res = reka_updater.discover_github_release(
                    VERSION,
                    channel=ch,
                    cache_path=manager.data_dir / "github-release-cache.json",
                    timeout=8.0,
                )
                def _apply() -> None:
                    if not root.winfo_exists():
                        return
                    bg_update_result["check"] = res
                    postponed_ver = str(launcher_settings.get("postponed_version") or "")
                    postpone_until = float(launcher_settings.get("postpone_until") or 0.0)
                    if res.update_available and not (postponed_ver == res.latest_version and time.time() < postpone_until):
                        update_status_lbl.configure(
                            text=f"Update available: v{res.latest_version} ↗",
                            fg=BRAND_LAVENDER,
                            font=("Segoe UI", 8, "bold"),
                        )
                    else:
                        update_status_lbl.configure(text=f"v{VERSION} · Up to date", fg=BRAND_STATUS_OK)
                root.after(0, _apply)
            except Exception:
                # Never block or alarm the user if offline at startup
                root.after(0, lambda: update_status_lbl.configure(text="Updates: offline", fg=BRAND_MUTED) if root.winfo_exists() else None)

        threading.Thread(target=_worker, daemon=True).start()

    root.after(1800, _run_startup_update_check)

    def parse_current_ports_safe() -> tuple[int, int]:
        try:
            ap = int(ports_entry["api"].get().strip())
        except ValueError:
            ap = DEFAULT_API_PORT
        try:
            wp = int(ports_entry["web"].get().strip())
        except ValueError:
            wp = DEFAULT_WEB_PORT
        return ap, wp

    def selected_ports() -> tuple[int, int]:
        try:
            ap = int(ports_entry["api"].get().strip())
            wp = int(ports_entry["web"].get().strip())
        except ValueError:
            raise RuntimeError("Ports must be valid integers between 1024 and 65535.")
        if not (1024 <= ap <= 65535 and 1024 <= wp <= 65535):
            raise RuntimeError("Ports must be between 1024 and 65535.")
        if ap == wp:
            raise RuntimeError("API port and Web port must be different.")
        return ap, wp

    def sync_button_states() -> None:
        if busy["flag"]:
            for b in btn_map.values():
                b.configure(state="disabled")
            return
        api_info = last_status.get("api", {})
        web_info = last_status.get("web", {})
        any_tracked = bool(api_info.get("tracked") or web_info.get("tracked"))
        both_healthy = bool(api_info.get("healthy") and web_info.get("healthy"))

        btn_map["start"].configure(state="disabled" if both_healthy else "normal")
        btn_map["stop"].configure(state="normal" if any_tracked else "disabled")
        btn_map["restart"].configure(state="normal" if any_tracked else "disabled")
        btn_map["open_web"].configure(state="normal" if web_info.get("healthy") else "disabled")
        btn_map["open_docs"].configure(state="normal" if api_info.get("healthy") else "disabled")
        btn_map["refresh"].configure(state="normal")
        if "updates" in btn_map:
            btn_map["updates"].configure(state="normal")
        if "diagnostics" in btn_map:
            btn_map["diagnostics"].configure(state="normal")

    def set_busy(value: bool, message: str = "Ready") -> None:
        busy["flag"] = value
        if value:
            busy_label.pack_forget()
            progress_bar.pack(side="left")
            busy_label.configure(text=message)
            busy_label.pack(side="left", padx=(10, 0))
            progress_bar.start(12)
        else:
            progress_bar.stop()
            progress_bar.pack_forget()
            busy_label.configure(text=message)
            busy_label.pack(side="left", padx=0)
        sync_button_states()

    def background_task(fn, status_message: str, on_success: str | None = None) -> None:
        if busy["flag"]:
            return
        set_busy(True, status_message)

        def runner() -> None:
            err = None
            result = None
            try:
                result = fn()
            except Exception as exc:
                err = exc
            ui_queue.put(("done", (result, err, on_success)))

        threading.Thread(target=runner, daemon=True).start()

    def do_start() -> None:
        try:
            ap, wp = selected_ports()
        except RuntimeError as exc:
            show_branded_dialog(root, "Invalid Port Configuration", str(exc), tone="error")
            return
        seed = seed_var.get()
        background_task(
            lambda: manager.start(api_port=ap, web_port=wp, seed_demo=seed),
            status_message=f"Starting API (:{ap}) & Web (:{wp})…",
            on_success="start",
        )

    def do_stop() -> None:
        background_task(
            lambda: manager.stop(),
            status_message="Stopping tracked REKA services…",
            on_success="stop",
        )

    def do_restart() -> None:
        try:
            ap, wp = selected_ports()
        except RuntimeError as exc:
            show_branded_dialog(root, "Invalid Port Configuration", str(exc), tone="error")
            return
        seed = seed_var.get()

        def task():
            manager.stop()
            return manager.start(api_port=ap, web_port=wp, seed_demo=seed)

        background_task(
            task,
            status_message=f"Restarting API (:{ap}) & Web (:{wp})…",
            on_success="start",
        )

    for key, text, cmd, is_accent in (
        ("start", "Start", do_start, True),
        ("stop", "Stop", do_stop, False),
        ("restart", "Restart", do_restart, False),
        (
            "open_web",
            "Open Web App",
            lambda: _open_card_url("web"),
            False,
        ),
        (
            "open_docs",
            "Open API Docs",
            lambda: _open_card_url("api"),
            False,
        ),
        ("refresh", "Refresh", lambda: refresh_status_async(force=True), False),
        ("updates", "Check for Updates", lambda: show_update_dialog(root, manager, current_version=VERSION), False),
        ("diagnostics", "Diagnostics", lambda: show_diagnostics_dialog(root, manager, last_status), False),
    ):
        b = ttk.Button(buttons, text=text, command=cmd, style="Accent.TButton" if is_accent else "TButton")
        b.pack(side="left", padx=(0, 8))
        btn_map[key] = b

    # ── Footer (packed side="bottom" FIRST so it is NEVER clipped on resize) ─
    bottom = ttk.Frame(root)
    bottom.pack(side="bottom", fill="x", padx=20, pady=(6, 10))
    ttk.Button(
        bottom,
        text="Open Logs Folder",
        command=lambda: (
            manager.logs_dir.mkdir(parents=True, exist_ok=True),
            os.startfile(str(manager.logs_dir))
            if IS_WINDOWS and hasattr(os, "startfile")
            else webbrowser.open(manager.logs_dir.as_uri()),
        ),
    ).pack(side="left")
    ttk.Label(bottom, text=f"Data & logs: {manager.data_dir}", style="Muted.TLabel").pack(side="left", padx=12)
    ttk.Label(bottom, text=APP_TAGLINE, style="Muted.TLabel").pack(side="right")

    # ── Log Console with Filter Tabs, Collapse, Copy & Scrollbars ────────────
    logs_frame = ttk.Frame(root, style="Card.TFrame")
    logs_frame.pack(fill="both", expand=True, padx=20, pady=(4, 4))

    logs_header = tk.Frame(logs_frame, bg=BRAND_SURFACE)
    logs_header.pack(fill="x", padx=10, pady=(7, 4))
    ttk.Label(logs_header, text="Service Logs", style="CardHead.TLabel").pack(side="left")

    filter_buttons: dict[str, ttk.Button] = {}
    logs_collapsed = {"value": False}

    def set_log_filter(mode: str) -> None:
        log_filter["mode"] = mode
        for m, b in filter_buttons.items():
            b.configure(style="FilterActive.TButton" if m == mode else "Filter.TButton")
        last_log_snapshot["text"] = ""
        update_logs(force=True)

    filter_row = tk.Frame(logs_header, bg=BRAND_SURFACE)
    filter_row.pack(side="left", padx=(14, 0))
    for mode, label in (("all", "All"), ("api", "API"), ("web", "Web")):
        fb = ttk.Button(
            filter_row,
            text=label,
            style="FilterActive.TButton" if mode == "all" else "Filter.TButton",
            command=lambda m=mode: set_log_filter(m),
        )
        fb.pack(side="left", padx=(0, 4))
        filter_buttons[mode] = fb

    collapse_btn = ttk.Button(logs_header, text="Collapse", style="Filter.TButton")
    collapse_btn.pack(side="right", padx=(6, 0))

    copy_btn = ttk.Button(logs_header, text="Copy Logs", style="Filter.TButton")
    copy_btn.pack(side="right")

    terminal_font_size = {"value": clamp_terminal_font_size(launcher_settings.get("terminal_font_size", DEFAULT_TERMINAL_FONT_SIZE))}
    avail_families = set(tkfont.families(root))
    mono_family = "Cascadia Mono" if "Cascadia Mono" in avail_families else "Consolas"
    terminal_font = tkfont.Font(root=root, family=mono_family, size=terminal_font_size["value"])

    font_size_lbl = tk.Label(
        logs_header,
        text=f"{terminal_font_size['value']}pt (Ctrl+Wheel)",
        bg=BRAND_SURFACE,
        fg=BRAND_MUTED,
        font=("Consolas", 8),
    )
    font_size_lbl.pack(side="right", padx=(0, 10))

    tk.Checkbutton(
        logs_header,
        text="Auto-scroll",
        variable=autoscroll_var,
        bg=BRAND_SURFACE,
        fg=BRAND_MUTED,
        selectcolor=BRAND_DEEP_PURPLE,
        activebackground=BRAND_SURFACE,
        activeforeground=BRAND_OFFWHITE,
        highlightthickness=0,
        bd=0,
        font=("Segoe UI", 8),
        cursor="hand2",
    ).pack(side="right", padx=(0, 10))

    log_container = tk.Frame(logs_frame, bg=BRAND_SURFACE)
    log_container.pack(fill="both", expand=True, padx=10, pady=(0, 8))
    log_container.rowconfigure(0, weight=1)
    log_container.columnconfigure(0, weight=1)

    log_box = tk.Text(
        log_container,
        height=8,
        bg=BRAND_CHARCOAL,
        fg=BRAND_OFFWHITE,
        insertbackground=BRAND_OFFWHITE,
        selectbackground=BRAND_SELECTED,
        highlightthickness=1,
        highlightbackground=BRAND_BORDER,
        font=terminal_font,
        relief="flat",
        wrap="char",
        spacing1=1,
        spacing3=2,
        padx=8,
        pady=6,
        state="disabled",
    )
    log_box.tag_configure("section", foreground=BRAND_LAVENDER)
    log_box.tag_configure("error", foreground=BRAND_STATUS_ERR)
    log_box.tag_configure("warning", foreground=BRAND_STATUS_WARN)

    # Vertical scrollbar ONLY — horizontal scrolling is strictly disabled (wrap="char")
    v_scroll = ttk.Scrollbar(log_container, orient="vertical", command=log_box.yview)
    log_box.configure(yscrollcommand=v_scroll.set)

    log_box.grid(row=0, column=0, sticky="nsew")
    v_scroll.grid(row=0, column=1, sticky="ns")

    def set_terminal_font_size(new_size: int) -> None:
        clamped = clamp_terminal_font_size(new_size)
        if clamped == terminal_font_size["value"]:
            return
        terminal_font_size["value"] = clamped
        terminal_font.configure(size=clamped)
        font_size_lbl.configure(text=f"{clamped}pt (Ctrl+Wheel)")
        launcher_settings["terminal_font_size"] = clamped
        save_launcher_settings(manager.data_dir, launcher_settings)

    def _on_ctrl_wheel(event) -> str:
        delta = getattr(event, "delta", 0)
        if delta > 0 or getattr(event, "num", None) == 4:
            set_terminal_font_size(terminal_font_size["value"] + 1)
        elif delta < 0 or getattr(event, "num", None) == 5:
            set_terminal_font_size(terminal_font_size["value"] - 1)
        return "break"

    def _on_ctrl_zero(_event) -> str:
        set_terminal_font_size(DEFAULT_TERMINAL_FONT_SIZE)
        return "break"

    log_box.bind("<Control-MouseWheel>", _on_ctrl_wheel)
    log_box.bind("<Control-Button-4>", _on_ctrl_wheel)
    log_box.bind("<Control-Button-5>", _on_ctrl_wheel)
    log_box.bind("<Control-Key-0>", _on_ctrl_zero)
    log_box.bind("<Control-KP_0>", _on_ctrl_zero)

    def toggle_logs_panel() -> None:
        logs_collapsed["value"] = not logs_collapsed["value"]
        if logs_collapsed["value"]:
            log_container.pack_forget()
            logs_frame.pack_configure(fill="x", expand=False)
            collapse_btn.configure(text="Expand")
        else:
            logs_frame.pack_configure(fill="both", expand=True)
            log_container.pack(fill="both", expand=True, padx=10, pady=(0, 8))
            collapse_btn.configure(text="Collapse")

    collapse_btn.configure(command=toggle_logs_panel)

    def copy_logs() -> None:
        content = log_box.get("1.0", "end-1c")
        root.clipboard_clear()
        root.clipboard_append(content)
        copy_btn.configure(text="Copied!")
        root.after(1400, lambda: copy_btn.configure(text="Copy Logs"))

    copy_btn.configure(command=copy_logs)

    # ── Status & Log Updaters (Non-Blocking) ─────────────────────────────────
    def apply_status(st: dict) -> None:
        last_status.clear()
        last_status.update(st)
        for key in ("api", "web"):
            info = st[key]
            lbl = status_labels[key]
            url_lbl = url_labels[key]
            if info["healthy"] and info["tracked"]:
                suffix = " · auto-port" if info.get("auto_selected") else ""
                text = f"● Running & healthy (PID {info['pid']}{suffix})"
                color = BRAND_STATUS_OK
            elif info["tracked"] and info["port_in_use"]:
                text = f"● Starting… (PID {info['pid']})"
                color = BRAND_LAVENDER
            elif info["tracked"]:
                text = f"● Tracked (PID {info['pid']}) — not responding"
                color = BRAND_STATUS_WARN
            elif info["port_in_use"]:
                text = f"● Port {info['port']} busy (external — will auto-select)"
                color = BRAND_STATUS_WARN
            else:
                text = "● Stopped"
                color = BRAND_MUTED
            lbl.configure(text=text, fg=color)

            url_text = f"http://127.0.0.1:{info['port']}" + ("/docs" if key == "api" else "/")
            if info["healthy"] and info["tracked"]:
                url_lbl.configure(
                    text=f"{url_text}  ↗",
                    fg=BRAND_LAVENDER,
                    cursor="hand2",
                )
            else:
                url_lbl.configure(text=url_text, fg=BRAND_MUTED, cursor="")
        sync_button_states()

    def refresh_status_async(force: bool = False) -> None:
        if polling["active"] and not force:
            return
        polling["active"] = True
        ap, wp = parse_current_ports_safe()

        def worker() -> None:
            try:
                st = manager.status(api_port=ap, web_port=wp)
                ui_queue.put(("status", st))
            except Exception:
                pass
            finally:
                polling["active"] = False

        threading.Thread(target=worker, daemon=True).start()

    def update_logs(force: bool = False) -> None:
        keys = ("api", "web") if log_filter["mode"] == "all" else (log_filter["mode"],)
        chunks: list[str] = []
        any_file = False
        for key in keys:
            p = manager.logs_dir / f"{key}.log"
            if p.is_file():
                any_file = True
                chunks.append(f"=== {key.upper()} ({p}) ===")
                try:
                    with open(p, "rb") as fh:
                        size = p.stat().st_size
                        fh.seek(max(0, size - 24576))
                        raw = fh.read().decode("utf-8", errors="replace")
                    lines = raw.splitlines()[-60:]
                    chunks.append(("\n".join(lines) if lines else "(log file is empty)") + "\n")
                except OSError as exc:
                    chunks.append(f"(could not read log: {exc})\n")
        if not any_file:
            rendered = (
                "No service logs yet.\n\n"
                "Click Start above to launch REKA and view live API & Web service output here.\n"
                f"Logs directory: {manager.logs_dir}\n"
            )
        else:
            rendered = "\n".join(chunks)
        if not force and rendered == last_log_snapshot["text"]:
            return
        last_log_snapshot["text"] = rendered

        # Preserve scroll position when user scrolled up or disabled auto-scroll
        y_first, y_last = log_box.yview()
        at_bottom = y_last >= 0.98
        log_box.configure(state="normal")
        log_box.delete("1.0", "end")
        for line in rendered.splitlines(keepends=True):
            upper = line.upper()
            if line.startswith("==="):
                log_box.insert("end", line, "section")
            elif "ERROR" in upper or "CRITICAL" in upper or "TRACEBACK" in upper:
                log_box.insert("end", line, "error")
            elif "WARNING" in upper or "WARN" in upper:
                log_box.insert("end", line, "warning")
            else:
                log_box.insert("end", line)
        log_box.configure(state="disabled")
        if autoscroll_var.get() and at_bottom:
            log_box.see("end")
        else:
            log_box.yview_moveto(y_first)

    def tick() -> None:
        try:
            while True:
                kind, payload = ui_queue.get_nowait()
                if kind == "status":
                    apply_status(payload)
                elif kind == "done":
                    result, err, action = payload
                    if err is not None:
                        set_busy(False, "Last action failed")
                        diag = classify_launcher_exception(err, log_dir=manager.logs_dir)
                        retry_cb = do_start if action == "start" else (do_stop if action == "stop" else None)
                        show_error_dialog(root, diag, manager, on_retry=retry_cb)
                    else:
                        if action == "start" and isinstance(result, dict):
                            actual_ap = result.get("api", {}).get("port")
                            actual_wp = result.get("web", {}).get("port")
                            if actual_ap:
                                ports_entry["api"].delete(0, "end")
                                ports_entry["api"].insert(0, str(actual_ap))
                            if actual_wp:
                                ports_entry["web"].delete(0, "end")
                                ports_entry["web"].insert(0, str(actual_wp))
                            auto_any = bool(
                                result.get("api", {}).get("auto_selected")
                                or result.get("web", {}).get("auto_selected")
                            )
                            msg = (
                                f"Running on API :{actual_ap}, Web :{actual_wp} (auto-selected free port)"
                                if auto_any
                                else f"REKA services are running (API :{actual_ap}, Web :{actual_wp})"
                            )
                        elif action == "stop":
                            msg = "REKA services stopped"
                        else:
                            msg = "Ready"
                        set_busy(False, msg)
                        if action == "start" and open_browser_var.get():
                            try:
                                wp = (
                                    int(result["web"]["port"])
                                    if isinstance(result, dict) and result.get("web", {}).get("port")
                                    else int(ports_entry["web"].get().strip())
                                )
                                webbrowser.open(f"http://127.0.0.1:{wp}/")
                            except (ValueError, KeyError, TypeError):
                                pass
                    refresh_status_async(force=True)
                    update_logs(force=True)
        except queue.Empty:
            pass
        refresh_status_async()
        update_logs()
        root.after(3000, tick)

    def on_close() -> None:
        any_running = any(v.get("tracked") for v in last_status.values())
        if not any_running:
            root.destroy()
            return
        choice = show_branded_dialog(
            root,
            "REKA Services Are Running",
            "REKA API and/or Web services are currently running.\n\nChoose whether to stop them cleanly before exiting or leave them running in the background.",
            tone="warning",
            buttons=[
                ("stop", "Stop & Exit", True),
                ("keep", "Keep Running", False),
                ("cancel", "Cancel", False),
            ],
        )
        if choice == "keep":
            root.destroy()
        elif choice == "stop":
            set_busy(True, "Stopping tracked REKA services before exit…")

            def _stop_and_exit() -> None:
                try:
                    manager.stop()
                finally:
                    root.after(0, root.destroy)

            threading.Thread(target=_stop_and_exit, daemon=True).start()

    root.protocol("WM_DELETE_WINDOW", on_close)
    check_prebuilt_port_hint()
    sync_button_states()
    refresh_status_async(force=True)
    update_logs(force=True)
    root.after(400, tick)

    def reveal_main() -> None:
        try:
            root.deiconify()
            root.update_idletasks()
            apply_native_title_bar_colors(root)
            root.after(50, lambda: apply_native_title_bar_colors(root))
            root.after(200, lambda: apply_native_title_bar_colors(root))
            root.lift()
            root.focus_force()
        except tk.TclError:
            pass

    if getattr(args, "no_splash", False):
        reveal_main()
    else:
        create_brand_splash(
            root,
            on_close=reveal_main,
            min_duration_ms=getattr(args, "splash_ms", 700),
        )

    root.mainloop()
    return 0


# ---------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="REKA Windows Launcher")
    parser.add_argument(
        "--cli",
        choices=["start", "stop", "status", "restart", "doctor", "check-update", "apply-update"],
        help="Run without GUI",
    )
    parser.add_argument("--manifest", default=None, help="Update manifest URL or local JSON path")
    parser.add_argument("--patch", default=None, help="Local patch zip path for --cli apply-update")
    parser.add_argument("--data-dir", default=None, help="Directory for DB, storage, logs, and PID state")
    parser.add_argument("--api-port", type=int, default=DEFAULT_API_PORT)
    parser.add_argument("--web-port", type=int, default=DEFAULT_WEB_PORT)
    parser.add_argument(
        "--port-search-range",
        type=int,
        default=DEFAULT_PORT_SEARCH_LIMIT,
        help="Maximum ports to probe when preferred port is occupied",
    )
    parser.add_argument(
        "--no-auto-port",
        action="store_true",
        help="Fail instead of selecting the next available port when preferred port is busy",
    )
    parser.add_argument("--no-seed", action="store_true", help="Do not seed demo project")
    parser.add_argument("--timeout", type=float, default=150.0)
    parser.add_argument("--no-splash", action="store_true", help="Skip the startup splash screen")
    parser.add_argument("--splash-ms", type=int, default=700, help="Startup splash duration in milliseconds")
    args = parser.parse_args(argv)

    if not args.cli:
        return run_gui(args)

    if IS_WINDOWS and sys.stdout is None and getattr(sys, "frozen", False):
        import ctypes

        attached = False
        try:
            if ctypes.windll.kernel32.AttachConsole(-1):  # noqa: S721
                sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")
                sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace")
                attached = True
        except OSError:
            attached = False
        if not attached:
            sys.stdout = open(os.devnull, "w", encoding="utf-8")
            sys.stderr = open(os.devnull, "w", encoding="utf-8")

    manager = ServiceManager(Path(args.data_dir) if args.data_dir else None)
    try:
        if args.cli == "doctor":
            print(json.dumps(run_doctor(), indent=2))
            return 0
        if args.cli == "check-update":
            res = reka_updater.check_for_updates(VERSION, manifest_source=args.manifest)
            print(
                json.dumps(
                    {
                        "current_version": res.current_version,
                        "latest_version": res.latest_version,
                        "update_available": res.update_available,
                        "signature_status": res.signature_status,
                        "savings_percent": res.savings_percent,
                        "artifact": res.artifact.__dict__ if res.artifact else None,
                    },
                    indent=2,
                )
            )
            return 0
        if args.cli == "apply-update":
            if not args.patch:
                raise RuntimeError("--patch <path-to-patch.zip> is required for --cli apply-update")
            applied = reka_updater.apply_patch_archive(
                Path(args.patch),
                app_base_dir(),
                current_version=VERSION,
                stop_services_fn=lambda: manager.stop(),
            )
            print(
                json.dumps(
                    {
                        "from_version": applied.from_version,
                        "to_version": applied.to_version,
                        "files_updated": applied.files_updated,
                        "files_deleted": applied.files_deleted,
                        "backup_dir": str(applied.backup_dir),
                    },
                    indent=2,
                )
            )
            return 0
        if args.cli == "status":
            st = manager.status(api_port=args.api_port, web_port=args.web_port)
            print(json.dumps(st, indent=2))
            return 0 if all(v["healthy"] for v in st.values()) else 1
        if args.cli == "stop":
            print(json.dumps(manager.stop(), indent=2))
            return 0
        if args.cli == "restart":
            print(json.dumps(manager.stop(), indent=2))
            time.sleep(1)
        # start or restart
        st = manager.start(
            api_port=args.api_port,
            web_port=args.web_port,
            seed_demo=not args.no_seed,
            timeout=args.timeout,
            auto_port=not args.no_auto_port,
            max_port_attempts=args.port_search_range,
        )
        print(json.dumps(st, indent=2))
        print(f"Web: http://127.0.0.1:{st['web']['port']}/")
        print(f"API docs: http://127.0.0.1:{st['api']['port']}/docs")
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

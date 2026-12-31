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

APP_NAME = "REKA"
APP_SUBTITLE = "BIM Project Intelligence"
APP_TAGLINE = "BIM Project Intelligence Platform"
VERSION = "0.2.0-alpha.1"
DEFAULT_API_PORT = 8000
DEFAULT_WEB_PORT = 3000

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
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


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


def ensure_web_junctions(web_root: Path) -> None:
    """Materialize pnpm-style links as Windows directory junctions on the target machine.

    Next standalone traces node_modules as symlinks without directory flags on Windows
    (listdir fails) and absolute paths inside junctions cannot be pre-baked into a zip.
    Creating junctions locally at startup requires no admin rights and resolves realpath
    peer dependencies inside web/node_modules/.pnpm correctly.
    """
    manifest_path = web_root / "node_modules-links.json"
    if not manifest_path.is_file():
        return
    try:
        entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Invalid web link manifest {manifest_path}: {exc}")

    root_abs = web_root.resolve()
    for entry in entries:
        link_path = (root_abs / entry["link"]).resolve()
        target_path = (root_abs / entry["target"]).resolve()
        if root_abs not in link_path.parents or root_abs not in target_path.parents:
            raise RuntimeError(f"Unsafe web link path in manifest: {entry}")
        if not target_path.is_dir():
            raise RuntimeError(f"Missing web link target directory: {target_path}")

        if link_path.is_dir() and os.path.isdir(str(link_path)):
            continue
        if os.path.lexists(str(link_path)):
            try:
                link_path.unlink()
            except OSError:
                try:
                    link_path.rmdir()
                except OSError as exc:
                    raise RuntimeError(f"Cannot replace broken link {link_path}: {exc}")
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
        pid = int(record.get("pid") or 0)
        if not pid or not pid_alive(pid):
            return False
        cmdline = process_command_line(pid).lower()
        markers = record.get("markers", [])
        if not markers:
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
    ) -> dict:
        if api_port == web_port:
            raise RuntimeError("API port and Web port must be different.")

        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        state = self._read_state()

        # Clean stale entries for our tracked services (never touch untracked PIDs).
        for key in ("api", "web"):
            rec = state.get(key)
            if rec and self._state_matches(key, rec):
                continue
            state.pop(key, None)

        # Check API
        if not self._state_matches("api", state.get("api", {})):
            if port_in_use("127.0.0.1", api_port):
                raise RuntimeError(
                    f"API port {api_port} is already in use by another process not started by REKA. "
                    f"REKA will not terminate unknown processes. Close that process or choose a different API port."
                )
            api_healthy_port_cors = f"http://localhost:{web_port},http://127.0.0.1:{web_port}"
            cmd, cwd, env, markers = self.resolve_backend(api_port, seed_demo, api_healthy_port_cors)
            drop = ("REKA_REDIS_URL",) if not os.environ.get("REKA_REDIS_URL") else ()
            pid = self._spawn("api", cmd, cwd, env, markers, drop_env=drop)
            state["api"] = {"pid": pid, "port": api_port, "markers": markers, "started_at": time.time()}
            self._write_state(state)

        # Wait for API health before starting web (web needs API available).
        deadline = time.time() + min(timeout, 90)
        while time.time() < deadline:
            rec = state["api"]
            if not pid_alive(rec["pid"]):
                raise RuntimeError(
                    f"API process exited before becoming healthy. See {self.logs_dir / 'api.log'}"
                )
            if api_healthy(api_port):
                break
            time.sleep(1.0)
        else:
            raise RuntimeError(
                f"API did not become healthy on port {api_port} within timeout. See {self.logs_dir / 'api.log'}"
            )

        # Check Web
        if not self._state_matches("web", state.get("web", {})):
            if port_in_use("127.0.0.1", web_port):
                raise RuntimeError(
                    f"API started on port {api_port}, but Web port {web_port} is already in use by another "
                    f"process not started by REKA. Close it or choose a different Web port (API left running)."
                )
            cmd, cwd, env, markers = self.resolve_frontend(web_port, api_port)
            pid = self._spawn("web", cmd, cwd, env, markers)
            state["web"] = {"pid": pid, "port": web_port, "markers": markers, "started_at": time.time()}
            self._write_state(state)

        deadline = time.time() + timeout
        while time.time() < deadline:
            rec = state["web"]
            if not pid_alive(rec["pid"]):
                raise RuntimeError(
                    f"Web process exited before becoming ready. See {self.logs_dir / 'web.log'}"
                )
            if http_ok(f"http://127.0.0.1:{web_port}/", timeout=5.0):
                return self.status()
            time.sleep(1.5)

        raise RuntimeError(
            f"Web did not respond on port {web_port} within timeout. See {self.logs_dir / 'web.log'}"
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

    def status(self) -> dict:
        state = self._read_state()
        out: dict[str, dict] = {}
        for key, default_port, health_fn in (
            ("api", DEFAULT_API_PORT, api_healthy),
            ("web", DEFAULT_WEB_PORT, lambda p: http_ok(f"http://127.0.0.1:{p}/", timeout=3.0)),
        ):
            rec = state.get(key)
            tracked = bool(rec and self._state_matches(key, rec))
            pid = int(rec.get("pid") or 0) if rec else 0
            port = int(rec.get("port") or default_port) if rec else default_port
            healthy = health_fn(port) if (tracked or port_in_use("127.0.0.1", port)) else False
            out[key] = {
                "tracked": tracked,
                "pid": pid if tracked else None,
                "port": port,
                "port_in_use": port_in_use("127.0.0.1", port),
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


def create_brand_splash(root, on_close=None, min_duration_ms: int = 700):
    import tkinter as tk

    w, h = 880, 495
    splash = tk.Toplevel(root)
    splash.withdraw()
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


def run_gui(args: argparse.Namespace) -> int:
    import tkinter as tk
    from tkinter import messagebox, ttk

    manager = ServiceManager(Path(args.data_dir) if args.data_dir else None)
    ui_queue: queue.Queue = queue.Queue()

    root = tk.Tk()
    root.withdraw()
    root.title(f"REKA — {APP_SUBTITLE} Launcher")
    root.geometry("940x780")
    root.minsize(880, 730)
    root.configure(bg=BRAND_BG)
    apply_window_brand_icon(root)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("TFrame", background=BRAND_BG)
    style.configure("Card.TFrame", background=BRAND_SURFACE, bordercolor=BRAND_BORDER, borderwidth=1, relief="solid")
    style.configure("TLabel", background=BRAND_BG, foreground=BRAND_OFFWHITE, font=("Segoe UI", 10))
    style.configure("Title.TLabel", background=BRAND_BG, foreground=BRAND_OFFWHITE, font=("Segoe UI", 16, "bold"))
    style.configure("Muted.TLabel", background=BRAND_BG, foreground=BRAND_MUTED, font=("Segoe UI", 9))
    style.configure("Card.TLabel", background=BRAND_SURFACE, foreground=BRAND_MUTED, font=("Segoe UI", 10))
    style.configure("CardHead.TLabel", background=BRAND_SURFACE, foreground=BRAND_LAVENDER, font=("Segoe UI", 11, "bold"))
    style.configure(
        "TButton",
        font=("Segoe UI", 10),
        padding=(12, 7),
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
        foreground=[("disabled", BRAND_MUTED), ("active", BRAND_OFFWHITE)],
        bordercolor=[("active", BRAND_PURPLE)],
    )
    style.configure(
        "Accent.TButton",
        font=("Segoe UI", 10, "bold"),
        padding=(14, 7),
        background=BRAND_DEEP_PURPLE,
        foreground=BRAND_OFFWHITE,
        bordercolor=BRAND_DEEP_PURPLE,
        darkcolor=BRAND_DEEP_PURPLE,
        lightcolor=BRAND_DEEP_PURPLE,
        focuscolor=BRAND_LAVENDER,
    )
    style.map(
        "Accent.TButton",
        background=[("disabled", "#3B2A66"), ("pressed", BRAND_HOVER_PURPLE), ("active", BRAND_HOVER_PURPLE)],
        foreground=[("disabled", BRAND_MUTED), ("active", BRAND_OFFWHITE)],
    )
    style.configure(
        "TCheckbutton",
        background=BRAND_BG,
        foreground=BRAND_OFFWHITE,
        font=("Segoe UI", 10),
        indicatorcolor=BRAND_ELEVATED,
        indicatormargin=4,
    )
    style.map(
        "TCheckbutton",
        background=[("active", BRAND_BG)],
        foreground=[("active", BRAND_OFFWHITE)],
        indicatorcolor=[("selected", BRAND_DEEP_PURPLE), ("!selected", BRAND_ELEVATED)],
    )
    style.configure(
        "Horizontal.TProgressbar",
        troughcolor=BRAND_SURFACE,
        background=BRAND_PURPLE,
        bordercolor=BRAND_BORDER,
        lightcolor=BRAND_PURPLE,
        darkcolor=BRAND_PURPLE,
        thickness=6,
    )

    top_bar = tk.Frame(root, bg=BRAND_PURPLE, height=4)
    top_bar.pack(fill="x")
    top_bar.pack_propagate(False)

    busy = {"flag": False}
    status_labels: dict[str, tk.Label] = {}
    ports_entry: dict[str, tk.Entry] = {}
    seed_var = tk.BooleanVar(value=True)
    open_browser_var = tk.BooleanVar(value=True)
    log_text_widget: list = []

    header = tk.Frame(root, bg=BRAND_BG)
    header.pack(fill="x", padx=22, pady=(16, 6))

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
        font=("Segoe UI", 9, "bold"),
        padx=10,
        pady=4,
    ).pack(anchor="e")
    ttk.Label(header_meta, text=APP_TAGLINE, style="TLabel").pack(anchor="e", pady=(10, 2))
    ttk.Label(
        header_meta,
        text="Local single-user mode (no authentication) — do not expose ports.",
        style="Muted.TLabel",
    ).pack(anchor="e")

    cards = ttk.Frame(root)
    cards.pack(fill="x", padx=22, pady=(8, 10))

    for col, (key, title) in enumerate((("api", "API Service (FastAPI)"), ("web", "Web App (Next.js)"))):
        card = ttk.Frame(cards, style="Card.TFrame", padding=14)
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 6 if col == 0 else 0))
        cards.columnconfigure(col, weight=1)
        tk.Frame(card, bg=BRAND_PURPLE, height=2, width=28).pack(anchor="w", pady=(0, 6))
        ttk.Label(card, text=title, style="CardHead.TLabel").pack(anchor="w")
        lbl = tk.Label(
            card,
            text="Checking...",
            bg=BRAND_SURFACE,
            fg=BRAND_MUTED,
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        )
        lbl.pack(anchor="w", pady=(6, 0))
        status_labels[key] = lbl
        url_lbl = ttk.Label(card, text="", style="Card.TLabel")
        url_lbl.pack(anchor="w")
        status_labels[f"{key}_url"] = url_lbl

    cfg = ttk.Frame(root)
    cfg.pack(fill="x", padx=22, pady=(4, 6))
    ttk.Label(cfg, text="API port:").grid(row=0, column=0, sticky="w")
    entry_opts = dict(
        bg=BRAND_ELEVATED,
        fg=BRAND_OFFWHITE,
        insertbackground=BRAND_OFFWHITE,
        relief="flat",
        highlightthickness=1,
        highlightbackground=BRAND_BORDER,
        highlightcolor=BRAND_PURPLE,
    )
    api_port_entry = tk.Entry(cfg, width=8, **entry_opts)
    api_port_entry.insert(0, str(args.api_port or DEFAULT_API_PORT))
    api_port_entry.grid(row=0, column=1, sticky="w", padx=(6, 20))
    ports_entry["api"] = api_port_entry

    ttk.Label(cfg, text="Web port:").grid(row=0, column=2, sticky="w")
    web_port_entry = tk.Entry(cfg, width=8, **entry_opts)
    web_port_entry.insert(0, str(args.web_port or DEFAULT_WEB_PORT))
    web_port_entry.grid(row=0, column=3, sticky="w", padx=(6, 20))
    ports_entry["web"] = web_port_entry

    ttk.Checkbutton(cfg, text="Seed demo project", variable=seed_var).grid(row=0, column=4, padx=6)
    ttk.Checkbutton(cfg, text="Open browser when ready", variable=open_browser_var).grid(row=0, column=5, padx=6)

    buttons = ttk.Frame(root)
    buttons.pack(fill="x", padx=22, pady=(8, 4))

    action_buttons: list = []

    progress_frame = ttk.Frame(root)
    progress_frame.pack(fill="x", padx=22, pady=(2, 4))
    progress_bar = ttk.Progressbar(progress_frame, mode="indeterminate", length=220)
    progress_bar.pack(side="left")
    busy_label = ttk.Label(progress_frame, text="Ready", style="Muted.TLabel")
    busy_label.pack(side="left", padx=12)

    def set_busy(value: bool) -> None:
        busy["flag"] = value
        for b in action_buttons:
            b.configure(state="disabled" if value else "normal")
        if value:
            busy_label.configure(text="Working… starting or stopping tracked services")
            progress_bar.start(12)
        else:
            progress_bar.stop()
            busy_label.configure(text="Ready")

    def selected_ports() -> tuple[int, int]:
        try:
            ap = int(ports_entry["api"].get().strip())
            wp = int(ports_entry["web"].get().strip())
        except ValueError:
            raise RuntimeError("Ports must be integers.")
        if not (1024 <= ap <= 65535 and 1024 <= wp <= 65535):
            raise RuntimeError("Ports must be between 1024 and 65535.")
        return ap, wp

    def background_task(fn, on_success=None):
        if busy["flag"]:
            return
        set_busy(True)

        def runner():
            err = None
            result = None
            try:
                result = fn()
            except Exception as exc:
                err = exc
            ui_queue.put(("done", (result, err, on_success)))

        threading.Thread(target=runner, daemon=True).start()

    def do_start():
        ap, wp = selected_ports()
        set_busy(True)

        def runner():
            err = None
            result = None
            try:
                result = manager.start(api_port=ap, web_port=wp, seed_demo=seed_var.get())
            except Exception as exc:
                err = exc
            ui_queue.put(("done", (result, err, "start")))

        threading.Thread(target=runner, daemon=True).start()

    def do_stop():
        set_busy(True)

        def runner():
            err = None
            result = None
            try:
                result = manager.stop()
            except Exception as exc:
                err = exc
            ui_queue.put(("done", (result, err, "stop")))

        threading.Thread(target=runner, daemon=True).start()

    def do_restart():
        def task():
            manager.stop()
            ap, wp = selected_ports()
            return manager.start(api_port=ap, web_port=wp, seed_demo=seed_var.get())

        background_task(task, on_success="start")

    for text, cmd in (
        ("Start", do_start),
        ("Stop", do_stop),
        ("Restart", do_restart),
        (
            "Open Web App",
            lambda: webbrowser.open(
                f"http://127.0.0.1:{ports_entry['web'].get().strip() or DEFAULT_WEB_PORT}/"
            ),
        ),
        (
            "Open API Docs",
            lambda: webbrowser.open(
                f"http://127.0.0.1:{ports_entry['api'].get().strip() or DEFAULT_API_PORT}/docs"
            ),
        ),
        ("Refresh Status", lambda: refresh_status()),
    ):
        b = ttk.Button(buttons, text=text, command=cmd, style="Accent.TButton" if text == "Start" else "TButton")
        b.pack(side="left", padx=(0, 8))
        action_buttons.append(b)

    logs_frame = ttk.Frame(root, style="Card.TFrame")
    logs_frame.pack(fill="both", expand=True, padx=22, pady=(8, 10))
    ttk.Label(logs_frame, text="Recent logs (API / Web)", style="CardHead.TLabel").pack(anchor="w", padx=10, pady=(8, 4))
    log_box = tk.Text(
        logs_frame,
        bg=BRAND_CHARCOAL,
        fg=BRAND_OFFWHITE,
        insertbackground=BRAND_OFFWHITE,
        selectbackground=BRAND_SELECTED,
        highlightthickness=1,
        highlightbackground=BRAND_BORDER,
        font=("Consolas", 9),
        relief="flat",
        wrap="none",
        state="disabled",
    )
    log_box.pack(fill="both", expand=True, padx=10, pady=(0, 6))
    log_text_widget.append(log_box)

    bottom = ttk.Frame(root)
    bottom.pack(fill="x", padx=22, pady=(0, 12))
    ttk.Button(
        bottom,
        text="Open Logs Folder",
        command=lambda: (
            manager.logs_dir.mkdir(parents=True, exist_ok=True),
            os.startfile(str(manager.logs_dir)) if IS_WINDOWS and hasattr(os, "startfile") else webbrowser.open(manager.logs_dir.as_uri()),
        ),
    ).pack(side="left")
    ttk.Label(bottom, text=f"Data & logs: {manager.data_dir}", style="Muted.TLabel").pack(side="left", padx=14)
    ttk.Label(bottom, text=APP_TAGLINE, style="Muted.TLabel").pack(side="right")

    def refresh_status():
        st = manager.status()
        for key, label in (("api", "API"), ("web", "Web")):
            info = st[key]
            lbl = status_labels[key]
            url_lbl = status_labels[f"{key}_url"]
            if info["healthy"] and info["tracked"]:
                text = f"{label}: Running & healthy (PID {info['pid']})"
                color = BRAND_STATUS_OK
            elif info["healthy"] and not info["tracked"]:
                text = f"{label}: Port in use (unmanaged process)"
                color = BRAND_STATUS_WARN
            elif info["tracked"] and info["port_in_use"]:
                text = f"{label}: Starting... (PID {info['pid']})"
                color = BRAND_LAVENDER
            elif info["tracked"]:
                text = f"{label}: Process tracked (PID {info['pid']}) but not responding"
                color = BRAND_STATUS_WARN
            elif info["port_in_use"]:
                text = f"{label}: Port {info['port']} occupied by unknown process"
                color = BRAND_STATUS_ERR
            else:
                text = f"{label}: Stopped"
                color = BRAND_MUTED
            lbl.configure(text=text, fg=color)
            url_lbl.configure(text=f"http://127.0.0.1:{info['port']}")

    def update_logs():
        log_box.configure(state="normal")
        log_box.delete("1.0", "end")
        for key in ("api", "web"):
            p = manager.logs_dir / f"{key}.log"
            log_box.insert("end", f"=== {key.upper()} ({p}) ===\n")
            if p.is_file():
                try:
                    with open(p, "rb") as fh:
                        size = p.stat().st_size
                        fh.seek(max(0, size - 16384))
                        raw = fh.read().decode("utf-8", errors="replace")
                    lines = raw.splitlines()[-30:]
                    log_box.insert("end", "\n".join(lines) + "\n\n")
                except OSError as exc:
                    log_box.insert("end", f"(could not read log: {exc})\n\n")
        log_box.configure(state="disabled")
        log_box.see("end")

    def tick():
        try:
            while True:
                kind, payload = ui_queue.get_nowait()
                if kind == "done":
                    result, err, action = payload
                    set_busy(False)
                    if err is not None:
                        messagebox.showerror("REKA Launcher — Error", str(err))
                    elif action == "start" and open_browser_var.get():
                        try:
                            wp = int(ports_entry["web"].get().strip())
                            webbrowser.open(f"http://127.0.0.1:{wp}/")
                        except ValueError:
                            pass
                    refresh_status()
                    update_logs()
        except queue.Empty:
            pass
        refresh_status()
        update_logs()
        root.after(3000, tick)

    def on_close():
        st = manager.status()
        any_running = any(v["tracked"] for v in st.values())
        if any_running:
            leave = messagebox.askyesno(
                "REKA is running",
                "REKA services are currently running.\n\nClick Yes to leave them running in the background, or No to stop them before closing the launcher.",
            )
            if leave:
                root.destroy()
            else:
                try:
                    manager.stop()
                finally:
                    root.destroy()
        else:
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    refresh_status()
    root.after(500, tick)

    def reveal_main() -> None:
        try:
            root.deiconify()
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
    parser.add_argument("--cli", choices=["start", "stop", "status", "restart", "doctor"], help="Run without GUI")
    parser.add_argument("--data-dir", default=None, help="Directory for DB, storage, logs, and PID state")
    parser.add_argument("--api-port", type=int, default=DEFAULT_API_PORT)
    parser.add_argument("--web-port", type=int, default=DEFAULT_WEB_PORT)
    parser.add_argument("--no-seed", action="store_true", help="Do not seed demo project")
    parser.add_argument("--timeout", type=float, default=150.0)
    parser.add_argument("--no-splash", action="store_true", help="Skip the startup splash screen")
    parser.add_argument("--splash-ms", type=int, default=700, help="Startup splash duration in milliseconds")
    args = parser.parse_args(argv)

    if not args.cli:
        return run_gui(args)

    if IS_WINDOWS and sys.stdout is None and getattr(sys, "frozen", False):
        import ctypes

        ctypes.windll.kernel32.AttachConsole(-1)  # noqa: S721
        sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")
        sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace")

    manager = ServiceManager(Path(args.data_dir) if args.data_dir else None)
    try:
        if args.cli == "doctor":
            print(json.dumps(run_doctor(), indent=2))
            return 0
        if args.cli == "status":
            print(json.dumps(manager.status(), indent=2))
            st = manager.status()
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
        )
        print(json.dumps(st, indent=2))
        print(f"Web: http://127.0.0.1:{args.web_port}/")
        print(f"API docs: http://127.0.0.1:{args.api_port}/docs")
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

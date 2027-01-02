"""Automated tests for intelligent port selection, strict process ownership, and PID-reuse safety."""

from __future__ import annotations

import http.server
import json
import os
import socket
import sys
import threading
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "launcher") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "launcher"))

import reka_launcher as rl


def _bind_ephemeral_tcp() -> tuple[socket.socket, int]:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    s.listen(5)
    return s, s.getsockname()[1]


def _start_external_health_http_server() -> tuple[http.server.ThreadingHTTPServer, int]:
    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps({"status": "ok", "service": "unrelated-external-app"}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):  # noqa: A002
            return

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def test_default_port_available_selects_preferred():
    s, free_port = _bind_ephemeral_tcp()
    s.close()
    assert rl.find_available_port(free_port, max_attempts=5) == free_port


def test_occupied_port_selects_next_available_and_bounded_range_error():
    s1, p1 = _bind_ephemeral_tcp()
    try:
        chosen = rl.find_available_port(p1, max_attempts=10)
        assert chosen > p1
        assert not rl.port_in_use("127.0.0.1", chosen)
        # Bounded range of 1 on an occupied port must fail clearly
        with pytest.raises(RuntimeError, match="No available port found"):
            rl.find_available_port(p1, max_attempts=1)
    finally:
        s1.close()


def test_external_app_returning_200_on_health_is_never_treated_as_managed(tmp_path: Path):
    srv, ext_port = _start_external_health_http_server()
    try:
        mgr = rl.ServiceManager(data_dir=tmp_path)
        st = mgr.status(api_port=ext_port, web_port=ext_port + 50)
        # Even though GET /health returns 200 {"status": "ok"}, ownership MUST be "external"
        assert st["api"]["ownership"] == "external"
        assert st["api"]["tracked"] is False
        assert st["api"]["healthy"] is False
        assert st["api"]["port_in_use"] is True

        # stop() must NEVER touch the external server
        with patch.object(rl, "terminate_tree") as mock_kill:
            res = mgr.stop()
            mock_kill.assert_not_called()
            assert "not running" in res["api"]

        # External server is still alive and serving 200 OK
        assert rl.api_healthy(ext_port) is True
    finally:
        srv.shutdown()
        srv.server_close()


def test_stale_state_and_pid_reuse_never_terminates_unrelated_process(tmp_path: Path):
    mgr = rl.ServiceManager(data_dir=tmp_path)
    my_pid = os.getpid()
    my_ident = rl.get_process_identity(my_pid)
    assert my_ident is not None

    # Simulate PID reuse: live PID matches current python process,
    # BUT creation_time differs from the live OS creation_time!
    mgr._write_state(
        {
            "api": {
                "pid": my_pid,
                "creation_time": int(my_ident["creation_time"]) - 999999,
                "executable": "reka-api.exe",
                "port": 18000,
                "markers": ["reka-api"],
            },
            "web": {
                "pid": 99999999,  # dead stale PID
                "creation_time": 12345,
                "executable": "node.exe",
                "port": 13000,
                "markers": ["node", "server.js"],
            },
        }
    )

    assert mgr._state_matches("api", mgr._read_state()["api"]) is False
    assert mgr._state_matches("web", mgr._read_state()["web"]) is False

    with patch.object(rl, "terminate_tree") as mock_kill:
        stop_res = mgr.stop()
        mock_kill.assert_not_called()
        assert "PID reused" in stop_res["api"] or "skipped" in stop_res["api"]
        assert "already exited" in stop_res["web"] or "skipped" in stop_res["web"]


def test_auto_port_selection_when_api_web_or_both_occupied_and_reuses_managed(tmp_path: Path):
    # Bind two real sockets to simulate external apps occupying preferred API & Web ports
    ext_api_sock, ext_api_port = _bind_ephemeral_tcp()
    ext_web_sock, ext_web_port = _bind_ephemeral_tcp()
    try:
        mgr = rl.ServiceManager(data_dir=tmp_path)
        spawned: list[tuple[str, int, dict]] = []
        fake_pids = {"api": 41001, "web": 41002}
        live_fake_ident = {
            41001: {"pid": 41001, "creation_time": 10001, "executable": "reka-api.exe"},
            41002: {"pid": 41002, "creation_time": 10002, "executable": "node.exe"},
        }
        live_fake_cmd = {
            41001: "reka-api.exe",
            41002: "node.exe server.js",
        }

        def fake_spawn(key, cmd, cwd, extra_env, markers, drop_env=()):
            port = int(extra_env.get("REKA_API_PORT") or extra_env.get("PORT"))
            spawned.append((key, port, dict(extra_env)))
            return fake_pids[key]

        with (
            patch.object(mgr, "resolve_backend", side_effect=lambda p, seed, cors: (["reka-api.exe"], tmp_path, {"REKA_API_PORT": str(p)}, ["reka-api"])),
            patch.object(mgr, "resolve_frontend", side_effect=lambda wp, ap: (["node.exe", "server.js"], tmp_path, {"PORT": str(wp), "REKA_API_URL": f"http://127.0.0.1:{ap}"}, ["node", "server.js"])),
            patch.object(mgr, "_spawn", side_effect=fake_spawn),
            patch.object(rl, "pid_alive", side_effect=lambda pid: pid in live_fake_ident),
            patch.object(rl, "get_process_identity", side_effect=lambda pid: live_fake_ident.get(pid)),
            patch.object(rl, "process_command_line", side_effect=lambda pid: live_fake_cmd.get(pid, "")),
            patch.object(rl, "api_healthy", return_value=True),
            patch.object(rl, "http_ok", return_value=True),
        ):
            st = mgr.start(api_port=ext_api_port, web_port=ext_web_port, auto_port=True, max_port_attempts=20)
            assert st["api"]["ownership"] == "managed"
            assert st["web"]["ownership"] == "managed"
            assert st["api"]["port"] != ext_api_port
            assert st["web"]["port"] != ext_web_port
            assert st["api"]["auto_selected"] is True
            assert st["web"]["auto_selected"] is True

            # Verify Next.js received runtime REKA_API_URL pointing to the actual selected API port!
            web_spawn = [item for item in spawned if item[0] == "web"][0]
            assert web_spawn[2]["REKA_API_URL"] == f"http://127.0.0.1:{st['api']['port']}"

            # Calling start() again while managed services are running must NOT spawn duplicates!
            spawned.clear()
            st2 = mgr.start(api_port=ext_api_port, web_port=ext_web_port, auto_port=True)
            assert spawned == []
            assert st2["api"]["port"] == st["api"]["port"]
            assert st2["web"]["port"] == st["web"]["port"]

        # External sockets remained completely untouched and still bound
        assert rl.port_in_use("127.0.0.1", ext_api_port) is True
        assert rl.port_in_use("127.0.0.1", ext_web_port) is True
    finally:
        ext_api_sock.close()
        ext_web_sock.close()


def test_custom_ports_work_and_pass_reka_api_url(tmp_path: Path):
    s_api, custom_api = _bind_ephemeral_tcp()
    s_web, custom_web = _bind_ephemeral_tcp()
    s_api.close()
    s_web.close()
    portable_dir = tmp_path / "portable"
    (portable_dir / "web").mkdir(parents=True)
    (portable_dir / "node").mkdir(parents=True)
    (portable_dir / "web" / "server.js").write_text("// stub\n", encoding="utf-8")
    (portable_dir / "node" / "node.exe").write_text("stub", encoding="utf-8")
    mgr = rl.ServiceManager(data_dir=tmp_path)
    mgr.base_dir = portable_dir
    _cmd, _cwd, env, _markers = mgr.resolve_frontend(web_port=custom_web, api_port=custom_api)
    assert env["REKA_API_URL"] == f"http://127.0.0.1:{custom_api}"
    assert env["PORT"] == str(custom_web)

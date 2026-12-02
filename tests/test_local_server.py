import os
import signal
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from urllib.parse import urlsplit

import pytest
import requests

from resprint.demo import REPORT_PATH, demo_services

CLI = [sys.executable, "-c", "from resprint.cli import main; raise SystemExit(main())"]


def _free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def _wait_for(url, process):
    for _ in range(150):
        if process.poll() is not None:
            pytest.fail(f"Server stopped before readiness, exit {process.returncode}")
        try:
            if requests.get(url, timeout=0.2).ok:
                return
        except requests.RequestException:
            pass
        time.sleep(0.05)
    pytest.fail("Server did not become ready")


@contextmanager
def _server(command, cwd, env):
    with subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as process:
        try:
            yield process
        finally:
            if process.poll() is None:
                process.kill()
            process.communicate(timeout=5)


def _environment(tmp_path):
    environment = os.environ.copy()
    for name in ("JIRA_API_TOKEN", "PHORGE_API_TOKEN", "RESPRINT_CONFIG"):
        environment.pop(name, None)
    environment["HOME"] = str(tmp_path)
    environment["XDG_CONFIG_HOME"] = str(tmp_path)
    environment["LOCALAPPDATA"] = str(tmp_path)
    return environment


@pytest.mark.integration
def test_configured_local_runtime_serves_reports_concurrently(tmp_path):
    profile = tmp_path / "demo-profile.toml"
    working = tmp_path / "working"
    working.mkdir()
    with demo_services() as fixture:
        profile.write_text(
            f'[jira]\nbase_url = "{fixture.jira_base_url}"\n'
            f'project_key = "ABC"\napi_token = "{fixture.jira_api_token}"\n'
            f'[phorge]\nenabled = true\nbase_url = "{fixture.phorge_base_url}"\n'
            f'api_token = "{fixture.phorge_api_token}"\n'
            'jira_fields = ["customfield_reviews"]\n',
            encoding="utf-8",
        )
        port = _free_port()
        base = f"http://127.0.0.1:{port}"
        with _server(
            [*CLI, "--config", str(profile), "--port", str(port)],
            working,
            _environment(tmp_path),
        ) as process:
            _wait_for(base + "/healthz", process)
            forwarded = requests.get(
                base + "/healthz",
                headers={
                    "X-Forwarded-Host": "invalid.example.test",
                    "X-Forwarded-Proto": "https",
                    "Origin": base,
                },
                timeout=3,
            )
            assert forwarded.status_code == 200
            with ThreadPoolExecutor(max_workers=2) as pool:
                reports = [
                    pool.submit(requests.get, base + REPORT_PATH, timeout=15)
                    for _ in range(2)
                ]
                for future in reports:
                    response = future.result()
                    assert response.status_code == 200
                    assert response.headers["Cache-Control"] == "no-store"
                    assert "ABC-" in response.text
                    assert "À clôturer" in response.text
                    assert fixture.jira_api_token not in response.text
                assert (working / "settings.toml").exists() is False
            assert requests.get(base + "/assets/min/common.min.css", timeout=3).ok

            if sys.platform != "win32":
                process.send_signal(signal.SIGTERM)
                stdout, stderr = process.communicate(timeout=8)
                assert process.returncode == 143
                assert stdout == ""
                assert base in stderr
                assert "Traceback" not in stderr
                assert fixture.jira_api_token not in stderr


@pytest.mark.integration
def test_bound_port_and_missing_configuration_are_reported(tmp_path):
    env = _environment(tmp_path)
    missing = subprocess.run(
        CLI,
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        timeout=8,
    )
    assert missing.returncode == 1
    assert "Configuration not found" in missing.stderr
    assert "settings.toml" in missing.stderr
    assert "resprint --demo" in missing.stderr
    assert "Traceback" not in missing.stderr
    assert missing.stdout == ""

    profile = tmp_path / "explicit-profile.toml"
    profile.write_text('[jira]\nbase_url = "http://127.0.0.1:9"\napi_token = "fake"\n')
    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]
        conflict = subprocess.run(
            [*CLI, "--config", str(profile), "--port", str(port)],
            cwd=tmp_path,
            env=env,
            text=True,
            capture_output=True,
            timeout=8,
        )
    assert conflict.returncode == 1
    assert f"Port {port} is already in use" in conflict.stderr
    assert "Traceback" not in conflict.stderr


@pytest.mark.parametrize(
    "arguments",
    [
        ["--host", "0.0.0.0"],
        ["--port", "0"],
        ["--demo", "--config", "some.toml"],
        ["--serve", "--format", "json"],
        ["--sprint-id", "456", "--port", "5000"],
    ],
)
def test_local_runtime_rejects_ambiguous_or_unsafe_arguments(arguments, tmp_path):
    result = subprocess.run(
        [*CLI, *arguments],
        cwd=tmp_path,
        env=_environment(tmp_path),
        text=True,
        capture_output=True,
        timeout=8,
    )
    assert result.returncode == 2
    assert "error:" in result.stderr
    assert result.stdout == ""


@pytest.mark.integration
@pytest.mark.skipif(sys.platform == "win32", reason="Uses POSIX signals.")
def test_sigint_stops_a_stalled_report_worker_within_the_grace_period(tmp_path):
    # Simulate the report engine waiting on an executor during shutdown.
    code = """
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from resprint.config import Settings
from resprint.frontend import local_server
from resprint.frontend.app import create_app

def stalled(_settings, *, local_hosts):
    app = create_app(_settings, local_hosts=local_hosts)

    @app.get("/delayed")
    def delayed():
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(time.sleep, 30)
            open("started", "w").close()
            future.result()
        return "finished"

    return app

local_server.create_app = stalled
raise SystemExit(local_server.run_local_server(
    Settings.from_sources("profile.toml"), "127.0.0.1", int(sys.argv[1])
))
"""
    (tmp_path / "profile.toml").write_text(
        '[jira]\nbase_url = "http://127.0.0.1:9"\napi_token = "fake"\n'
    )
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    with _server(
        [sys.executable, "-c", code, str(port)], tmp_path, _environment(tmp_path)
    ) as process:
        _wait_for(base + "/healthz", process)
        with socket.create_connection(
            (urlsplit(base).hostname, port), timeout=3
        ) as sock:
            sock.sendall(
                f"GET /delayed HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n\r\n".encode()
            )
            deadline = time.monotonic() + 3
            while not (tmp_path / "started").exists() and time.monotonic() < deadline:
                time.sleep(0.025)
            assert (tmp_path / "started").exists()
            process.send_signal(signal.SIGINT)
            _, stderr = process.communicate(timeout=8)
        assert process.returncode == 130
        assert "requests still running" in stderr
        assert "Traceback" not in stderr


@pytest.mark.parametrize(
    "interrupt, pending, result",
    [(False, False, 0), (True, False, 130), (True, True, 130)],
)
def test_server_cleans_up_listener_and_restores_handlers(
    interrupt, pending, result, monkeypatch, capsys
):
    from unittest.mock import MagicMock, Mock

    from resprint.frontend import local_server

    listener = MagicMock()
    dispatcher = Mock(threads={1} if pending else set())
    connection = Mock()
    signal_handler = signal.getsignal(signal.SIGINT)

    def serve(_app, *, map, **_kwargs):
        map[1] = connection

        def run():
            if interrupt:
                signal.raise_signal(signal.SIGINT)

        return Mock(run=run, task_dispatcher=dispatcher)

    def force_exit(status):
        raise SystemExit(status)

    monkeypatch.setattr(
        local_server.socket, "create_server", Mock(return_value=listener)
    )
    monkeypatch.setattr(local_server, "create_app", Mock())
    monkeypatch.setattr(local_server, "create_server", serve)
    monkeypatch.setattr(local_server.os, "_exit", force_exit)

    if pending:
        with pytest.raises(SystemExit) as stopped:
            local_server.run_local_server(None, "::1", 5001)
        assert stopped.value.code == result
        assert "requests still running" in capsys.readouterr().err
    else:
        assert local_server.run_local_server(None, "::1", 5001) == result
        assert "http://[::1]:5001/" in capsys.readouterr().err
    assert signal.getsignal(signal.SIGINT) == signal_handler
    connection.close.assert_called_once()
    dispatcher.shutdown.assert_called_once()
    listener.__exit__.assert_called_once()


def test_listener_failure_has_safe_diagnostic(monkeypatch, capsys):
    from unittest.mock import Mock

    from resprint.frontend import local_server

    monkeypatch.setattr(
        local_server.socket,
        "create_server",
        Mock(side_effect=PermissionError("private-system-detail")),
    )
    assert local_server.run_local_server(None, "127.0.0.1", 5001) == 1
    diagnostic = capsys.readouterr().err
    assert "Cannot listen on 127.0.0.1:5001" in diagnostic
    assert "private-system-detail" not in diagnostic


@pytest.mark.parametrize("value", ["not-a-host", "203.0.113.1"])
def test_non_loopback_host_is_rejected(value):
    from resprint.frontend.local_server import loopback_address

    assert loopback_address("localhost") == "127.0.0.1"
    with pytest.raises(ValueError, match="loopback"):
        loopback_address(value)

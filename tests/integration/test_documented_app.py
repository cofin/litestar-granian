from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from tests.integration._runtime import (
    descendants,
    free_port,
    start_process,
    terminate_process_group,
    wait_for_descendants_to_exit,
    wait_for_port,
)

_ROOT = Path(__file__).parents[2]


def _start_example_app(app_path: str, *extra_args: str) -> tuple[subprocess.Popen[str], int]:
    port = free_port()
    command = [
        sys.executable,
        "-m",
        "litestar",
        "--app",
        app_path,
        "run",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--loop",
        "asyncio",
        *extra_args,
    ]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join(filter(None, [str(_ROOT), environment.get("PYTHONPATH", "")]))
    environment["PYTHONUNBUFFERED"] = "1"
    return start_process(command, cwd=_ROOT, env=environment), port


def _stop_example_app(process: subprocess.Popen[str], port: int) -> None:
    child_pids = descendants(process.pid)
    assert child_pids
    if sys.platform == "win32":
        process.send_signal(signal.CTRL_BREAK_EVENT)
    else:
        os.kill(process.pid, signal.SIGINT)
    exit_code = process.wait(timeout=20)
    wait_for_port(port, process, open_=False)
    wait_for_descendants_to_exit(child_pids, parent_pid=process.pid)
    if sys.platform == "win32" and exit_code == 1:
        pytest.xfail("Granian on Windows reports exit status 1 after CTRL_BREAK worker teardown")
    assert exit_code == 0


def test_documented_app_runs_through_the_real_supervisor() -> None:
    process, port = _start_example_app(
        "docs.examples.app:app",
        "--log-config",
        "docs/examples/logging.json",
        "--static-path-route",
        "/assets",
        "--static-path-mount",
        "docs/examples/static",
    )

    try:
        wait_for_port(port, process, open_=True)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as response:
            assert response.status == 200
            assert json.load(response) == {"hello": "world"}
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/assets/index.html", timeout=5) as response:
            assert response.status == 200
            assert response.read().decode().strip() == "hello from static"

        _stop_example_app(process, port)
    finally:
        terminate_process_group(process)


def test_documented_static_provider_app_serves_native_static_assets() -> None:
    process, port = _start_example_app("docs.examples.static_provider:app")

    try:
        wait_for_port(port, process, open_=True)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as response:
            assert response.status == 200
            assert json.load(response) == {"hello": "world"}
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/assets/", timeout=5) as response:
            assert response.status == 200
            assert response.read().decode().strip() == "hello from static"
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/assets/index.html", timeout=5) as response:
            assert response.status == 200
            assert response.read().decode().strip() == "hello from static"

        _stop_example_app(process, port)
    finally:
        terminate_process_group(process)


def test_documented_static_provider_app_falls_back_under_url_path_prefix() -> None:
    process, port = _start_example_app(
        "docs.examples.static_provider:app",
        "--url-path-prefix",
        "/sub",
    )

    try:
        wait_for_port(port, process, open_=True)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as response:
            assert response.status == 200
            assert json.load(response) == {"hello": "world"}
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/assets/index.html", timeout=5)
        assert exc_info.value.code == 404

        _stop_example_app(process, port)
    finally:
        terminate_process_group(process)

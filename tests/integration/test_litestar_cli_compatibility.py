from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path

import pytest

from litestar_granian.command import is_free_threaded_build
from tests.integration._runtime import free_port, start_process, terminate_process_group, wait_for_port


@pytest.mark.skipif(sys.platform == "win32", reason="inherited file descriptors are POSIX-only")
def test_file_descriptor_serves_requests_through_supervised_granian() -> None:
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", 0))
        listener.listen(128)
        listener.set_inheritable(True)
        port = int(listener.getsockname()[1])
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "litestar",
                "--app",
                "docs.examples.app:app",
                "run",
                "--fd",
                str(listener.fileno()),
                "--granian-no-log",
            ],
            pass_fds=(listener.fileno(),),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            cwd=Path(__file__).parents[2],
        )
        try:
            response = _request_when_ready(process, port)
            assert response.startswith(b"HTTP/1.1 200 OK")
            assert b'"hello":"world"' in response
        finally:
            process.send_signal(signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def _request_when_ready(process: subprocess.Popen[str], port: int) -> bytes:
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            output = process.stdout.read() if process.stdout is not None else ""
            message = f"server exited before readiness ({process.returncode}):\n{output}"
            raise AssertionError(message)
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2) as client:
                client.sendall(b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
                response = b""
                while chunk := client.recv(4096):
                    response += chunk
                return response
        except OSError:
            time.sleep(0.05)
    msg = f"server did not accept inherited socket on port {port}"
    raise AssertionError(msg)


def test_app_dir_serves_requests_through_supervised_granian(tmp_path: Path) -> None:
    app_dir = tmp_path / "external_app_src"
    app_dir.mkdir()
    (app_dir / "external_demo.py").write_text(
        "from litestar import Litestar, get\n"
        "from litestar_granian import GranianPlugin\n"
        "@get('/')\n"
        "async def hello() -> dict[str, str]:\n"
        "    return {'hello': 'app-dir'}\n"
        "app = Litestar(route_handlers=[hello], plugins=[GranianPlugin()])\n",
        encoding="utf-8",
    )
    port = free_port()
    process = start_process(
        [
            sys.executable,
            "-m",
            "litestar",
            "--app-dir",
            str(app_dir),
            "--app",
            "external_demo:app",
            "run",
            "--port",
            str(port),
            "--granian-no-log",
        ],
        cwd=tmp_path,
        env=os.environ.copy(),
    )
    try:
        response = _request_when_ready(process, port)
        assert response.startswith(b"HTTP/1.1 200 OK")
        assert b'"hello":"app-dir"' in response
    finally:
        terminate_process_group(process)


def test_app_scoped_dependency_lifespan_runs_under_supervised_granian(tmp_path: Path) -> None:
    import litestar.di as litestar_di

    if not hasattr(litestar_di, "Provider"):
        pytest.skip("app dependency scope requires Litestar 3+")

    marker = tmp_path / "di_scope.txt"
    app_dir = tmp_path / "di_app_src"
    app_dir.mkdir()
    (app_dir / "di_demo.py").write_text(
        "from __future__ import annotations\n"
        "import os\n"
        "from collections.abc import AsyncGenerator\n"
        "from pathlib import Path\n"
        "from typing import Annotated\n"
        "from litestar import Litestar, get\n"
        "from litestar.di import Dependency, Provider\n"
        "from litestar_granian import GranianPlugin\n"
        "marker = Path(os.environ['DI_SCOPE_MARKER'])\n"
        "async def provide_token() -> AsyncGenerator[str, None]:\n"
        "    with marker.open('a', encoding='utf-8') as stream:\n"
        "        stream.write('app-di-start\\n')\n"
        "    try:\n"
        "        yield 'scoped-ok'\n"
        "    finally:\n"
        "        with marker.open('a', encoding='utf-8') as stream:\n"
        "            stream.write('app-di-stop\\n')\n"
        "@get('/')\n"
        "async def hello(token: Annotated[str, Dependency()]) -> dict[str, str]:\n"
        "    return {'token': token}\n"
        "app = Litestar(\n"
        "    route_handlers=[hello],\n"
        "    dependencies={'token': Provider(provide_token, key='token', scope='app')},\n"
        "    plugins=[GranianPlugin()],\n"
        ")\n",
        encoding="utf-8",
    )
    port = free_port()
    env = os.environ.copy()
    env["DI_SCOPE_MARKER"] = str(marker)
    process = start_process(
        [
            sys.executable,
            "-m",
            "litestar",
            "--app-dir",
            str(app_dir),
            "--app",
            "di_demo:app",
            "run",
            "--port",
            str(port),
            "--granian-no-log",
            "--workers-kill-timeout",
            "1",
        ],
        cwd=tmp_path,
        env=env,
    )
    try:
        response = _request_when_ready(process, port)
        assert response.startswith(b"HTTP/1.1 200 OK")
        assert b'"token":"scoped-ok"' in response
        if sys.platform == "win32":
            process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            os.kill(process.pid, signal.SIGINT)
        process.wait(timeout=12)
        lines = marker.read_text(encoding="utf-8").splitlines()
        assert lines == ["app-di-start", "app-di-stop"]
    finally:
        terminate_process_group(process)


def test_backpressure_options_serve_requests_under_granian(tmp_path: Path) -> None:
    app_dir = tmp_path / "backpressure_basic_src"
    app_dir.mkdir()
    (app_dir / "backpressure_basic.py").write_text(
        "from litestar import Litestar, get\n"
        "from litestar_granian import GranianPlugin\n"
        "@get('/ok')\n"
        "async def ok() -> dict[str, str]:\n"
        "    return {'status': 'ok'}\n"
        "app = Litestar(route_handlers=[ok], plugins=[GranianPlugin()])\n",
        encoding="utf-8",
    )
    port = free_port()
    process = start_process(
        [
            sys.executable,
            "-m",
            "litestar",
            "--app-dir",
            str(app_dir),
            "--app",
            "backpressure_basic:app",
            "run",
            "--port",
            str(port),
            "--workers",
            "1",
            "--backpressure",
            "4",
            "--backpressure-timeout",
            "150",
            "--backpressure-response",
            "429",
            "--granian-no-log",
            "--workers-kill-timeout",
            "1",
        ],
        cwd=tmp_path,
        env=os.environ.copy(),
    )
    try:
        wait_for_port(port, process, open_=True)
        connection = HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.request("GET", "/ok")
            response = connection.getresponse()
            body = response.read()
        finally:
            connection.close()
        assert response.status == 200
        assert b'"status":"ok"' in body
    finally:
        terminate_process_group(process)


@pytest.mark.skipif(is_free_threaded_build(), reason="GIL contention trigger requires GIL-enabled Python")
def test_backpressure_timeout_returns_configured_overload_status(tmp_path: Path) -> None:
    app_dir = tmp_path / "backpressure_app_src"
    app_dir.mkdir()
    marker = tmp_path / "burning.txt"
    (app_dir / "backpressure_demo.py").write_text(
        "import os\n"
        "import sys\n"
        "import time\n"
        "from pathlib import Path\n"
        "from litestar import Litestar, get\n"
        "from litestar_granian import GranianPlugin\n"
        "@get('/burn')\n"
        "async def burn() -> dict[str, str]:\n"
        "    old_interval = sys.getswitchinterval()\n"
        "    sys.setswitchinterval(1.0)\n"
        "    Path(os.environ['BACKPRESSURE_MARKER']).write_text('burning', encoding='utf-8')\n"
        "    try:\n"
        "        deadline = time.monotonic() + 0.6\n"
        "        counter = 0\n"
        "        while time.monotonic() < deadline:\n"
        "            counter += 1\n"
        "        return {'count': str(counter)}\n"
        "    finally:\n"
        "        sys.setswitchinterval(old_interval)\n"
        "@get('/ok')\n"
        "async def ok() -> dict[str, str]:\n"
        "    return {'status': 'ok'}\n"
        "app = Litestar(route_handlers=[burn, ok], plugins=[GranianPlugin()])\n",
        encoding="utf-8",
    )
    port = free_port()
    env = os.environ.copy()
    env["BACKPRESSURE_MARKER"] = str(marker)
    process = start_process(
        [
            sys.executable,
            "-m",
            "litestar",
            "--app-dir",
            str(app_dir),
            "--app",
            "backpressure_demo:app",
            "run",
            "--port",
            str(port),
            "--workers",
            "1",
            "--backpressure",
            "1",
            "--backpressure-timeout",
            "100",
            "--backpressure-response",
            "429",
            "--granian-no-log",
            "--workers-kill-timeout",
            "1",
        ],
        cwd=tmp_path,
        env=env,
    )
    try:
        wait_for_port(port, process, open_=True)

        def fetch_status(path: str) -> int:
            connection = HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                connection.request("GET", path)
                response = connection.getresponse()
                response.read()
                return response.status
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=7) as executor:
            burn_future = executor.submit(fetch_status, "/burn")
            deadline = time.monotonic() + 5
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(0.01)
            assert marker.exists()
            time.sleep(0.02)
            ok_statuses = list(executor.map(fetch_status, ["/ok"] * 6))
            burn_status = burn_future.result()

        assert burn_status == 200
        assert 429 in ok_statuses
    finally:
        terminate_process_group(process)

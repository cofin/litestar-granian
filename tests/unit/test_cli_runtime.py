from __future__ import annotations

import os
import signal
import subprocess
import sys
from collections.abc import Generator
from contextlib import AbstractContextManager, ExitStack, contextmanager
from pathlib import Path
from types import SimpleNamespace, TracebackType
from typing import Any
from unittest.mock import MagicMock

import pytest
from litestar import Litestar
from litestar.cli._utils import LitestarEnv  # pyright: ignore[reportPrivateImportUsage]
from litestar.plugins import CLIPlugin

from litestar_granian import GranianPlugin, cli
from litestar_granian.command import GranianCommand


def _make_app(*cli_plugins: object) -> Any:
    return SimpleNamespace(plugins=SimpleNamespace(cli=cli_plugins))


def test_supervised_runtime_keeps_handlers_and_app_env_through_lifespan_exit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[tuple[str, str | None, int | None, str | None, str | None, str | None, bool]] = []
    installed = False

    class Forwarder:
        def __init__(self, _supervisor: object) -> None:
            pass

        def install(self) -> None:
            nonlocal installed
            installed = True

        def restore(self) -> None:
            nonlocal installed
            installed = False

    @contextmanager
    def lifespan(_app: object) -> Generator[None, None, None]:
        events.append((
            "enter",
            env.host,
            env.port,
            os.environ.get("LITESTAR_APP"),
            os.environ.get("LITESTAR_HOST"),
            os.environ.get("LITESTAR_PORT"),
            installed,
        ))
        assert {key for key in os.environ if key.startswith("LITESTAR_")} == (
            before_litestar_keys | {"LITESTAR_APP", "LITESTAR_HOST", "LITESTAR_PORT"}
        )
        try:
            yield
        finally:
            events.append((
                "exit",
                env.host,
                env.port,
                os.environ.get("LITESTAR_APP"),
                os.environ.get("LITESTAR_HOST"),
                os.environ.get("LITESTAR_PORT"),
                installed,
            ))

    supervisor = MagicMock()
    supervisor.run.return_value = 7
    monkeypatch.setattr(cli, "GranianSupervisor", MagicMock(return_value=supervisor))
    monkeypatch.setattr(cli, "SignalForwarder", Forwarder)
    monkeypatch.setenv("LITESTAR_APP", "previous:app")
    monkeypatch.setenv("LITESTAR_HOST", "10.1.2.3")
    monkeypatch.setenv("LITESTAR_PORT", "8123")
    before_litestar_keys = {key for key in os.environ if key.startswith("LITESTAR_")}
    built: Any = SimpleNamespace(argv=["granian"], cleanup=MagicMock(), environment={}, pass_fds=())
    plugin = SimpleNamespace(server_lifespan=lifespan)
    env: Any = SimpleNamespace(app=_make_app(plugin), app_path="resolved:app", host="10.1.2.3", port=8123)

    exit_code = cli._run_supervised(env, built, workers_kill_timeout=5, host="0.0.0.0", port=9000)

    assert exit_code == 7
    assert env.host == "0.0.0.0"
    assert env.port == 9000
    assert events == [
        ("enter", "0.0.0.0", 9000, "resolved:app", "0.0.0.0", "9000", False),
        ("exit", "0.0.0.0", 9000, "resolved:app", "0.0.0.0", "9000", True),
    ]
    assert os.environ["LITESTAR_APP"] == "previous:app"
    assert os.environ["LITESTAR_HOST"] == "10.1.2.3"
    assert os.environ["LITESTAR_PORT"] == "8123"
    assert installed is False
    built.cleanup.assert_called_once()


def test_supervised_runtime_syncs_env_and_enters_mixed_plugin_lifespans_in_order(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    events: list[tuple[Any, ...]] = []

    class CallableLifespanPlugin(CLIPlugin):
        def on_cli_init(self, cli: Any) -> None:
            return None

        @contextmanager
        def server_lifespan(self, app: Litestar) -> Generator[None, None, None]:
            events.append(("callable-enter", app is litestar_app, env.host, env.port))
            try:
                yield
            finally:
                events.append(("callable-exit", app is litestar_app, env.host, env.port))

    class DirectLifespanContext(AbstractContextManager[None]):
        def __enter__(self) -> None:
            events.append(("direct-enter", env.host, env.port))

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
        ) -> None:
            events.append(("direct-exit", env.host, env.port))

    class DirectLifespanPlugin(CLIPlugin):
        def __init__(self) -> None:
            self.server_lifespan: Any = DirectLifespanContext()

        def on_cli_init(self, cli: Any) -> None:
            return None

    callable_plugin = CallableLifespanPlugin()
    direct_plugin = DirectLifespanPlugin()
    litestar_app = Litestar(plugins=[GranianPlugin(), callable_plugin, direct_plugin])
    env = LitestarEnv(app_path="resolved:app", app=litestar_app, cwd=tmp_path, host="127.0.0.1", port=8000)

    def run_supervisor() -> int:
        events.append(("supervisor-run", env.host, env.port))
        return 0

    supervisor = MagicMock()
    supervisor.run.side_effect = run_supervisor
    monkeypatch.setattr(cli, "GranianSupervisor", MagicMock(return_value=supervisor))
    monkeypatch.setattr(cli, "SignalForwarder", MagicMock())
    built: Any = SimpleNamespace(argv=["granian"], cleanup=MagicMock(), environment={}, pass_fds=())

    exit_code = cli._run_supervised(env, built, workers_kill_timeout=5, host="0.0.0.0", port=9000)

    assert exit_code == 0
    assert env.host == "0.0.0.0"
    assert env.port == 9000
    assert events == [
        ("callable-enter", True, "0.0.0.0", 9000),
        ("direct-enter", "0.0.0.0", 9000),
        ("supervisor-run", "0.0.0.0", 9000),
        ("direct-exit", "0.0.0.0", 9000),
        ("callable-exit", True, "0.0.0.0", 9000),
    ]


def test_enter_server_lifespans_skips_missing_hook_and_unwinds_on_entry_error() -> None:
    events: list[str] = []

    @contextmanager
    def first_lifespan(_app: object) -> Generator[None, None, None]:
        events.append("first-enter")
        try:
            yield
        finally:
            events.append("first-exit")

    class FailingLifespanContext(AbstractContextManager[None]):
        def __enter__(self) -> None:
            events.append("failing-enter")
            msg = "boom"
            raise RuntimeError(msg)

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
        ) -> None:
            return None

    app = _make_app(
        SimpleNamespace(),
        SimpleNamespace(server_lifespan=first_lifespan),
        SimpleNamespace(server_lifespan=lambda _app: FailingLifespanContext()),
    )

    with pytest.raises(RuntimeError, match="boom"), ExitStack() as stack:
        cli._enter_server_lifespans(stack, app)

    assert events == ["first-enter", "failing-enter", "first-exit"]


@pytest.mark.skipif(not hasattr(signal, "SIGHUP"), reason="POSIX only")
@pytest.mark.skipif(sys.platform == "win32", reason="exercises the POSIX supervisor path")
def test_termination_signal_during_lifespan_teardown_after_child_exit(monkeypatch: pytest.MonkeyPatch) -> None:
    teardown: list[str] = []
    process = MagicMock(pid=4242)
    process.wait.return_value = 0
    process.poll.return_value = 0

    @contextmanager
    def lifespan(_app: object) -> Generator[None, None, None]:
        try:
            yield
        finally:
            handler = signal.getsignal(signal.SIGINT)
            assert callable(handler)
            handler(signal.SIGINT, None)
            teardown.append("finished")

    monkeypatch.setattr(subprocess, "Popen", MagicMock(return_value=process))
    monkeypatch.setattr(os, "killpg", MagicMock(side_effect=ProcessLookupError))
    monkeypatch.setattr(signal, "setitimer", MagicMock())
    built: Any = SimpleNamespace(argv=["granian"], cleanup=MagicMock(), environment={}, pass_fds=())
    plugin = SimpleNamespace(server_lifespan=lifespan)
    env: Any = SimpleNamespace(app=_make_app(plugin), app_path="resolved:app", host=None, port=None)

    assert cli._run_supervised(env, built, workers_kill_timeout=5, host="127.0.0.1", port=9000) == 0
    assert teardown == ["finished"]


def test_supervised_runtime_restores_state_after_child_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    @contextmanager
    def lifespan(_app: object) -> Generator[None, None, None]:
        yield

    supervisor = MagicMock()
    supervisor.run.side_effect = RuntimeError("child failed")
    forwarder = MagicMock()
    monkeypatch.setattr(cli, "GranianSupervisor", MagicMock(return_value=supervisor))
    monkeypatch.setattr(cli, "SignalForwarder", MagicMock(return_value=forwarder))
    monkeypatch.delenv("LITESTAR_APP", raising=False)
    monkeypatch.delenv("LITESTAR_HOST", raising=False)
    monkeypatch.delenv("LITESTAR_PORT", raising=False)
    built: Any = SimpleNamespace(argv=["granian"], cleanup=MagicMock(), environment={}, pass_fds=())
    plugin = SimpleNamespace(server_lifespan=lifespan)
    env: Any = SimpleNamespace(app=_make_app(plugin), app_path="resolved:app", host=None, port=None)

    with pytest.raises(RuntimeError, match="child failed"):
        cli._run_supervised(env, built, workers_kill_timeout=5, host="127.0.0.1", port=9000)

    assert "LITESTAR_APP" not in os.environ
    assert "LITESTAR_HOST" not in os.environ
    assert "LITESTAR_PORT" not in os.environ
    forwarder.restore.assert_called_once()
    built.cleanup.assert_called_once()


def test_supervised_runtime_removes_generated_log_config(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    @contextmanager
    def lifespan(_app: object) -> Generator[None, None, None]:
        yield

    config_path = tmp_path / "generated-log-config.json"
    config_path.write_text('{"version": 1}')
    supervisor = MagicMock()
    supervisor.run.return_value = 0
    monkeypatch.setattr(cli, "GranianSupervisor", MagicMock(return_value=supervisor))
    monkeypatch.setattr(cli, "SignalForwarder", MagicMock())
    built = GranianCommand(["granian"], (config_path,))
    plugin = SimpleNamespace(server_lifespan=lifespan)
    env: Any = SimpleNamespace(app=_make_app(plugin), app_path="resolved:app", host=None, port=None)

    assert cli._run_supervised(env, built, workers_kill_timeout=5, host="127.0.0.1", port=9000) == 0
    assert not config_path.exists()


def test_supervised_runtime_removes_generated_config_if_supervisor_setup_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "generated-log-config.json"
    config_path.write_text('{"version": 1}')
    monkeypatch.setattr(cli, "GranianSupervisor", MagicMock(side_effect=RuntimeError("supervisor setup failed")))
    built = GranianCommand(["granian"], (config_path,))
    env: Any = SimpleNamespace(app=_make_app(), app_path="resolved:app", host=None, port=None)

    with pytest.raises(RuntimeError, match="supervisor setup failed"):
        cli._run_supervised(env, built, workers_kill_timeout=5, host="127.0.0.1", port=9000)

    assert not config_path.exists()


def test_supervised_runtime_removes_generated_config_if_lifespan_entry_fails(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "generated-log-config.json"
    config_path.write_text('{"version": 1}')
    lifespan = MagicMock()
    lifespan.__enter__.side_effect = RuntimeError("lifespan failed")
    built = GranianCommand(["granian"], (config_path,))
    plugin = SimpleNamespace(server_lifespan=lambda _app: lifespan)
    env: Any = SimpleNamespace(app=_make_app(plugin), app_path="resolved:app", host=None, port=None)

    with pytest.raises(RuntimeError, match="lifespan failed"):
        cli._run_supervised(env, built, workers_kill_timeout=5, host="127.0.0.1", port=9000)

    assert not config_path.exists()

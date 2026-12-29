from __future__ import annotations

import json
import os
import re
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock

import pytest

from litestar_granian import cli

if TYPE_CHECKING:
    from click.testing import CliRunner
    from litestar.cli._utils import LitestarGroup  # pyright: ignore[reportPrivateImportUsage]

    from tests.conftest import CreateAppFileFixture


_ANSI_ESCAPES = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_PANEL_CHARACTERS = re.compile(r"[│╭╮╰╯─]")


def _plain_output(output: str) -> str:
    text = _PANEL_CHARACTERS.sub(" ", _ANSI_ESCAPES.sub("", output))
    return " ".join(text.split())


def test_root_cli_invokes_the_supervised_runtime(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)
    monkeypatch.delenv("LITESTAR_PORT", raising=False)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", "--port", "9876", "--workers", "999"],
    )

    assert result.exit_code == 0, result.output
    built = run_supervised.call_args.args[1]
    assert "--port=9876" in built.argv
    assert "--workers=999" in built.argv


def test_litestar_environment_wins_over_granian_environment(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run"],
        env={"LITESTAR_HOST": "127.0.0.2", "GRANIAN_HOST": "127.0.0.3"},
    )

    assert result.exit_code == 0, result.output
    assert "--host=127.0.0.2" in run_supervised.call_args.args[1].argv


def test_granian_environment_supplies_shared_option_when_litestar_is_unset(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)
    monkeypatch.delenv("LITESTAR_PORT", raising=False)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run"],
        env={"GRANIAN_PORT": "9877"},
    )

    assert result.exit_code == 0, result.output
    assert "--port=9877" in run_supervised.call_args.args[1].argv


def test_metrics_warn_when_litestar_prometheus_is_not_configured(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", "--metrics"],
    )

    assert result.exit_code == 0, result.output
    normalized_output = _plain_output(result.output)
    assert "--metrics enables Granian server and worker metrics only" in normalized_output
    assert "application-level request metrics are not being exported" in normalized_output
    assert "--metrics" in run_supervised.call_args.args[1].argv


def test_metrics_warning_is_suppressed_for_litestar_prometheus(
    runner: CliRunner,
    root_command: LitestarGroup,
    create_app_file: CreateAppFileFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prometheus_app = create_app_file(
        "prometheus_app.py",
        content=(
            "from litestar import Litestar\n"
            "from litestar_granian import GranianPlugin\n"
            "PrometheusPlugin = type('PrometheusPlugin', (), {'__module__': 'litestar.plugins.prometheus.plugin'})\n"
            "app = Litestar(plugins=[GranianPlugin(), PrometheusPlugin()])\n"
        ),
    )
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        ["--app", f"{prometheus_app.stem}:app", "run", "--metrics"],
    )

    assert result.exit_code == 0, result.output
    assert "--metrics enables Granian server and worker metrics only" not in _plain_output(result.output)


@pytest.mark.parametrize(
    ("component_name", "component_module", "direct_middleware"),
    [
        ("PrometheusMiddleware", "litestar.plugins.prometheus.middleware", False),
        ("PrometheusMiddleware", "litestar.plugins.prometheus.middleware", True),
        ("PrometheusPlugin", "litestar.plugins.prometheus.plugin", False),
    ],
)
def test_litestar_prometheus_detection(
    component_name: str,
    component_module: str,
    direct_middleware: bool,
) -> None:
    component_type = type(component_name, (), {"__module__": component_module})
    component = component_type()
    if component_name == "PrometheusMiddleware":
        entry: Any = component if direct_middleware else SimpleNamespace(middleware=component_type)
        app: Any = SimpleNamespace(middleware=[entry], plugins=[])
    else:
        app = SimpleNamespace(middleware=[], plugins=[component])

    assert cli._has_litestar_prometheus_instrumentation(app)


def test_ssl_client_verification_requires_ca(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
) -> None:
    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", "--ssl-client-verify"],
    )

    assert result.exit_code == 2
    assert "--ssl-client-verify requires --ssl-ca" in _plain_output(result.output)


def test_certificate_authority_must_exist(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    tmp_path: Path,
) -> None:
    missing = tmp_path / "ca.pem"

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", "--ssl-client-verify", "--ssl-ca", str(missing)],
    )

    assert result.exit_code == 2
    assert "does not exist" in _plain_output(result.output)


def test_empty_reload_patterns_do_not_trigger_compatibility_runner(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", "-I", "", "-E", ""],
    )

    assert result.exit_code == 0, result.output
    built = run_supervised.call_args.args[1]
    assert built.argv[:4] == [built.argv[0], "-m", "granian", f"{app_file.stem}:app"]
    assert built.environment == {}


@pytest.mark.parametrize(
    ("args", "option_name"),
    [
        (["--reload"], "--reload"),
        (["--reload-paths", "."], "--reload"),
        (["--reload-include", "*.html"], "--reload"),
        (["--reload-exclude", "*.tmp"], "--reload"),
        (["--workers-max-rss", "256"], "--workers-max-rss"),
    ],
)
def test_free_threaded_usage_errors_precede_command_and_supervisor_startup(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    option_name: str,
) -> None:
    build_command = MagicMock()
    run_supervised = MagicMock(return_value=0)
    server_lifespan = MagicMock()
    monkeypatch.setattr(cli, "is_free_threaded_build", lambda: True, raising=False)
    monkeypatch.setattr(cli, "build_granian_command", build_command)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)
    monkeypatch.setattr(cli, "_server_lifespan", server_lifespan)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", *args],
    )

    assert result.exit_code == 2
    assert f"{option_name} is not supported on free-threaded Python" in _plain_output(result.output)
    build_command.assert_not_called()
    run_supervised.assert_not_called()
    server_lifespan.assert_not_called()


def test_ordinary_build_forwards_reload_and_worker_rss(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "is_free_threaded_build", lambda: False, raising=False)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        [
            "--app",
            f"{app_file.stem}:app",
            "run",
            "--reload-include",
            "*.html",
            "--workers-max-rss",
            "256",
        ],
    )

    assert result.exit_code == 0, result.output
    argv = run_supervised.call_args.args[1].argv
    assert "--reload" in argv
    assert "--workers-max-rss=256" in argv


def test_free_threaded_build_omits_workers_kill_timeout_from_granian_argv(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "is_free_threaded_build", lambda: True, raising=False)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        [
            "--app",
            f"{app_file.stem}:app",
            "run",
            "--workers-kill-timeout",
            "2",
        ],
    )

    assert result.exit_code == 0, result.output
    argv = run_supervised.call_args.args[1].argv
    assert not any(arg.startswith("--workers-kill-timeout") for arg in argv)
    assert run_supervised.call_args.kwargs["workers_kill_timeout"] == 2


@pytest.mark.parametrize(("args", "env"), [(["--pdb"], {}), ([], {"LITESTAR_PDB": "true"})])
@pytest.mark.filterwarnings("ignore:Python Debugger on exception enabled")
def test_pdb_matches_litestar_run_behavior(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    env: dict[str, str],
) -> None:
    observed: dict[str, object] = {}

    def run_supervised(litestar_env: Any, *_args: object, **_kwargs: object) -> int:
        observed["pdb_env"] = os.getenv("LITESTAR_PDB")
        observed["pdb_on_exception"] = litestar_env.app.pdb_on_exception
        return 0

    monkeypatch.setattr(cli, "_run_supervised", run_supervised)
    monkeypatch.setenv("LITESTAR_PDB", "0")
    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", *args],
        env=env,
    )

    assert result.exit_code == 0, result.output
    assert observed == {"pdb_env": "1", "pdb_on_exception": True}
    assert os.getenv("LITESTAR_PDB") == "0"


@pytest.mark.parametrize(("args", "env"), [(["--debug"], {}), ([], {"LITESTAR_DEBUG": "true"})])
def test_debug_matches_litestar_run_and_restores_parent_environment(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    env: dict[str, str],
) -> None:
    observed: dict[str, object] = {}

    def run_supervised(litestar_env: Any, *_args: object, **_kwargs: object) -> int:
        observed["debug_env"] = os.getenv("LITESTAR_DEBUG")
        observed["debug"] = litestar_env.app.debug
        return 0

    monkeypatch.setattr(cli, "_run_supervised", run_supervised)
    monkeypatch.delenv("LITESTAR_DEBUG", raising=False)
    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", *args],
        env=env,
    )

    assert result.exit_code == 0, result.output
    assert observed == {"debug_env": "1", "debug": True}
    assert "LITESTAR_DEBUG" not in os.environ


def test_readonly_debug_property_is_not_mutated_and_warns_when_precreated(
    runner: CliRunner,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class ReadOnlyApp:
        def __init__(self) -> None:
            self._debug = False
            self.pdb_on_exception = False
            self.middleware: list[object] = []
            self.plugins: list[object] = []

        @property
        def debug(self) -> bool:
            return self._debug

    app = ReadOnlyApp()
    env = SimpleNamespace(app=app, app_path="app:app", is_app_factory=False, cwd=None)
    observed: dict[str, str | None] = {}

    def run_supervised(*_args: object, **_kwargs: object) -> int:
        observed["force_debug"] = os.getenv("LITESTAR_FORCE_DEBUG")
        observed["force_pdb"] = os.getenv("LITESTAR_FORCE_PDB")
        return 0

    monkeypatch.setattr(cli, "_run_supervised", run_supervised)
    monkeypatch.setattr(cli, "build_granian_command", lambda *_a, **_kw: SimpleNamespace(argv=[], cleanup=lambda: None))
    result = runner.invoke(cli.run_command, ["--debug", "--pdb"], obj=env)

    assert result.exit_code == 0, result.output
    assert app.debug is False
    assert app.pdb_on_exception is False
    assert observed == {"force_debug": "1", "force_pdb": "1"}
    normalized = _plain_output(result.output)
    assert "'--debug' has no effect" in normalized
    assert "'--pdb' has no effect" in normalized
    assert "LITESTAR_FORCE_DEBUG" not in os.environ
    assert "LITESTAR_FORCE_PDB" not in os.environ


def test_nonzero_supervisor_exit_code_propagates_to_cli(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli, "_run_supervised", MagicMock(return_value=42))

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run"],
    )

    assert result.exit_code == 42


def test_litestar_app_dir_is_forwarded_as_granian_working_dir(
    runner: CliRunner,
    root_command: LitestarGroup,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_dir = tmp_path / "external_src"
    app_dir.mkdir()
    (app_dir / "nested_app.py").write_text(
        "from litestar import Litestar\n"
        "from litestar_granian import GranianPlugin\n"
        "app = Litestar(plugins=[GranianPlugin()])\n"
    )
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        ["--app-dir", str(app_dir), "--app", "nested_app:app", "run"],
    )

    assert result.exit_code == 0, result.output
    assert f"--working-dir={app_dir.resolve()}" in run_supervised.call_args.args[1].argv


def test_reload_dir_alias_is_forwarded(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    watched = tmp_path / "watched"
    watched.mkdir()
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "is_free_threaded_build", lambda: False, raising=False)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", "-R", str(watched)],
    )

    assert result.exit_code == 0, result.output
    argv = run_supervised.call_args.args[1].argv
    assert f"--reload-paths={watched.resolve()}" in argv
    assert "--reload" in argv


def test_litestar_reload_filters_are_forwarded_and_enable_reload(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "is_free_threaded_build", lambda: False, raising=False)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        [
            "--app",
            f"{app_file.stem}:app",
            "run",
            "-I",
            "*.html",
            "-E",
            "*.tmp",
        ],
    )

    assert result.exit_code == 0, result.output
    built = run_supervised.call_args.args[1]
    assert "--reload" in built.argv
    assert json.loads(built.environment["LITESTAR_GRANIAN_RELOAD_INCLUDES"]) == ["*.html"]
    assert json.loads(built.environment["LITESTAR_GRANIAN_RELOAD_EXCLUDES"]) == ["*.tmp"]


@pytest.mark.parametrize(
    "option_name",
    [
        "--in-subprocess",
        "--no-subprocess",
        "--use-litestar-logger",
        "--no-litestar-logger",
        "--blocking-threads",
        "--blocking-threads-idle-timeout",
        "--task-impl",
    ],
)
def test_removed_options_are_rejected(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    option_name: str,
) -> None:
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", option_name],
    )

    assert result.exit_code == 2
    output = _plain_output(result.output)
    assert "No such option" in output
    assert option_name in output
    run_supervised.assert_not_called()


@pytest.mark.parametrize("alias", ["-U", "--unix-domain-socket", "--uds"])
def test_litestar_and_granian_uds_aliases_are_forwarded(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    alias: str,
) -> None:
    socket_path = tmp_path / "app.sock"
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", alias, str(socket_path)],
    )

    assert result.exit_code == 0, result.output
    assert f"--uds={socket_path.resolve()}" in run_supervised.call_args.args[1].argv


@pytest.mark.parametrize(
    "args",
    [
        ["--workers", "0"],
        ["--runtime-threads", "0"],
        ["--backlog", "127"],
        ["--workers-max-rss", "0"],
        ["--workers-lifetime", "59"],
        ["--metrics-port", "0"],
        ["--reload-tick", "49"],
        ["--http", "HTTP2"],
    ],
)
def test_native_range_and_choice_validation(runner: CliRunner, args: list[str]) -> None:
    result = runner.invoke(cli.run_command, args)

    assert result.exit_code == 2


def test_self_signed_certificate_paths_are_forwarded(
    runner: CliRunner,
    root_command: LitestarGroup,
    create_app_file: CreateAppFileFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_file = create_app_file("ssl_app.py")
    cert = tmp_path / "cert.pem"
    key = tmp_path / "key.pem"
    monkeypatch.setattr(cli, "create_ssl_files", MagicMock(return_value=(str(cert), str(key))))
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        [
            "--app",
            f"{app_file.stem}:app",
            "run",
            "--create-self-signed-cert",
            "--ssl-certificate",
            str(cert),
            "--ssl-keyfile",
            str(key),
        ],
    )

    assert result.exit_code == 0, result.output
    argv = run_supervised.call_args.args[1].argv
    assert f"--ssl-certificate={cert.resolve()}" in argv
    assert f"--ssl-keyfile={key.resolve()}" in argv


def test_self_signed_certificate_without_paths_matches_litestar_run(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", "--create-self-signed-cert"],
    )

    assert result.exit_code != 0
    assert "No value provided for --ssl-certfile" in _plain_output(result.output)
    run_supervised.assert_not_called()
    assert not (app_file.parent / "None").exists()


def test_ssl_certificate_without_keyfile_is_rejected(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    certificate = tmp_path / "cert.pem"
    certificate.write_text("certificate")
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", "--ssl-certfile", str(certificate)],
        terminal_width=200,
    )

    assert result.exit_code == 2
    assert "No value provided for --ssl-keyfile" in _plain_output(result.output)
    run_supervised.assert_not_called()


def test_ssl_certificate_must_exist_without_self_signed_generation(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    certificate = tmp_path / "missing-cert.pem"
    keyfile = tmp_path / "missing-key.pem"
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        [
            "--app",
            f"{app_file.stem}:app",
            "run",
            "--ssl-certfile",
            str(certificate),
            "--ssl-keyfile",
            str(keyfile),
        ],
        terminal_width=200,
    )

    assert result.exit_code == 2
    normalized_output = _plain_output(result.output)
    assert "File provided for --ssl-certfile was not found" in normalized_output
    assert str(certificate.resolve()) in normalized_output.replace(" ", "")
    run_supervised.assert_not_called()


def test_litestar_ssl_client_verify_environment_wins_over_granian(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority = tmp_path / "ca.pem"
    authority.write_text("authority")
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", "--ssl-ca", str(authority)],
        env={"LITESTAR_SSL_CLIENT_VERIFY": "true", "GRANIAN_SSL_CLIENT_VERIFY": "false"},
    )

    assert result.exit_code == 0, result.output
    argv = run_supervised.call_args.args[1].argv
    assert "--ssl-client-verify" in argv
    assert "--no-ssl-client-verify" not in argv


def test_build_options_match_the_declared_command_parameters(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    certificate = tmp_path / "cert.pem"
    keyfile = tmp_path / "key.pem"
    observed: dict[str, Any] = {}

    def build_granian_command(
        env: Any,
        options: dict[str, Any],
        *,
        free_threaded: bool | None = None,
    ) -> Any:
        observed.update(options)
        assert free_threaded is False
        return SimpleNamespace(argv=[], environment={}, pass_fds=(), cleanup=lambda: None)

    monkeypatch.setattr(cli, "create_ssl_files", MagicMock(return_value=(str(certificate), str(keyfile))))
    monkeypatch.setattr(cli, "build_granian_command", build_granian_command)
    monkeypatch.setattr(cli, "_run_supervised", MagicMock(return_value=0))
    monkeypatch.setattr(cli, "is_free_threaded_build", lambda: False)

    result = runner.invoke(
        root_command,
        [
            "--app",
            f"{app_file.stem}:app",
            "run",
            "--create-self-signed-cert",
            "--reload-include",
            "*.html",
        ],
    )

    assert result.exit_code == 0, result.output
    expected_keys = {parameter.name for parameter in cli.run_command.params}
    assert set(observed) == expected_keys
    assert observed["reload"] is True
    assert observed["ssl_certificate"] == certificate
    assert observed["ssl_keyfile"] == keyfile


@pytest.mark.parametrize(
    ("args", "env", "is_printed"),
    [
        ([], {"LITESTAR_QUIET_CONSOLE": "1"}, False),
        ([], {"LITESTAR_QUIET_CONSOLE": ""}, True),
        ([], {"LITESTAR_QUIET_CONSOLE": "0"}, True),
        (["-q"], {}, False),
        (["--quiet-console"], {}, False),
    ],
)
def test_quiet_console_controls_the_workers_stopped_notice(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    env: dict[str, str],
    is_printed: bool,
) -> None:
    monkeypatch.setattr(cli, "_run_supervised", MagicMock(return_value=0))

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", *args],
        env=env,
    )

    assert result.exit_code == 0, result.output
    assert ("Granian workers stopped" in _plain_output(result.output)) is is_printed


def test_ssl_certfile_compatibility_alias_is_forwarded(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cert = tmp_path / "cert.pem"
    key = tmp_path / "key.pem"
    cert.write_text("cert")
    key.write_text("key")
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        [
            "--app",
            f"{app_file.stem}:app",
            "run",
            "--ssl-certfile",
            str(cert),
            "--ssl-keyfile",
            str(key),
        ],
    )

    assert result.exit_code == 0, result.output
    argv = run_supervised.call_args.args[1].argv
    assert f"--ssl-certificate={cert.resolve()}" in argv


@pytest.mark.parametrize(
    ("flag", "fmt_flag"),
    [
        ("--access-log", "--access-log-fmt"),
        ("--granian-access-log", "--granian-access-log-fmt"),
    ],
)
def test_access_log_aliases_are_forwarded(
    runner: CliRunner,
    root_command: LitestarGroup,
    app_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    flag: str,
    fmt_flag: str,
) -> None:
    run_supervised = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_run_supervised", run_supervised)

    result = runner.invoke(
        root_command,
        ["--app", f"{app_file.stem}:app", "run", flag, fmt_flag, "[%(time)s] %(message)s"],
    )

    assert result.exit_code == 0, result.output
    argv = run_supervised.call_args.args[1].argv
    assert "--access-log" in argv
    assert "--access-log-fmt=[%(time)s] %(message)s" in argv

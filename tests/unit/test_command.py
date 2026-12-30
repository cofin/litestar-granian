from __future__ import annotations

import json
import logging
import multiprocessing
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import granian.cli as granian_cli
import pytest
from click import Parameter, UsageError
from granian.constants import HTTPModes, Loops, PyRuntimes, SSLCipherSuites, SSLProtocols
from granian.log import LogLevels

from litestar_granian import command
from litestar_granian.cli import _validate_cli_options, run_command
from litestar_granian.command import build_granian_command
from litestar_granian.logging import build_logging_config
from litestar_granian.plugin import GranianPlugin


@pytest.fixture(autouse=True)
def _isolate_litestar_logger(monkeypatch: pytest.MonkeyPatch) -> None:
    logger = logging.getLoggerClass()("litestar")
    logger.propagate = False
    monkeypatch.setattr(command, "build_logging_config", lambda config: build_logging_config(config, logger=logger))


def _env(
    plugin: GranianPlugin | None = None,
    logging_config: object | None = None,
    *,
    is_app_factory: bool = False,
    cwd: Path | None = None,
    extra_plugins: tuple[object, ...] = (),
) -> Any:
    plugin = plugin or GranianPlugin()
    return SimpleNamespace(
        app_path="app:app",
        is_app_factory=is_app_factory,
        cwd=cwd,
        app=SimpleNamespace(logging_config=logging_config, plugins=[plugin, *extra_plugins]),
    )


def _options(**overrides: Any) -> dict[str, Any]:
    options: dict[str, Any] = {
        "host": "127.0.0.1",
        "port": 8000,
        "http": HTTPModes.auto,
        "wc": 1,
        "ws_enabled": True,
        "log_enabled": True,
        "log_level": LogLevels.info,
        "log_access_enabled": False,
        "http1_buffer_size": 417792,
        "http1_header_read_timeout": 30000,
        "http1_keep_alive": True,
        "http1_pipeline_flush": False,
        "http2_adaptive_window": False,
        "http2_initial_connection_window_size": 1048576,
        "http2_initial_stream_window_size": 1048576,
        "http2_keep_alive_interval": None,
        "http2_keep_alive_timeout": 20,
        "http2_max_concurrent_streams": 200,
        "http2_max_frame_size": 16384,
        "http2_max_headers_size": 16777216,
        "http2_max_send_buffer_size": 409600,
        "static_path_route": (),
        "static_path_mount": (),
        "static_path_dir_to_file": None,
        "static_path_expires": 86400,
        "log_config": None,
    }
    options.update(overrides)
    return options


def _argv(**overrides: Any) -> list[str]:
    built = build_granian_command(_env(), _options(**overrides))
    try:
        return built.argv
    finally:
        built.cleanup()


def test_command_uses_current_interpreter_and_native_module() -> None:
    assert _argv()[:5] == [sys.executable, "-m", "granian", "app:app", "--interface=asgi"]


@pytest.mark.parametrize("loop", list(Loops))
def test_event_loop_values_are_forwarded_verbatim(loop: Loops) -> None:
    assert f"--loop={loop.value}" in _argv(loop=loop)


@pytest.mark.parametrize(
    ("http", "has_http1", "has_http2", "ws_enabled", "ws_flag"),
    [
        (HTTPModes.auto, True, True, True, "--ws"),
        (HTTPModes.http1, True, False, True, "--ws"),
        (HTTPModes.http2, False, True, True, "--ws"),
        (HTTPModes.http2, False, True, False, "--no-ws"),
    ],
)
def test_http_mode_forwards_only_compatible_settings(
    http: HTTPModes,
    has_http1: bool,
    has_http2: bool,
    ws_enabled: bool,
    ws_flag: str,
) -> None:
    argv = _argv(http=http, ws_enabled=ws_enabled)

    assert any(arg.startswith("--http1-buffer-size=") for arg in argv) is has_http1
    assert any(arg.startswith("--http2-max-frame-size=") for arg in argv) is has_http2
    assert ws_flag in argv


def test_boolean_arguments_use_explicit_native_spellings() -> None:
    argv = _argv(
        log_enabled=False,
        http1_keep_alive=False,
        http1_pipeline_flush=True,
        log_access_enabled=True,
    )

    assert "--no-log" in argv
    assert "--no-http1-keep-alive" in argv
    assert "--http1-pipeline-flush" in argv
    assert "--access-log" in argv
    assert "--no-log-enabled" not in argv
    assert "--log-access-enabled" not in argv


def test_worker_lifecycle_and_runtime_options_are_forwarded(tmp_path: Path) -> None:
    pid_file = tmp_path / "granian.pid"
    argv = _argv(
        pid_file=pid_file,
        respawn_failed_workers=True,
        respawn_interval=7.5,
        runtime_threads=3,
        runtime_blocking_threads=2,
        py_runtime=PyRuntimes.asyncio,
        py_runtime_threads=2,
        backpressure_timeout=2500,
        backpressure_response="429",
        workers_lifetime=3600,
        workers_kill_timeout=5,
        workers_max_rss=512,
        rss_sample_interval=10,
        rss_samples=3,
    )

    assert f"--pid-file={pid_file.resolve()}" in argv
    assert "--respawn-failed-workers" in argv
    assert "--respawn-interval=7.5" in argv
    assert "--runtime-threads=3" in argv
    assert "--runtime-blocking-threads=2" in argv
    assert "--py-runtime=asyncio" in argv
    assert "--py-runtime-threads=2" in argv
    assert "--backpressure-timeout=2500" in argv
    assert "--backpressure-response=429" in argv
    assert "--workers-lifetime=3600" in argv
    assert ("--workers-kill-timeout=5" in argv) is (not command.is_free_threaded_build())
    assert "--workers-max-rss=512" in argv
    assert "--rss-sample-interval=10" in argv
    assert "--rss-samples=3" in argv
    assert not any(arg.startswith("--task-impl") for arg in argv)


@pytest.mark.parametrize(("free_threaded", "expected"), [(False, True), (True, False)])
def test_workers_kill_timeout_is_omitted_on_free_threaded_builds(
    free_threaded: bool,
    expected: bool,
) -> None:
    built = build_granian_command(_env(), _options(workers_kill_timeout=5), free_threaded=free_threaded)
    try:
        assert ("--workers-kill-timeout=5" in built.argv) is expected
    finally:
        built.cleanup()


def test_runtime_backpressure_and_ssl_cipher_options_parse_through_granian_cli(tmp_path: Path) -> None:
    certificate = tmp_path / "cert.pem"
    keyfile = tmp_path / "key.pem"
    certificate.write_text("certificate")
    keyfile.write_text("key")
    ciphers = (
        SSLCipherSuites.tls13_aes_256_gcm_sha384,
        SSLCipherSuites.tls12_ecdhe_ecdsa_with_aes_256_gcm_sha384,
    )
    built = build_granian_command(
        _env(),
        _options(
            py_runtime="asyncio",
            py_runtime_threads=2,
            backpressure_timeout=1500,
            backpressure_response="429",
            ssl_certificate=certificate,
            ssl_keyfile=keyfile,
            ssl_protocol_min=SSLProtocols.tls12,
            ssl_ciphers=ciphers,
        ),
    )
    try:
        assert "--py-runtime=asyncio" in built.argv
        assert "--py-runtime-threads=2" in built.argv
        assert "--backpressure-timeout=1500" in built.argv
        assert "--backpressure-response=429" in built.argv
        assert "--ssl-ciphers=TLS13_AES_256_GCM_SHA384" in built.argv
        assert "--ssl-ciphers=TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384" in built.argv
        ctx = granian_cli.cli.make_context("granian", built.argv[3:])
        assert ctx.params["py_runtime"] is PyRuntimes.asyncio
        assert ctx.params["py_runtime_threads"] == 2
        assert ctx.params["backpressure_timeout"] == 1500
        assert ctx.params["backpressure_response"] == "429"
        assert ctx.params["ssl_ciphers"] == ciphers
    finally:
        built.cleanup()


@pytest.mark.parametrize("runtime", ["asyncio", "trio", "tonio", "tonio-colored"])
def test_py_runtime_accepts_asgi_choices(runtime: str) -> None:
    parameter = next(param for param in run_command.params if param.name == "py_runtime")

    assert parameter.type.convert(runtime, parameter, None) == runtime


@pytest.mark.parametrize("runtime", ["gevent", "threading", "tonio-gen"])
def test_py_runtime_rejects_non_asgi_choices(runtime: str) -> None:
    parameter = next(param for param in run_command.params if param.name == "py_runtime")

    with pytest.raises(UsageError):
        parameter.type.convert(runtime, parameter, None)


def test_working_directory_env_files_metrics_and_uds_are_forwarded(tmp_path: Path) -> None:
    working_dir = tmp_path / "work"
    working_dir.mkdir()
    env_file = tmp_path / ".env"
    env_file.write_text("VALUE=1")
    uds = tmp_path / "granian.sock"

    argv = _argv(
        working_dir=working_dir,
        env_files=(env_file,),
        uds=uds,
        uds_permissions=0o660,
        metrics_enabled=True,
        metrics_scrape_interval=30,
        metrics_address="0.0.0.0",
        metrics_port=9191,
    )

    assert f"--working-dir={working_dir.resolve()}" in argv
    assert f"--env-files={env_file.resolve()}" in argv
    assert f"--uds={uds.resolve()}" in argv
    assert f"--uds-permissions={0o660}" in argv
    assert "--metrics" in argv
    assert "--metrics-scrape-interval=30" in argv
    assert "--metrics-address=0.0.0.0" in argv
    assert "--metrics-port=9191" in argv


def test_explicit_multi_mount_static_configuration_is_forwarded(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()

    argv = _argv(
        static_path_route=("/one", "/two"),
        static_path_mount=(first, second),
        static_path_dir_to_file="index.html",
        static_path_expires=0,
    )

    assert "--static-path-route=/one" in argv
    assert "--static-path-route=/two" in argv
    assert f"--static-path-mount={first.resolve()}" in argv
    assert f"--static-path-mount={second.resolve()}" in argv
    assert "--static-path-dir-to-file=index.html" in argv
    assert "--static-path-expires=0" in argv


def _structural_logging_config() -> SimpleNamespace:
    return SimpleNamespace(
        formatters={"standard": {"format": "%(levelname)s %(message)s"}},
        handlers={"console": {"formatter": "standard"}},
        loggers={"litestar": {"handlers": ["console"], "propagate": False}},
        root={"handlers": []},
    )


def test_explicit_log_config_wins_completely(tmp_path: Path) -> None:
    config_path = tmp_path / "logging.json"
    config_path.write_text('{"version": 1}')

    built = build_granian_command(
        _env(GranianPlugin(), _structural_logging_config()),
        _options(log_config=config_path),
    )

    assert f"--log-config={config_path.resolve()}" in built.argv
    assert built.temporary_files == ()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX file modes")
def test_automatic_formatter_matching_generates_mode_600_config() -> None:
    built = build_granian_command(_env(GranianPlugin(), _structural_logging_config()), _options())
    try:
        (config_path,) = built.temporary_files
        payload = json.loads(config_path.read_text())
        assert payload["formatters"]["generic"]["()"] == "litestar_granian.logging.load_serialized_formatter"
        assert config_path.stat().st_mode & 0o777 == 0o600
    finally:
        built.cleanup()
    assert not config_path.exists()
    assert built.temporary_files == ()


def test_no_logging_config_keeps_granian_native_logging(monkeypatch: pytest.MonkeyPatch) -> None:
    logger = logging.getLogger("litestar")
    monkeypatch.setattr(logger, "handlers", [])
    monkeypatch.setattr(logger, "propagate", False)

    built = build_granian_command(_env(GranianPlugin(), None), _options())

    assert not any(argument.startswith("--log-config=") for argument in built.argv)
    assert built.temporary_files == ()


def _validate(**overrides: Any) -> None:
    options: dict[str, Any] = {
        "fd": None,
        "reload": False,
        "workers_max_rss": None,
        "ssl_client_verify": False,
        "ssl_ca": None,
        "ssl_certificate": None,
        "ssl_keyfile": None,
        "create_self_signed_cert": False,
        "static_path_route": (),
        "static_path_mount": (),
    }
    options.update(overrides)
    _validate_cli_options(**options)


def test_static_route_and_mount_counts_must_match(tmp_path: Path) -> None:
    with pytest.raises(UsageError, match="counts"):
        _validate(static_path_route=("/one", "/two"), static_path_mount=(tmp_path,))


@pytest.mark.parametrize(
    ("provided", "missing_option"),
    [("ssl_certificate", "--ssl-keyfile"), ("ssl_keyfile", "--ssl-certfile")],
)
def test_certificate_and_key_must_be_provided_together(
    tmp_path: Path,
    provided: str,
    missing_option: str,
) -> None:
    path = tmp_path / "provided.pem"
    path.write_text("value")

    with pytest.raises(UsageError, match=f"No value provided for {missing_option}"):
        _validate(**{provided: path})


def test_certificate_and_key_must_exist_without_self_signed_generation(tmp_path: Path) -> None:
    certificate = tmp_path / "cert.pem"
    keyfile = tmp_path / "key.pem"
    certificate.write_text("certificate")

    with pytest.raises(
        UsageError, match=f"File provided for --ssl-keyfile was not found: {re.escape(str(keyfile.resolve()))}"
    ):
        _validate(ssl_certificate=certificate, ssl_keyfile=keyfile)


def test_certificate_path_must_not_be_a_directory(tmp_path: Path) -> None:
    keyfile = tmp_path / "key.pem"
    keyfile.write_text("key")

    with pytest.raises(
        UsageError, match=f"Path provided for --ssl-certfile is a directory: {re.escape(str(tmp_path.resolve()))}"
    ):
        _validate(ssl_certificate=tmp_path, ssl_keyfile=keyfile)


def test_self_signed_generation_skips_existence_checks(tmp_path: Path) -> None:
    _validate(
        ssl_certificate=tmp_path / "cert.pem",
        ssl_keyfile=tmp_path / "key.pem",
        create_self_signed_cert=True,
    )


def test_existing_certificate_and_key_pass_validation(tmp_path: Path) -> None:
    certificate = tmp_path / "cert.pem"
    keyfile = tmp_path / "key.pem"
    certificate.write_text("certificate")
    keyfile.write_text("key")

    _validate(ssl_certificate=certificate, ssl_keyfile=keyfile)


def test_tls13_requires_at_least_one_tls13_cipher_suite(tmp_path: Path) -> None:
    certificate = tmp_path / "cert.pem"
    keyfile = tmp_path / "key.pem"
    certificate.write_text("certificate")
    keyfile.write_text("key")
    tls12_only = (SSLCipherSuites.tls12_ecdhe_ecdsa_with_aes_256_gcm_sha384,)

    with pytest.raises(UsageError, match=r"TLS 1\.3 cipher suite"):
        _validate(
            ssl_certificate=certificate,
            ssl_keyfile=keyfile,
            ssl_protocol_min=SSLProtocols.tls13,
            ssl_ciphers=tls12_only,
        )

    _validate(
        ssl_certificate=certificate,
        ssl_keyfile=keyfile,
        ssl_protocol_min=SSLProtocols.tls12,
        ssl_ciphers=tls12_only,
    )
    _validate(
        ssl_certificate=certificate,
        ssl_keyfile=keyfile,
        ssl_protocol_min=SSLProtocols.tls13,
        ssl_ciphers=(SSLCipherSuites.tls13_aes_256_gcm_sha384, *tls12_only),
    )


def test_litestar_reload_filters_use_compatibility_runner() -> None:
    built = build_granian_command(
        _env(),
        _options(reload=True, reload_include=("*.html",), reload_exclude=("*.tmp",)),
    )

    assert built.argv[:4] == [sys.executable, "-m", "litestar_granian._runner", "app:app"]
    includes = built.environment["LITESTAR_GRANIAN_RELOAD_INCLUDES"]
    excludes = built.environment["LITESTAR_GRANIAN_RELOAD_EXCLUDES"]
    assert includes is not None
    assert excludes is not None
    assert json.loads(includes) == ["*.html"]
    assert json.loads(excludes) == ["*.tmp"]


@pytest.mark.skipif(sys.platform == "win32", reason="inherited file descriptors are POSIX-only")
def test_litestar_file_descriptor_uses_compatibility_runner() -> None:
    built = build_granian_command(_env(), _options(fd=7))

    assert built.argv[:4] == [sys.executable, "-m", "litestar_granian._runner", "app:app"]
    assert built.environment["LITESTAR_GRANIAN_FILE_DESCRIPTOR"] == "7"
    assert built.pass_fds == (7,)


def test_worker_count_has_no_cpu_based_maximum() -> None:
    workers = next(parameter for parameter in run_command.params if parameter.name == "wc")
    workers_type: Any = workers.type

    assert workers_type.min == 1
    assert workers_type.max is None


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("host", ["LITESTAR_HOST", "GRANIAN_HOST"]),
        ("port", ["LITESTAR_PORT", "GRANIAN_PORT"]),
        ("uds", ["LITESTAR_UNIX_DOMAIN_SOCKET", "GRANIAN_UDS"]),
        (
            "wc",
            ["LITESTAR_WEB_CONCURRENCY", "WEB_CONCURRENCY", "GRANIAN_WORKERS"],
        ),
        ("reload", ["LITESTAR_RELOAD", "GRANIAN_RELOAD"]),
        ("reload_paths", ["LITESTAR_RELOAD_DIRS", "GRANIAN_RELOAD_PATHS"]),
        (
            "ssl_certificate",
            ["LITESTAR_SSL_CERT_PATH", "GRANIAN_SSL_CERTIFICATE"],
        ),
        ("ssl_keyfile", ["LITESTAR_SSL_KEY_PATH", "GRANIAN_SSL_KEYFILE"]),
        (
            "ssl_client_verify",
            ["LITESTAR_SSL_CLIENT_VERIFY", "GRANIAN_SSL_CLIENT_VERIFY"],
        ),
    ],
)
def test_litestar_environment_precedes_granian_environment(name: str, expected: list[str]) -> None:
    parameter = next(parameter for parameter in run_command.params if parameter.name == name)

    assert parameter.envvar == expected


@pytest.mark.parametrize("name", ["reload_paths", "reload_include", "reload_exclude"])
def test_litestar_reload_environment_values_are_comma_separated(name: str) -> None:
    parameter = next(parameter for parameter in run_command.params if parameter.name == name)

    assert parameter.type.envvar_list_splitter == ","


_EXPECTED_GRANIAN_ENV = {
    opt: f"GRANIAN_{parameter.name.upper()}"
    for parameter in granian_cli.cli.params
    if parameter.name is not None
    for opt in parameter.opts
    if opt.startswith("--")
}
_NON_GRANIAN_OPTIONS = {
    "debug",
    "pdb",
    "quiet_console",
    "create_self_signed_cert",
    "fd",
    "reload_include",
    "reload_exclude",
}


_PLUGIN_LONG_OPTIONS = {
    opt
    for parameter in run_command.params
    for opt in (*parameter.opts, *getattr(parameter, "secondary_opts", ()))
    if opt.startswith("--")
}
_MANAGED_GRANIAN_OPTIONS = {"app", "interface", "factory", "version", "log_enabled", "log_level"}
_NON_ASGI_GRANIAN_OPTIONS = {"blocking_threads", "blocking_threads_idle_timeout"}


@pytest.mark.parametrize("parameter", granian_cli.cli.params, ids=lambda param: param.name or "")
def test_every_granian_cli_option_is_exposed(parameter: Parameter) -> None:
    if parameter.name in _MANAGED_GRANIAN_OPTIONS | _NON_ASGI_GRANIAN_OPTIONS:
        return
    granian_long_options = {
        opt for opt in (*parameter.opts, *getattr(parameter, "secondary_opts", ())) if opt.startswith("--")
    }
    assert granian_long_options, parameter.name
    assert granian_long_options <= _PLUGIN_LONG_OPTIONS, (
        parameter.name,
        sorted(granian_long_options - _PLUGIN_LONG_OPTIONS),
    )


@pytest.mark.parametrize("parameter", run_command.params, ids=lambda param: param.name or "")
def test_every_native_option_matches_granian_environment_contract(parameter: Parameter) -> None:
    envvars = [parameter.envvar] if isinstance(parameter.envvar, str) else list(parameter.envvar or ())
    if parameter.name in _NON_GRANIAN_OPTIONS:
        assert not any(envvar.startswith("GRANIAN_") for envvar in envvars), parameter.name
        return
    matched = {_EXPECTED_GRANIAN_ENV[opt] for opt in parameter.opts if opt in _EXPECTED_GRANIAN_ENV}
    if parameter.name == "log_enabled":
        matched = {"GRANIAN_LOG_ENABLED"}
    elif parameter.name == "log_level":
        matched = {"GRANIAN_LOG_LEVEL"}
    assert matched, parameter.name
    assert matched <= set(envvars), (parameter.name, matched, envvars)


def test_built_command_parses_through_granian_cli_and_supports_factory_and_auto_static(tmp_path: Path) -> None:

    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "main.js").write_text("console.log('ok')")
    provider = SimpleNamespace(
        get_static_server_config=lambda: SimpleNamespace(
            placement="native",
            mounts=(SimpleNamespace(route="/assets", directory=assets, directory_index="index.html"),),
            fallback_reason=None,
        )
    )
    app_dir = tmp_path / "src"
    app_dir.mkdir()
    built = build_granian_command(
        _env(
            GranianPlugin(static="auto"),
            is_app_factory=True,
            cwd=app_dir,
            extra_plugins=(provider,),
        ),
        _options(),
    )
    try:
        assert "--factory" in built.argv
        assert f"--working-dir={app_dir.resolve()}" in built.argv
        assert "--static-path-route=/assets" in built.argv
        assert f"--static-path-mount={assets.resolve()}" in built.argv
        assert "--static-path-dir-to-file=index.html" in built.argv
        ctx = granian_cli.cli.make_context("granian", built.argv[3:])
        assert ctx.params["factory"] is True
        assert ctx.params["working_dir"] == app_dir.resolve()
        assert ctx.params["static_path_route"] == ("/assets",)
    finally:
        built.cleanup()


def test_auto_static_falls_back_when_url_path_prefix_is_set(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "main.js").write_text("console.log('ok')")
    provider = SimpleNamespace(
        get_static_server_config=lambda: SimpleNamespace(
            placement="native",
            mounts=(SimpleNamespace(route="/assets", directory=assets, directory_index="index.html"),),
            fallback_reason=None,
        )
    )
    built = build_granian_command(
        _env(GranianPlugin(static="auto"), extra_plugins=(provider,)),
        _options(url_path_prefix="/sub"),
    )
    try:
        assert "--url-path-prefix=/sub" in built.argv
        assert not any(arg.startswith("--static-path-") for arg in built.argv)
    finally:
        built.cleanup()


def test_explicit_static_mounts_are_forwarded_with_url_path_prefix(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    built = build_granian_command(
        _env(GranianPlugin(static="auto")),
        _options(
            url_path_prefix="/sub",
            static_path_route=("/sub/assets",),
            static_path_mount=(assets,),
        ),
    )
    try:
        assert "--url-path-prefix=/sub" in built.argv
        assert "--static-path-route=/sub/assets" in built.argv
        assert f"--static-path-mount={assets.resolve()}" in built.argv
    finally:
        built.cleanup()


def test_app_dir_and_distinct_working_dir_prepends_pythonpath_without_compat_runner(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_dir = tmp_path / "app_dir"
    working_dir = tmp_path / "working_dir"
    app_dir.mkdir()
    working_dir.mkdir()
    monkeypatch.setenv("PYTHONPATH", "/existing/path")

    built = build_granian_command(_env(cwd=app_dir), _options(working_dir=working_dir))
    try:
        assert built.argv[:4] == [sys.executable, "-m", "granian", "app:app"]
        assert f"--working-dir={working_dir.resolve()}" in built.argv
        assert built.environment["PYTHONPATH"] == os.pathsep.join((str(app_dir.resolve()), "/existing/path"))
    finally:
        built.cleanup()


def test_granian_cli_params_are_not_mutated() -> None:
    by_name = {parameter.name: parameter for parameter in granian_cli.cli.params if parameter.name is not None}

    assert all(parameter.envvar is None for parameter in by_name.values())
    assert by_name["working_dir"].help == "Set the working directory"
    assert by_name["http"].help == "HTTP version"


@pytest.mark.parametrize(
    "option_name",
    ["app", "interface", "factory", "version", "blocking_threads", "blocking_threads_idle_timeout"],
)
def test_unsupported_granian_env_vars_are_masked_from_child(
    option_name: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_name = f"GRANIAN_{option_name.upper()}"
    monkeypatch.setenv(env_name, "value")

    built = build_granian_command(_env(), _options())
    try:
        assert built.environment[env_name] is None
        assert os.environ[env_name] == "value"
    finally:
        built.cleanup()


@pytest.mark.parametrize(("free_threaded", "masked"), [(False, False), (True, True)])
def test_granian_workers_kill_timeout_env_is_masked_only_on_free_threaded(
    free_threaded: bool,
    masked: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GRANIAN_WORKERS_KILL_TIMEOUT", "10")

    built = build_granian_command(_env(), _options(workers_kill_timeout=10), free_threaded=free_threaded)
    try:
        assert ("GRANIAN_WORKERS_KILL_TIMEOUT" in built.environment) is masked
        if masked:
            assert built.environment["GRANIAN_WORKERS_KILL_TIMEOUT"] is None
        assert os.environ["GRANIAN_WORKERS_KILL_TIMEOUT"] == "10"
    finally:
        built.cleanup()


def test_unset_unsupported_granian_env_vars_are_not_added(monkeypatch: pytest.MonkeyPatch) -> None:
    for option_name in (
        "app",
        "interface",
        "factory",
        "version",
        "blocking_threads",
        "blocking_threads_idle_timeout",
        "workers_kill_timeout",
    ):
        monkeypatch.delenv(f"GRANIAN_{option_name.upper()}", raising=False)

    built = build_granian_command(_env(), _options(), free_threaded=True)
    try:
        assert built.environment == {}
    finally:
        built.cleanup()


def test_reload_does_not_mutate_global_multiprocessing_state() -> None:
    original = multiprocessing.get_start_method(allow_none=True)

    argv = _argv(reload=True)

    assert "--reload" in argv
    assert multiprocessing.get_start_method(allow_none=True) == original

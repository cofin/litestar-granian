"""Define the Granian-backed ``litestar run`` compatibility command."""

import copy
import os
import sys
from contextlib import AbstractContextManager, ExitStack
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from granian.constants import PyRuntimes, SSLCipherSuites, SSLProtocols
from granian.log import LogLevels

from litestar_granian._cli_compat import create_console, load_click_primitives, load_litestar_cli_primitives
from litestar_granian.supervisor import GranianSupervisor, SignalForwarder

if TYPE_CHECKING:
    from typing import ClassVar

    from click import Choice, Context, IntRange, UsageError, command
    from click import Path as ClickPath
    from click.core import ParameterSource
    from click.exceptions import Exit
    from granian.cli import Duration, EnumType, option
    from litestar import Litestar
    from litestar.cli._utils import (
        LitestarEnv,  # pyright: ignore[reportPrivateImportUsage]
        create_ssl_files,  # pyright: ignore[reportPrivateImportUsage]
        show_app_info,  # pyright: ignore[reportPrivateImportUsage]
    )

    from litestar_granian.command import (
        GRANIAN_OPTIONS,
        GranianCommand,
        build_granian_command,
        is_free_threaded_build,
    )

    class _CommaSplittedPath(ClickPath[Any]):
        envvar_list_splitter: ClassVar[str] = ","

else:
    _click_primitives = load_click_primitives()
    Choice = _click_primitives.choice
    _CommaSplittedPath = _click_primitives.comma_splitted_path
    ClickPath = _click_primitives.path
    Context = _click_primitives.context
    Exit = _click_primitives.exit_error
    IntRange = _click_primitives.int_range
    ParameterSource = _click_primitives.parameter_source
    UsageError = _click_primitives.usage_error
    command = _click_primitives.command

    _litestar_cli = load_litestar_cli_primitives()
    LitestarEnv = _litestar_cli.env
    create_ssl_files = _litestar_cli.create_ssl_files
    show_app_info = _litestar_cli.show_app_info

    from granian.cli import Duration, EnumType, option

    from litestar_granian.command import (
        GRANIAN_OPTIONS,
        GranianCommand,
        build_granian_command,
        is_free_threaded_build,
    )

console = create_console()


ASGI_PY_RUNTIMES: tuple[PyRuntimes, ...] = (
    PyRuntimes.asyncio,
    PyRuntimes.trio,
    PyRuntimes.tonio,
    PyRuntimes.tonio_colored,
)

_HELP_OVERRIDES: dict[str, str] = {
    "uds_permissions": "Unix Domain Socket permissions (octal)",
    "http": "HTTP version to use: auto, HTTP/1, or HTTP/2",
    "runtime_threads": "Number of Rust network I/O threads per worker; does not control Python application parallelism",
    "runtime_mode": "Granian Rust runtime mode (single/multi-threaded/auto-detect); ASGI auto resolves to multi-threaded",
    "http2_keep_alive_interval": "Sets the interval (in milliseconds) between HTTP/2 keep-alive pings",
    "http2_keep_alive_timeout": (
        "Sets a timeout for receiving an acknowledgement of the HTTP2 keep-alive ping "
        "(supports human-readable format like '20s')"
    ),
    "log_config": "Explicit Granian JSON dictConfig; completely overrides automatic formatter matching",
    "ssl_ca": "Root SSL certificate file for client verification",
    "workers_lifetime": (
        "The maximum amount of time a worker will be kept alive before respawn "
        "(supports human-readable format like '6h', '30m')"
    ),
    "working_dir": "Working directory to use when starting Granian workers.",
    "env_files": "One or more dotenv files to load before starting workers (repeatable).",
    "static_path_mount": (
        "Directory path for Granian to serve static files from. Repeat for multi-mount; "
        "paired positionally with --static-path-route."
    ),
    "static_path_dir_to_file": (
        "Filename to serve for directory requests under a static mount (e.g. 'index.html'). "
        "Enables HTML mode for SPA-style serving."
    ),
    "static_path_expires": (
        "Cache expiration for Granian static files (supports human-readable format like '1d', '1h'). "
        "Pass 0 to disable caching."
    ),
    "metrics_enabled": "Enable Granian's built-in Prometheus metrics endpoint.",
    "metrics_scrape_interval": "Metrics sample interval (supports human-readable format like '15s', '1m').",
    "metrics_address": "Address to bind the metrics endpoint to.",
    "reload_ignore_dirs": "Names of directories to ignore. Extends the default directory list in watchfiles' default filter",
    "process_name": "Set a custom name for Granian processes",
}


@command(name="run", context_settings={"show_default": True}, help="Start application server")
@option(
    "-r",
    "--reload/--no-reload",
    default=False,
    help="Enable auto reload when application files change",
    envvar=["LITESTAR_RELOAD", "GRANIAN_RELOAD"],
)
@option(
    "-R",
    "--reload-dir",
    "--reload-paths",
    "reload_paths",
    type=_CommaSplittedPath(
        exists=True,
        file_okay=True,
        dir_okay=True,
        readable=True,
        path_type=Path,
    ),
    multiple=True,
    help="Paths to watch for changes; repeatable",
    envvar=["LITESTAR_RELOAD_DIRS", "GRANIAN_RELOAD_PATHS"],
)
@option(
    "-I",
    "--reload-include",
    type=_CommaSplittedPath(),
    multiple=True,
    help="Glob patterns for files to include when watching for file changes",
    envvar="LITESTAR_RELOAD_INCLUDES",
)
@option(
    "-E",
    "--reload-exclude",
    type=_CommaSplittedPath(),
    multiple=True,
    help="Glob patterns for files to exclude when watching for file changes",
    envvar="LITESTAR_RELOAD_EXCLUDES",
)
@option(
    "-p",
    "--port",
    help="Port to bind to",
    type=int,
    default=8000,
    envvar=["LITESTAR_PORT", "GRANIAN_PORT"],
)
@option(
    "-W",
    "--wc",
    "--web-concurrency",
    "--workers",
    type=IntRange(min=1),
    default=1,
    help="Number of Granian application workers (processes on GIL builds; threads on free-threaded builds)",
    envvar=["LITESTAR_WEB_CONCURRENCY", "WEB_CONCURRENCY", "GRANIAN_WORKERS"],
)
@option(
    "-H",
    "--host",
    help="Host address to bind to",
    default="127.0.0.1",
    envvar=["LITESTAR_HOST", "GRANIAN_HOST"],
)
@option(
    "-F",
    "--fd",
    "--file-descriptor",
    "fd",
    type=int,
    help="Bind to a socket from this file descriptor.",
    envvar="LITESTAR_FILE_DESCRIPTOR",
)
@option(
    "-U",
    "--uds",
    "--unix-domain-socket",
    "uds",
    type=ClickPath(exists=False, writable=True),
    help="Unix Domain Socket path",
    envvar=["LITESTAR_UNIX_DOMAIN_SOCKET", "GRANIAN_UDS"],
)
@option("-d", "--debug", is_flag=True, help="Run app in debug mode", envvar="LITESTAR_DEBUG")
@option(
    "-P",
    "--pdb",
    "--use-pdb",
    is_flag=True,
    help="Drop into PDB on an exception",
    envvar="LITESTAR_PDB",
)
@option(
    "-q",
    "--quiet-console",
    is_flag=True,
    default=False,
    help="Suppress formatted console output (useful for non-TTY environments, logs, and CI/CD)",
    envvar="LITESTAR_QUIET_CONSOLE",
)
@option(
    "--ssl-certfile",
    "--ssl-certificate",
    "ssl_certificate",
    type=ClickPath(file_okay=True, exists=False, dir_okay=False, readable=True, path_type=Path),
    help="SSL certificate file (Granian alias: --ssl-certificate)",
    envvar=["LITESTAR_SSL_CERT_PATH", "GRANIAN_SSL_CERTIFICATE"],
)
@option(
    "--ssl-keyfile",
    type=ClickPath(file_okay=True, exists=False, dir_okay=False, readable=True, path_type=Path),
    help="SSL private key file (PKCS#8 format only)",
    envvar=["LITESTAR_SSL_KEY_PATH", "GRANIAN_SSL_KEYFILE"],
)
@option(
    "--create-self-signed-cert",
    is_flag=True,
    help="If certificate and key are not found at specified locations, create a self-signed certificate and a key",
    envvar="LITESTAR_CREATE_SELF_SIGNED_CERT",
)
@option(
    "--py-runtime",
    type=Choice([runtime.value for runtime in ASGI_PY_RUNTIMES], case_sensitive=False),
    help="Python runtime to use",
    envvar="GRANIAN_PY_RUNTIME",
)
@option(
    "--granian-log/--granian-no-log",
    "log_enabled",
    default=True,
    help="Enable logging",
    envvar="GRANIAN_LOG_ENABLED",
)
@option(
    "--granian-log-level",
    "log_level",
    type=EnumType(cast("Any", LogLevels), case_sensitive=False),
    default=LogLevels.info,
    help="Log level",
    envvar="GRANIAN_LOG_LEVEL",
)
@option(
    "--granian-access-log/--granian-no-access-log",
    "--access-log/--no-access-log",
    "log_access_enabled",
    default=False,
    help="Enable access log",
    envvar="GRANIAN_LOG_ACCESS_ENABLED",
)
@option(
    "--granian-access-log-fmt",
    "--access-log-fmt",
    "log_access_fmt",
    help="Access log format",
    envvar="GRANIAN_LOG_ACCESS_FMT",
)
@option(
    "--ssl-client-verify/--no-ssl-client-verify",
    default=False,
    help="Verify clients SSL certificates",
    envvar=["LITESTAR_SSL_CLIENT_VERIFY", "GRANIAN_SSL_CLIENT_VERIFY"],
)
@option(
    "--workers-kill-timeout",
    type=Duration(1, 1800),
    default=5,
    help="Granian worker shutdown timeout; the parent deadline adds five seconds",
    envvar="GRANIAN_WORKERS_KILL_TIMEOUT",
)
@option(
    "--ws/--no-ws", "ws_enabled", default=True, help="Enable or disable WebSocket handling", envvar="GRANIAN_WEBSOCKETS"
)
@option(
    "--static-path-route",
    multiple=True,
    help=(
        "URL route prefix for Granian-served static files. Repeat for multi-mount; "
        "paired positionally with --static-path-mount."
    ),
    envvar="GRANIAN_STATIC_PATH_ROUTE",
)
@option(
    "--metrics-port",
    type=IntRange(1, 65535),
    default=9090,
    help="Port to bind the metrics endpoint to.",
    envvar="GRANIAN_METRICS_PORT",
)
def run_command(ctx: Context, **options: Any) -> None:
    """Run a Litestar application under a supervised Granian process group.

    The Litestar parent owns server lifespans and signal forwarding. One fresh
    Granian child group owns ASGI workers and returns its normalized exit
    status to this command. ``ctx`` stays a named parameter so Litestar's
    CLI group injects the Click context by signature inspection.
    """
    reload_include = tuple(pattern for pattern in options["reload_include"] if pattern)
    reload_exclude = tuple(pattern for pattern in options["reload_exclude"] if pattern)
    reload = bool(options["reload"] or options["reload_paths"] or reload_include or reload_exclude)
    ssl_certificate: Path | None = options["ssl_certificate"]
    ssl_keyfile: Path | None = options["ssl_keyfile"]

    _validate_cli_options(
        fd=options["fd"],
        reload=reload,
        workers_max_rss=options["workers_max_rss"],
        ssl_client_verify=bool(options["ssl_client_verify"]),
        ssl_ca=options["ssl_ca"],
        ssl_certificate=ssl_certificate,
        ssl_keyfile=ssl_keyfile,
        create_self_signed_cert=bool(options["create_self_signed_cert"]),
        static_path_route=options["static_path_route"],
        static_path_mount=options["static_path_mount"],
        ssl_protocol_min=options["ssl_protocol_min"],
        ssl_ciphers=options["ssl_ciphers"],
    )
    with ExitStack() as run_env_stack:
        if options["debug"]:
            _export_environment(run_env_stack, "LITESTAR_DEBUG", "1")
            if ctx.get_parameter_source("debug") is ParameterSource.COMMANDLINE:
                _export_environment(run_env_stack, "LITESTAR_FORCE_DEBUG", "1")
        if options["pdb"]:
            _export_environment(run_env_stack, "LITESTAR_PDB", "1")
            if ctx.get_parameter_source("pdb") is ParameterSource.COMMANDLINE:
                _export_environment(run_env_stack, "LITESTAR_FORCE_PDB", "1")
        if options["quiet_console"]:
            _export_environment(run_env_stack, "LITESTAR_QUIET_CONSOLE", "1")
        if callable(ctx.obj):
            ctx.obj = ctx.obj()
        env: LitestarEnv = ctx.obj
        _apply_runtime_debug_flags(env.app, ctx=ctx, debug=bool(options["debug"]), pdb=bool(options["pdb"]))

        _warn_if_only_granian_metrics(env.app, metrics_enabled=bool(options["metrics_enabled"]))

        if options["create_self_signed_cert"]:
            certificate_path, keyfile_path = create_ssl_files(
                str(ssl_certificate) if ssl_certificate is not None else None,
                str(ssl_keyfile) if ssl_keyfile is not None else None,
                options["host"],
            )
            ssl_certificate = Path(certificate_path)
            ssl_keyfile = Path(keyfile_path)

        if not options["quiet_console"] and sys.stdout.isatty():
            console.rule("Starting [blue]Granian[/] supervisor", align="left")
            show_app_info(env.app)

        build_options = dict(ctx.params)
        build_options["reload"] = reload
        build_options["reload_include"] = reload_include
        build_options["reload_exclude"] = reload_exclude
        build_options["ssl_certificate"] = ssl_certificate
        build_options["ssl_keyfile"] = ssl_keyfile
        built_command = build_granian_command(
            env,
            build_options,
            free_threaded=is_free_threaded_build(),
        )
        exit_code = _run_supervised(
            env,
            built_command,
            workers_kill_timeout=options["workers_kill_timeout"],
            host=options["host"],
            port=options["port"],
        )

    if not options["quiet_console"]:
        console.print("[yellow]Granian workers stopped.[/]")
    if exit_code:
        raise Exit(exit_code)


def _attach_derived_granian_options() -> None:
    declared = {parameter.name for parameter in run_command.params if parameter.name is not None}
    for name, source in GRANIAN_OPTIONS.items():
        if name in declared:
            continue
        derived = copy.copy(source)
        derived.envvar = f"GRANIAN_{name.upper()}"
        if name in _HELP_OVERRIDES:
            derived.help = _HELP_OVERRIDES[name]
        run_command.params.append(derived)


_attach_derived_granian_options()


def _run_supervised(
    env: LitestarEnv,
    built_command: GranianCommand,
    *,
    workers_kill_timeout: int,
    host: str,
    port: int,
) -> int:
    with ExitStack() as stack:
        stack.callback(built_command.cleanup)
        supervisor = GranianSupervisor(
            built_command.argv,
            kill_timeout=workers_kill_timeout,
            environment=built_command.environment,
            pass_fds=built_command.pass_fds,
        )
        signal_forwarder = SignalForwarder(supervisor)
        env.host = host
        env.port = port
        for name, value in (("LITESTAR_APP", env.app_path), ("LITESTAR_HOST", host), ("LITESTAR_PORT", str(port))):
            _export_environment(stack, name, value)
        stack.callback(signal_forwarder.restore)
        _enter_server_lifespans(stack, env.app)
        signal_forwarder.install()
        return supervisor.run()


def _enter_server_lifespans(stack: ExitStack, app: "Litestar") -> None:
    """Enter registered CLI plugin server lifespans in registration order.

    Iterates the public ``app.plugins.cli`` tuple so Litestar 2.25+ and 3.0
    work without importing ``litestar.cli.commands.core._server_lifespan``.
    Both ``@contextmanager`` methods and direct ``AbstractContextManager``
    instances are entered; plugins without ``server_lifespan`` are skipped.
    """
    for plugin in app.plugins.cli:
        manager: Any = getattr(plugin, "server_lifespan", None)
        if manager is None:
            continue
        if not isinstance(manager, AbstractContextManager):
            manager = manager(app)
        stack.enter_context(manager)


def _validate_cli_options(
    *,
    fd: int | None,
    reload: bool,
    workers_max_rss: int | None,
    ssl_client_verify: bool,
    ssl_ca: Path | None,
    ssl_certificate: Path | None,
    ssl_keyfile: Path | None,
    create_self_signed_cert: bool,
    static_path_route: tuple[str, ...],
    static_path_mount: tuple[Path, ...],
    ssl_protocol_min: SSLProtocols = SSLProtocols.tls13,
    ssl_ciphers: tuple[SSLCipherSuites, ...] = (),
) -> None:
    if is_free_threaded_build():
        if reload:
            message = "--reload is not supported on free-threaded Python"
            raise UsageError(message)
        if workers_max_rss is not None:
            message = "--workers-max-rss is not supported on free-threaded Python"
            raise UsageError(message)
    if fd is not None and sys.platform == "win32":
        message = "--fd is not supported on Windows"
        raise UsageError(message)
    if ssl_client_verify and ssl_ca is None:
        message = "--ssl-client-verify requires --ssl-ca"
        raise UsageError(message)
    _validate_tls_options(
        ssl_certificate=ssl_certificate,
        ssl_keyfile=ssl_keyfile,
        create_self_signed_cert=create_self_signed_cert,
        ssl_protocol_min=ssl_protocol_min,
        ssl_ciphers=ssl_ciphers,
    )
    if len(static_path_route) != len(static_path_mount):
        message = "--static-path-route and --static-path-mount counts must match"
        raise UsageError(message)


def _validate_tls_options(
    *,
    ssl_certificate: Path | None,
    ssl_keyfile: Path | None,
    create_self_signed_cert: bool,
    ssl_protocol_min: SSLProtocols = SSLProtocols.tls13,
    ssl_ciphers: tuple[SSLCipherSuites, ...] = (),
) -> None:
    if ssl_certificate is None and ssl_keyfile is None:
        return
    for option_name, path in {"--ssl-certfile": ssl_certificate, "--ssl-keyfile": ssl_keyfile}.items():
        if path is None:
            message = f"No value provided for {option_name}"
            raise UsageError(message)
        if not create_self_signed_cert:
            _validate_tls_file(option_name, path)
    if ssl_ciphers and ssl_protocol_min == SSLProtocols.tls13 and not any(cipher.is_tls13 for cipher in ssl_ciphers):
        message = "--ssl-protocol-min tls1.3 requires at least one TLS 1.3 cipher suite in --ssl-ciphers"
        raise UsageError(message)


def _validate_tls_file(option_name: str, path: Path) -> None:
    resolved = path.resolve()
    if resolved.is_dir():
        message = f"Path provided for {option_name} is a directory: {resolved}"
        raise UsageError(message)
    if not resolved.exists():
        message = f"File provided for {option_name} was not found: {resolved}"
        raise UsageError(message)


def _warn_if_only_granian_metrics(app: "Litestar", *, metrics_enabled: bool) -> None:
    if metrics_enabled and not _has_litestar_prometheus_instrumentation(app):
        console.print(
            "[yellow]Warning:[/] --metrics enables Granian server and worker metrics only. "
            "No Litestar Prometheus middleware was detected, so application-level request metrics "
            "are not being exported."
        )


def _has_litestar_prometheus_instrumentation(app: "Litestar") -> bool:
    for definition in app.middleware:
        middleware = getattr(definition, "middleware", definition)
        if isinstance(middleware, tuple):
            middleware = middleware[0]
        if _is_litestar_prometheus_type(middleware, {"PrometheusMiddleware"}):
            return True
    return any(_is_litestar_prometheus_type(plugin, {"PrometheusPlugin"}) for plugin in app.plugins)


def _apply_runtime_debug_flags(
    app: "Litestar",
    *,
    ctx: Context,
    debug: bool,
    pdb: bool,
) -> None:
    debug_descriptor = getattr(type(app), "debug", None)
    is_debug_writable = not isinstance(debug_descriptor, property) or debug_descriptor.fset is not None
    if is_debug_writable:
        if debug and not app.debug:
            if isinstance(debug_descriptor, property) and debug_descriptor.fset is not None:
                debug_descriptor.fset(app, True)
            else:
                setattr(app, "debug", True)
        if pdb and not app.pdb_on_exception:
            app.pdb_on_exception = True
        return

    for option_name, param_name, enabled in (
        ("--debug", "debug", app.debug),
        ("--pdb", "pdb", app.pdb_on_exception),
    ):
        if not enabled and ctx.get_parameter_source(param_name) is ParameterSource.COMMANDLINE:
            console.print(
                f"[yellow]'{option_name}' has no effect: the application was created before it could be applied[/]"
            )


def _is_litestar_prometheus_type(value: object, names: set[str]) -> bool:
    value_type = value if isinstance(value, type) else type(value)
    return any(
        base.__name__ in names and base.__module__.startswith("litestar.plugins.prometheus")
        for base in value_type.__mro__
    )


def _export_environment(stack: ExitStack, name: str, value: str) -> None:
    previous = os.environ.get(name)
    os.environ[name] = value
    if previous is None:
        stack.callback(os.environ.pop, name, None)
    else:
        stack.callback(os.environ.__setitem__, name, previous)

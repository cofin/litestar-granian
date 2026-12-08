from __future__ import annotations

import pytest
from click import Option
from click.testing import CliRunner
from litestar.cli.commands.core import run_command as litestar_run_command

from litestar_granian.cli import run_command


def test_every_litestar_run_option_is_supported() -> None:
    litestar_options = {
        option for parameter in litestar_run_command.params for option in (*parameter.opts, *parameter.secondary_opts)
    }
    plugin_options = {
        option for parameter in run_command.params for option in (*parameter.opts, *parameter.secondary_opts)
    }

    assert litestar_options <= plugin_options


def test_help_exposes_only_truthful_compatibility_aliases() -> None:
    result = CliRunner().invoke(run_command, ["--help"], terminal_width=200)

    assert result.exit_code == 0
    assert "--ssl-certfile" in result.output
    assert "--ssl-keyfile" in result.output
    assert "--uds" in result.output
    assert "--unix-domain-socket" in result.output
    assert "-U" in result.output
    assert "--reload-dir" in result.output
    assert "--reload-paths" in result.output
    assert "-I" in result.output
    assert "--reload-include" in result.output
    assert "-E" in result.output
    assert "--reload-exclude" in result.output
    assert "-F" in result.output
    assert "--fd" in result.output
    assert "--file-descriptor" in result.output
    assert "--in-subprocess" in result.output
    assert "--no-subprocess" in result.output
    logger_option = next(parameter for parameter in run_command.params if parameter.name == "use_litestar_logger")
    assert "--no-litestar-logger" in logger_option.secondary_opts
    access_log_option = next(parameter for parameter in run_command.params if parameter.name == "log_access_enabled")
    assert "--access-log" in access_log_option.opts
    assert "--granian-access-log" in access_log_option.opts
    assert "--no-access-log" in access_log_option.secondary_opts
    assert "--granian-no-access-log" in access_log_option.secondary_opts
    access_log_fmt_option = next(parameter for parameter in run_command.params if parameter.name == "log_access_fmt")
    assert "--access-log-fmt" in access_log_fmt_option.opts
    assert "--granian-access-log-fmt" in access_log_fmt_option.opts


@pytest.mark.parametrize(
    ("name", "description"),
    [
        ("reload", "Enable auto reload when application files change"),
        ("host", "Host address to bind to"),
        ("port", "Port to bind to"),
        ("uds", "Unix Domain Socket path"),
        ("http", "HTTP version to use: auto, HTTP/1, or HTTP/2"),
        ("pdb", "Drop into PDB on an exception"),
        ("wc", "Number of Granian application workers (processes on GIL builds; threads on free-threaded builds)"),
        (
            "runtime_threads",
            "Number of Rust network I/O threads per worker; does not control Python application parallelism",
        ),
        (
            "runtime_mode",
            "Granian Rust runtime mode (single/multi-threaded/auto-detect); ASGI auto resolves to multi-threaded",
        ),
        ("ssl_certificate", "SSL certificate file (Granian alias: --ssl-certificate)"),
        ("ssl_keyfile", "SSL private key file (PKCS#8 format only)"),
        ("reload_paths", "Paths to watch for changes; repeatable"),
        ("reload_include", "Glob patterns for files to include when watching for file changes"),
        ("reload_exclude", "Glob patterns for files to exclude when watching for file changes"),
        ("workers_kill_timeout", "Granian worker shutdown timeout; the parent deadline adds five seconds"),
        ("log_config", "Explicit Granian JSON dictConfig; completely overrides automatic formatter matching"),
        ("process_name", "Set a custom name for Granian processes"),
    ],
)
def test_help_descriptions_explain_litestar_and_granian_behavior(name: str, description: str) -> None:
    actual_help = {parameter.name: parameter.help for parameter in run_command.params if isinstance(parameter, Option)}

    assert description in (actual_help[name] or "")

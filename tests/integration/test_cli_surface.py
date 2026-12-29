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


def test_help_exits_zero() -> None:
    result = CliRunner().invoke(run_command, ["--help"], terminal_width=200)

    assert result.exit_code == 0


@pytest.mark.parametrize(
    ("param_name", "flag"),
    [
        ("ssl_certificate", "--ssl-certfile"),
        ("ssl_keyfile", "--ssl-keyfile"),
        ("uds", "--uds"),
        ("uds", "--unix-domain-socket"),
        ("uds", "-U"),
        ("reload_paths", "--reload-dir"),
        ("reload_paths", "--reload-paths"),
        ("reload_include", "-I"),
        ("reload_include", "--reload-include"),
        ("reload_exclude", "-E"),
        ("reload_exclude", "--reload-exclude"),
        ("fd", "-F"),
        ("fd", "--fd"),
        ("fd", "--file-descriptor"),
        ("log_access_enabled", "--access-log"),
        ("log_access_enabled", "--granian-access-log"),
        ("log_access_enabled", "--no-access-log"),
        ("log_access_enabled", "--granian-no-access-log"),
        ("log_access_fmt", "--access-log-fmt"),
        ("log_access_fmt", "--granian-access-log-fmt"),
    ],
)
def test_help_exposes_only_truthful_compatibility_aliases(param_name: str, flag: str) -> None:
    parameter = next(item for item in run_command.params if item.name == param_name)

    assert flag in (*parameter.opts, *parameter.secondary_opts)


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

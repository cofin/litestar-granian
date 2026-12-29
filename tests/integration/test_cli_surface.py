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


@pytest.mark.parametrize(
    ("param_name", "attr", "flag"),
    [
        (None, None, "--ssl-certfile"),
        (None, None, "--ssl-keyfile"),
        (None, None, "--uds"),
        (None, None, "--unix-domain-socket"),
        (None, None, "-U"),
        (None, None, "--reload-dir"),
        (None, None, "--reload-paths"),
        (None, None, "-I"),
        (None, None, "--reload-include"),
        (None, None, "-E"),
        (None, None, "--reload-exclude"),
        (None, None, "-F"),
        (None, None, "--fd"),
        (None, None, "--file-descriptor"),
        ("log_access_enabled", "opts", "--access-log"),
        ("log_access_enabled", "opts", "--granian-access-log"),
        ("log_access_enabled", "secondary_opts", "--no-access-log"),
        ("log_access_enabled", "secondary_opts", "--granian-no-access-log"),
        ("log_access_fmt", "opts", "--access-log-fmt"),
        ("log_access_fmt", "opts", "--granian-access-log-fmt"),
    ],
)
def test_help_exposes_only_truthful_compatibility_aliases(
    param_name: str | None,
    attr: str | None,
    flag: str,
) -> None:
    if param_name is None or attr is None:
        result = CliRunner().invoke(run_command, ["--help"], terminal_width=200)
        assert result.exit_code == 0
        assert flag in result.output
        return
    parameter = next(item for item in run_command.params if item.name == param_name)
    assert flag in getattr(parameter, attr)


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

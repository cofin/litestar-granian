from __future__ import annotations

import importlib
import subprocess
import sys
from contextlib import nullcontext
from types import ModuleType
from typing import Any

import click
import pytest
from click.core import ParameterSource
from click.exceptions import Exit
from litestar.exceptions import MissingDependencyException

from litestar_granian._cli_compat import (
    LazyConsole,
    PlainConsole,
    create_console,
    load_click_primitives,
    load_litestar_cli_primitives,
    module_available,
    strip_rich_markup,
)


def test_load_click_primitives_prefers_rich_click() -> None:
    primitives = load_click_primitives()

    assert primitives.using_rich_click is True
    assert primitives.choice is click.Choice
    assert primitives.path is click.Path
    assert primitives.context is click.Context
    assert primitives.int_range is click.IntRange
    assert primitives.usage_error is click.UsageError
    assert primitives.parameter_source is ParameterSource
    assert primitives.exit_error is Exit
    assert callable(primitives.command)


def test_load_click_primitives_falls_back_to_click(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "rich_click", None)

    primitives = load_click_primitives()

    assert primitives.using_rich_click is False
    assert primitives.command is click.command
    assert primitives.choice is click.Choice
    assert primitives.path is click.Path
    assert primitives.context is click.Context
    assert primitives.int_range is click.IntRange
    assert primitives.usage_error is click.UsageError
    assert primitives.parameter_source is ParameterSource
    assert primitives.exit_error is Exit


def test_load_click_primitives_raises_when_click_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "rich_click", None)
    monkeypatch.setitem(sys.modules, "click", None)

    with pytest.raises(MissingDependencyException, match=r"litestar\[cli\]") as exc_info:
        load_click_primitives()

    assert isinstance(exc_info.value.__cause__, ImportError)


def test_load_click_primitives_raises_when_click_submodule_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "rich_click", None)
    monkeypatch.setitem(sys.modules, "click.core", None)

    with pytest.raises(MissingDependencyException, match=r"litestar\[cli\]") as exc_info:
        load_click_primitives()

    assert isinstance(exc_info.value.__cause__, ImportError)


def test_load_litestar_cli_primitives_prefers_public_exports(monkeypatch: pytest.MonkeyPatch) -> None:
    public_mod = ModuleType("litestar.cli")
    core_mod = ModuleType("litestar.cli.commands.core")
    comma_path = type("PublicCommaPath", (), {})
    env_cls = type("PublicEnv", (), {})
    fake_console = PlainConsole()
    ssl_fn = object()
    isatty_fn = object()
    show_info_fn = object()
    lifespan_fn = nullcontext

    public_mod.__dict__.update({
        "CommaSplittedPath": comma_path,
        "LitestarEnv": env_cls,
        "console": fake_console,
        "create_ssl_files": ssl_fn,
        "isatty": isatty_fn,
        "show_app_info": show_info_fn,
    })
    core_mod.__dict__["_server_lifespan"] = lifespan_fn

    imported: list[str] = []

    def fake_import(name: str) -> ModuleType:
        imported.append(name)
        if name == "litestar.cli":
            return public_mod
        if name == "litestar.cli.commands.core":
            return core_mod
        msg = f"unexpected import: {name}"
        raise AssertionError(msg)

    monkeypatch.setattr(importlib, "import_module", fake_import)

    resolved = load_litestar_cli_primitives()

    assert imported == ["litestar.cli", "litestar.cli.commands.core"]
    assert resolved.comma_splitted_path is comma_path
    assert resolved.env is env_cls
    assert resolved.console is fake_console
    assert resolved.create_ssl_files is ssl_fn
    assert resolved.isatty is isatty_fn
    assert resolved.show_app_info is show_info_fn
    assert resolved.server_lifespan is lifespan_fn


def test_load_litestar_cli_primitives_falls_back_to_private_modules_and_plain_console(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    public_mod = ModuleType("litestar.cli")
    utils_mod = ModuleType("litestar.cli._utils")
    core_mod = ModuleType("litestar.cli.commands.core")
    comma_path = type("CoreCommaPath", (), {})
    env_cls = type("UtilsEnv", (), {})
    ssl_fn = object()
    isatty_fn = object()
    show_info_fn = object()
    lifespan_fn = nullcontext

    utils_mod.__dict__.update({
        "LitestarEnv": env_cls,
        "create_ssl_files": ssl_fn,
        "isatty": isatty_fn,
        "show_app_info": show_info_fn,
    })
    core_mod.__dict__.update({
        "CommaSplittedPath": comma_path,
        "_server_lifespan": lifespan_fn,
    })

    modules = {
        "litestar.cli": public_mod,
        "litestar.cli._utils": utils_mod,
        "litestar.cli.commands.core": core_mod,
    }
    monkeypatch.setattr(importlib, "import_module", lambda name: modules[name])
    monkeypatch.setitem(sys.modules, "rich", None)

    resolved = load_litestar_cli_primitives()

    assert resolved.comma_splitted_path is comma_path
    assert resolved.env is env_cls
    assert resolved.server_lifespan is lifespan_fn
    assert isinstance(resolved.console, PlainConsole)


@pytest.mark.parametrize(
    ("missing_name", "expected_package"),
    [
        ("rich", "rich"),
        ("rich.table", "rich"),
        ("click", "click"),
        ("litestar.cli._utils", "click"),
        (None, "click"),
    ],
)
def test_load_litestar_cli_primitives_wraps_import_errors(
    monkeypatch: pytest.MonkeyPatch,
    missing_name: str | None,
    expected_package: str,
) -> None:
    error = ModuleNotFoundError(f"No module named {missing_name!r}", name=missing_name)

    def failing_import(name: str) -> Any:
        del name
        raise error

    monkeypatch.setattr(importlib, "import_module", failing_import)

    with pytest.raises(MissingDependencyException, match=rf"Package '{expected_package}'.*litestar\[cli\]") as exc_info:
        load_litestar_cli_primitives()

    assert exc_info.value.__cause__ is error


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Starting [blue]Granian[/] supervisor", "Starting Granian supervisor"),
        ("[yellow]Warning:[/] plain text", "Warning: plain text"),
        ("[bold red]Error[/bold red]", "Error"),
        (r"\[literal] value", "[literal] value"),
        (r"\\[blue]tagged[/]", r"\tagged"),
        ("empty [] brackets", "empty [] brackets"),
        (r"dangling \[bracket", "dangling [bracket"),
        ("plain [not:a:tag]", "plain [not:a:tag]"),
    ],
)
def test_strip_rich_markup(raw: str, expected: str) -> None:
    assert strip_rich_markup(raw) == expected


def test_plain_console_writes_print_and_rule(capsys: pytest.CaptureFixture[str]) -> None:
    plain = PlainConsole()

    assert plain.is_terminal is False
    plain.rule("Starting [blue]Granian[/] supervisor", align="left")
    plain.rule("   ")
    plain.print("[yellow]Stopped[/]", "ok", sep=" - ")
    plain.print("[yellow]Raw[/]", markup=False)

    assert capsys.readouterr().out == "Starting Granian supervisor\nStopped - ok\n[yellow]Raw[/]\n"


def test_lazy_console_reuses_loaded_litestar_console(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    backing = PlainConsole()
    fake_cli = ModuleType("litestar.cli")
    fake_cli.__dict__["console"] = backing
    monkeypatch.setitem(sys.modules, "litestar.cli", fake_cli)

    lazy = LazyConsole()
    lazy.print("[green]ready[/]")
    lazy.rule("[blue]done[/]")

    assert lazy.is_terminal is False
    assert capsys.readouterr().out == "ready\ndone\n"


def test_create_console_and_lazy_console_fall_back_without_rich(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "rich", None)
    monkeypatch.delitem(sys.modules, "litestar.cli", raising=False)
    monkeypatch.delitem(sys.modules, "litestar.cli._utils", raising=False)

    assert module_available("rich") is False
    assert isinstance(create_console(), PlainConsole)

    lazy = LazyConsole()
    assert isinstance(lazy._resolve(), PlainConsole)


def test_plugin_import_and_app_creation_do_not_import_cli_dependencies() -> None:
    script = (
        "import sys\n"
        "for name in ('click', 'rich', 'rich_click', 'granian'):\n"
        "    sys.modules[name] = None\n"
        "from litestar import Litestar\n"
        "from litestar_granian import GranianPlugin\n"
        "app = Litestar(plugins=[GranianPlugin()])\n"
        "assert app is not None\n"
        "assert 'litestar.cli' not in sys.modules\n"
    )
    completed = subprocess.run([sys.executable, "-c", script], check=False, capture_output=True, text=True)

    assert completed.returncode == 0, completed.stderr


@pytest.mark.parametrize(
    ("blocked_modules", "expect_missing"),
    [
        (("rich_click",), False),
        (("rich_click", "click"), True),
        (("rich",), True),
    ],
)
def test_cli_module_import_modes(blocked_modules: tuple[str, ...], expect_missing: bool) -> None:
    lines = [
        "import importlib, sys",
        "import click as _real_click" if not expect_missing else "pass",
        *(f"sys.modules[{name!r}] = None" for name in blocked_modules),
    ]
    if expect_missing:
        lines.extend([
            "from litestar.exceptions import MissingDependencyException",
            "try:",
            "    importlib.import_module('litestar_granian.cli')",
            "except MissingDependencyException as exc:",
            "    assert 'litestar[cli]' in str(exc), str(exc)",
            "else:",
            "    raise AssertionError('Expected MissingDependencyException')",
        ])
    else:
        lines.extend([
            "mod = importlib.import_module('litestar_granian.cli')",
            "assert type(mod.run_command) is _real_click.Command",
            "assert 'rich_click' not in sys.modules or sys.modules['rich_click'] is None",
        ])
    completed = subprocess.run([sys.executable, "-c", "\n".join(lines)], check=False, capture_output=True, text=True)

    assert completed.returncode == 0, completed.stderr

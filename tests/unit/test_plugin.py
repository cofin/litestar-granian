from __future__ import annotations

import logging
from typing import Literal

import pytest
from click import Group
from litestar import Litestar
from litestar.cli.commands.core import _server_lifespan  # pyright: ignore[reportPrivateUsage]
from litestar.config.app import AppConfig
from litestar.plugins import CLIPlugin, InitPlugin

from litestar_granian.cli import run_command
from litestar_granian.plugin import GranianPlugin


def test_plugin_uses_current_litestar_base_classes() -> None:
    plugin = GranianPlugin()

    assert isinstance(plugin, InitPlugin)
    assert isinstance(plugin, CLIPlugin)


def test_plugin_registers_with_litestar_app_and_server_lifespan() -> None:
    plugin = GranianPlugin()
    app = Litestar(plugins=[plugin])

    assert plugin in app.plugins.init
    assert plugin in app.plugins.cli
    with _server_lifespan(app):
        pass


def test_on_cli_init_registers_run_command_on_supplied_group() -> None:
    cli_group = Group()

    GranianPlugin().on_cli_init(cli_group)

    assert cli_group.commands["run"] is run_command


@pytest.mark.parametrize(
    "static",
    [
        "off",
        "auto",
    ],
)
def test_plugin_configuration(static: Literal["off", "auto"]) -> None:
    plugin = GranianPlugin(static=static)

    assert plugin.static == static


def test_plugin_rejects_invalid_static_configuration() -> None:
    with pytest.raises(ValueError):
        GranianPlugin(static="invalid")  # type: ignore[arg-type]


def test_on_app_init_does_not_mutate_or_eagerly_configure_logging() -> None:
    logger = logging.getLogger("litestar")
    before_handlers = tuple(logger.handlers)
    before_propagate = logger.propagate
    app_config = AppConfig()

    result = GranianPlugin().on_app_init(app_config)

    assert result is app_config
    assert tuple(logger.handlers) == before_handlers
    assert logger.propagate == before_propagate

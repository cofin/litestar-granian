"""Expose the public plugin that installs the supervised Granian command."""

from typing import TYPE_CHECKING, Literal

from litestar.plugins import CLIPlugin, InitPlugin

if TYPE_CHECKING:
    try:
        from rich_click import Group
    except ImportError:
        from click import Group

StaticMode = Literal["off", "auto"]
"""Supported native static-file discovery modes."""
_VALID_STATIC_MODES: frozenset[str] = frozenset({"off", "auto"})


class GranianPlugin(InitPlugin, CLIPlugin):
    """Register the supervised Granian runtime with Litestar's CLI.

    Args:
        static: Native static-file discovery mode. ``"off"`` keeps Litestar's
            static routing. ``"auto"`` consumes exactly one compatible static
            provider when its configuration is safe, otherwise it falls back
            to Litestar. Explicit CLI mounts always take precedence.

    Raises:
        ValueError: If ``static`` is not one of the documented literal values.
    """

    static: StaticMode
    """Configured native static-file discovery mode (``"off"`` or ``"auto"``)."""

    def __init__(
        self,
        *,
        static: StaticMode = "off",
    ) -> None:
        if static not in _VALID_STATIC_MODES:
            message = "static must be 'off' or 'auto'"
            raise ValueError(message)
        self.static = static

    def on_cli_init(self, cli: "Group") -> None:  # ruff: ignore[unused-self]
        from litestar_granian.cli import run_command

        cli.add_command(run_command)

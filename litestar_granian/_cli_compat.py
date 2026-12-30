"""Graceful CLI and Rich selection helpers for optional ``rich-click``, ``click``, and ``rich``."""

import importlib
import importlib.util
import re
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar

from litestar.exceptions import MissingDependencyException

if TYPE_CHECKING:
    from types import ModuleType

__all__ = (
    "ClickPrimitives",
    "LazyConsole",
    "LitestarCLIPrimitives",
    "PlainConsole",
    "create_console",
    "load_click_primitives",
    "load_litestar_cli_primitives",
    "module_available",
    "strip_rich_markup",
)

_RICH_MARKUP_RE = re.compile(r"(\\*)\[(/?(?:[a-zA-Z][a-zA-Z0-9_ ]*)?)\]|(\\*)\[")


@dataclass(frozen=True, slots=True)
class ClickPrimitives:
    """Resolved Click or Rich-Click decorators, types, and exception classes."""

    choice: Any
    command: Any
    context: Any
    exit_error: Any
    int_range: Any
    parameter_source: Any
    path: Any
    usage_error: Any
    using_rich_click: bool


@dataclass(frozen=True, slots=True)
class LitestarCLIPrimitives:
    """Resolved Litestar CLI helpers and console output object."""

    comma_splitted_path: Any
    console: Any
    create_ssl_files: Any
    env: Any
    isatty: Any
    server_lifespan: Any
    show_app_info: Any


class PlainConsole:
    """Plain stdout console fallback used when ``rich`` is not installed."""

    __slots__ = ()

    is_terminal: ClassVar[bool] = False

    @staticmethod
    def print(
        *objects: Any,
        sep: str = " ",
        end: str = "\n",
        markup: bool = True,
        **kwargs: Any,
    ) -> None:
        """Write rendered values to stdout after optionally stripping Rich markup.

        Args:
            *objects: Values to render.
            sep: Separator placed between rendered values.
            end: Trailing string appended after the rendered output.
            markup: Whether to strip Rich markup tags from string values.
            **kwargs: Extra Rich keyword arguments ignored in plain mode.
        """
        del kwargs
        rendered = [strip_rich_markup(obj) if markup and isinstance(obj, str) else str(obj) for obj in objects]
        sys.stdout.write(f"{sep.join(rendered)}{end}")
        sys.stdout.flush()

    @staticmethod
    def rule(title: Any = "", **kwargs: Any) -> None:
        """Write a non-empty heading to stdout after stripping Rich markup.

        Args:
            title: Optional heading text for the rule.
            **kwargs: Extra Rich keyword arguments ignored in plain mode.
        """
        del kwargs
        cleaned = strip_rich_markup(str(title)).strip() if title else ""
        if cleaned:
            sys.stdout.write(f"{cleaned}\n")
            sys.stdout.flush()


class LazyConsole:
    """Console proxy that defers importing ``rich`` until first console output."""

    __slots__ = ("_console",)

    def __init__(self) -> None:
        self._console: Any = None

    @property
    def is_terminal(self) -> bool:
        """Whether the resolved console writes to an interactive terminal."""
        return bool(self._resolve().is_terminal)

    def print(self, *objects: Any, **kwargs: Any) -> None:
        """Render objects through the resolved console."""
        self._resolve().print(*objects, **kwargs)

    def rule(self, title: Any = "", **kwargs: Any) -> None:
        """Render a section heading through the resolved console."""
        self._resolve().rule(title, **kwargs)

    def __getattr__(self, name: str) -> Any:
        """Forward additional attributes to the resolved console.

        Args:
            name: Attribute name to read from the backing console.

        Returns:
            The attribute resolved on the backing console.
        """
        return getattr(self._resolve(), name)

    def _resolve(self) -> Any:
        if self._console is None:
            self._console = self._load_console()
        return self._console

    @staticmethod
    def _load_console() -> Any:
        for module_name in ("litestar.cli", "litestar.cli._utils"):
            cli_module = sys.modules.get(module_name)
            resolved = getattr(cli_module, "console", None) if cli_module is not None else None
            if resolved is not None:
                return resolved

        try:
            from rich import get_console
        except ImportError:
            return PlainConsole()
        return get_console()


def module_available(name: str) -> bool:
    """Return whether ``name`` can be imported without loading it.

    Args:
        name: Dotted module name to probe with ``importlib.util.find_spec``.

    Returns:
        ``True`` when a module spec exists, otherwise ``False``.
    """
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def strip_rich_markup(text: str) -> str:
    """Strip unescaped Rich markup tags and unescape literal brackets.

    Args:
        text: String that may contain Rich markup tags such as ``[blue]`` or ``[/]``.

    Returns:
        Plain text with unescaped tags removed and escaped brackets preserved.
    """

    def _replace(match: re.Match[str]) -> str:
        tag_slashes = match.group(1)
        tag_body = match.group(2)
        if tag_body is not None:
            collapsed = "\\" * (len(tag_slashes) // 2)
            if len(tag_slashes) % 2 == 1:
                return f"{collapsed}[{tag_body}]"
            if tag_body == "":
                return f"{collapsed}[]"
            return collapsed
        literal_slashes = match.group(3)
        if len(literal_slashes) % 2 == 1:
            collapsed = "\\" * (len(literal_slashes) // 2)
            return f"{collapsed}["
        return match.group(0)

    return _RICH_MARKUP_RE.sub(_replace, text)


def create_console() -> Any:
    """Return a lazy Rich console when ``rich`` is discoverable, else ``PlainConsole``."""
    return LazyConsole() if module_available("rich") else PlainConsole()


def load_click_primitives() -> ClickPrimitives:
    """Resolve Click decorators and types, preferring ``rich_click`` over ``click``.

    Returns:
        Resolved Click primitives along with whether ``rich_click`` was selected.

    Raises:
        MissingDependencyException: When neither ``rich_click`` nor ``click`` is installed.
    """
    using_rich_click = False
    try:
        click_ui: Any = importlib.import_module("rich_click")
        using_rich_click = True
    except ImportError:
        try:
            click_ui = importlib.import_module("click")
        except ImportError as exc:
            raise MissingDependencyException(package="click", extra="cli") from exc

    try:
        click_core: Any = importlib.import_module("click.core")
        click_exceptions: Any = importlib.import_module("click.exceptions")
    except ImportError as exc:
        raise MissingDependencyException(package="click", extra="cli") from exc

    return ClickPrimitives(
        choice=click_ui.Choice,
        command=click_ui.command,
        context=click_ui.Context,
        exit_error=click_exceptions.Exit,
        int_range=click_ui.IntRange,
        parameter_source=click_core.ParameterSource,
        path=click_ui.Path,
        usage_error=click_ui.UsageError,
        using_rich_click=using_rich_click,
    )


def load_litestar_cli_primitives() -> LitestarCLIPrimitives:
    """Resolve Litestar CLI helpers, preferring public ``litestar.cli`` exports.

    Checks ``litestar.cli`` first for forward compatibility with public CLI
    re-exports, then falls back to ``litestar.cli._utils`` and
    ``litestar.cli.commands.core`` for Litestar 2.25+ and earlier 3.0 layouts.

    Returns:
        Resolved Litestar CLI helpers and console output object.

    Raises:
        MissingDependencyException: When Litestar CLI dependencies are unavailable.
    """
    last_error: ImportError | None = None
    resolved: dict[str, Any] = {}

    public_module, last_error = _try_import("litestar.cli", last_error)
    _collect_attrs(
        public_module,
        resolved,
        (
            "CommaSplittedPath",
            "LitestarEnv",
            "console",
            "create_ssl_files",
            "isatty",
            "show_app_info",
            "_server_lifespan",
        ),
    )

    if not _has_all(resolved, ("LitestarEnv", "create_ssl_files", "isatty", "show_app_info")):
        utils_module, last_error = _try_import("litestar.cli._utils", last_error)
        _collect_attrs(
            utils_module, resolved, ("LitestarEnv", "console", "create_ssl_files", "isatty", "show_app_info")
        )

    if not _has_all(resolved, ("CommaSplittedPath", "_server_lifespan")):
        core_module, last_error = _try_import("litestar.cli.commands.core", last_error)
        _collect_attrs(core_module, resolved, ("CommaSplittedPath", "_server_lifespan"))

    required = ("CommaSplittedPath", "LitestarEnv", "create_ssl_files", "isatty", "show_app_info", "_server_lifespan")
    if not _has_all(resolved, required):
        if isinstance(last_error, MissingDependencyException):
            raise last_error
        package = _missing_package_name(last_error)
        if last_error is not None:
            raise MissingDependencyException(package=package, extra="cli") from last_error
        raise MissingDependencyException(package=package, extra="cli")

    console = resolved["console"] if resolved.get("console") is not None else create_console()
    return LitestarCLIPrimitives(
        comma_splitted_path=resolved["CommaSplittedPath"],
        console=console,
        create_ssl_files=resolved["create_ssl_files"],
        env=resolved["LitestarEnv"],
        isatty=resolved["isatty"],
        server_lifespan=resolved["_server_lifespan"],
        show_app_info=resolved["show_app_info"],
    )


def _try_import(module_name: str, last_error: ImportError | None) -> tuple["ModuleType | None", ImportError | None]:
    try:
        return importlib.import_module(module_name), last_error
    except ImportError as exc:
        return None, exc


def _collect_attrs(module: "ModuleType | None", target: dict[str, Any], names: tuple[str, ...]) -> None:
    if module is None:
        return
    for name in names:
        if name in target:
            continue
        value = getattr(module, name, None)
        if value is not None:
            target[name] = value


def _has_all(mapping: dict[str, Any], names: tuple[str, ...]) -> bool:
    return all(name in mapping for name in names)


def _missing_package_name(error: ImportError | None) -> str:
    missing_name = getattr(error, "name", None) if error is not None else None
    top_level = missing_name.split(".", 1)[0] if isinstance(missing_name, str) and missing_name else None
    return top_level if top_level and top_level != "litestar" else "click"

"""Translate Litestar-facing options into one native Granian child command."""

import json
import os
import sys
import sysconfig
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any

from click import Option
from click import Path as ClickPath
from granian.cli import cli as granian_cli

from litestar_granian.logging import build_logging_config
from litestar_granian.plugin import GranianPlugin
from litestar_granian.static import resolve_static_mounts

if TYPE_CHECKING:
    from litestar.cli._utils import LitestarEnv

_RENAMED_OPTIONS: dict[str, str] = {
    "workers": "wc",
    "websockets": "ws_enabled",
}
_UNSUPPORTED_OPTIONS: frozenset[str] = frozenset({
    "app",
    "interface",
    "factory",
    "version",
    "blocking_threads",
    "blocking_threads_idle_timeout",
})
_MANAGED_OPTIONS: frozenset[str] = frozenset({
    "log_config",
    "static_path_dir_to_file",
    "static_path_expires",
    "static_path_mount",
    "static_path_route",
    "working_dir",
})

GRANIAN_OPTIONS: dict[str, Option] = {
    _RENAMED_OPTIONS.get(parameter.name, parameter.name): parameter
    for parameter in granian_cli.params
    if isinstance(parameter, Option) and parameter.name is not None and parameter.name not in _UNSUPPORTED_OPTIONS
}


@dataclass(slots=True)
class GranianCommand:
    """Resolved Granian child command, environment, and temporary files.

    Environment entries mapped to ``None`` remove inherited variables from the
    child process without mutating the parent environment.
    """

    argv: list[str]
    temporary_files: tuple[Path, ...] = ()
    environment: dict[str, str | None] = field(default_factory=dict)
    pass_fds: tuple[int, ...] = ()

    def cleanup(self) -> None:
        temporary_files, self.temporary_files = self.temporary_files, ()
        for path in temporary_files:
            path.unlink(missing_ok=True)


def is_free_threaded_build() -> bool:
    """Return whether the current interpreter is a free-threaded Python build."""
    return bool(sysconfig.get_config_var("Py_GIL_DISABLED") == 1)


def build_granian_command(
    env: "LitestarEnv",
    options: Mapping[str, Any],
    *,
    free_threaded: bool | None = None,
) -> GranianCommand:
    """Build one native Granian command from the Litestar-facing options.

    On free-threaded Python builds Granian rejects ``--workers-kill-timeout``
    with a configuration error, so the flag is omitted from child argv while
    the parent supervisor retains the configured hard-shutdown deadline.

    Returns:
        A command and any temporary files that must be cleaned up after use.
    """
    is_free_threaded = is_free_threaded_build() if free_threaded is None else free_threaded
    runner_module, environment, pass_fds = _compatibility_process(options)
    _mask_unsupported_granian_env(environment, is_free_threaded=is_free_threaded)
    argv = [sys.executable, "-m", runner_module, env.app_path, "--interface=asgi"]

    raw_http = options.get("http")
    http_value = raw_http.value if isinstance(raw_http, Enum) else raw_http
    for name, parameter in GRANIAN_OPTIONS.items():
        if name in _MANAGED_OPTIONS:
            continue
        if name.startswith("http1_") and http_value not in {"auto", "1"}:
            continue
        if name.startswith("http2_") and http_value not in {"auto", "2"}:
            continue
        if name.startswith("metrics_") and name != "metrics_enabled" and not options.get("metrics_enabled"):
            continue
        if name == "workers_kill_timeout" and is_free_threaded:
            continue
        argv.extend(_render_option(parameter, options.get(name)))

    argv.append("--factory" if env.is_app_factory else "--no-factory")

    working_dir, app_dir_pythonpath = _resolve_working_dir(env, options.get("working_dir"))
    argv.extend(_render_option(GRANIAN_OPTIONS["working_dir"], working_dir))
    if app_dir_pythonpath is not None:
        environment["PYTHONPATH"] = app_dir_pythonpath

    _append_static_options(argv, env, options)
    return _finalize_log_config(argv, env, options, environment, pass_fds)


def _append_static_options(argv: list[str], env: "LitestarEnv", options: Mapping[str, Any]) -> None:
    plugin = next((item for item in env.app.plugins if isinstance(item, GranianPlugin)), None) or GranianPlugin()
    static_config = resolve_static_mounts(
        env.app,
        static_mode=plugin.static,
        explicit_routes=tuple(options.get("static_path_route") or ()),
        explicit_mounts=tuple(options.get("static_path_mount") or ()),
        explicit_directory_index=options.get("static_path_dir_to_file"),
        url_path_prefix=options.get("url_path_prefix"),
    )
    if static_config is not None:
        argv.extend(_render_option(GRANIAN_OPTIONS["static_path_route"], static_config.routes))
        argv.extend(_render_option(GRANIAN_OPTIONS["static_path_mount"], static_config.mounts))
        argv.extend(_render_option(GRANIAN_OPTIONS["static_path_dir_to_file"], static_config.directory_index))
        argv.extend(_render_option(GRANIAN_OPTIONS["static_path_expires"], options.get("static_path_expires")))


def _finalize_log_config(
    argv: list[str],
    env: "LitestarEnv",
    options: Mapping[str, Any],
    environment: dict[str, str | None],
    pass_fds: tuple[int, ...],
) -> GranianCommand:
    explicit_log_config = options.get("log_config")
    if explicit_log_config is not None:
        argv.extend(_render_option(GRANIAN_OPTIONS["log_config"], explicit_log_config))
        return GranianCommand(argv, environment=environment, pass_fds=pass_fds)

    log_config = build_logging_config(getattr(env.app, "logging_config", None))
    if log_config is None:
        return GranianCommand(argv, environment=environment, pass_fds=pass_fds)

    fd, raw_path = tempfile.mkstemp(prefix="litestar-granian-", suffix=".json")
    config_path = Path(raw_path)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as config_file:
            json.dump(log_config, config_file, ensure_ascii=True)
    except Exception:
        config_path.unlink(missing_ok=True)
        raise
    argv.extend(_render_option(GRANIAN_OPTIONS["log_config"], config_path))
    return GranianCommand(argv, (config_path,), environment, pass_fds)


def _render_option(parameter: Option, value: Any) -> list[str]:
    if value is None:
        return []
    flag = parameter.opts[0]
    if parameter.is_flag:
        return [flag if bool(value) else parameter.secondary_opts[0]]
    values = value if parameter.multiple else (value,)
    if isinstance(parameter.type, ClickPath):
        return [f"{flag}={Path(item).resolve()}" for item in values]
    return [f"{flag}={item.value if isinstance(item, Enum) else item}" for item in values]


def _compatibility_process(options: Mapping[str, Any]) -> tuple[str, dict[str, str | None], tuple[int, ...]]:
    reload_include = tuple(options.get("reload_include") or ())
    reload_exclude = tuple(options.get("reload_exclude") or ())
    fd = options.get("fd")
    environment: dict[str, str | None] = {}
    if reload_include:
        environment["LITESTAR_GRANIAN_RELOAD_INCLUDES"] = json.dumps(reload_include)
    if reload_exclude:
        environment["LITESTAR_GRANIAN_RELOAD_EXCLUDES"] = json.dumps(reload_exclude)
    if fd is not None:
        environment["LITESTAR_GRANIAN_FILE_DESCRIPTOR"] = str(fd)
    use_compat_runner = bool(reload_include or reload_exclude or fd is not None)
    runner_module = "litestar_granian._runner" if use_compat_runner else "granian"
    return runner_module, environment, (fd,) if fd is not None else ()


def _mask_unsupported_granian_env(environment: dict[str, str | None], *, is_free_threaded: bool) -> None:
    masked_options = (*_UNSUPPORTED_OPTIONS, "workers_kill_timeout") if is_free_threaded else _UNSUPPORTED_OPTIONS
    for name in masked_options:
        env_name = f"GRANIAN_{name.upper()}"
        if env_name in os.environ:
            environment[env_name] = None


def _resolve_working_dir(env: "LitestarEnv", explicit_working_dir: Path | None) -> tuple[Path | None, str | None]:
    env_cwd = getattr(env, "cwd", None)
    if env_cwd is None:
        return explicit_working_dir, None
    resolved_app_dir = Path(env_cwd).resolve()
    if explicit_working_dir is None:
        if resolved_app_dir != Path.cwd().resolve():
            return resolved_app_dir, None
        return None, None
    resolved_working_dir = Path(explicit_working_dir).resolve()
    if resolved_app_dir == resolved_working_dir:
        return explicit_working_dir, None
    existing_pythonpath = os.environ.get("PYTHONPATH")
    if existing_pythonpath:
        entries = existing_pythonpath.split(os.pathsep)
        if str(resolved_app_dir) in entries:
            return explicit_working_dir, None
        return explicit_working_dir, os.pathsep.join((str(resolved_app_dir), existing_pythonpath))
    return explicit_working_dir, str(resolved_app_dir)

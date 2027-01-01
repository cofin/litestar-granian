from __future__ import annotations

import atexit
import base64
import io
import json
import logging
import logging.config
import logging.handlers
import pickle  # ruff: ignore[suspicious-pickle-import]
import queue
import sys
import threading
from copy import deepcopy
from types import SimpleNamespace
from typing import Any, cast

import pytest
from granian.log import LOGGING_CONFIG

from litestar_granian.logging import (
    FormatterSetupError,
    _resolve_std_stream,
    build_logging_config,
    load_serialized_formatter,
)


class PrefixFormatter(logging.Formatter):
    """Importable formatter representative of an application's formatter."""

    def __init__(self, *, prefix: str) -> None:
        super().__init__()
        self.prefix = prefix

    def format(self, record: logging.LogRecord) -> str:
        return f"{self.prefix}::{record.levelname.lower()}::{record.getMessage()}"


class JSONFormatter(logging.Formatter):
    """User-defined JSON formatter with no production package dependency."""

    def format(self, record: logging.LogRecord) -> str:
        return json.dumps({"level": record.levelname.lower(), "message": record.getMessage()}, sort_keys=True)


class SlottedFormatter(logging.Formatter):
    """User-defined formatter that stores presentation state in a slot."""

    __slots__ = ("prefix",)

    def __init__(self, *, prefix: str) -> None:
        super().__init__()
        self.prefix = prefix

    def format(self, record: logging.LogRecord) -> str:
        return f"{self.prefix}::{record.getMessage()}"


class MetadataFormatter(logging.Formatter):
    """User-defined formatter storing dict and list kwargs configured via dictConfig."""

    def __init__(self, *, metadata: dict[str, str], tags: list[str]) -> None:
        super().__init__()
        self.metadata = metadata
        self.tags = tags

    def format(self, record: logging.LogRecord) -> str:
        return f"{self.metadata['env']}::{','.join(self.tags)}::{record.levelname}::{record.getMessage()}"


class StreamBoundFormatter(logging.Formatter):
    """Formatter holding an explicit text stream reference."""

    def __init__(self, *, stream: Any) -> None:
        super().__init__()
        self.stream = stream

    def format(self, record: logging.LogRecord) -> str:
        return f"stream::{record.levelname.lower()}::{record.getMessage()}"


class AddApplicationFields:
    """Stateful structlog processor representative of an application processor."""

    def __init__(self, application: str) -> None:
        self.application = application

    def __call__(self, _: Any, __: str, event_dict: dict[str, Any]) -> dict[str, Any]:
        event_dict["application"] = self.application
        return event_dict


def _logger_with_handler(formatter: logging.Formatter) -> tuple[logging.Logger, logging.Handler]:
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    logger = _new_logger()
    logger.handlers = [handler]
    logger.propagate = False
    return logger, handler


def _new_logger() -> logging.Logger:
    return logging.getLoggerClass()("litestar")


def _configured_formatter(config: dict[str, Any]) -> logging.Formatter:
    return logging.config.DictConfigurator({"version": 1}).configure_formatter(deepcopy(config))


def _record() -> logging.LogRecord:
    return logging.LogRecord("_granian", logging.WARNING, __file__, 1, "served %s", ("request",), None)


def test_no_compatible_formatter_retains_granian_native_logging() -> None:
    logger = _new_logger()
    logger.propagate = False

    assert build_logging_config(None, logger=logger) is None


def test_direct_handler_formatter_replaces_only_granian_native_formatters() -> None:
    logger, _ = _logger_with_handler(PrefixFormatter(prefix="application"))
    native_config = deepcopy(LOGGING_CONFIG)

    config = build_logging_config(None, logger=logger)

    assert config is not None
    assert native_config == LOGGING_CONFIG
    assert config["handlers"] == native_config["handlers"]
    assert config["loggers"] == native_config["loggers"]
    assert set(config["formatters"]) == {"generic", "access"}
    assert config["formatters"]["generic"] == config["formatters"]["access"]
    assert _configured_formatter(config["formatters"]["generic"]).format(_record()) == (
        "application::warning::served request"
    )


def test_propagated_root_formatter_is_discovered() -> None:
    root_handler = logging.StreamHandler()
    root_handler.setFormatter(PrefixFormatter(prefix="root"))
    root = logging.RootLogger(logging.INFO)
    root.handlers = [root_handler]
    logger = _new_logger()
    logger.parent = root
    logger.propagate = True

    config = build_logging_config(None, logger=logger)

    assert config is not None
    assert _configured_formatter(config["formatters"]["generic"]).format(_record()) == "root::warning::served request"


def test_queue_listener_output_formatter_is_discovered_without_lifecycle_changes() -> None:
    formatter = PrefixFormatter(prefix="listener")
    output_handler = logging.StreamHandler()
    output_handler.setFormatter(formatter)
    queue_handler: Any = logging.handlers.QueueHandler(queue.SimpleQueue())
    listener = logging.handlers.QueueListener(queue_handler.queue, output_handler)
    queue_handler.listener = listener
    logger = _new_logger()
    logger.handlers = [queue_handler]
    logger.propagate = False
    before_handlers = tuple(logger.handlers)
    before_threads = tuple(threading.enumerate())

    config = build_logging_config(None, logger=logger)

    assert config is not None
    assert tuple(logger.handlers) == before_handlers
    assert queue_handler.listener is listener
    assert listener._thread is None
    assert tuple(threading.enumerate()) == before_threads
    assert _configured_formatter(config["formatters"]["generic"]).format(_record()) == (
        "listener::warning::served request"
    )


def test_structurally_compatible_configuration_is_a_read_only_fallback() -> None:
    configured = SimpleNamespace(
        formatters={"custom": {"()": PrefixFormatter, "prefix": "configured"}},
        handlers={
            "queue": {"handlers": ["output"]},
            "output": {"formatter": "custom"},
        },
        loggers={"litestar": {"handlers": ["queue"], "propagate": False}},
        root={"handlers": []},
    )
    before = deepcopy(configured)
    logger = _new_logger()
    logger.propagate = False

    config = build_logging_config(configured, logger=logger)

    assert config is not None
    assert configured == before
    assert _configured_formatter(config["formatters"]["generic"]).format(_record()) == (
        "configured::warning::served request"
    )


def test_user_defined_json_formatter_is_recreated_automatically() -> None:
    logger, _ = _logger_with_handler(JSONFormatter())

    config = build_logging_config(None, logger=logger)

    assert config is not None
    assert json.loads(_configured_formatter(config["formatters"]["generic"]).format(_record())) == {
        "level": "warning",
        "message": "served request",
    }


def test_slotted_formatter_state_is_preserved_on_reconstruction() -> None:
    logger, _ = _logger_with_handler(SlottedFormatter(prefix="slotted"))

    config = build_logging_config(None, logger=logger)

    assert config is not None
    assert _configured_formatter(config["formatters"]["generic"]).format(_record()) == "slotted::served request"


def test_optional_structlog_formatter_is_recreated_without_production_classification() -> None:
    structlog = pytest.importorskip("structlog")
    formatter = structlog.stdlib.ProcessorFormatter(
        processors=[
            AddApplicationFields("example"),
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(sort_keys=True),
        ]
    )
    logger, _ = _logger_with_handler(formatter)

    config = build_logging_config(None, logger=logger)

    assert config is not None
    assert json.loads(_configured_formatter(config["formatters"]["generic"]).format(_record()))["application"] == (
        "example"
    )


def test_selected_formatter_reconstruction_failure_is_actionable() -> None:
    class LocalFormatter(logging.Formatter):
        pass

    logger, _ = _logger_with_handler(LocalFormatter())

    with pytest.raises(FormatterSetupError, match="--log-config"):
        build_logging_config(None, logger=logger)


def test_structlog_formatter_removes_dictconfig_live_state_on_serialization() -> None:
    structlog = pytest.importorskip("structlog")

    config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "structlog": {
                "()": structlog.stdlib.ProcessorFormatter,
                "processors": [
                    structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                    structlog.processors.JSONRenderer(sort_keys=True),
                ],
                "foreign_pre_chain": [
                    AddApplicationFields("example"),
                ],
            }
        },
        "handlers": {
            "queue": {
                "class": "logging.handlers.QueueHandler",
                "queue": queue.Queue(),
            },
            "output": {
                "class": "logging.StreamHandler",
                "formatter": "structlog",
            },
        },
        "loggers": {
            "litestar": {
                "handlers": ["queue"],
                "propagate": False,
            }
        },
    }

    try:
        logging.config.dictConfig(config)
        logger = logging.getLogger("litestar")

        queue_handler = cast("logging.handlers.QueueHandler", logger.handlers[0])
        logging_handlers = cast("dict[str, logging.Handler]", logging._handlers)  # pyright: ignore[reportAttributeAccessIssue]

        output_handler = logging_handlers["output"]
        listener = logging.handlers.QueueListener(queue_handler.queue, output_handler)
        setattr(queue_handler, "listener", listener)

        granian_config = build_logging_config(None, logger=logger)
        assert granian_config is not None

        payload = granian_config["formatters"]["generic"]["payload"]
        reconstructed = pickle.loads(base64.b64decode(payload.encode("ascii")))  # ruff: ignore[suspicious-pickle-usage]

        def _check_no_live_state(obj: Any, visited: set[int] | None = None) -> None:
            if visited is None:
                visited = set()
            if id(obj) in visited:
                return
            visited.add(id(obj))

            if isinstance(obj, list):
                assert type(obj) is list
                for item in obj:
                    _check_no_live_state(item, visited)
            elif isinstance(obj, dict):
                assert type(obj) is dict
                for v in obj.values():
                    _check_no_live_state(v, visited)

            type_name = type(obj).__name__
            assert type_name not in (
                "ConvertingList",
                "DictConfigurator",
                "QueueHandler",
                "QueueListener",
                "StreamHandler",
                "RLock",
            )

        _check_no_live_state(reconstructed.__dict__)
        assert json.loads(reconstructed.format(_record()))["application"] == "example"
    finally:
        handlers_dict = cast("dict[str, logging.Handler]", getattr(logging, "_handlers", {}))
        handlers_dict.pop("output", None)
        handlers_dict.pop("queue", None)
        logging.getLogger("litestar").handlers.clear()


def _run_with_dict_config(dict_config: dict[str, Any]) -> dict[str, Any]:
    logger = logging.getLogger("litestar")
    root_logger = logging.getLogger()
    previous_handlers = list(logger.handlers)
    previous_propagate = logger.propagate
    previous_root_handlers = list(root_logger.handlers)
    handlers_dict = cast("dict[str, logging.Handler]", getattr(logging, "_handlers", {}))
    previous_named_handlers = {
        name: handlers_dict[name] for name in ("console", "queue_listener") if name in handlers_dict
    }
    try:
        logging.config.dictConfig(dict_config)
        granian_config = build_logging_config(None, logger=logger)
        assert granian_config is not None
        return granian_config
    finally:
        seen_listeners: set[int] = set()
        for handler in (*logger.handlers, *root_logger.handlers):
            listener = getattr(handler, "listener", None)
            if listener is not None and id(listener) not in seen_listeners:
                seen_listeners.add(id(listener))
                atexit.unregister(listener.stop)
                if getattr(listener, "_thread", None) is not None:
                    listener.stop()
        logger.handlers = previous_handlers
        logger.propagate = previous_propagate
        root_logger.handlers = previous_root_handlers
        for name in ("console", "queue_listener"):
            if name in previous_named_handlers:
                handlers_dict[name] = previous_named_handlers[name]
            else:
                handlers_dict.pop(name, None)


def test_logging_config_custom_formatter_detaches_converting_containers() -> None:
    dict_config: dict[str, Any] = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "standard": {
                "()": MetadataFormatter,
                "metadata": {"env": "prod"},
                "tags": ["api", "edge"],
            }
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "standard",
            }
        },
        "loggers": {
            "litestar": {
                "handlers": ["console"],
                "propagate": False,
            }
        },
    }

    granian_config = _run_with_dict_config(dict_config)
    reconstructed = cast("MetadataFormatter", _configured_formatter(granian_config["formatters"]["generic"]))

    assert reconstructed.format(_record()) == "prod::api,edge::WARNING::served request"
    assert type(reconstructed.metadata) is dict
    assert type(reconstructed.tags) is list


@pytest.mark.skipif(sys.version_info < (3, 12), reason="dictConfig formatter defaults require Python 3.12+")
def test_logging_config_formatter_with_defaults_detaches_converting_dict() -> None:
    dict_config: dict[str, Any] = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "standard": {
                "format": "%(env)s::%(levelname)s::%(message)s",
                "defaults": {"env": "prod"},
            }
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "standard",
            }
        },
        "loggers": {
            "litestar": {
                "handlers": ["console"],
                "propagate": False,
            }
        },
    }

    granian_config = _run_with_dict_config(dict_config)
    reconstructed = _configured_formatter(granian_config["formatters"]["generic"])

    assert reconstructed.format(_record()) == "prod::WARNING::served request"
    assert type(getattr(reconstructed._style, "_defaults", None)) is dict


def test_config_fallback_respects_propagate_and_root_fallback() -> None:
    no_propagate = SimpleNamespace(
        formatters={"root_fmt": {"()": PrefixFormatter, "prefix": "root"}},
        handlers={"root_h": {"formatter": "root_fmt"}},
        loggers={"litestar": {"handlers": [], "propagate": False}},
        root={"handlers": ["root_h"]},
    )
    propagating = SimpleNamespace(
        formatters={"root_fmt": {"()": PrefixFormatter, "prefix": "root"}},
        handlers={
            "null_h": {"class": "logging.NullHandler"},
            "root_h": {"formatter": "root_fmt"},
        },
        loggers={"litestar": {"handlers": ["null_h"], "propagate": True}},
        root={"handlers": ["root_h"]},
    )
    logger = _new_logger()
    logger.propagate = False

    assert build_logging_config(no_propagate, logger=logger) is None
    config = build_logging_config(propagating, logger=logger)
    assert config is not None
    assert _configured_formatter(config["formatters"]["generic"]).format(_record()) == "root::warning::served request"


def test_struct_logging_config_unwraps_standard_lib_logging_config() -> None:
    struct_config = SimpleNamespace(
        standard_lib_logging_config=SimpleNamespace(
            formatters={"standard": {"()": PrefixFormatter, "prefix": "wrapped"}},
            handlers={"console": {"formatter": "standard"}},
            loggers={"litestar": {"handlers": ["console"], "propagate": False}},
            root={"handlers": []},
        )
    )
    logger = _new_logger()
    logger.propagate = False

    config = build_logging_config(struct_config, logger=logger)

    assert config is not None
    assert _configured_formatter(config["formatters"]["generic"]).format(_record()) == (
        "wrapped::warning::served request"
    )


def test_null_and_test_capture_handlers_are_ignored_on_root_logger() -> None:
    unpicklable = StreamBoundFormatter(stream=io.TextIOWrapper(io.BytesIO(), encoding="utf-8"))
    null_handler = logging.NullHandler()
    null_handler.setFormatter(unpicklable)

    pytest_handler_type = type("LogCaptureHandler", (logging.StreamHandler,), {"__module__": "_pytest.logging"})
    pytest_handler = pytest_handler_type()
    pytest_handler.setFormatter(unpicklable)

    unittest_handler_type = type("_CapturingHandler", (logging.Handler,), {"__module__": "unittest._log"})
    unittest_handler = unittest_handler_type()
    unittest_handler.setFormatter(PrefixFormatter(prefix="unittest"))

    root = logging.RootLogger(logging.INFO)
    root.handlers = [null_handler, pytest_handler, unittest_handler]
    logger = _new_logger()
    logger.parent = root
    logger.propagate = True

    assert build_logging_config(None, logger=logger) is None


def test_real_root_handler_after_ignored_capture_handlers_is_discovered() -> None:
    pytest_handler_type = type("LogCaptureHandler", (logging.StreamHandler,), {"__module__": "_pytest.logging"})
    pytest_handler = pytest_handler_type()
    pytest_handler.setFormatter(StreamBoundFormatter(stream=io.TextIOWrapper(io.BytesIO(), encoding="utf-8")))

    app_handler = logging.StreamHandler()
    app_handler.setFormatter(PrefixFormatter(prefix="app-root"))

    root = logging.RootLogger(logging.INFO)
    root.handlers = [pytest_handler, app_handler]
    logger = _new_logger()
    logger.parent = root
    logger.propagate = True

    config = build_logging_config(None, logger=logger)

    assert config is not None
    assert _configured_formatter(config["formatters"]["generic"]).format(_record()) == (
        "app-root::warning::served request"
    )


def test_formatter_referencing_std_stream_reconstructs_cleanly() -> None:
    if not isinstance(sys.__stderr__, io.TextIOWrapper):
        pytest.skip("requires standard TextIOWrapper stream")
    logger, _ = _logger_with_handler(StreamBoundFormatter(stream=sys.__stderr__))

    config = build_logging_config(None, logger=logger)

    assert config is not None
    reconstructed = cast("StreamBoundFormatter", _configured_formatter(config["formatters"]["generic"]))
    assert reconstructed.stream is sys.__stderr__
    assert reconstructed.format(_record()) == "stream::warning::served request"


def test_formatter_referencing_non_std_text_io_wrapper_fails_actionably() -> None:
    logger, _ = _logger_with_handler(StreamBoundFormatter(stream=io.TextIOWrapper(io.BytesIO(), encoding="utf-8")))

    with pytest.raises(FormatterSetupError, match="TextIOWrapper"):
        build_logging_config(None, logger=logger)


def test_load_serialized_formatter_rejects_objects_without_format() -> None:
    payload = base64.b64encode(pickle.dumps({"not": "a formatter"})).decode("ascii")

    with pytest.raises(TypeError, match="format"):
        load_serialized_formatter(payload)


def test_resolve_std_stream_rejects_arbitrary_sys_attributes() -> None:
    with pytest.raises(ValueError, match="Unsupported stdio stream"):
        _resolve_std_stream("modules")

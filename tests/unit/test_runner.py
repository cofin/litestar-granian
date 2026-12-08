from __future__ import annotations

import os
import socket
import sys
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import granian._granian
import granian.cli
import pytest
from granian.server.mp import MPServer
from granian.server.mt import MTServer
from watchfiles import Change

from litestar_granian._runner import (
    _configure_server,
    _load_patterns,
    _probe_granian_compatibility,
    _ReloadPatternFilter,
)


def test_reload_filter_matches_litestar_uvicorn_include_and_exclude_globs() -> None:
    reload_filter = _ReloadPatternFilter(
        includes=("*.html",),
        excludes=("*.tmp", "ignored/*"),
    )

    assert reload_filter(Change.modified, str(Path("/app/module.py")))
    assert reload_filter(Change.modified, str(Path("/app/template.html")))
    assert not reload_filter(Change.modified, str(Path("/app/notes.txt")))
    assert not reload_filter(Change.modified, str(Path("/app/module.tmp")))
    assert not reload_filter(Change.modified, str(Path("/app/ignored/module.py")))


def test_reload_filter_ignores_empty_patterns() -> None:
    reload_filter = _ReloadPatternFilter(
        includes=("*.html", ""),
        excludes=("*.tmp", ""),
    )

    assert reload_filter(Change.modified, str(Path("/app/module.py")))
    assert reload_filter(Change.modified, str(Path("/app/template.html")))
    assert not reload_filter(Change.modified, str(Path("/app/module.tmp")))


def test_reload_filter_excludes_relative_and_symlinked_directories(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    excluded = tmp_path / "ignored"
    nested = excluded / "sub"
    nested.mkdir(parents=True)
    target = nested / "module.py"
    target.write_text("x = 1")
    monkeypatch.chdir(tmp_path)

    reload_filter = _ReloadPatternFilter(excludes=("ignored",))
    assert not reload_filter(Change.modified, "ignored/sub/module.py")

    if sys.platform != "win32":
        symlink_dir = tmp_path / "link_ignored"
        symlink_dir.symlink_to(excluded)
        assert not reload_filter(Change.modified, str(symlink_dir / "sub" / "module.py"))


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, ()),
        ('["*.html", "*.css"]', ("*.html", "*.css")),
    ],
)
def test_load_patterns_parses_valid_json_lists(
    monkeypatch: pytest.MonkeyPatch,
    raw: str | None,
    expected: tuple[str, ...],
) -> None:
    if raw is None:
        monkeypatch.delenv("TEST_PATTERNS", raising=False)
    else:
        monkeypatch.setenv("TEST_PATTERNS", raw)

    assert _load_patterns("TEST_PATTERNS") == expected


@pytest.mark.parametrize("raw", ['"not-a-list"', "[1, 2]", '{"a": "b"}'])
def test_load_patterns_rejects_non_string_lists(monkeypatch: pytest.MonkeyPatch, raw: str) -> None:
    monkeypatch.setenv("TEST_PATTERNS", raw)

    with pytest.raises(ValueError, match="JSON list of strings"):
        _load_patterns("TEST_PATTERNS")


@pytest.mark.skipif(sys.platform == "win32", reason="inherited file descriptors are POSIX-only")
@pytest.mark.parametrize(("base_cls", "expects_sso"), [(MPServer, True), (MTServer, False)])
def test_configure_server_only_retains_sso_on_mp_server(
    monkeypatch: pytest.MonkeyPatch,
    base_cls: type[Any],
    expects_sso: bool,
) -> None:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(16)
        fd = listener.fileno()
        holder = MagicMock()
        holder.get_fd.return_value = fd
        monkeypatch.setattr(granian._granian, "SocketHolder", MagicMock(return_value=holder))
        monkeypatch.setenv("LITESTAR_GRANIAN_FILE_DESCRIPTOR", str(fd))
        monkeypatch.delenv("LITESTAR_GRANIAN_RELOAD_INCLUDES", raising=False)
        monkeypatch.delenv("LITESTAR_GRANIAN_RELOAD_EXCLUDES", raising=False)

        class FakeServer(base_cls):  # type: ignore[misc]
            def __init__(self) -> None:
                self.backlog = 128

        stub_cli = SimpleNamespace(Server=FakeServer)
        _configure_server(stub_cli)
        server = stub_cli.Server()
        server._init_shared_socket()
        try:
            assert server._sfd == fd
            assert os.get_inheritable(fd) is True
            assert hasattr(server, "_sso") is expects_sso
        finally:
            sso = getattr(server, "_sso", None)
            if sso is not None:
                sso.detach()


def test_probe_passes_against_the_installed_granian_release() -> None:
    _probe_granian_compatibility(granian.cli)


def test_probe_fails_when_entrypoint_is_missing() -> None:
    stub = SimpleNamespace(Server=granian.cli.Server)  # pyright: ignore[reportPrivateImportUsage]

    with pytest.raises(SystemExit) as exc_info:
        _probe_granian_compatibility(stub)

    message = str(exc_info.value)
    assert "granian.cli.entrypoint is missing" in message
    assert version("granian") in message
    assert "granian==2.8.*" in message
    assert "--fd/--reload-include/--reload-exclude" in message


def test_probe_fails_when_server_no_longer_exposes_init_shared_socket() -> None:
    stub = SimpleNamespace(entrypoint=granian.cli.entrypoint, Server=type("StubServer", (), {}))

    with pytest.raises(SystemExit) as exc_info:
        _probe_granian_compatibility(stub)

    assert "StubServer._init_shared_socket is missing" in str(exc_info.value)


def test_probe_fails_when_socket_holder_signature_is_incompatible(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(granian._granian, "SocketHolder", lambda: None)

    with pytest.raises(SystemExit) as exc_info:
        _probe_granian_compatibility(granian.cli)

    assert "granian._granian.SocketHolder no longer accepts (" in str(exc_info.value)


def test_probe_fails_when_socket_holder_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr("granian._granian.SocketHolder")

    with pytest.raises(SystemExit) as exc_info:
        _probe_granian_compatibility(granian.cli)

    assert "granian._granian.SocketHolder is missing" in str(exc_info.value)

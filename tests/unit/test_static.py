from __future__ import annotations

import logging
from enum import StrEnum
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from litestar_granian.static import resolve_static_mounts


class StaticPlacement(StrEnum):
    """Mirror the provider's str-Enum discriminator so ``==`` comparison is exercised."""

    NATIVE = "native"
    ASGI = "asgi"


class StaticProvider:
    def __init__(self, config: Any) -> None:
        self.config = config

    def get_static_server_config(self) -> Any:
        return self.config


def _mount(directory: Path, route: str = "/assets", directory_index: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(route=route, directory=directory, directory_index=directory_index)


def _config(*mounts: Any, fallback_reason: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(mounts=mounts, fallback_reason=fallback_reason)


def _placement_config(placement: Any, *mounts: Any, reason: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(placement=placement, mounts=mounts, reason=reason)


def _app(*plugins: Any, path: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(plugins=plugins, path=path)


def test_valid_structural_provider_is_selected(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("ok")

    selection = resolve_static_mounts(_app(StaticProvider(_config(_mount(assets)))), static_mode="auto")

    assert selection is not None
    assert selection.routes == ("/assets",)
    assert selection.mounts == (assets,)
    assert selection.directory_index is None


def test_explicit_mounts_bypass_provider_discovery(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    provider = MagicMock()
    provider.get_static_server_config.side_effect = AssertionError("provider must not be called")

    selection = resolve_static_mounts(
        _app(provider),
        static_mode="auto",
        explicit_routes=("/manual",),
        explicit_mounts=(assets,),
        explicit_directory_index="index.html",
    )

    assert selection is not None
    assert selection.routes == ("/manual",)
    provider.get_static_server_config.assert_not_called()


@pytest.mark.parametrize(
    "plugins",
    [
        (),
        (StaticProvider(_config()), StaticProvider(_config())),
    ],
)
def test_missing_or_multiple_providers_fall_back_once(
    plugins: tuple[Any, ...],
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="litestar_granian.static"):
        selection = resolve_static_mounts(_app(*plugins), static_mode="auto")

    assert selection is None
    assert len(caplog.records) == 1


@pytest.mark.parametrize(
    "config_factory",
    [
        lambda directory: _config(_mount(directory), fallback_reason="SSR owns assets"),
        lambda directory: _config(_mount(directory, route="assets")),
        lambda directory: _config(_mount(directory.parent / "missing")),
        lambda directory: _config(_mount(directory.parent / "empty")),
        lambda directory: _config(_mount(directory, directory_index=".")),
        lambda directory: _config(_mount(directory, directory_index="..")),
        lambda directory: _config(_mount(directory, directory_index="sub/index.html")),
        lambda directory: _config(_mount(directory, directory_index="sub\\index.html")),
        lambda directory: _config(_mount(directory, directory_index="")),
        lambda _directory: _config(SimpleNamespace(route="/assets", directory=123, directory_index=None)),
        lambda directory: _config(
            _mount(directory, route="/a", directory_index="index.html"),
            _mount(directory, route="/b", directory_index="home.html"),
        ),
        lambda _directory: SimpleNamespace(mounts="not-a-sequence", fallback_reason=None),
        lambda _directory: _placement_config(StaticPlacement.ASGI, reason=None),
        lambda _directory: _placement_config("sidecar", reason=None),
        lambda directory: SimpleNamespace(
            placement=StaticPlacement.NATIVE,
            mounts=(_mount(directory),),
            fallback_reason="dual signal owns assets",
        ),
    ],
)
def test_ineligible_provider_falls_back_once(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    config_factory: Any,
) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("ok")
    (tmp_path / "empty").mkdir()

    with caplog.at_level(logging.INFO, logger="litestar_granian.static"):
        selection = resolve_static_mounts(
            _app(StaticProvider(config_factory(assets))),
            static_mode="auto",
        )

    assert selection is None
    assert [record.getMessage() for record in caplog.records] == ["Using Litestar for static files"]


def test_placement_native_is_selected(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("ok")

    config = _placement_config(StaticPlacement.NATIVE, _mount(assets))
    selection = resolve_static_mounts(_app(StaticProvider(config)), static_mode="auto")

    assert selection is not None
    assert selection.routes == ("/assets",)
    assert selection.mounts == (assets,)
    assert selection.directory_index is None


def test_static_mode_off_skips_provider_discovery() -> None:
    provider = MagicMock()
    provider.get_static_server_config.side_effect = AssertionError("provider must not be called")

    assert resolve_static_mounts(_app(provider), static_mode="off") is None
    provider.get_static_server_config.assert_not_called()


def test_explicit_mounts_reject_mismatched_route_and_mount_counts(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="counts must match"):
        resolve_static_mounts(
            _app(),
            static_mode="off",
            explicit_routes=("/one", "/two"),
            explicit_mounts=(tmp_path,),
        )


class RaisingProvider:
    def get_static_server_config(self) -> Any:
        raise KeyError("boom")


def test_provider_raising_unexpected_exception_degrades_to_fallback(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="litestar_granian.static"):
        selection = resolve_static_mounts(_app(RaisingProvider()), static_mode="auto")

    assert selection is None
    assert len(caplog.records) == 1
    assert [record.getMessage() for record in caplog.records] == ["Using Litestar for static files"]


def test_fallback_reason_is_logged_once_without_console_output(
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = _placement_config(StaticPlacement.ASGI, reason="SSR owns assets")

    with caplog.at_level(logging.INFO, logger="litestar_granian.static"):
        selection = resolve_static_mounts(_app(StaticProvider(config)), static_mode="auto")

    assert selection is None
    assert [record.getMessage() for record in caplog.records] == ["Using Litestar for static files"]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


@pytest.mark.parametrize("prefix", ["/sub", "/sub/", "sub", "/api/v1"])
def test_subpath_url_path_prefix_falls_back_without_calling_provider(
    prefix: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    provider = MagicMock()
    provider.get_static_server_config.side_effect = AssertionError("provider must not be called")

    with caplog.at_level(logging.DEBUG, logger="litestar_granian.static"):
        selection = resolve_static_mounts(_app(provider), static_mode="auto", url_path_prefix=prefix)

    assert selection is None
    provider.get_static_server_config.assert_not_called()
    assert [r.getMessage() for r in caplog.records if r.levelno == logging.INFO] == ["Using Litestar for static files"]
    assert any("url_path_prefix" in r.getMessage() for r in caplog.records if r.levelno == logging.DEBUG)


@pytest.mark.parametrize("prefix", [None, "", "/", "///", "   "])
def test_root_url_path_prefix_allows_provider_discovery(tmp_path: Path, prefix: str | None) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("ok")

    selection = resolve_static_mounts(
        _app(StaticProvider(_config(_mount(assets))), path="/"),
        static_mode="auto",
        url_path_prefix=prefix,
    )

    assert selection is not None
    assert selection.routes == ("/assets",)
    assert selection.mounts == (assets,)


@pytest.mark.parametrize("app_path", ["/sub", "/api/v1"])
def test_subpath_app_path_falls_back_without_calling_provider(
    app_path: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    provider = MagicMock()
    provider.get_static_server_config.side_effect = AssertionError("provider must not be called")

    with caplog.at_level(logging.DEBUG, logger="litestar_granian.static"):
        selection = resolve_static_mounts(_app(provider, path=app_path), static_mode="auto")

    assert selection is None
    provider.get_static_server_config.assert_not_called()
    assert [r.getMessage() for r in caplog.records if r.levelno == logging.INFO] == ["Using Litestar for static files"]
    assert any("app.path" in r.getMessage() for r in caplog.records if r.levelno == logging.DEBUG)


def test_explicit_mounts_bypass_subpath_fallback(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    provider = MagicMock()
    provider.get_static_server_config.side_effect = AssertionError("provider must not be called")

    selection = resolve_static_mounts(
        _app(provider, path="/sub"),
        static_mode="auto",
        explicit_routes=("/sub/assets",),
        explicit_mounts=(assets,),
        url_path_prefix="/sub",
    )

    assert selection is not None
    assert selection.routes == ("/sub/assets",)
    assert selection.mounts == (assets,)
    provider.get_static_server_config.assert_not_called()

"""Example static-file provider plugin for native Granian serving."""

from dataclasses import dataclass
from pathlib import Path

from litestar import Litestar, get
from litestar.plugins import InitPlugin

from litestar_granian import GranianPlugin


@dataclass(frozen=True)
class StaticMount:
    """One native static-file route and directory pair."""

    route: str
    directory: Path
    directory_index: str | None = None


@dataclass(frozen=True)
class StaticServerConfig:
    """Configuration returned by a static-file provider plugin."""

    mounts: tuple[StaticMount, ...]
    placement: str = "native"
    reason: str | None = None


class StaticProviderPlugin(InitPlugin):
    """Expose a static directory to GranianPlugin automatic discovery."""

    @staticmethod
    def get_static_server_config() -> StaticServerConfig:
        """Return native static mount configuration for this application."""
        return StaticServerConfig(
            mounts=(
                StaticMount(
                    route="/assets",
                    directory=Path(__file__).parent / "static",
                    directory_index="index.html",
                ),
            )
        )


@get("/")
async def hello() -> dict[str, str]:
    """Return a minimal JSON greeting."""
    return {"hello": "world"}


app = Litestar(
    route_handlers=[hello],
    plugins=[GranianPlugin(static="auto"), StaticProviderPlugin()],
)

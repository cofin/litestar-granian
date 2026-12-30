"""Example proxy-header configuration for Litestar behind a reverse proxy."""

from granian.utils.proxies import wrap_asgi_with_proxy_headers
from litestar import Litestar, Request, get
from litestar.middleware import DefineMiddleware

from litestar_granian import GranianPlugin


@get("/")
async def client_info(request: Request) -> dict[str, str]:
    """Return the resolved client address and URL scheme."""
    return {
        "client": request.client.host if request.client is not None else "",
        "scheme": request.url.scheme,
    }


app = Litestar(
    route_handlers=[client_info],
    plugins=[GranianPlugin()],
    middleware=[DefineMiddleware(wrap_asgi_with_proxy_headers, trusted_hosts=["127.0.0.1"])],
)

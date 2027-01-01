<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/litestar-org/litestar-granian/main/docs/assets/banner-inline-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/litestar-org/litestar-granian/main/docs/assets/banner-inline-light.svg">
  <img alt="Litestar Granian" src="https://raw.githubusercontent.com/litestar-org/litestar-granian/main/docs/assets/banner-inline-light.svg" width="520">
</picture>

<p><strong>Run Litestar apps on Granian's Rust ASGI server with HTTP/2, WebSockets, native static files, and free-threaded Python.</strong></p>

[![PyPI](https://img.shields.io/pypi/v/litestar-granian)](https://pypi.org/project/litestar-granian/)
[![Python](https://img.shields.io/pypi/pyversions/litestar-granian)](https://pypi.org/project/litestar-granian/)
[![License](https://img.shields.io/pypi/l/litestar-granian)](https://github.com/litestar-org/litestar-granian/blob/main/LICENSE)
[![Docs](https://img.shields.io/badge/docs-litestar--granian-1d4ed8)](https://litestar-org.github.io/litestar-granian/)

[Documentation](https://litestar-org.github.io/litestar-granian/) · [Quickstart](https://litestar-org.github.io/litestar-granian/getting-started/quickstart.html) · [CLI Reference](https://litestar-org.github.io/litestar-granian/reference/cli.html) · [Discord](https://discord.gg/litestar)

</div>

`litestar-granian` swaps the `litestar run` server backend to [Granian](https://github.com/emmett-framework/granian) while keeping Litestar's CLI flags, environment variables, and plugin lifespans intact.

## Install

```bash
pip install litestar-granian
```

On Litestar 3, install `litestar[granian]` to include the CLI. Optional event loop extras: `uvloop`, `rloop`, `winloop`, and `zuvloop`.

## Quickstart

Save as `example.py`:

<!-- quickstart-app:start -->
```python
from litestar import Litestar, get

from litestar_granian import GranianPlugin


@get("/")
async def hello() -> dict[str, str]:
    return {"hello": "world"}


app = Litestar(route_handlers=[hello], plugins=[GranianPlugin()])
```
<!-- quickstart-app:end -->

Start the server:

```bash
litestar --app example:app run
```

## What It Handles

- Replaces `litestar run` with Granian's Rust HTTP/1, HTTP/2, and WebSocket server while keeping `LITESTAR_*` flags and environment variables ([CLI Reference](https://litestar-org.github.io/litestar-granian/reference/cli.html)).
- Supervises the Granian worker process group so `server_lifespan` hooks run once in the parent and `SIGINT`/`SIGTERM` shut workers down cleanly ([Deployment & TLS](https://litestar-org.github.io/litestar-granian/guides/deployment.html)).
- Reconstructs Litestar's active standard, JSON, or `structlog` formatter inside workers, or accepts an explicit `--log-config` ([Logging & Metrics](https://litestar-org.github.io/litestar-granian/guides/logging-and-metrics.html)).
- Serves static asset directories directly from Granian via `--static-path-mount` or `GranianPlugin(static="auto")` ([Static Files](https://litestar-org.github.io/litestar-granian/guides/static-files.html)).
- Supports `asyncio`, `uvloop`, `rloop`, `winloop`, and `zuvloop` across Python 3.11 to 3.15, including free-threaded `3.14t` and `3.15t` builds ([Configuration & Runtime](https://litestar-org.github.io/litestar-granian/guides/configuration.html)).

## License & Contributing

See the [Contribution Guide](https://litestar-org.github.io/litestar-granian/contribution-guide.html) for local setup and testing, and [Troubleshooting](https://litestar-org.github.io/litestar-granian/guides/troubleshooting.html) for common startup fixes. Distributed under the [MIT License](https://github.com/litestar-org/litestar-granian/blob/main/LICENSE).

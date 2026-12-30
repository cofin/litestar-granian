<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/cofin/litestar-granian/main/docs/assets/banner-inline-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/cofin/litestar-granian/main/docs/assets/banner-inline-light.svg">
  <img alt="Litestar Granian" src="https://raw.githubusercontent.com/cofin/litestar-granian/main/docs/assets/banner-inline-light.svg" width="520">
</picture>

<p><strong>Granian HTTP and WebSocket server plugin for Litestar applications.</strong></p>

[![PyPI](https://img.shields.io/pypi/v/litestar-granian)](https://pypi.org/project/litestar-granian/)
[![Python](https://img.shields.io/pypi/pyversions/litestar-granian)](https://pypi.org/project/litestar-granian/)
[![License](https://img.shields.io/pypi/l/litestar-granian)](https://github.com/cofin/litestar-granian/blob/main/LICENSE)
[![Docs](https://img.shields.io/badge/docs-litestar--granian-1d4ed8)](https://cofin.github.io/litestar-granian/)

[Documentation](https://cofin.github.io/litestar-granian/) · [Quickstart](https://cofin.github.io/litestar-granian/getting-started/quickstart.html) · [Configuration](https://cofin.github.io/litestar-granian/guides/configuration.html) · [Deployment](https://cofin.github.io/litestar-granian/guides/deployment.html) · [CLI Reference](https://cofin.github.io/litestar-granian/reference/cli.html) · [Plugin API](https://cofin.github.io/litestar-granian/reference/plugin.html)

</div>

`litestar-granian` runs [Litestar](https://litestar.dev/) applications on [Granian](https://github.com/emmett-framework/granian)'s Rust HTTP/1, HTTP/2, and WebSocket runtime through the standard `litestar run` CLI. A supervised parent process manages `server_lifespan` hooks, forwards OS signals across the Granian worker group, bridges Litestar's active log formatters, and promotes static asset directories to Granian's native file server.

## Install

```bash
uv add litestar-granian
```

Or with `pip`:

```bash
pip install litestar-granian
```

Litestar 2 includes the CLI dependencies automatically. On Litestar 3, also install `litestar[cli]` (for example `uv add "litestar[cli]" litestar-granian`) to run `litestar run`.

Install an optional event loop extra when needed (`uvloop`, `rloop`, `winloop`, or `zuvloop`):

```bash
uv add "litestar-granian[uvloop]"
```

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

Start the server with `litestar run`:

```bash
litestar --app example:app run
```

## Capabilities

| Area | Overview |
| --- | --- |
| **Drop-In `litestar run`** | Replaces Litestar's `run` command with Granian's HTTP/1, HTTP/2, and WebSocket server while keeping `LITESTAR_*` flags and environment variables. |
| **Process Supervision** | Runs `server_lifespan` context managers once in the parent process and forwards `SIGINT`/`SIGTERM` cleanly across the Granian worker process group. |
| **Log Formatter Bridge** | Reconstructs Litestar's active standard, JSON, or `structlog` formatters inside Granian workers, or accepts an explicit `--log-config` override. |
| **Native Static Files** | Serves static asset directories directly from Granian via `--static-path-mount` or automatic `GranianPlugin(static="auto")` discovery. |
| **Event Loops & Runtimes** | Supports `asyncio`, `uvloop`, `rloop`, `winloop`, and `zuvloop` across Python 3.11–3.15, including free-threaded `3.14t` and `3.15t` builds. |

## Documentation

- **[Getting Started & Quickstart](https://cofin.github.io/litestar-granian/getting-started/quickstart.html)** — installation, first server run, and migration notes (`v0.19` and `v0.16`).
- **[Configuration & Runtime](https://cofin.github.io/litestar-granian/guides/configuration.html)** — bindings, workers, runtime threads, HTTP/2, reload, and event loops.
- **[Logging & Metrics](https://cofin.github.io/litestar-granian/guides/logging-and-metrics.html)** — automatic formatter matching, custom log configs, and Prometheus metrics.
- **[Static Files](https://cofin.github.io/litestar-granian/guides/static-files.html)** — native Rust static asset mounts and SPA index rewrites.
- **[Deployment & TLS](https://cofin.github.io/litestar-granian/guides/deployment.html)** — containers, Kubernetes, systemd, reverse proxies, Unix sockets, TLS, and mTLS.
- **[Troubleshooting](https://cofin.github.io/litestar-granian/guides/troubleshooting.html)** — common startup errors, causes, and fixes.
- **[API & CLI Reference](https://cofin.github.io/litestar-granian/reference/)** — `GranianPlugin` API, `litestar run` CLI options, and compatibility notes.

## Contributing & License

Contributions are welcome; see the [Contribution Guide](https://cofin.github.io/litestar-granian/contribution-guide.html) for local environment setup, testing, and release workflow. Distributed under the [MIT License](https://github.com/cofin/litestar-granian/blob/main/LICENSE).

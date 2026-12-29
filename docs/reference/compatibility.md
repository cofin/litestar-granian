# Compatibility & Behaviour

## Package Requirements

`litestar-granian` requires Python `>= 3.11`, Litestar `>= 2.25.0` (including Litestar 3.0), and Granian `>= 2.8.10, < 3`. Its public runtime API exports:

- [`litestar_granian.GranianPlugin`](plugin.md#litestar_granian.GranianPlugin)
- [`litestar_granian.__project__`](plugin.md#litestar_granian.__project__)
- [`litestar_granian.__version__`](plugin.md#litestar_granian.__version__)

## CLI Aliases

The plugin owns Litestar's `run` compatibility surface. It preserves Litestar option aliases when they describe the same setting and forwards Granian-native option names to the child process group.

| Litestar-Compatible or Plugin Alias | Granian Setting |
| --- | --- |
| `--web-concurrency` or `--wc` | `--workers` |
| `--unix-domain-socket` | `--uds` |
| `--ssl-certfile` | `--ssl-certificate` |
| `--reload-dir` | `--reload-paths` |
| `--granian-access-log` or `--granian-no-access-log` | `--access-log` or `--no-access-log` |
| `--granian-access-log-fmt` | `--access-log-fmt` |

## Environment Precedence

Shared settings accept both environment variable namespaces. An explicit command-line flag always wins; otherwise `LITESTAR_*` takes precedence over the equivalent `GRANIAN_*` variable. For example, `LITESTAR_PORT` takes precedence over `GRANIAN_PORT`.

The generated [CLI Reference](cli.md) lists the accepted environment variables alongside each option.

## Optional Extras

The base package installs `rich` and `rich-click` so `litestar run` works on both Litestar 2.25+ and Litestar 3.0 without pulling in `uvicorn` or optional event loops. The `cli` extra installs `litestar[cli]` when full Litestar CLI extras are needed, and the `rloop`, `uvloop`, and `winloop` extras install the matching Granian event-loop integration. Install only the loop being validated and pass its explicit `--loop` value when testing it. `--loop auto` remains the default.

Changelog
=========

All notable changes to ``litestar-granian`` are documented in this file.

0.20.0
------

Changed
~~~~~~~

- Aligned ``litestar_granian._cli_compat.LitestarCLIPrimitives`` with Litestar 3's public ``litestar.cli`` exports (``LitestarEnv``, ``create_ssl_files``, and ``show_app_info``), removed ``litestar.cli.commands.core`` imports, replaced ``CommaSplittedPath``, ``isatty``, and ``console`` imports with local helpers, and entered CLI plugin ``server_lifespan`` hooks directly from ``app.plugins.cli`` (`#108 <https://github.com/litestar-org/litestar-granian/pull/108>`_).
- Bumped ``amannn/action-semantic-pull-request`` from ``6.1.4`` to ``6.1.5`` in GitHub Actions workflows (`#106 <https://github.com/litestar-org/litestar-granian/pull/106>`_).

Fixed
~~~~~

- Synced ``LitestarEnv.host`` and ``LitestarEnv.port`` before entering CLI plugin server lifespans in ``litestar_granian.cli._run_supervised`` alongside ``LITESTAR_APP``, ``LITESTAR_HOST``, and ``LITESTAR_PORT`` (`#108 <https://github.com/litestar-org/litestar-granian/pull/108>`_).
- Made ``GranianPlugin(static="auto")`` fall back to Litestar static routing in ``resolve_static_mounts`` when mounted under a non-root URL sub-path via ``--url-path-prefix``, ``GRANIAN_URL_PATH_PREFIX``, or ``Litestar(path=...)``, while keeping explicit ``--static-path-route`` and ``--static-path-mount`` options authoritative (`#105 <https://github.com/litestar-org/litestar-granian/pull/105>`_).

0.19.1
------

Added
~~~~~

- Added ``litestar_granian._cli_compat`` for progressive ``rich-click`` to ``click`` and ``rich`` to plain-text console selection, preferring public ``litestar.cli`` exports before falling back to ``litestar.cli._utils`` and ``litestar.cli.commands.core`` (`#104 <https://github.com/litestar-org/litestar-granian/pull/104>`_).

Changed
~~~~~~~

- Removed ``rich`` and ``rich-click`` from base package dependencies and moved them to the ``dev`` group, so bare installs stay free of CLI UI dependencies on Litestar 3.0 (`#104 <https://github.com/litestar-org/litestar-granian/pull/104>`_).
- Narrowed the ``cli`` optional extra from ``litestar[cli]>=2.25.0`` to ``click`` so installing ``litestar-granian[cli]`` on Litestar 2.25+ does not pull in ``uvicorn`` or optional event loops (`#104 <https://github.com/litestar-org/litestar-granian/pull/104>`_).

0.19.0
------

Added
~~~~~

- Added Granian ``3.0`` support (``granian[all]>=3.0.0``) and the ``zuvloop`` optional event-loop extra (`#99 <https://github.com/litestar-org/litestar-granian/pull/99>`_).
- Added ``--py-runtime`` (``asyncio``, ``trio``, ``tonio``, and ``tonio-colored``), ``--py-runtime-threads``, ``--backpressure-timeout``, ``--backpressure-response``, and repeatable ``--ssl-ciphers`` CLI options with ``GRANIAN_*`` environment variable support and TLS 1.3 cipher validation (`#99 <https://github.com/litestar-org/litestar-granian/pull/99>`_).
- Enabled ``--ws`` forwarding under ``--http 2`` for WebSockets over HTTP/2 (`#99 <https://github.com/litestar-org/litestar-granian/pull/99>`_).

Changed
~~~~~~~

- Migrated documentation from Zensical to Sphinx with the Shibuya theme, reStructuredText sources, grouped native ``.. option::`` CLI reference generation, doctree-based ``llms.txt`` and ``llms-full.txt`` exports, and trailing-slash redirect stubs (`#98 <https://github.com/litestar-org/litestar-granian/pull/98>`_).
- Updated ``--backpressure`` help text and documentation to reflect Granian ``3.0``'s per-worker request queue (`#99 <https://github.com/litestar-org/litestar-granian/pull/99>`_).
- Derived the remaining ``litestar run`` options from Granian's own CLI so new Granian options appear automatically; ``--help`` lists Litestar's options first and then Granian's order (`#102 <https://github.com/litestar-org/litestar-granian/pull/102>`_).

Removed
~~~~~~~

- Removed ``--task-impl`` to match Granian ``3.0``, the retired ``v0.16`` no-op compatibility switches (``--in-subprocess``, ``--no-subprocess``, ``--use-litestar-logger``, and ``--no-litestar-logger``), and non-ASGI threadpool flags (``--blocking-threads`` and ``--blocking-threads-idle-timeout``) (`#99 <https://github.com/litestar-org/litestar-granian/pull/99>`_).

Fixed
~~~~~

- Omitted ``--workers-kill-timeout`` from Granian child arguments on free-threaded Python builds where Granian raises ``ConfigurationError``, while preserving the parent supervisor hard-shutdown deadline (`#99 <https://github.com/litestar-org/litestar-granian/pull/99>`_).
- Removed unsupported ``GRANIAN_*`` environment variables (and ``GRANIAN_WORKERS_KILL_TIMEOUT`` on free-threaded Python) from the Granian child environment so stale variables do not fail startup (`#103 <https://github.com/litestar-org/litestar-granian/pull/103>`_).

0.18.1
------

Fixed
~~~~~

- Capped ``granian[all]`` and the ``rloop``, ``uvloop``, and ``winloop`` optional extras to ``>=2.8.10,<3`` so ``0.18.x`` installs resolve Granian ``2.8.x`` instead of Granian ``3.0`` (`#101 <https://github.com/litestar-org/litestar-granian/pull/101>`_).

0.18.0
------

Added
~~~~~

- Added dual compatibility for Litestar ``2.25+`` and Litestar ``3.0`` (`#96 <https://github.com/litestar-org/litestar-granian/pull/96>`_).
- Added ``-q``/``--quiet-console`` (``LITESTAR_QUIET_CONSOLE``) to ``run_command`` and exported ``LITESTAR_FORCE_DEBUG`` and ``LITESTAR_FORCE_PDB`` from CLI flags (`#96 <https://github.com/litestar-org/litestar-granian/pull/96>`_).
- Declared the ``cli`` optional extra (``litestar[cli]>=2.25.0``) (`#96 <https://github.com/litestar-org/litestar-granian/pull/96>`_).

Changed
~~~~~~~

- Raised minimum dependency versions to ``litestar>=2.25.0`` and ``granian[all]>=2.8.10`` (including the ``rloop``, ``uvloop``, and ``winloop`` extras) and added ``rich>=13.0.0`` and ``rich-click>=1.9`` to base dependencies so ``litestar run`` works on Litestar ``3.0`` without pulling in ``uvicorn`` or optional event loops (`#96 <https://github.com/litestar-org/litestar-granian/pull/96>`_).
- Removed ``__slots__`` from ``GranianPlugin`` to remain compatible with Litestar ``3.0``'s unslotted ``CLIPlugin`` base class (`#96 <https://github.com/litestar-org/litestar-granian/pull/96>`_).
- Removed the deleted ``litestar.contrib.prometheus`` module check from Prometheus detection while keeping ``litestar.plugins.prometheus`` middleware and instance detection (`#96 <https://github.com/litestar-org/litestar-granian/pull/96>`_).
- Bumped ``amannn/action-semantic-pull-request`` from ``6.1.2`` to ``6.1.4``, ``astral-sh/setup-uv`` from ``10.3.3`` to ``10.4.2``, and ``actions/upload-pages-artifact`` from ``5.0.0`` to ``5.0.1`` across GitHub Actions workflows (`#91 <https://github.com/litestar-org/litestar-granian/pull/91>`_, `#92 <https://github.com/litestar-org/litestar-granian/pull/92>`_, `#95 <https://github.com/litestar-org/litestar-granian/pull/95>`_).

Fixed
~~~~~

- Avoided mutating Litestar ``3.0``'s read-only ``Litestar.debug`` property on pre-created applications and printed Litestar's warning when debug flags cannot be applied (`#96 <https://github.com/litestar-org/litestar-granian/pull/96>`_).
- Ignored ``logging.NullHandler`` and test-runner capture handlers (``_pytest.*`` and ``unittest._log``) during formatter discovery in ``build_logging_config``, and added a pickler reducer for standard stdio streams so unconfigured Litestar ``3.0`` applications start cleanly under pytest (`#96 <https://github.com/litestar-org/litestar-granian/pull/96>`_).

0.17.1
------

Changed
~~~~~~~

- Updated ``GranianPlugin`` to subclass ``litestar.plugins.CLIPlugin`` instead of ``CLIPluginProtocol`` and removed its redundant ``on_app_init`` override (inherited from ``InitPlugin``) (`#93 <https://github.com/litestar-org/litestar-granian/pull/93>`_).
- Simplified ``README.md`` and aligned package metadata (`#86 <https://github.com/litestar-org/litestar-granian/pull/86>`_).
- Bumped ``amannn/action-semantic-pull-request`` from ``6.1.1`` to ``6.1.2`` in ``.github/workflows/pr-title.yml`` (`#87 <https://github.com/litestar-org/litestar-granian/pull/87>`_).

Fixed
~~~~~

- Forwarded POSIX ``SIGHUP``, ``SIGINT``, and ``SIGTERM`` directly to the Granian supervisor PID via ``os.kill`` while keeping ``os.killpg(..., SIGKILL)`` for forced escalation, fixing ``SIGHUP`` worker reloads under ``spawn`` and clean exit status ``0`` under ``--reload``; eliminated a startup signal/deadline race, guarded post-exit signal forwarding, and reaped the child process on supervisor exceptions (`#93 <https://github.com/litestar-org/litestar-granian/pull/93>`_).
- Forwarded Litestar's ``--app-dir`` (``LitestarEnv.cwd``) to Granian via ``--working-dir`` (or ``PYTHONPATH`` when a distinct ``--working-dir`` is also supplied) so application modules and custom formatters under ``--app-dir`` remain importable in workers (`#93 <https://github.com/litestar-org/litestar-granian/pull/93>`_).
- Detached nested ``logging.config.ConvertingDict``, ``ConvertingList``, and ``ConvertingTuple`` containers via a custom ``pickle.Pickler`` dispatch table in ``build_logging_config``, fixing ``_FormatterSetupError`` crashes on ``LoggingConfig`` formatters using ``defaults`` or dict/list kwargs, and aligned ``_formatter_from_config`` root fallback with ``propagate`` semantics (`#93 <https://github.com/litestar-org/litestar-granian/pull/93>`_).
- Avoided creating an un-detached ``_sso`` socket wrapper on free-threaded ``MTServer`` instances in ``litestar_granian._runner`` when inheriting ``--fd`` sockets, filtered empty reload patterns before ``Path.match``, and resolved candidate paths against symlinked excluded directories (`#93 <https://github.com/litestar-org/litestar-granian/pull/93>`_).
- Restored ``LITESTAR_DEBUG`` and ``LITESTAR_PDB`` in the parent process environment after ``litestar run`` exits, removed nonexistent ``GRANIAN_*`` environment variable declarations from non-Granian CLI options, rejected ``"."``, ``".."``, and path-separated values as native static ``directory_index`` filenames, and corrected the inverted ``--access-log`` alias table in ``docs/reference/compatibility.md`` (`#93 <https://github.com/litestar-org/litestar-granian/pull/93>`_).

0.17.0
------

Added
~~~~~

- Added ``--access-log``/``--no-access-log`` and ``--access-log-fmt`` CLI aliases for ``--granian-access-log``/``--granian-no-access-log`` and ``--granian-access-log-fmt`` (`#82 <https://github.com/litestar-org/litestar-granian/pull/82>`_).

Changed
~~~~~~~

- Dropped Python 3.10 support (``requires-python = ">=3.11"``) and added Python 3.15 and 3.15t (free-threaded) support and CI coverage (`#82 <https://github.com/litestar-org/litestar-granian/pull/82>`_).
- Updated minimum Granian requirement to ``granian[all]>=2.8.5`` (and the ``rloop``, ``uvloop``, and ``winloop`` extras to ``>=2.8.5``), adopting Granian 2.8's per-worker ``SO_REUSEPORT`` TCP listener sockets on Linux, ``%(header{...})s`` access log format atoms, and upstream free-threaded Python (``3.14t``) lifecycle fixes (`#82 <https://github.com/litestar-org/litestar-granian/pull/82>`_).
- Updated ``--backlog`` CLI help text and configuration guidance to reflect Granian 2.8's per-socket backlog semantics and documented ``--backpressure`` sizing relative to per-worker database connection pools (`#82 <https://github.com/litestar-org/litestar-granian/pull/82>`_).
- Retained ``--in-subprocess``/``--no-subprocess`` and ``--use-litestar-logger``/``--no-litestar-logger`` as deprecated no-op compatibility switches for ``0.17.0``, planned for removal in ``0.18`` (`#82 <https://github.com/litestar-org/litestar-granian/pull/82>`_).
- Added ``slots=True`` to ``_GranianCommand`` and ``_StaticMounts`` (`#82 <https://github.com/litestar-org/litestar-granian/pull/82>`_).
- Migrated documentation to Zensical with ``mkdocstrings-python``, automated CLI reference generation, ``llms.txt`` / ``llms-full.txt`` artifacts, and HTML verification gates (`#82 <https://github.com/litestar-org/litestar-granian/pull/82>`_).
- Bumped ``actions/checkout`` to ``v7.0.1``, ``actions/setup-python`` to ``v6.2.0``, ``actions/upload-pages-artifact`` to ``v5``, ``actions/deploy-pages`` to ``v5``, ``astral-sh/setup-uv`` to ``v10.3.2``, and ``pypa/gh-action-pypi-publish`` to ``v1.14.3`` across GitHub Actions workflows (`#82 <https://github.com/litestar-org/litestar-granian/pull/82>`_, `#84 <https://github.com/litestar-org/litestar-granian/pull/84>`_, `#85 <https://github.com/litestar-org/litestar-granian/pull/85>`_).

Fixed
~~~~~

- Promoted the free-threaded Python (``3.14t``) repeated metrics lifecycle (`emmett-framework/granian#881 <https://github.com/emmett-framework/granian/issues/881>`_) and WebSocket teardown (`emmett-framework/granian#884 <https://github.com/emmett-framework/granian/issues/884>`_) diagnostics to standard integration regressions now that both upstream defects are fixed in Granian 2.8.5 (`#82 <https://github.com/litestar-org/litestar-granian/pull/82>`_).

0.16.0
------

Modified Behavior
~~~~~~~~~~~~~~~~~

- ``litestar run`` now has one execution model: the Litestar parent enters server lifespans once and supervises a fresh Granian child process group.
- ``--in-subprocess``/``--no-subprocess`` and ``--use-litestar-logger``/``--no-litestar-logger`` remain as deprecated no-op compatibility switches for ``0.16``. Supervision and automatic formatter matching remain unconditional.
- Restored Litestar's ``-I``/``--reload-include`` and ``-E``/``--reload-exclude`` glob behavior. Reload directories and filters now enable reload automatically, matching ``litestar run``.
- Added Litestar-compatible ``-F``/``--fd``/``--file-descriptor`` inherited socket support on POSIX.
- Added Litestar-compatible ``-U`` and ``--unix-domain-socket`` aliases for Granian's retained native ``--uds`` option.
- ``--pdb``/``--use-pdb`` and ``LITESTAR_PDB=true`` now propagate Litestar's ``pdb_on_exception`` behavior into Granian workers.
- Granian metrics are explicit and disabled by default. When ``--metrics`` is used without Litestar Prometheus middleware, the command warns that only Granian server and worker metrics will be exported.
- The deprecated ``InitPluginProtocol`` base is replaced by ``InitPlugin``.

Supervisor and Lifespans
~~~~~~~~~~~~~~~~~~~~~~~~

- POSIX starts Granian in a new session and forwards signals to the process group. Windows uses a new process group, ``CTRL_BREAK_EVENT`` for graceful shutdown, and list-based ``taskkill`` only after escalation.
- The first termination signal is forwarded once and starts a deadline equal to ``--workers-kill-timeout`` plus five seconds. A second signal or expired deadline kills the Granian process group.
- Litestar's server lifespans remain active until Granian exits and are still unwound after forced termination.
- The resolved application path, bind host, and bind port are available to server-lifespan sidecars as ``LITESTAR_APP``, ``LITESTAR_HOST``, and ``LITESTAR_PORT``, and previous environment values are restored afterward.
- Granian's exact child status is returned; signal exits use ``128 + signal``.

Logging
~~~~~~~

- Granian now matches Litestar's active compatible formatter automatically. Direct handlers, queue-listener output handlers, propagation/root handlers, and structurally compatible configuration fallback are supported without classifying the formatter as standard, JSON, or ``structlog``.
- Formatter presentation is no longer a plugin mode or built-in schema. Optional ``structlog`` and JSON packages remain application choices and are not production dependencies of this plugin.
- Generated configurations deep-copy Granian's native logging configuration and replace only its ``generic`` and ``access`` formatters. Parent handlers, queues, listeners, locks, loggers, and levels are never transplanted or mutated.
- One mode-``0600`` generated file remains available for the complete supervised lifetime so worker reload and respawn reuse the same formatter payload. It is removed idempotently after normal exit, startup failure, signal termination, or lifespan failure.
- If no compatible formatter exists, Granian retains native formatting. If a selected formatter cannot be reconstructed, startup fails before serving with actionable ``--log-config`` guidance instead of silently changing presentation.
- Explicit ``--log-config`` bypasses matching and wins completely.

Granian 2.7.9 Parity
~~~~~~~~~~~~~~~~~~~~

- The plugin continues to own Litestar's ``run`` command surface and translates it to Granian. Litestar aliases are retained where their semantics match, Granian-native option spellings remain available, and both environment namespaces are accepted for equivalent settings with explicit ``LITESTAR_*`` precedence.
- CLI help presents every standard Litestar ``run`` option first, in Litestar's order, followed by Granian-specific extensions and then the deprecated compatibility shims.
- Removed the CPU-derived worker ceiling; ``--workers`` validates only a minimum of one.
- HTTP mode forwarding is protocol-aware. ``auto`` receives HTTP/1 and HTTP/2 settings, HTTP/1 receives only HTTP/1 settings, and HTTP/2 receives only HTTP/2 settings with WebSockets disabled.
- Updated every HTTP/2 numeric range to Granian 2.7.9.
- ``--ssl-client-verify`` requires ``--ssl-ca``.
- Minimum dependencies updated to ``litestar>=2.19.0`` and ``granian[all]>=2.7.9``. ``rloop``, ``uvloop``, and ``winloop`` extras are delegated through Granian; redundant direct ``httptools`` and ``websockets`` dependencies are removed.

Static Serving
~~~~~~~~~~~~~~

- Added ``GranianPlugin(static="auto")`` as a structural consumer of one plugin exposing ``get_static_server_config()``.
- Discovery validates local absolute routes, existing non-empty directories, consistent directory-index values, and explicit fallback reasons.
- Missing, multiple, malformed, or ineligible providers produce one ``INFO`` fallback and leave serving to Litestar. Explicit CLI mounts always win.

Documentation and Release Repair
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- Replaced the stale direct/subprocess guide with beginner-first process, signal, logging, deployment, native-option, and migration documentation.
- Replaced the custom multiversion Pages builder with the official configure/upload/deploy actions and one current site artifact.
- Corrected project URLs to ``https://cofin.github.io/litestar-granian/`` and removed ``latest/`` assumptions.

Known Upstream Limitations (2.7.9)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- Granian's open shutdown defect tracked in `emmett-framework/granian#875 <https://github.com/emmett-framework/granian/issues/875>`_.
- Granian 2.7.9 rejects reload on free-threaded Python.
- Granian metrics remain explicit because of the shutdown panic in `emmett-framework/granian#881 <https://github.com/emmett-framework/granian/issues/881>`_.
- The PyO3 pointer panic tracked in `emmett-framework/granian#884 <https://github.com/emmett-framework/granian/issues/884>`_.

0.15.0
------

Breaking Changes
~~~~~~~~~~~~~~~~

- ``--runtime-mode`` default changed from ``single`` (``st``) to ``auto``. Pass ``--runtime-mode st`` explicitly if you relied on the old default.
- ``--static-path-route`` and ``--static-path-mount`` are repeatable for multi-mount serving. The previous implicit ``/static`` default has been removed.
- ``--static-path-expires`` type changed from ``IntRange(min=60)`` to ``Duration(0)``. ``0`` disables caching; human-readable values like ``1d`` and ``1h`` are accepted.
- Duration type migrations: ``--blocking-threads-idle-timeout``, ``--workers-kill-timeout``, and ``--http2-keep-alive-timeout`` accept human-readable durations in addition to integer seconds.
- Minimum ``granian`` bumped to ``>=2.7.0``.
- Python 3.9 support dropped; Python 3.14 and 3.14t (free-threaded) added to the test matrix.

Migration Notes
~~~~~~~~~~~~~~~

- ``_granian`` and ``granian.access`` loggers are no longer overwritten when defined in user ``LoggingConfig``.
- ``granian.log.LOGGING_CONFIG`` is no longer mutated across invocations.
- Added ``--working-dir``, ``--env-files``, ``--log-config``, ``--static-path-dir-to-file``, ``--metrics``, ``--metrics-scrape-interval``, ``--metrics-address``, ``--metrics-port``, ``--reload-include``, ``--reload-exclude``, and ``--ssl-certfile``.
- Fixed ``--pid-file`` path serialization and ``--respawn-failed-workers`` subprocess forwarding.

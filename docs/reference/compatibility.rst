Compatibility & Behavior
========================

Package Requirements
--------------------

``litestar-granian`` requires Python ``>= 3.11``, Litestar ``>= 2.25.0``
(including Litestar 3.0), and Granian ``>= 3.0.0``. Its public runtime API
exports:

- :class:`litestar_granian.GranianPlugin`
- :data:`litestar_granian.__project__`
- :data:`litestar_granian.__version__`

CLI Aliases
-----------

The plugin owns Litestar's ``run`` compatibility surface. It preserves Litestar
option aliases when they describe the same setting and forwards Granian-native
option names to the child process group.

.. list-table::
   :header-rows: 1
   :widths: 55 45

   * - Litestar-Compatible or Plugin Alias
     - Granian Setting
   * - :option:`--web-concurrency <litestar run --web-concurrency>` or :option:`--wc <litestar run --wc>`
     - :option:`--workers <litestar run --workers>`
   * - :option:`--unix-domain-socket <litestar run --unix-domain-socket>`
     - :option:`--uds <litestar run --uds>`
   * - :option:`--ssl-certfile <litestar run --ssl-certfile>`
     - :option:`--ssl-certificate <litestar run --ssl-certificate>`
   * - :option:`--reload-dir <litestar run --reload-dir>`
     - :option:`--reload-paths <litestar run --reload-paths>`
   * - :option:`--granian-access-log <litestar run --granian-access-log>` or :option:`--granian-no-access-log <litestar run --granian-no-access-log>`
     - :option:`--access-log <litestar run --access-log>` or :option:`--no-access-log <litestar run --no-access-log>`
   * - :option:`--granian-access-log-fmt <litestar run --granian-access-log-fmt>`
     - :option:`--access-log-fmt <litestar run --access-log-fmt>`

Granian Options That Differ
---------------------------

Most Granian CLI options are forwarded directly under their native names. These
options differ from running ``granian`` directly:

- ``--log`` and ``--log-level`` are exposed as :option:`--granian-log <litestar run --granian-log>` (with ``--granian-no-log``) and :option:`--granian-log-level <litestar run --granian-log-level>`.
- ``--interface`` is omitted because ``litestar run`` always serves ASGI.
- ``--factory`` is omitted because Litestar detects application factories automatically.
- ``--blocking-threads`` and ``--blocking-threads-idle-timeout`` are omitted because Granian fixes them for ASGI runtimes.
- :option:`--py-runtime <litestar run --py-runtime>` limits choices to ``asyncio``, ``trio``, ``tonio``, and ``tonio-colored`` (excluding ``gevent``, ``threading``, and ``tonio-gen``). ``tonio`` and ``tonio-colored`` are accepted by the CLI, but Litestar does not run on them as tested on Litestar 2 and 3.

Free-Threaded Python
--------------------

On free-threaded Python builds (``3.14t`` and ``3.15t``):

- Workers run as threads inside one process rather than separate processes.
- :option:`--reload <litestar run --reload>` (and reload path/filter flags) and :option:`--workers-max-rss <litestar run --workers-max-rss>` are rejected before application loading.
- :option:`--workers-kill-timeout <litestar run --workers-kill-timeout>` is omitted from Granian's child arguments and governs only the parent supervisor's hard-shutdown deadline. ``GRANIAN_WORKERS_KILL_TIMEOUT`` is also removed from the child environment so it does not fail startup.
- Test graceful shutdown with multiple workers before deploying: free-threaded multi-worker runs can exit before every ASGI lifespan shutdown hook completes, and a ``SIGHUP`` reload can hang, so the server may then need a forced stop.

Environment Precedence
----------------------

Shared settings accept both environment variable namespaces. An explicit
command-line flag always wins; otherwise ``LITESTAR_*`` takes precedence over the
equivalent ``GRANIAN_*`` variable. For example, ``LITESTAR_PORT`` takes
precedence over ``GRANIAN_PORT``.

The generated :doc:`cli` lists the accepted environment variables alongside each
option.

Optional Extras
---------------

The base package installs ``rich`` and ``rich-click`` so ``litestar run`` works
on both Litestar 2.25+ and Litestar 3.0 without pulling in ``uvicorn`` or
optional event loops. The ``cli`` extra installs ``litestar[cli]`` when full
Litestar CLI extras are needed, and the ``rloop``, ``uvloop``, ``winloop``, and
``zuvloop`` extras install the matching Granian event-loop integration. Install
only the loop being validated and pass its explicit :option:`--loop <litestar run --loop>`
value when testing it. ``--loop auto`` remains the default.

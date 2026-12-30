Configuration & Runtime
=======================

:class:`~litestar_granian.GranianPlugin` registers a Granian-backed
``litestar run`` command. Server settings belong on that command, while the
plugin constructor controls native static-file auto-discovery.

Bindings and Reload
-------------------

The default binding is ``127.0.0.1:8000``. Change it with
:option:`--host <litestar run --host>` and :option:`--port <litestar run --port>`,
or pass :option:`--uds <litestar run --uds>`
(:option:`--unix-domain-socket <litestar run --unix-domain-socket>`) for a Unix
domain socket. On POSIX systems, :option:`--fd <litestar run --fd>`
(:option:`--file-descriptor <litestar run --file-descriptor>`) accepts an
inherited listening socket.

.. code-block:: bash

   litestar --app example:app run --host 0.0.0.0 --port 8080

Use :option:`--reload <litestar run --reload>` during development. Passing
:option:`--reload-paths <litestar run --reload-paths>`
(:option:`--reload-dir <litestar run --reload-dir>`),
:option:`--reload-include <litestar run --reload-include>`, or
:option:`--reload-exclude <litestar run --reload-exclude>` also enables reload
automatically. Reload and :option:`--workers-max-rss <litestar run --workers-max-rss>`
are rejected before application resolution on free-threaded Python builds
(``3.14t`` and ``3.15t``) because Granian does not support those combinations on
thread-based workers.

Configure with Environment Variables
------------------------------------

Every option backed by an environment variable can be set without passing CLI
flags. Explicit flags take precedence over ``LITESTAR_*``, which take precedence
over ``GRANIAN_*``:

.. code-block:: bash

   LITESTAR_PORT=8080 GRANIAN_WORKERS=4 litestar --app example:app run

Unsupported ``GRANIAN_*`` variables (and ``GRANIAN_WORKERS_KILL_TIMEOUT`` on
free-threaded Python) are removed from the Granian child environment so stale
variables do not block startup.

Workers, Runtime, and Event Loops
---------------------------------

- :option:`--workers <litestar run --workers>` (:option:`--web-concurrency <litestar run --web-concurrency>` or :option:`--wc <litestar run --wc>`) selects the number of application workers.
- :option:`--runtime-threads <litestar run --runtime-threads>` selects Rust network I/O threads per worker.
- :option:`--runtime-mode <litestar run --runtime-mode>` selects Granian's Rust runtime mode (``auto``, ``st``, or ``mt``).
- :option:`--py-runtime <litestar run --py-runtime>` and :option:`--py-runtime-threads <litestar run --py-runtime-threads>` configure Granian's ASGI Python runtime and runtime thread count.
- :option:`--loop <litestar run --loop>` selects the Python event-loop implementation (``auto``, ``asyncio``, ``uvloop``, ``rloop``, ``winloop``, or ``zuvloop``).
- :option:`--backlog <litestar run --backlog>` limits queued connections on the listening socket (per worker on Linux TCP sockets and shared across workers on UDS, Windows, and macOS).
- :option:`--backpressure <litestar run --backpressure>` limits requests queued for the Python interpreter per worker. Pair it with :option:`--backpressure-timeout <litestar run --backpressure-timeout>` and :option:`--backpressure-response <litestar run --backpressure-response>` to bound queue wait time and return ``429``, ``503``, or ``524`` on overload rather than exhausting per-worker database connection pools inside the application.

``asyncio`` is the default Python runtime. ``trio`` works on Litestar 2 and
Litestar 3 after installing the ``trio`` package separately. ``tonio`` and
``tonio-colored`` are accepted by the CLI, but Litestar does not run on them in
testing on Litestar 2 or Litestar 3 with Python ``3.14t``.

The base installation includes no optional event loop. When ``--loop auto`` is
active (the default), Granian picks the first installed loop in this order:
``rloop``, ``zuvloop``, ``uvloop``, ``winloop``, then ``asyncio``. Install an
optional loop extra when you want a specific implementation:

.. tab-set::

   .. tab-item:: uv
      :sync: uv

      .. code-block:: bash

         uv add "litestar-granian[uvloop]"

   .. tab-item:: pip
      :sync: pip

      .. code-block:: bash

         pip install "litestar-granian[uvloop]"

   .. tab-item:: pdm
      :sync: pdm

      .. code-block:: bash

         pdm add "litestar-granian[uvloop]"

   .. tab-item:: poetry
      :sync: poetry

      .. code-block:: bash

         poetry add "litestar-granian[uvloop]"

Then pass :option:`--loop <litestar run --loop>` to ``litestar run``:

.. code-block:: bash

   litestar --app example:app run --loop uvloop

The equivalent extras are ``rloop`` (Unix), ``winloop`` (Windows), and
``zuvloop`` (Python ``>= 3.12``) on platforms where those packages are
available.

HTTP, WebSockets, and TLS
-------------------------

- :option:`--http <litestar run --http>` ``auto`` forwards both HTTP/1 and HTTP/2 settings.
- :option:`--http <litestar run --http>` ``1`` forwards only HTTP/1 settings.
- :option:`--http <litestar run --http>` ``2`` forwards only HTTP/2 settings and supports WebSockets over HTTP/2 (RFC 8441) unless :option:`--no-ws <litestar run --no-ws>` is passed. HTTP/1.1 clients are rejected with or without TLS. Without TLS, clients must also start with prior-knowledge HTTP/2 directly, which browsers do not do; use ``--http auto`` to serve both HTTP/1.1 and HTTP/2.

For Granian-managed TLS, pass a certificate and a PKCS#8 private key (or
terminate TLS at a reverse proxy). See :doc:`deployment` for key conversion,
cipher suite configuration, mutual TLS (mTLS), and local self-signed certificates.

Worker Environment and Lifecycle
--------------------------------

:option:`--working-dir <litestar run --working-dir>` and repeatable
:option:`--env-files <litestar run --env-files>` are forwarded to Granian. They
configure the worker environment and do not change the Litestar parent's current
directory or load dotenv values into parent-owned server lifespans.

Granian also exposes worker respawn, lifetime, RSS, PID-file, and process-name
settings. :option:`--workers-kill-timeout <litestar run --workers-kill-timeout>`
controls Granian's graceful worker deadline on GIL builds, and the Litestar
supervisor adds five seconds before forcefully reaping the child process group.
On free-threaded Python builds, ``--workers-kill-timeout`` is omitted from
Granian's child arguments and governs only the parent supervisor's hard-shutdown
deadline.

See the :doc:`../reference/cli` for every switch, default, range, and
environment variable.

Logging & Metrics
=================

Granian automatically matches Litestar's active formatter. Configure logging once
in Litestar, and the Granian server and access loggers will use the same
standard, custom JSON, ``structlog``, or other compatible formatter.

Automatic Formatter Matching
----------------------------

Litestar and Granian run in separate processes, so they own separate logger and
handler instances. Before serving, the plugin inspects Litestar's active logging
graph and reconstructs only the effective formatter in Granian's process. It
inspects:

- Direct Litestar handlers
- Queue-listener output handlers
- Propagated and root handlers
- Structurally compatible Litestar logging configuration when the active graph has no formatter

Discovery is strictly read-only. It does not call Litestar's ``configure()``,
start or stop queue listeners, change logger levels, or retain application-owned
formatter objects. The generated configuration is a deep copy of Granian's
native logging configuration with only its ``generic`` and ``access`` formatters
replaced. Granian keeps its own handlers, loggers, streams, levels, queues,
locks, and listener lifecycle.

The mode-``0600`` generated configuration file remains available for the full
supervised process lifetime, including worker reload and respawn, and is removed
when the supervisor exits. Its serialized payload contains only the selected
formatter's object graph, which can include formatter-owned state such as a
``structlog`` processor chain. It does not contain Litestar's logging
configuration, handlers, queues, listeners, loggers, locks, or levels.

If Litestar has no compatible formatter, Granian keeps its native formatting.
Non-emitting handlers (``logging.NullHandler``) and test-runner capture handlers
are ignored during discovery. If an active application formatter is selected but
cannot be reconstructed, startup stops with an error that directs you to
:option:`--log-config <litestar run --log-config>` instead of silently changing
output.

.. note::

   Automatic matching reproduces the active **formatter**, not the active
   **handler**. A handler that owns its own presentation, such as
   ``rich.logging.RichHandler``, renders differently in the Granian child
   because handlers remain process-local by design and only the formatter
   crosses the process boundary. Use
   :option:`--log-config <litestar run --log-config>` to configure an equivalent
   handler directly in Granian's process when handler-level presentation
   matters.

Optional Formatting Packages
----------------------------

The plugin does not import or depend on ``structlog`` or any JSON logging
package. Those libraries work automatically when your application installs and
configures a compatible formatter upstream.

Explicit Configuration
----------------------

:option:`--log-config <litestar run --log-config>` is a complete Granian logging
override that bypasses automatic formatter matching. It does not enable request
access logs on its own; pass :option:`--access-log <litestar run --access-log>`
as well when you want access log lines.

Save this as ``logging.json``:

.. literalinclude:: /examples/logging.json
   :language: json

Run it with:

.. code-block:: bash

   litestar --app example:app run --log-config logging.json

Granian server logging and access logging remain independent:

- Use :option:`--granian-no-log <litestar run --granian-no-log>` to disable server logs.
- Use :option:`--access-log <litestar run --access-log>` (or :option:`--granian-access-log <litestar run --granian-access-log>`) to enable request access logs.
- Use :option:`--access-log-fmt <litestar run --access-log-fmt>` (or :option:`--granian-access-log-fmt <litestar run --granian-access-log-fmt>`) to customize the access log format string.

Access Log Format
-----------------

The default access log format is:

.. code-block:: text

   [%(time)s] %(addr)s - "%(method)s %(path)s %(protocol)s" %(status)d %(dt_ms).3f

Available format fields:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Field
     - Meaning
   * - ``%(addr)s``
     - Client remote address.
   * - ``%(time)s``
     - Request timestamp in local time (``%Y-%m-%d %H:%M:%S %z``).
   * - ``%(dt_ms).3f``
     - Request duration in milliseconds.
   * - ``%(status)d``
     - HTTP response status code.
   * - ``%(path)s``
     - Request path.
   * - ``%(query_string)s``
     - Raw query string without the leading ``?``.
   * - ``%(method)s``
     - HTTP method.
   * - ``%(scheme)s``
     - Request scheme (``http`` or ``https``).
   * - ``%(protocol)s``
     - Protocol version string (for example ``HTTP/1.1``).
   * - ``%(header{name})s``
     - Request header value (case-insensitive); ``-`` when missing.

Custom format example:

.. code-block:: bash

   litestar --app example:app run --access-log --access-log-fmt '%(addr)s %(method)s %(path)s %(query_string)s %(protocol)s %(scheme)s %(status)d %(dt_ms).2f ua=%(header{user-agent})s'

Metrics
-------

Prometheus metrics are disabled until :option:`--metrics <litestar run --metrics>`
is passed:

.. code-block:: bash

   litestar --app example:app run --metrics

By default, Granian serves metrics at ``http://127.0.0.1:9090/metrics``.
Configure the exporter endpoint with
:option:`--metrics-address <litestar run --metrics-address>`,
:option:`--metrics-port <litestar run --metrics-port>`, and
:option:`--metrics-scrape-interval <litestar run --metrics-scrape-interval>`.

This exposes Granian server and worker metrics only. When no Litestar
Prometheus middleware or plugin is detected, the command warns that
application-level request metrics are not included. To export request metrics,
register Litestar's `PrometheusPlugin <https://docs.litestar.dev/latest/usage/metrics/prometheus.html>`_.

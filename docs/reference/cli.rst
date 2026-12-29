CLI Reference
=============

.. code-block:: python

   from litestar_granian.cli import run_command

When :class:`~litestar_granian.GranianPlugin` is registered on a Litestar
application, it replaces the standard ``litestar run`` command with the
Granian-backed implementation below. See :doc:`../guides/configuration` for
usage examples.

.. program:: litestar run

Synopsis
--------

.. code-block:: bash

   litestar [--app MODULE:APP] run [OPTIONS]

Start application server. Explicit CLI flags take precedence over ``LITESTAR_*``
environment variables, which take precedence over ``GRANIAN_*`` environment
variables.

Server & Binding
----------------

Network binding, socket handoff, HTTP/WebSocket protocol toggles, and process metadata.

.. option:: -H <host>, --host <host>

   Host address to bind to

   .. rst-class:: granian-option-meta

   *Type:* ``text`` | *Default:* ``127.0.0.1`` | *Env:* ``LITESTAR_HOST`` or ``GRANIAN_HOST``

.. option:: -p <port>, --port <port>

   Port to bind to

   .. rst-class:: granian-option-meta

   *Type:* ``integer`` | *Default:* ``8000`` | *Env:* ``LITESTAR_PORT`` or ``GRANIAN_PORT``

.. option:: -F <fd>, --fd <fd>, --file-descriptor <fd>

   Bind to a socket from this file descriptor.

   .. rst-class:: granian-option-meta

   *Type:* ``integer`` | *Env:* ``LITESTAR_FILE_DESCRIPTOR``

.. option:: -U <uds>, --uds <uds>, --unix-domain-socket <uds>

   Unix Domain Socket path

   .. rst-class:: granian-option-meta

   *Type:* ``path`` | *Env:* ``LITESTAR_UNIX_DOMAIN_SOCKET`` or ``GRANIAN_UDS``

.. option:: --uds-permissions <uds-permissions>

   Unix Domain Socket permissions (octal)

   .. rst-class:: granian-option-meta

   *Type:* ``octal integer`` | *Env:* ``GRANIAN_UDS_PERMISSIONS``

.. option:: --http <http>

   HTTP version to use: auto, HTTP/1, or HTTP/2

   .. rst-class:: granian-option-meta

   *Type:* ``choice`` | *Choices:* ``auto``, ``1``, ``2`` | *Default:* ``auto`` | *Env:* ``GRANIAN_HTTP``

.. option:: --ws, --no-ws

   Enable or disable WebSocket handling

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``enabled`` | *Env:* ``GRANIAN_WEBSOCKETS``

.. option:: --url-path-prefix <url-path-prefix>

   URL path prefix the app is mounted on

   .. rst-class:: granian-option-meta

   *Type:* ``text`` | *Env:* ``GRANIAN_URL_PATH_PREFIX``

.. option:: --backlog <backlog>

   Maximum number of connections to hold in backlog

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``1024`` | *Env:* ``GRANIAN_BACKLOG``

.. option:: --backpressure <backpressure>

   Maximum number of requests queued for the Python interpreter (per worker)

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``backlog/workers`` | *Env:* ``GRANIAN_BACKPRESSURE``

.. option:: --backpressure-timeout <backpressure-timeout>

   Sets a timeout (in milliseconds) for requests waiting on backpressure

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``1000`` | *Env:* ``GRANIAN_BACKPRESSURE_TIMEOUT``

.. option:: --backpressure-response <backpressure-response>

   HTTP status code to respond with when the backpressure timeout expires

   .. rst-class:: granian-option-meta

   *Type:* ``choice`` | *Choices:* ``429``, ``503``, ``524`` | *Default:* ``503`` | *Env:* ``GRANIAN_BACKPRESSURE_RESPONSE``

.. option:: --working-dir <working-dir>

   Working directory to use when starting Granian workers.

   .. rst-class:: granian-option-meta

   *Type:* ``directory`` | *Env:* ``GRANIAN_WORKING_DIR``

.. option:: --env-files <env-files>

   One or more dotenv files to load before starting workers (repeatable).

   .. rst-class:: granian-option-meta

   *Type:* ``file`` | *Env:* ``GRANIAN_ENV_FILES``

.. option:: --process-name <process-name>

   Set a custom name for Granian processes

   .. rst-class:: granian-option-meta

   *Type:* ``text`` | *Env:* ``GRANIAN_PROCESS_NAME``

.. option:: --pid-file <pid-file>

   A path to write the PID file to

   .. rst-class:: granian-option-meta

   *Type:* ``file`` | *Env:* ``GRANIAN_PID_FILE``

Workers & Runtime
-----------------

Granian worker concurrency, Rust tokio runtime threads, blocking thread pools, event loops, and worker respawn policies.

.. option:: -W <wc>, --wc <wc>, --web-concurrency <wc>, --workers <wc>

   Number of Granian application workers (processes on GIL builds; threads on free-threaded builds)

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``1`` | *Env:* ``LITESTAR_WEB_CONCURRENCY`` or ``WEB_CONCURRENCY`` or ``GRANIAN_WORKERS``

.. option:: --runtime-mode <runtime-mode>

   Granian Rust runtime mode (single/multi-threaded/auto-detect); ASGI auto resolves to multi-threaded

   .. rst-class:: granian-option-meta

   *Type:* ``choice`` | *Choices:* ``auto``, ``mt``, ``st`` | *Default:* ``auto`` | *Env:* ``GRANIAN_RUNTIME_MODE``

.. option:: --py-runtime <py-runtime>

   Python runtime to use

   .. rst-class:: granian-option-meta

   *Type:* ``choice`` | *Choices:* ``asyncio``, ``gevent``, ``tonio``, ``tonio-colored``, ``tonio-gen``, ``threading``, ``trio`` | *Env:* ``GRANIAN_PY_RUNTIME``

.. option:: --py-runtime-threads <py-runtime-threads>

   Number of Python runtime threads

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``1`` | *Env:* ``GRANIAN_PY_RUNTIME_THREADS``

.. option:: --runtime-threads <runtime-threads>

   Number of Rust network I/O threads per worker; does not control Python application parallelism

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``1`` | *Env:* ``GRANIAN_RUNTIME_THREADS``

.. option:: --runtime-blocking-threads <runtime-blocking-threads>

   Number of runtime I/O blocking threads (per worker)

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Env:* ``GRANIAN_RUNTIME_BLOCKING_THREADS``

.. option:: --blocking-threads <blocking-threads>

   Number of blocking threads (per worker)

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Env:* ``GRANIAN_BLOCKING_THREADS``

.. option:: --blocking-threads-idle-timeout <blocking-threads-idle-timeout>

   The maximum amount of time an idle blocking thread will be kept alive (supports human-readable format like '5m', '30s')

   .. rst-class:: granian-option-meta

   *Type:* ``duration`` | *Default:* ``30`` | *Env:* ``GRANIAN_BLOCKING_THREADS_IDLE_TIMEOUT``

.. option:: --loop <loop>

   Event loop implementation

   .. rst-class:: granian-option-meta

   *Type:* ``choice`` | *Choices:* ``auto``, ``asyncio``, ``rloop``, ``uvloop``, ``winloop``, ``zuvloop`` | *Default:* ``auto`` | *Env:* ``GRANIAN_LOOP``

.. option:: --respawn-failed-workers, --no-respawn-failed-workers

   Enable workers respawn on unexpected exit

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``disabled`` | *Env:* ``GRANIAN_RESPAWN_FAILED_WORKERS``

.. option:: --respawn-interval <respawn-interval>

   The number of seconds to sleep between workers respawn

   .. rst-class:: granian-option-meta

   *Type:* ``float`` | *Default:* ``3.5`` | *Env:* ``GRANIAN_RESPAWN_INTERVAL``

.. option:: --workers-lifetime <workers-lifetime>

   The maximum amount of time a worker will be kept alive before respawn (supports human-readable format like '6h', '30m')

   .. rst-class:: granian-option-meta

   *Type:* ``duration`` | *Env:* ``GRANIAN_WORKERS_LIFETIME``

.. option:: --workers-kill-timeout <workers-kill-timeout>

   Granian worker shutdown timeout; the parent deadline adds five seconds

   .. rst-class:: granian-option-meta

   *Type:* ``duration`` | *Default:* ``5`` | *Env:* ``GRANIAN_WORKERS_KILL_TIMEOUT``

.. option:: --workers-max-rss <workers-max-rss>

   The maximum amount of memory (in MiB) a worker can consume before respawn

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Env:* ``GRANIAN_WORKERS_MAX_RSS``

.. option:: --rss-sample-interval <rss-sample-interval>

   The sample rate in seconds (or a human-readable duration) for the resource monitor

   .. rst-class:: granian-option-meta

   *Type:* ``duration`` | *Default:* ``30`` | *Env:* ``GRANIAN_RSS_SAMPLE_INTERVAL``

.. option:: --rss-samples <rss-samples>

   The number of consecutive samples to consider a worker over resource limit

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``1`` | *Env:* ``GRANIAN_RSS_SAMPLES``

HTTP/1, HTTP/2 & TLS
--------------------

Protocol-specific buffer and window tuning plus TLS certificate, key, and mTLS client verification options.

.. option:: --http1-buffer-size <http1-buffer-size>

   Sets the maximum buffer size for HTTP/1 connections

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``417792`` | *Env:* ``GRANIAN_HTTP1_BUFFER_SIZE``

.. option:: --http1-header-read-timeout <http1-header-read-timeout>

   Sets a timeout (in milliseconds) to read headers

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``30000`` | *Env:* ``GRANIAN_HTTP1_HEADER_READ_TIMEOUT``

.. option:: --http1-keep-alive, --no-http1-keep-alive

   Enables or disables HTTP/1 keep-alive

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``enabled`` | *Env:* ``GRANIAN_HTTP1_KEEP_ALIVE``

.. option:: --http1-pipeline-flush, --no-http1-pipeline-flush

   Aggregates HTTP/1 flushes to better support pipelined responses (experimental)

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``disabled`` | *Env:* ``GRANIAN_HTTP1_PIPELINE_FLUSH``

.. option:: --http2-adaptive-window, --no-http2-adaptive-window

   Sets whether to use an adaptive flow control for HTTP2

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``disabled`` | *Env:* ``GRANIAN_HTTP2_ADAPTIVE_WINDOW``

.. option:: --http2-initial-connection-window-size <http2-initial-connection-window-size>

   Sets the max connection-level flow control for HTTP2

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``1048576`` | *Env:* ``GRANIAN_HTTP2_INITIAL_CONNECTION_WINDOW_SIZE``

.. option:: --http2-initial-stream-window-size <http2-initial-stream-window-size>

   Sets the `SETTINGS_INITIAL_WINDOW_SIZE` option for HTTP2 stream-level flow control

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``1048576`` | *Env:* ``GRANIAN_HTTP2_INITIAL_STREAM_WINDOW_SIZE``

.. option:: --http2-keep-alive-interval <http2-keep-alive-interval>

   Sets the interval (in milliseconds) between HTTP/2 keep-alive pings

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Env:* ``GRANIAN_HTTP2_KEEP_ALIVE_INTERVAL``

.. option:: --http2-keep-alive-timeout <http2-keep-alive-timeout>

   Sets a timeout for receiving an acknowledgement of the HTTP2 keep-alive ping (supports human-readable format like '20s')

   .. rst-class:: granian-option-meta

   *Type:* ``duration`` | *Default:* ``20`` | *Env:* ``GRANIAN_HTTP2_KEEP_ALIVE_TIMEOUT``

.. option:: --http2-max-concurrent-streams <http2-max-concurrent-streams>

   Sets the SETTINGS_MAX_CONCURRENT_STREAMS option for HTTP2 connections

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``200`` | *Env:* ``GRANIAN_HTTP2_MAX_CONCURRENT_STREAMS``

.. option:: --http2-max-frame-size <http2-max-frame-size>

   Sets the maximum frame size to use for HTTP2

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``16384`` | *Env:* ``GRANIAN_HTTP2_MAX_FRAME_SIZE``

.. option:: --http2-max-headers-size <http2-max-headers-size>

   Sets the max size of received header frames

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``16777216`` | *Env:* ``GRANIAN_HTTP2_MAX_HEADERS_SIZE``

.. option:: --http2-max-send-buffer-size <http2-max-send-buffer-size>

   Set the maximum write buffer size for each HTTP/2 stream

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``409600`` | *Env:* ``GRANIAN_HTTP2_MAX_SEND_BUFFER_SIZE``

.. option:: --ssl-certfile <ssl-certificate>, --ssl-certificate <ssl-certificate>

   SSL certificate file (Granian alias: --ssl-certificate)

   .. rst-class:: granian-option-meta

   *Type:* ``file`` | *Env:* ``LITESTAR_SSL_CERT_PATH`` or ``GRANIAN_SSL_CERTIFICATE``

.. option:: --ssl-keyfile <ssl-keyfile>

   SSL private key file (PKCS#8 format only)

   .. rst-class:: granian-option-meta

   *Type:* ``file`` | *Env:* ``LITESTAR_SSL_KEY_PATH`` or ``GRANIAN_SSL_KEYFILE``

.. option:: --ssl-keyfile-password <ssl-keyfile-password>

   SSL key password

   .. rst-class:: granian-option-meta

   *Type:* ``text`` | *Env:* ``GRANIAN_SSL_KEYFILE_PASSWORD``

.. option:: --ssl-protocol-min <ssl-protocol-min>

   Set the minimum supported protocol for SSL connections.

   .. rst-class:: granian-option-meta

   *Type:* ``choice`` | *Choices:* ``tls1.2``, ``tls1.3`` | *Default:* ``tls1.3`` | *Env:* ``GRANIAN_SSL_PROTOCOL_MIN``

.. option:: --ssl-ciphers <cipher>

   Set the supported SSL cipher suites (rustls names), in preference order.

   .. rst-class:: granian-option-meta

   *Type:* ``choice`` | *Choices:* ``TLS13_AES_256_GCM_SHA384``, ``TLS13_AES_128_GCM_SHA256``, ``TLS13_CHACHA20_POLY1305_SHA256``, ``TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384``, ``TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256``, ``TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256``, ``TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384``, ``TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256``, ``TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256`` | *Env:* ``GRANIAN_SSL_CIPHERS``

.. option:: --ssl-ca <ssl-ca>

   Root SSL certificate file for client verification

   .. rst-class:: granian-option-meta

   *Type:* ``file`` | *Env:* ``GRANIAN_SSL_CA``

.. option:: --ssl-crl <ssl-crl>

   SSL CRL file(s)

   .. rst-class:: granian-option-meta

   *Type:* ``file`` | *Env:* ``GRANIAN_SSL_CRL``

.. option:: --ssl-client-verify, --no-ssl-client-verify

   Verify clients SSL certificates

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``disabled`` | *Env:* ``LITESTAR_SSL_CLIENT_VERIFY`` or ``GRANIAN_SSL_CLIENT_VERIFY``

.. option:: --create-self-signed-cert

   If certificate and key are not found at specified locations, create a self-signed certificate and a key

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Env:* ``LITESTAR_CREATE_SELF_SIGNED_CERT``

Logging, Metrics & Static Files
-------------------------------

Granian logging and access logs, built-in Prometheus metrics exporter, and Rust-served static file mounts.

.. option:: --granian-log, --granian-no-log

   Enable logging

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``enabled`` | *Env:* ``GRANIAN_LOG_ENABLED``

.. option:: --granian-log-level <log-level>

   Log level

   .. rst-class:: granian-option-meta

   *Type:* ``choice`` | *Choices:* ``critical``, ``error``, ``warning``, ``warn``, ``info``, ``debug``, ``notset`` | *Default:* ``info`` | *Env:* ``GRANIAN_LOG_LEVEL``

.. option:: --granian-access-log, --access-log, --granian-no-access-log, --no-access-log

   Enable access log

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``disabled`` | *Env:* ``GRANIAN_LOG_ACCESS_ENABLED``

.. option:: --granian-access-log-fmt <log-access-fmt>, --access-log-fmt <log-access-fmt>

   Access log format

   .. rst-class:: granian-option-meta

   *Type:* ``text`` | *Env:* ``GRANIAN_LOG_ACCESS_FMT``

.. option:: --log-config <log-config>

   Explicit Granian JSON dictConfig; completely overrides automatic formatter matching

   .. rst-class:: granian-option-meta

   *Type:* ``file`` | *Env:* ``GRANIAN_LOG_CONFIG``

.. option:: --metrics, --no-metrics

   Enable Granian's built-in Prometheus metrics endpoint.

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``disabled`` | *Env:* ``GRANIAN_METRICS_ENABLED``

.. option:: --metrics-scrape-interval <metrics-scrape-interval>

   Metrics sample interval (supports human-readable format like '15s', '1m').

   .. rst-class:: granian-option-meta

   *Type:* ``duration`` | *Default:* ``15`` | *Env:* ``GRANIAN_METRICS_SCRAPE_INTERVAL``

.. option:: --metrics-address <metrics-address>

   Address to bind the metrics endpoint to.

   .. rst-class:: granian-option-meta

   *Type:* ``text`` | *Default:* ``127.0.0.1`` | *Env:* ``GRANIAN_METRICS_ADDRESS``

.. option:: --metrics-port <metrics-port>

   Port to bind the metrics endpoint to.

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``9090`` | *Env:* ``GRANIAN_METRICS_PORT``

.. option:: --static-path-route <static-path-route>

   URL route prefix for Granian-served static files. Repeat for multi-mount; paired positionally with --static-path-mount.

   .. rst-class:: granian-option-meta

   *Type:* ``text`` | *Env:* ``GRANIAN_STATIC_PATH_ROUTE``

.. option:: --static-path-mount <static-path-mount>

   Directory path for Granian to serve static files from. Repeat for multi-mount; paired positionally with --static-path-route.

   .. rst-class:: granian-option-meta

   *Type:* ``directory`` | *Env:* ``GRANIAN_STATIC_PATH_MOUNT``

.. option:: --static-path-dir-to-file <static-path-dir-to-file>

   Filename to serve for directory requests under a static mount (e.g. 'index.html'). Enables HTML mode for SPA-style serving.

   .. rst-class:: granian-option-meta

   *Type:* ``text`` | *Env:* ``GRANIAN_STATIC_PATH_DIR_TO_FILE``

.. option:: --static-path-expires <static-path-expires>

   Cache expiration for Granian static files (supports human-readable format like '1d', '1h'). Pass 0 to disable caching.

   .. rst-class:: granian-option-meta

   *Type:* ``duration`` | *Default:* ``86400`` | *Env:* ``GRANIAN_STATIC_PATH_EXPIRES``

Development, Reload & Compatibility
-----------------------------------

Watchfiles auto-reload filters, Litestar debug/PDB toggles, and deprecated compatibility flags.

.. option:: -r, --reload, --no-reload

   Enable auto reload when application files change

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``disabled`` | *Env:* ``LITESTAR_RELOAD`` or ``GRANIAN_RELOAD``

.. option:: -R <reload-paths>, --reload-dir <reload-paths>, --reload-paths <reload-paths>

   Paths to watch for changes; repeatable

   .. rst-class:: granian-option-meta

   *Type:* ``path`` | *Env:* ``LITESTAR_RELOAD_DIRS`` or ``GRANIAN_RELOAD_PATHS``

.. option:: -I <reload-include>, --reload-include <reload-include>

   Glob patterns for files to include when watching for file changes

   .. rst-class:: granian-option-meta

   *Type:* ``path`` | *Env:* ``LITESTAR_RELOAD_INCLUDES``

.. option:: -E <reload-exclude>, --reload-exclude <reload-exclude>

   Glob patterns for files to exclude when watching for file changes

   .. rst-class:: granian-option-meta

   *Type:* ``path`` | *Env:* ``LITESTAR_RELOAD_EXCLUDES``

.. option:: --reload-ignore-dirs <reload-ignore-dirs>

   Names of directories to ignore. Extends the default directory list in watchfiles' default filter

   .. rst-class:: granian-option-meta

   *Type:* ``text`` | *Env:* ``GRANIAN_RELOAD_IGNORE_DIRS``

.. option:: --reload-ignore-patterns <reload-ignore-patterns>

   File/directory name patterns (regex) to ignore changes for. Extends the default list of patterns to ignore in watchfiles' default filter

   .. rst-class:: granian-option-meta

   *Type:* ``text`` | *Env:* ``GRANIAN_RELOAD_IGNORE_PATTERNS``

.. option:: --reload-ignore-paths <reload-ignore-paths>

   Absolute paths to ignore changes for

   .. rst-class:: granian-option-meta

   *Type:* ``path`` | *Env:* ``GRANIAN_RELOAD_IGNORE_PATHS``

.. option:: --reload-tick <reload-tick>

   The tick frequency (in milliseconds) the reloader watch for changes

   .. rst-class:: granian-option-meta

   *Type:* ``integer range`` | *Default:* ``50`` | *Env:* ``GRANIAN_RELOAD_TICK``

.. option:: --reload-ignore-worker-failure, --no-reload-ignore-worker-failure

   Ignore worker failures when auto reload is enabled

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``disabled`` | *Env:* ``GRANIAN_RELOAD_IGNORE_WORKER_FAILURE``

.. option:: -d, --debug

   Run app in debug mode

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Env:* ``LITESTAR_DEBUG``

.. option:: -P, --pdb, --use-pdb

   Drop into PDB on an exception

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Env:* ``LITESTAR_PDB``

.. option:: -q, --quiet-console

   Suppress formatted console output (useful for non-TTY environments, logs, and CI/CD)

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``disabled`` | *Env:* ``LITESTAR_QUIET_CONSOLE``

.. option:: --in-subprocess, --no-subprocess

   Deprecated compatibility option; supervised execution is always used.

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``False`` | *Env:* ``LITESTAR_GRANIAN_IN_SUBPROCESS``

.. option:: --use-litestar-logger, --no-litestar-logger

   Deprecated compatibility option; formatter matching is automatic.

   .. rst-class:: granian-option-meta

   *Type:* ``flag`` | *Default:* ``False`` | *Env:* ``LITESTAR_GRANIAN_USE_LITESTAR_LOGGER``

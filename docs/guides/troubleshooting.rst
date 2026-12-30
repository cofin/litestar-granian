Troubleshooting
===============

Common startup and runtime issues with exact error messages, causes, and fixes.

Uvicorn Starts Instead of Granian
---------------------------------

- **Symptom:** ``litestar run`` prints ``Uvicorn running on http://...`` and rejects Granian flags such as ``--runtime-mode`` with ``No such option '--runtime-mode'.`` and exit code ``2``.
- **Cause:** :class:`~litestar_granian.GranianPlugin` is not registered on the ``Litestar`` application, so Litestar falls back to its built-in Uvicorn command.
- **Fix:** Add ``GranianPlugin()`` to ``plugins=[...]`` in your app definition.

No Such Option After Upgrading
------------------------------

- **Symptom:** ``No such option '--task-impl'.`` (or another removed flag), exit code ``2``.
- **Cause:** Version ``0.19`` removed flags dropped in Granian ``3.0``, old ``v0.16`` no-op switches, and non-ASGI blocking-thread options.
- **Fix:** Update scripts using the table in :doc:`../migration/v0.19`.

Event Loop Not Available
------------------------

- **Symptom:** ``RuntimeError: 'rloop' implementation not available.`` (or another loop name), exit code ``1``.
- **Cause:** The requested :option:`--loop <litestar run --loop>` extra is not installed in the current environment.
- **Fix:** Install the matching extra (such as ``litestar-granian[uvloop]``) or pass ``--loop asyncio``.

Reload or Max RSS on Free-Threaded Python
-----------------------------------------

- **Symptom:** ``--reload is not supported on free-threaded Python`` or ``--workers-max-rss is not supported on free-threaded Python``, exit code ``2``.
- **Cause:** Granian does not support file-watching reload or RSS monitoring on free-threaded thread-based workers.
- **Fix:** Remove :option:`--reload <litestar run --reload>` (including reload path/filter flags) and :option:`--workers-max-rss <litestar run --workers-max-rss>` on ``3.14t`` and ``3.15t`` builds.

TLS File Missing or Paired Option Omitted
-----------------------------------------

- **Symptom:** ``File provided for --ssl-keyfile was not found: ...``, ``Path provided for --ssl-certfile is a directory: ...``, or ``No value provided for --ssl-keyfile``.
- **Cause:** Both :option:`--ssl-certificate <litestar run --ssl-certificate>` and :option:`--ssl-keyfile <litestar run --ssl-keyfile>` must be passed together and point to readable files unless generating local certificates.
- **Fix:** Pass both existing file paths (with a PKCS#8 key), or pass :option:`--create-self-signed-cert <litestar run --create-self-signed-cert>` for local development only.

Client Verification Without a CA File
-------------------------------------

- **Symptom:** ``--ssl-client-verify requires --ssl-ca``.
- **Cause:** Mutual TLS requires a root certificate authority file to verify client certificates.
- **Fix:** Pass :option:`--ssl-ca <litestar run --ssl-ca>` alongside :option:`--ssl-client-verify <litestar run --ssl-client-verify>`.

Static Route and Mount Counts Differ
------------------------------------

- **Symptom:** ``--static-path-route and --static-path-mount counts must match``.
- **Cause:** Each :option:`--static-path-route <litestar run --static-path-route>` needs a matching :option:`--static-path-mount <litestar run --static-path-mount>`.
- **Fix:** Repeat both flags the same number of times in matching order.

Active Formatter Cannot Be Reconstructed
----------------------------------------

- **Symptom:** ``Unable to reconstruct Litestar's active formatter for Granian. Provide a complete Granian logging configuration with --log-config. Original error: ...``
- **Cause:** The active formatter holds state that cannot be serialized across processes to the Granian child.
- **Fix:** Pass a standalone Granian dictConfig JSON file with :option:`--log-config <litestar run --log-config>`. See :doc:`logging-and-metrics`.

Automatic Static Mode Falls Back to Litestar
---------------------------------------------

- **Symptom:** ``Using Litestar for static files`` appears at ``INFO`` level and Granian does not serve static files directly.
- **Cause:** No single compatible provider plugin was found, the provider selected ASGI placement, or a mount failed validation (missing or empty directory, non-local route, or inconsistent ``directory_index``).
- **Fix:** Enable ``DEBUG`` logging on the ``litestar_granian.static`` logger to inspect the exact fallback reason. See :doc:`static-files`.

HTTP/1.1 Clients Fail in HTTP/2 Mode
------------------------------------

- **Symptom:** Plain HTTP/1.1 requests receive no response without TLS, or fail the TLS handshake with ``tlsv1 alert no application protocol``, when running with :option:`--http <litestar run --http>` ``2``.
- **Cause:** HTTP/2-only mode rejects HTTP/1.1 clients with or without TLS. Without TLS, clients must also start with prior-knowledge HTTP/2 directly, which browsers do not do.
- **Fix:** Use ``--http auto`` when serving both HTTP/1.1 and HTTP/2 clients.

Unix Socket Path Too Long
-------------------------

- **Symptom:** ``OSError: path must be shorter than SUN_LEN``, exit code ``1``.
- **Cause:** The path passed to :option:`--uds <litestar run --uds>` exceeds the operating system's Unix socket path length limit.
- **Fix:** Use a shorter socket path such as ``/run/app.sock``.

Container Killed During Shutdown
--------------------------------

- **Symptom:** Container exits with code ``137`` during ``docker stop`` or rolling deploys.
- **Cause:** The default server shutdown deadline (5 seconds plus 5 seconds supervisor grace) equals Docker's default 10-second stop timeout.
- **Fix:** Set ``stop_grace_period: 20s`` in Docker Compose, ``--stop-timeout 20`` in Docker, or ``terminationGracePeriodSeconds: 20`` in Kubernetes, and use ``tini`` with exec-form ``CMD``. See :doc:`deployment`.

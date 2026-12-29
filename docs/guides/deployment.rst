Deployment & TLS
================

Start production deployments with an explicit worker count and public network
binding:

.. code-block:: bash

   litestar --app example:app run --host 0.0.0.0 --port 8000 --workers 4 --granian-access-log

Keep the ``litestar`` process at the top of the service tree. Service managers
and container runtimes must send ``SIGINT`` or ``SIGTERM`` to that parent
process rather than directly to a Granian worker.

Process-Manager Checklist
-------------------------

- Use an init process (such as ``tini`` or Docker ``--init``) when ``litestar`` runs as container PID 1 so exited descendants are reaped cleanly.
- Send one termination signal to the Litestar parent and allow :option:`--workers-kill-timeout <litestar run --workers-kill-timeout>` plus five seconds before issuing an external ``SIGKILL``.
- Probe the configured HTTP port for readiness.
- During shutdown, verify that the port closes and no Granian descendant process remains.
- Treat a non-zero child exit as a service failure; the parent preserves Granian's exit status.

Containers
----------

The default shutdown deadline is ``--workers-kill-timeout`` (5 seconds) plus a
5-second supervisor grace period, totaling 10 seconds. Docker's default stop
timeout is also 10 seconds, so Docker can send ``SIGKILL`` right as the server
is finishing shutdown. Give the container a longer stop timeout than the server
deadline.

Use exec-form ``CMD`` with ``tini`` so ``SIGTERM`` reaches the ``litestar``
parent directly and exited workers are reaped:

.. code-block:: dockerfile

   FROM python:3.12-slim
   RUN apt-get update && apt-get install -y --no-install-recommends tini && rm -rf /var/lib/apt/lists/*
   WORKDIR /app
   COPY example.py ./
   RUN pip install --no-cache-dir litestar-granian
   ENTRYPOINT ["/usr/bin/tini", "--"]
   CMD ["litestar", "--app", "example:app", "run", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]

In Docker Compose, set ``stop_grace_period`` higher than
``workers_kill_timeout + 5``:

.. code-block:: yaml

   services:
     app:
       build: .
       ports:
         - "8000:8000"
       stop_grace_period: 20s

Kubernetes
----------

Set ``terminationGracePeriodSeconds`` above ``workers_kill_timeout + 5`` and
probe the application port for readiness:

.. code-block:: yaml

   spec:
     terminationGracePeriodSeconds: 20
     containers:
       - name: app
         image: example-app:latest
         ports:
           - containerPort: 8000
         readinessProbe:
           httpGet:
             path: /
             port: 8000

systemd
-------

Use ``KillMode=mixed`` so ``SIGTERM`` goes only to the ``litestar`` parent while
stray descendants are still cleaned up after ``TimeoutStopSec`` expires:

.. code-block:: ini

   [Unit]
   Description=Litestar Granian application
   After=network.target

   [Service]
   Type=simple
   WorkingDirectory=/srv/app
   RuntimeDirectory=litestar
   ExecStart=/srv/app/.venv/bin/litestar --app example:app run --host 0.0.0.0 --port 8000 --workers 4
   KillMode=mixed
   TimeoutStopSec=20
   Restart=on-failure

   [Install]
   WantedBy=multi-user.target

Reverse Proxy and Unix Sockets
------------------------------

Bind a Unix domain socket with explicit octal permissions when running behind a
local reverse proxy. Make sure ``/run/litestar`` exists and is writable by the
service user, and that the proxy user can access it through the socket group:

.. code-block:: bash

   litestar --app example:app run --uds /run/litestar/app.sock --uds-permissions 660 --workers 4

When running under systemd, add ``RuntimeDirectory=litestar`` to the unit so
``/run/litestar`` is created automatically.

Forward HTTP and WebSocket headers from nginx to the socket:

.. code-block:: nginx

   map $http_upgrade $connection_upgrade {
       default upgrade;
       ''      close;
   }

   server {
       listen 80;
       server_name example.com;

       location / {
           proxy_pass http://unix:/run/litestar/app.sock;
           proxy_http_version 1.1;
           proxy_set_header Host $host;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
           proxy_set_header X-Forwarded-Proto $scheme;
           proxy_set_header Upgrade $http_upgrade;
           proxy_set_header Connection $connection_upgrade;
       }
   }

Forwarded Headers
-----------------

Wrap the application with ``wrap_asgi_with_proxy_headers`` from
``granian.utils.proxies`` to apply ``X-Forwarded-For`` and
``X-Forwarded-Proto`` only from trusted proxy hosts:

.. literalinclude:: /examples/proxy_headers.py
   :language: python

Requests from hosts outside ``trusted_hosts`` leave ``request.client`` and
``request.url.scheme`` unchanged. Over a Unix domain socket, the ASGI client
host is an empty string, so IP-based ``trusted_hosts`` entries do not match;
pass ``trusted_hosts="*"`` only when socket permissions (such as
``--uds-permissions 660``) restrict access to the reverse proxy.

TLS and Client Certificates
---------------------------

For Granian-managed TLS, pass both a certificate and a PKCS#8 private key:

.. code-block:: bash

   litestar --app example:app run --ssl-certificate server.crt --ssl-keyfile server.key

Granian requires PKCS#8 keys. Convert an older RSA key with ``openssl``:

.. code-block:: bash

   openssl pkcs8 -topk8 -nocrypt -in server.rsa.key -out server.key

Use repeatable :option:`--ssl-ciphers <litestar run --ssl-ciphers>` to restrict
rustls cipher suites in preference order. When
:option:`--ssl-protocol-min <litestar run --ssl-protocol-min>` is ``tls1.3``
(the default), include at least one TLS 1.3 cipher suite.

For mutual TLS (mTLS), pass both :option:`--ssl-ca <litestar run --ssl-ca>` and
:option:`--ssl-client-verify <litestar run --ssl-client-verify>`:

.. code-block:: bash

   litestar --app example:app run --ssl-certificate server.crt --ssl-keyfile server.key --ssl-ca ca.crt --ssl-client-verify

Clients without a certificate signed by ``ca.crt`` fail the TLS handshake. For
local development only, pass
:option:`--create-self-signed-cert <litestar run --create-self-signed-cert>` to
generate a certificate and key if they do not exist yet.

Signals and Exit Status
-----------------------

.. mermaid::

   flowchart LR
       Signal["SIGINT / SIGTERM"] --> Parent["Litestar Parent"]
       Parent --> Forward["Forward Signal to Granian Supervisor"]
       Forward --> Wait["Await workers-kill-timeout + 5s"]
       Wait --> Lifespan["Unwind Litestar server_lifespan"]

1. The first ``SIGINT`` or ``SIGTERM`` is forwarded to the Granian supervisor process.
2. The parent waits for :option:`--workers-kill-timeout <litestar run --workers-kill-timeout>` plus five seconds (on free-threaded Python builds, Granian does not accept ``--workers-kill-timeout``, so the parent supervisor enforces the deadline directly).
3. A second termination signal or an expired deadline forcefully terminates the Granian process group.
4. Litestar unwinds its ``server_lifespan`` context managers before the parent exits.

On POSIX, ``SIGHUP`` is forwarded to Granian, which treats it as a native
worker-reload signal rather than a shutdown request. A terminal hangup therefore
does not stop a supervised server; use ``SIGINT`` or ``SIGTERM``. On Windows,
the parent requests graceful shutdown with ``CTRL_BREAK_EVENT`` before falling
back to a process-tree kill.

A normal Granian exit code is returned unchanged. A POSIX signal exit is
normalized to the shell convention ``128 + signal``, so an unhandled ``SIGTERM``
exit reports ``143``.

Environment Files and Working Directories
-----------------------------------------

:option:`--env-files <litestar run --env-files>` and
:option:`--working-dir <litestar run --working-dir>` configure Granian workers
only. Environment variables required by Litestar ``server_lifespan`` integrations
must already exist in the parent process environment.

Linux Socket Tuning for Worker Reloads
--------------------------------------

Granian 2.8+ binds independent per-worker listener sockets on Linux using
``SO_REUSEPORT``. When a worker is stopped or respawned (such as via ``SIGHUP``,
:option:`--workers-lifetime <litestar run --workers-lifetime>`, or
:option:`--respawn-failed-workers <litestar run --respawn-failed-workers>`), the
Linux kernel requires kernel ``>= 5.14`` and ``net.ipv4.tcp_migrate_req=1`` to
migrate pending ``SYN`` and ``ACK`` connection requests from the closing
listener socket to surviving worker sockets without dropping client connections:

.. code-block:: bash

   sysctl -w net.ipv4.tcp_migrate_req=1

To persist this setting across reboots, add ``/etc/sysctl.d/99-granian.conf``:

.. code-block:: ini

   net.ipv4.tcp_migrate_req = 1

For a complete option inventory, see the :doc:`../reference/cli`.

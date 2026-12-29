Guides
======

Operational guides for configuring, observing, serving static files, and
deploying Litestar applications with Granian.

In This Section
---------------

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Guide
     - Topics Covered
   * - :doc:`configuration`
     - Network bindings, hot reload, worker and Rust runtime thread tuning, optional event loops (``uvloop``, ``rloop``, ``winloop``, ``zuvloop``), HTTP/1 and HTTP/2, and TLS.
   * - :doc:`logging-and-metrics`
     - Automatic Litestar formatter reconstruction in Granian workers, explicit :option:`--log-config <litestar run --log-config>` JSON overrides, access logs, and Prometheus metrics.
   * - :doc:`static-files`
     - Native Rust static file mounts (:option:`--static-path-mount <litestar run --static-path-mount>`) and ``GranianPlugin(static="auto")`` provider discovery.
   * - :doc:`deployment`
     - Containers, Kubernetes, systemd, reverse proxies, Unix sockets, TLS, mTLS, signal handling, and Linux ``SO_REUSEPORT`` tuning.
   * - :doc:`troubleshooting`
     - Common startup and runtime errors with exact messages, causes, and fixes.

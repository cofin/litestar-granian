:layout: landing
:description: Run Litestar apps on Granian's Rust ASGI server with HTTP/2, WebSockets, native static files, and free-threaded Python.

.. title:: Litestar Granian

.. meta::
   :keywords: Litestar, Granian, ASGI, HTTP/2, WebSocket, Python, Rust, free-threaded, uvloop, static files, server

.. container::
   :name: home-head

   .. raw:: html

      <div class="granian-hero">
          <img src="_static/banner-inline-light.svg" alt="Litestar Granian" class="granian-hero-banner granian-hero-banner--light" width="760" height="184" />
          <img src="_static/banner-inline-dark.svg" alt="Litestar Granian" class="granian-hero-banner granian-hero-banner--dark" width="760" height="184" />
      </div>

   .. container:: badges
      :name: badges

      .. image:: https://img.shields.io/github/actions/workflow/status/litestar-org/litestar-granian/ci.yml?labelColor=202235&logo=github&logoColor=edb641&label=CI
         :alt: GitHub Actions CI Workflow Status
         :target: https://github.com/litestar-org/litestar-granian/actions/workflows/ci.yml

      .. image:: https://img.shields.io/github/actions/workflow/status/litestar-org/litestar-granian/docs.yml?labelColor=202235&logo=github&logoColor=edb641&label=Docs
         :alt: Documentation Build Workflow Status
         :target: https://github.com/litestar-org/litestar-granian/actions/workflows/docs.yml

      .. image:: https://img.shields.io/pypi/v/litestar-granian?labelColor=202235&color=edb641&logo=python&logoColor=edb641
         :alt: PyPI Version
         :target: https://pypi.org/project/litestar-granian/

      .. image:: https://img.shields.io/pypi/pyversions/litestar-granian?labelColor=202235&color=edb641&logo=python&logoColor=edb641
         :alt: Supported Python Versions
         :target: https://pypi.org/project/litestar-granian/

      .. image:: https://img.shields.io/pypi/l/litestar-granian?labelColor=202235&color=edb641
         :alt: MIT License
         :target: https://github.com/litestar-org/litestar-granian/blob/main/LICENSE

.. rst-class:: lead

   Run `Litestar <https://litestar.dev/>`_ apps on Granian's Rust ASGI server with HTTP/2, WebSockets, native static files, and free-threaded Python.

Run Litestar applications on `Granian <https://github.com/emmett-framework/granian>`_ while preserving Litestar server lifespans, signal supervision, logging formatters, and native static asset serving.

.. container:: buttons wrap

   .. raw:: html

      <a href="getting-started/quickstart.html" class="lg-btn lg-btn--primary btn-no-wrap">Get Started</a>
      <a href="guides/configuration.html" class="lg-btn lg-btn--secondary btn-no-wrap">Configuration Guide</a>
      <a href="reference/index.html" class="lg-btn lg-btn--secondary btn-no-wrap">API &amp; CLI Reference</a>

.. grid:: 1 1 2 2
   :padding: 0
   :gutter: 3

   .. grid-item-card:: Getting Started
      :link: getting-started/index
      :link-type: doc

      Installation, quickstart, ``v0.16`` and ``v0.19`` migration notes, contribution workflow, and release changelog.

   .. grid-item-card:: Guides
      :link: guides/index
      :link-type: doc

      Runtime configuration, event loops, automatic formatter matching, Prometheus metrics, native static files, and production deployment.

   .. grid-item-card:: Reference
      :link: reference/index
      :link-type: doc

      :class:`~litestar_granian.GranianPlugin` API documentation, generated ``litestar run`` CLI reference, and compatibility matrix.

   .. grid-item-card:: Free-Threaded Python Ready
      :link: reference/compatibility
      :link-type: doc

      Tested across Python 3.11-3.15 including free-threaded ``3.14t`` and ``3.15t`` builds with ``asyncio``, ``uvloop``, ``rloop``, ``winloop``, and ``zuvloop``.

Install
-------

.. tab-set::

   .. tab-item:: uv
      :sync: uv

      .. code-block:: bash

         uv add litestar-granian

   .. tab-item:: pip
      :sync: pip

      .. code-block:: bash

         pip install litestar-granian

   .. tab-item:: pdm
      :sync: pdm

      .. code-block:: bash

         pdm add litestar-granian

   .. tab-item:: poetry
      :sync: poetry

      .. code-block:: bash

         poetry add litestar-granian

Minimal example
---------------

Register :class:`~litestar_granian.GranianPlugin` on your ``Litestar`` application:

.. literalinclude:: /examples/app.py
   :language: python

Start the server with the standard ``litestar run`` command:

.. code-block:: bash

   litestar --app example:app run

Core capabilities
-----------------

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Capability
     - Summary
   * - **Drop-in** ``litestar run``
     - Replaces ``litestar run`` with a Granian-backed server command while preserving standard Litestar flags and ``LITESTAR_*`` environment variables.
   * - **Supervised process group**
     - The Litestar parent process enters ``server_lifespan`` context managers once and supervises a Granian child process group with signal forwarding.
   * - **Automatic formatter matching**
     - Reconstructs Litestar's active standard, JSON, or ``structlog`` formatter inside Granian workers without coupling parent handlers or queues across processes.
   * - **Rust static file serving**
     - Serves static asset directories directly from Granian via :option:`--static-path-mount <litestar run --static-path-mount>` or ``GranianPlugin(static="auto")`` provider discovery.
   * - **Free-threaded Python ready**
     - Tested across Python 3.11-3.15 including free-threaded ``3.14t`` and ``3.15t`` builds with ``asyncio``, ``uvloop``, ``rloop``, ``winloop``, and ``zuvloop``.

Runtime architecture
--------------------

When ``litestar run`` starts, the Litestar parent process enters application ``server_lifespan`` hooks once, prepares a temporary mode-``0600`` logging configuration if a compatible formatter is active, and spawns a supervised Granian worker group:

.. mermaid::

   flowchart LR
       CLI["litestar run CLI"] --> Parent["Litestar Parent (server_lifespan and Signal Forwarder)"]
       Parent --> LogCfg["Formatter Bridge (Mode-0600 Log Config)"]
       Parent --> Granian["Granian Supervisor Process Group"]
       Granian --> Workers["Rust HTTP/1, HTTP/2, and WebSocket Workers"]
       Workers --> App["Litestar ASGI Application"]

.. toctree::
   :hidden:
   :titlesonly:
   :caption: Getting Started

   Overview <getting-started/index>
   Quickstart <getting-started/quickstart>
   Migration (v0.19) <migration/v0.19>
   Migration (v0.16) <migration/v0.16>

.. toctree::
   :hidden:
   :titlesonly:
   :caption: Guides

   Overview <guides/index>
   Configuration & Runtime <guides/configuration>
   Logging & Metrics <guides/logging-and-metrics>
   Static Files <guides/static-files>
   Deployment & TLS <guides/deployment>
   Troubleshooting <guides/troubleshooting>

.. toctree::
   :hidden:
   :titlesonly:
   :caption: Reference

   Overview <reference/index>
   Plugin API <reference/plugin>
   CLI Reference <reference/cli>
   Compatibility & Behavior <reference/compatibility>

.. toctree::
   :hidden:
   :titlesonly:
   :caption: Project

   Contributing <contribution-guide>
   Changelog <changelog>

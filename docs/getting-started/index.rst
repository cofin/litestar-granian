Getting Started
===============

``litestar-granian`` integrates the Rust-powered
`Granian <https://github.com/emmett-framework/granian>`_ HTTP server with
`Litestar <https://litestar.dev/>`_ so ``litestar run`` executes under a
supervised Granian worker group while preserving Litestar server lifespans,
logging formatters, and CLI conventions.

Installation
------------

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

Litestar 2 includes the CLI dependencies by default. On Litestar 3, also install
``litestar[cli]`` (for example ``uv add "litestar[cli]" litestar-granian``) to
use ``litestar run``.

In This Section
---------------

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Page
     - Description
   * - :doc:`quickstart`
     - Create a minimal Litestar application with :class:`~litestar_granian.GranianPlugin` and run it locally with ``litestar run``.
   * - :doc:`../migration/v0.19`
     - Upgrade notes for Granian ``3.0``, removed options, and new runtime and backpressure controls.
   * - :doc:`../migration/v0.16`
     - Upgrade notes for the unified supervised process model and automatic formatter matching.
   * - :doc:`../contribution-guide`
     - Local development setup, testing expectations, and release workflow.
   * - :doc:`../changelog`
     - Release history for ``litestar-granian``.

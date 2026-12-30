Quickstart
==========

This guide takes you from an empty file to a running Litestar application
powered by Granian.

Install
-------

Install ``litestar-granian`` with your preferred package manager:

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

Create the Application
----------------------

Save this example as ``example.py``:

.. literalinclude:: /examples/app.py
   :language: python

Run the Server
--------------

Start the regular Litestar CLI:

.. code-block:: bash

   litestar --app example:app run

:class:`~litestar_granian.GranianPlugin` registers the ``run`` command and
starts Granian behind a supervised Litestar parent process.

Verify the Endpoint
-------------------

Open ``http://127.0.0.1:8000/`` in a browser, or run:

.. code-block:: bash

   curl http://127.0.0.1:8000/

The response payload is:

.. code-block:: json

   {"hello":"world"}

Press ``Ctrl+C`` in the server terminal. The port closes cleanly and the command
returns to your shell after unwinding any Litestar server lifespans.

Next Steps
----------

- Read :doc:`../guides/configuration` for bindings, reload, protocols, TLS, workers, and optional event loops.
- Read :doc:`../guides/deployment` for signal handling, graceful shutdown deadlines, and Linux socket tuning.
- Read :doc:`../guides/logging-and-metrics` for automatic formatter matching and Prometheus metrics.
- Keep the :doc:`../reference/cli` open for the complete option list.

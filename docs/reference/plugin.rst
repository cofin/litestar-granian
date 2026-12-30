Plugin API
==========

.. py:module:: litestar_granian

Public API exports for the ``litestar_granian`` package.

.. code-block:: python

   from litestar_granian import GranianPlugin, __project__, __version__

Pass ``static="auto"`` to discover a single compatible static-file provider
plugin automatically:

.. code-block:: python

   from litestar import Litestar
   from litestar_granian import GranianPlugin

   app = Litestar(route_handlers=[], plugins=[GranianPlugin(static="auto")])

Plugin
------

.. autoclass:: litestar_granian.GranianPlugin
   :members: static
   :exclude-members: on_cli_init, on_app_init
   :no-inherited-members:
   :show-inheritance:

.. autodata:: litestar_granian.plugin.StaticMode
   :no-value:

Package Metadata
----------------

.. autodata:: litestar_granian.__project__

.. autodata:: litestar_granian.__version__

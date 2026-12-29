Plugin API
==========

.. py:module:: litestar_granian

Public API exports for the ``litestar_granian`` package.

.. code-block:: python

   from litestar_granian import GranianPlugin, __project__, __version__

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

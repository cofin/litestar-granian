Static Files
============

Granian can serve static directories directly from Rust without routing static
asset requests through the Python ASGI worker layer.

Explicit Native Mounts
----------------------

Pair every URL route prefix with one directory mount:

.. code-block:: bash

   litestar --app example:app run --static-path-route /assets --static-path-mount static

Save this file as ``static/index.html``:

.. literalinclude:: /examples/static/index.html
   :language: html

Repeat both options in the same order for multiple mounts; their counts must
match. Pass :option:`--static-path-dir-to-file <litestar run --static-path-dir-to-file>`
to serve a directory index file such as ``index.html`` (enabling SPA HTML mode),
or pass :option:`--static-path-expires <litestar run --static-path-expires>` ``0``
to disable cache expiration headers.

Provider Auto-Discovery
-----------------------

``GranianPlugin(static="auto")`` inspects the Litestar application for exactly
one registered plugin with a callable ``get_static_server_config()`` method:

.. literalinclude:: /examples/static_provider.py
   :language: python

The returned object uses these fields:

- ``mounts``: non-empty sequence of mount objects, each with ``route`` (local absolute URL path), ``directory`` (existing non-empty directory path), and optional ``directory_index`` (filename only, consistent across all mounts).
- ``placement`` (optional): ``"native"`` to promote mounts to Granian, or ``"asgi"`` to keep Litestar static routing.
- ``reason`` (optional): explanation logged when falling back (also checks ``fallback_reason``).

If no provider is registered, multiple providers are present, the provider
selects ASGI placement, the application is mounted under a URL sub-path
(:option:`--url-path-prefix <litestar run --url-path-prefix>` or a non-root
``Litestar(path=...)``), paths are unsafe, or the returned configuration is
malformed, :class:`~litestar_granian.GranianPlugin` logs
``Using Litestar for static files`` at ``INFO`` level (and the detailed reason
at ``DEBUG`` level on the ``litestar_granian.static`` logger) and leaves
Litestar's Python static router in place. Explicit
:option:`--static-path-route <litestar run --static-path-route>` and
:option:`--static-path-mount <litestar run --static-path-mount>` CLI options
always take precedence over auto-discovery.

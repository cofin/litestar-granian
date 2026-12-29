Contribution Guide
==================

Setting Up the Environment
--------------------------

1. Run ``make install-uv`` to install `uv <https://docs.astral.sh/uv/>`_ if not already installed.
2. Run ``make install`` to install all dependencies and pre-commit hooks.

Code Contributions
------------------

Workflow
~~~~~~~~

1. `Fork <https://github.com/cofin/litestar-granian/fork>`_ the `litestar-granian repository <https://github.com/cofin/litestar-granian>`_.
2. Clone your fork locally with ``git``.
3. `Set up the environment <Setting Up the Environment_>`__.
4. Make your changes.
5. Run ``make lint`` or ``uvx prek run --all-files`` to run linters and formatters.
6. Commit your changes to ``git``.
7. Push the changes to your fork.
8. Open a `pull request <https://docs.github.com/en/pull-requests>`_ with a descriptive Conventional Commit title indicating what it changes.

.. tip::

   Pull requests and commits must follow the
   `Conventional Commits <https://www.conventionalcommits.org>`_ specification.

Guidelines for Writing Code
---------------------------

- All code must be strictly `typed <https://peps.python.org/pep-0484/>`_ and validated with `mypy <https://mypy.readthedocs.io/en/stable/>`_ and Pyright.
- All code must be tested with `pytest <https://docs.pytest.org/en/stable/>`_.
- All code must be formatted and linted with `Ruff <https://docs.astral.sh/ruff/>`_.

Writing and Running Tests
~~~~~~~~~~~~~~~~~~~~~~~~~

Run the complete test suite with ``make test``. Use a focused
``uv run pytest path/to/test_file.py`` command while developing, then run
``make lint``, ``make type-check``, ``make docs``, and ``make build`` before
release.

Runtime changes should cover both focused command-building behavior and real
subprocess shutdown. Signal tests must target the top-level Litestar PID and
verify that the port closes, server lifespans unwind, and no Granian descendant
is orphaned.

Project Documentation
---------------------

The documentation lives in the ``docs/`` directory and is built with
`Sphinx <https://www.sphinx-doc.org/>`_ and the
`Shibuya <https://shibuya.lepture.com/>`_ theme from reStructuredText sources.
``llms.txt`` and ``llms-full.txt`` are generated from the pages on every build
and are not edited by hand.

Running the Docs Locally
~~~~~~~~~~~~~~~~~~~~~~~~

Serve the documentation locally with ``make docs-serve``, validate external links
with ``make docs-linkcheck``, or build and verify all documentation artifacts
with ``make docs``.

Creating a New Release
----------------------

1. Increment the version in `pyproject.toml <https://github.com/cofin/litestar-granian/blob/main/pyproject.toml>`_ following `Semantic Versioning <https://semver.org/>`_ and `PEP 440 <https://peps.python.org/pep-0440/>`_.
2. `Draft a new release <https://github.com/cofin/litestar-granian/releases/new>`_ on GitHub using ``vMAJOR.MINOR.PATCH`` as both the tag and release title.
3. Commit your changes and push to ``main``.
4. Publish the release and verify that the GitHub Actions release workflow completes cleanly.

Contribution Guide
==================

Setting Up the Environment
--------------------------

1. Run ``make install-uv`` to install `uv <https://docs.astral.sh/uv/>`_ if not already installed.
2. Run ``make install`` to install all dependencies.
3. Run ``uvx prek install`` if you want git hooks locally, or ``uvx prek run --all-files`` before opening a pull request.

Code Contributions
------------------

.. important::
   We use a vouching system here, so PRs from outside contributors without an existing vouch are closed automatically.
   Before opening a PR, talk through the problem and your approach on an
   `issue <https://github.com/litestar-org/litestar-granian/issues>`_, in
   `GitHub Discussions <https://github.com/litestar-org/litestar-granian/discussions>`_, or on
   `Discord <https://discord.gg/litestar>`_. Using AI tools to help write code is fine if you understand the changes,
   explain them yourself, and follow our
   `AI Policy <https://github.com/litestar-org/litestar-granian/blob/main/AI_POLICY.md>`_.

Workflow
~~~~~~~~

1. `Fork <https://github.com/litestar-org/litestar-granian/fork>`_ the `litestar-granian repository <https://github.com/litestar-org/litestar-granian>`_.
2. Clone your fork locally with ``git``.
3. `Set up the environment <Setting Up the Environment_>`__.
4. Make your changes.
5. Run ``make lint`` or ``uvx prek run --all-files`` to run linters and formatters.
6. Commit your changes to ``git``.
7. Push the changes to your fork.
8. Open a `pull request <https://docs.github.com/en/pull-requests>`_ directly on GitHub once vouched (if you opened one
   before being vouched, a maintainer commenting ``!vouch`` on the closed pull request will reopen it automatically).
   Keep "Allow edits by maintainers" enabled on personal forks if you would like maintainers to help with small fixes.
   Give it a descriptive Conventional Commit title indicating what it changes.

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

1. Update ``docs/changelog.rst`` with the release changes.
2. Run ``make release bump=patch`` (or ``minor`` / ``major``) to bump the version, rebuild docs, and build distributions.
3. Open a pull request with the release commit and merge it to ``main``.
4. `Draft and publish a new release <https://github.com/litestar-org/litestar-granian/releases/new>`_ on GitHub using ``vMAJOR.MINOR.PATCH`` as both the tag and release title. Publishing the release triggers the PyPI publish workflow.

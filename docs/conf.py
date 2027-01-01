"""Sphinx documentation configuration for Litestar Granian.

Section auto-labels stay capped at ``autosectionlabel_maxdepth = 2`` so repeated
changelog subsection headings such as ``Added`` and ``Changed`` never collide
under ``sphinx-build -W``. Setting ``_LITESTAR_GRANIAN_DOCS_OFFLINE=1`` disables
remote intersphinx inventory fetches and adds narrow offline nitpick exclusions
for external base classes.
"""

from __future__ import annotations

import datetime as dt
import os
from inspect import getdoc
from types import UnionType
from typing import TYPE_CHECKING, Any

from litestar_granian.__metadata__ import __version__

if TYPE_CHECKING:
    from sphinx.application import Sphinx

current_year = dt.datetime.now(tz=dt.UTC).year
project = "Litestar Granian"
author = "Litestar Organization"
copyright = f"{current_year}, Litestar Organization"
version = __version__
release = __version__

_OFFLINE = os.getenv("_LITESTAR_GRANIAN_DOCS_OFFLINE", "").strip().lower() in {"1", "true", "yes"}

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosectionlabel",
    "sphinx.ext.githubpages",
    "sphinx.ext.intersphinx",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx_copybutton",
    "sphinx_design",
    "sphinxcontrib.mermaid",
    "tools.sphinx_ext.llms_txt",
    "tools.sphinx_ext.redirects",
]

intersphinx_mapping: dict[str, tuple[str, str | None]] = (
    {}
    if _OFFLINE
    else {
        "python": ("https://docs.python.org/3", None),
        "litestar": ("https://docs.litestar.dev/latest/", None),
        "click": ("https://click.palletsprojects.com/en/stable/", None),
    }
)

nitpicky = True
nitpick_ignore: list[tuple[str, str]] = [
    ("py:class", "'off'"),
    ("py:class", "'auto'"),
    *(
        [
            ("py:class", "InitPlugin"),
            ("py:class", "CLIPlugin"),
            ("py:class", "litestar.plugins.InitPlugin"),
            ("py:class", "litestar.plugins.CLIPlugin"),
            ("py:class", "litestar.plugins.base.InitPlugin"),
            ("py:class", "litestar.plugins.base.CLIPlugin"),
            ("py:data", "typing.Literal"),
            ("py:class", "typing.Literal"),
            ("py:class", "Literal"),
        ]
        if _OFFLINE
        else []
    ),
]

napoleon_numpy_docstring = False
napoleon_use_admonition_for_examples = True
napoleon_use_admonition_for_notes = True
napoleon_use_ivar = True
napoleon_preprocess_types = True

autodoc_default_options = {
    "members": True,
    "show-inheritance": True,
    "special-members": False,
}
autodoc_member_order = "bysource"
autodoc_preserve_defaults = True
autodoc_typehints = "description"
autodoc_typehints_description_target = "documented_params"
autodoc_use_legacy_class_based = True
python_maximum_signature_line_length = 68
python_use_unqualified_type_names = True
python_display_short_literal_types = True
toc_object_entries = False

autosectionlabel_prefix_document = True
autosectionlabel_maxdepth = 2
viewcode_follow_imported_members = False

copybutton_prompt_text = "$ "

mermaid_version = "11.4.1"
mermaid_init_js = """
mermaid.initialize({
    startOnLoad: true,
    theme: "base",
    flowchart: { curve: "basis", padding: 14, nodeSpacing: 42, rankSpacing: 48 },
    themeVariables: {
        fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif",
        fontSize: "14px",
        primaryColor: "#fef9ec",
        primaryTextColor: "#202235",
        primaryBorderColor: "#edb641",
        lineColor: "#64748b",
        secondaryColor: "#eff6ff",
        secondaryTextColor: "#202235",
        secondaryBorderColor: "#93c5fd",
        tertiaryColor: "#ecfdf5",
        tertiaryTextColor: "#202235",
        tertiaryBorderColor: "#86efac",
        clusterBkg: "#f8fafc",
        clusterBorder: "#cbd5e1",
        edgeLabelBackground: "#ffffff"
    }
});
"""

exclude_patterns = ["_build", "assets", "examples", "Thumbs.db", ".DS_Store"]
linkcheck_ignore = [
    r"^http://localhost(?::\d+)?(?:/.*)?$",
    r"^http://127\.0\.0\.1(?::\d+)?(?:/.*)?$",
    r"^https://discord\.gg/",
    r"^https://img\.shields\.io/",
    r"^https://litestar-org\.github\.io/litestar-granian/",
]

pygments_style = "default"
html_theme = "shibuya"
html_title = "Litestar Granian"
html_short_title = "Granian"
html_baseurl = "https://litestar-org.github.io/litestar-granian/"
llms_txt_base_url = "https://litestar-org.github.io/litestar-granian/"
html_static_path = ["_static", "assets"]
html_extra_path = [
    "assets/favicon.ico",
    "assets/favicon.svg",
    "assets/favicon.png",
    "assets/favicon-16x16.png",
    "assets/favicon-32x32.png",
    "assets/favicon-48x48.png",
    "assets/apple-touch-icon.png",
    "assets/android-chrome-192x192.png",
    "assets/android-chrome-512x512.png",
    "assets/site.webmanifest",
]
html_css_files = ["custom.css", "syntax-highlighting.css"]
html_favicon = "assets/favicon.svg"

html_meta = {
    "description": "Run Litestar apps on Granian's Rust ASGI server with HTTP/2, WebSockets, native static files, and free-threaded Python.",
    "keywords": "asgi, asgi-server, asyncio, free-threaded, granian, http, http2, litestar, litestar-plugin, python, rust, static-files, structlog, uvloop, web-server, websockets",
    "author": "Litestar Organization",
    "og:title": "Litestar Granian Documentation",
    "og:type": "website",
    "og:description": "Run Litestar apps on Granian's Rust ASGI server with HTTP/2, WebSockets, native static files, and free-threaded Python.",
    "og:site_name": "Litestar Granian",
    "twitter:card": "summary_large_image",
}

html_context = {
    "source_type": "github",
    "source_user": "litestar-org",
    "source_repo": "litestar-granian",
    "version": release,
}

html_theme_options: dict[str, Any] = {
    "logo_target": "/",
    "accent_color": "amber",
    "light_logo": "_static/logo.svg",
    "dark_logo": "_static/logo.svg",
    "github_url": "https://github.com/litestar-org/litestar-granian",
    "discord_url": "https://discord.gg/litestar",
    "navigation_with_keys": True,
    "globaltoc_expand_depth": 1,
    "nav_links": [
        {
            "title": "Getting Started",
            "url": "getting-started/index",
            "children": [
                {
                    "title": "Overview",
                    "url": "getting-started/index",
                    "summary": "Install litestar-granian and explore the docs",
                },
                {
                    "title": "Quickstart",
                    "url": "getting-started/quickstart",
                    "summary": "Run your first Litestar app on Granian",
                },
                {
                    "title": "Migration (v0.19)",
                    "url": "migration/v0.19",
                    "summary": "Granian 3.0 upgrade notes and removed flags",
                },
                {
                    "title": "Migration (v0.16)",
                    "url": "migration/v0.16",
                    "summary": "Upgrade notes for the supervised runtime model",
                },
            ],
        },
        {
            "title": "Guides",
            "url": "guides/index",
            "children": [
                {
                    "title": "Overview",
                    "url": "guides/index",
                    "summary": "Operational guides for configuring and deploying Granian",
                },
                {
                    "title": "Configuration & Runtime",
                    "url": "guides/configuration",
                    "summary": "Bindings, workers, runtime threads, HTTP/2, TLS, and event loops",
                },
                {
                    "title": "Logging & Metrics",
                    "url": "guides/logging-and-metrics",
                    "summary": "Automatic formatter matching, --log-config, and Prometheus metrics",
                },
                {
                    "title": "Static Files",
                    "url": "guides/static-files",
                    "summary": "Native Rust static mounts and provider auto-discovery",
                },
                {
                    "title": "Deployment & TLS",
                    "url": "guides/deployment",
                    "summary": "Containers, systemd, reverse proxies, TLS, and signals",
                },
                {
                    "title": "Troubleshooting",
                    "url": "guides/troubleshooting",
                    "summary": "Common startup errors, causes, and fixes",
                },
            ],
        },
        {
            "title": "Reference",
            "url": "reference/index",
            "children": [
                {
                    "title": "Overview",
                    "url": "reference/index",
                    "summary": "API, CLI, and compatibility reference",
                },
                {
                    "title": "Plugin API",
                    "url": "reference/plugin",
                    "summary": "GranianPlugin, StaticMode, and package metadata",
                },
                {
                    "title": "CLI Reference",
                    "url": "reference/cli",
                    "summary": "Complete litestar run option reference grouped by subsystem",
                },
                {
                    "title": "Compatibility & Behavior",
                    "url": "reference/compatibility",
                    "summary": "Supported versions, aliases, env precedence, and extras",
                },
            ],
        },
        {
            "title": "Project",
            "children": [
                {
                    "title": "Contributing",
                    "url": "contribution-guide",
                    "summary": "Local environment setup, testing, and release workflow",
                    "icon": "contributing",
                },
                {
                    "title": "Changelog",
                    "url": "changelog",
                    "summary": "Release history for litestar-granian",
                    "icon": "releases",
                },
                {
                    "title": "Litestar Organization",
                    "url": "https://litestar.dev/about/organization",
                    "summary": "Details about the Litestar organization and maintainers",
                    "icon": "org",
                },
                {
                    "title": "Code of Conduct",
                    "url": "https://github.com/litestar-org/.github?tab=coc-ov-file",
                    "summary": "Community standards and etiquette",
                    "icon": "coc",
                },
                {
                    "title": "Security",
                    "url": "https://github.com/litestar-org/.github?tab=coc-ov-file#security-ov-file",
                    "summary": "Security reporting guidelines",
                    "icon": "coc",
                },
                {
                    "title": "Discord Help Forum",
                    "url": "https://discord.gg/litestar",
                    "summary": "Ask questions and get help in Discord",
                    "icon": "coc",
                },
                {
                    "title": "Sponsor",
                    "url": "https://github.com/sponsors/litestar-org",
                    "icon": "heart",
                },
            ],
        },
    ],
}

__all__ = ("drop_type_docstring", "setup")


def drop_type_docstring(
    app: Sphinx,
    what: str,
    name: str,
    obj: object,
    options: object,
    lines: list[str],
) -> None:
    """Remove built-in ``str`` or ``UnionType`` docstrings from documented data items.

    Args:
        app: Active Sphinx application instance.
        what: Documented object category.
        name: Fully qualified symbol name.
        obj: Runtime object being documented.
        options: Directive options.
        lines: Mutable docstring line buffer.
    """
    if what == "data" and isinstance(obj, (str, UnionType)):
        type_doc = getdoc(type(obj)) or ""
        if type_doc and lines[:1] == type_doc.splitlines()[:1]:
            lines.clear()


def setup(app: Sphinx) -> dict[str, bool]:
    """Initialize Shibuya theme and autodoc docstring hooks.

    Args:
        app: Active Sphinx application instance.

    Returns:
        Extension parallel safety metadata.
    """
    app.connect("autodoc-process-docstring", drop_type_docstring)
    app.setup_extension("shibuya")
    return {"parallel_read_safe": True, "parallel_write_safe": True}

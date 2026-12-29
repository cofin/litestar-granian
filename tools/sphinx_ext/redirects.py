"""Sphinx extension emitting fragment-preserving trailing-slash redirect stubs."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sphinx.application import Sphinx

__all__ = ("on_build_finished", "setup")

_EXCLUDED_TOP_LEVEL = frozenset({"_static", "_modules", "_sources", "_images"})
_EXCLUDED_PAGES = frozenset({"index.html", "404.html", "search.html", "genindex.html", "py-modindex.html"})
_HTML_BUILDERS = frozenset({"html", "dirhtml", "singlehtml"})


def on_build_finished(app: Sphinx, exception: Exception | None) -> None:
    """Emit ``<page>/index.html`` redirects pointing to ``../<page>.html``.

    Args:
        app: Active Sphinx application instance.
        exception: Build exception if the build failed.
    """
    if exception is not None or getattr(app.builder, "name", "") not in _HTML_BUILDERS:
        return
    site_dir = Path(app.outdir)
    normalized_base = str(getattr(app.config, "html_baseurl", "")).rstrip("/")
    for html_file in sorted(site_dir.rglob("*.html")):
        rel_path = html_file.relative_to(site_dir)
        if not rel_path.parts or rel_path.parts[0] in _EXCLUDED_TOP_LEVEL:
            continue
        if rel_path.as_posix() in _EXCLUDED_PAGES or html_file.name == "index.html":
            continue
        stub_dir = html_file.with_suffix("")
        stub_file = stub_dir / "index.html"
        if stub_file.exists():
            continue
        target_href = f"../{html_file.name}"
        canonical_url = f"{normalized_base}/{rel_path.as_posix()}" if normalized_base else f"/{rel_path.as_posix()}"
        escaped_target = html.escape(target_href, quote=True)
        escaped_canonical = html.escape(canonical_url, quote=True)
        stub_dir.mkdir(parents=True, exist_ok=True)
        stub_file.write_text(
            "<!doctype html>\n"
            '<html lang="en">\n'
            "<head>\n"
            '  <meta charset="utf-8">\n'
            f'  <meta http-equiv="refresh" content="0; url={escaped_target}">\n'
            f'  <link rel="canonical" href="{escaped_canonical}">\n'
            "  <title>Redirecting...</title>\n"
            f"  <script>window.location.replace({json.dumps(target_href)} + window.location.hash);</script>\n"
            "</head>\n"
            "<body>\n"
            f'  <p>Redirecting to <a href="{escaped_target}">{escaped_canonical}</a>.</p>\n'
            "</body>\n"
            "</html>\n",
            encoding="utf-8",
        )


def setup(app: Sphinx) -> dict[str, str | bool]:
    """Register the trailing-slash redirects Sphinx extension.

    Args:
        app: Active Sphinx application instance.

    Returns:
        Extension metadata dictionary.
    """
    app.connect("build-finished", on_build_finished)
    return {"version": "1.0.0", "parallel_read_safe": True, "parallel_write_safe": True}

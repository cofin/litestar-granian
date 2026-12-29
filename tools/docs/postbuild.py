"""Post-build generator for root brand assets and trailing-slash redirect stubs."""

import argparse
import html
import json
import shutil
import sys
from pathlib import Path

__all__ = (
    "DEFAULT_BASE_URL",
    "build_postbuild_artifacts",
    "emit_directory_redirects",
    "main",
    "sync_root_brand_assets",
)

DEFAULT_BASE_URL = "https://cofin.github.io/litestar-granian/"

_EXCLUDED_TOP_LEVEL: frozenset[str] = frozenset({"_static", "_modules", "_sources", "_images"})
_EXCLUDED_PAGES: frozenset[str] = frozenset({
    "index.html",
    "404.html",
    "search.html",
    "genindex.html",
    "py-modindex.html",
})
_ROOT_BRAND_ASSETS: tuple[str, ...] = (
    "favicon.ico",
    "favicon.svg",
    "favicon.png",
    "favicon-16x16.png",
    "favicon-32x32.png",
    "favicon-48x48.png",
    "apple-touch-icon.png",
    "android-chrome-192x192.png",
    "android-chrome-512x512.png",
    "site.webmanifest",
)


def build_postbuild_artifacts(
    site_dir: Path,
    assets_dir: Path,
    base_url: str = DEFAULT_BASE_URL,
) -> int:
    """Copy root brand assets and emit trailing-slash directory redirect stubs.

    Args:
        site_dir: Built Sphinx HTML output directory.
        assets_dir: Source directory containing favicon and web-manifest files.
        base_url: Canonical site base URL used in redirect ``<link rel="canonical">`` tags.

    Returns:
        Number of directory redirect HTML stub files written.
    """
    sync_root_brand_assets(assets_dir=assets_dir, site_dir=site_dir)
    return emit_directory_redirects(site_dir=site_dir, base_url=base_url)


def sync_root_brand_assets(assets_dir: Path, site_dir: Path) -> int:
    """Copy favicon and web-manifest files into the root of site_dir.

    Args:
        assets_dir: Source directory containing brand asset files.
        site_dir: Built site directory.

    Returns:
        Number of brand asset files copied.
    """
    if not assets_dir.is_dir():
        return 0
    site_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    for filename in _ROOT_BRAND_ASSETS:
        source = assets_dir / filename
        if source.is_file():
            shutil.copy2(source, site_dir / filename)
            copied += 1
    return copied


def emit_directory_redirects(site_dir: Path, base_url: str = DEFAULT_BASE_URL) -> int:
    """Emit ``<page>/index.html`` redirects pointing to ``../<page>.html`` with hash preservation.

    Args:
        site_dir: Built Sphinx HTML output directory.
        base_url: Canonical base URL for published documentation.

    Returns:
        Total number of redirect HTML stub files written.
    """
    if not site_dir.is_dir():
        return 0

    normalized_base = base_url.rstrip("/")
    written = 0
    for html_file in sorted(site_dir.rglob("*.html")):
        rel_path = html_file.relative_to(site_dir)
        parts = rel_path.parts
        if not parts or parts[0] in _EXCLUDED_TOP_LEVEL:
            continue
        if rel_path.as_posix() in _EXCLUDED_PAGES:
            continue
        if html_file.name == "index.html":
            continue

        stub_dir = html_file.with_suffix("")
        stub_file = stub_dir / "index.html"
        if stub_file.exists():
            continue

        target_href = f"../{html_file.name}"
        canonical_url = f"{normalized_base}/{rel_path.as_posix()}" if normalized_base else f"/{rel_path.as_posix()}"
        stub_dir.mkdir(parents=True, exist_ok=True)
        stub_file.write_text(
            _render_redirect_html(target_href=target_href, canonical_url=canonical_url),
            encoding="utf-8",
        )
        written += 1

    return written


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Sphinx post-build asset and redirect generation.

    Args:
        argv: Optional command-line arguments.

    Returns:
        Process exit status code.
    """
    parser = argparse.ArgumentParser(description="Copy root brand assets and emit trailing-slash redirect stubs.")
    parser.add_argument("--site-dir", type=Path, default=Path("docs/_build/html"), help="Built HTML output directory.")
    parser.add_argument("--assets-dir", type=Path, default=Path("docs/assets"), help="Brand assets source directory.")
    parser.add_argument("--base-url", type=str, default=DEFAULT_BASE_URL, help="Canonical site base URL.")
    args = parser.parse_args(argv)

    redirects_count = build_postbuild_artifacts(
        site_dir=args.site_dir,
        assets_dir=args.assets_dir,
        base_url=args.base_url,
    )
    sys.stdout.write(f"Synced root brand assets and generated {redirects_count} directory redirect stub(s).\n")
    return 0


def _render_redirect_html(*, target_href: str, canonical_url: str) -> str:
    """Render a minimal fragment-preserving HTML redirect document.

    Args:
        target_href: Relative redirect target URL.
        canonical_url: Absolute canonical link URL.

    Returns:
        Complete HTML redirect document string.
    """
    escaped_target = html.escape(target_href, quote=True)
    escaped_canonical = html.escape(canonical_url, quote=True)
    js_target = json.dumps(target_href)
    script_body = f"window.location.replace({js_target} + window.location.hash);"

    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        f'  <meta http-equiv="refresh" content="0; url={escaped_target}">\n'
        f'  <link rel="canonical" href="{escaped_canonical}">\n'
        "  <title>Redirecting...</title>\n"
        f"  <script>{script_body}</script>\n"
        "</head>\n"
        "<body>\n"
        f'  <p>Redirecting to <a href="{escaped_target}">{escaped_canonical}</a>.</p>\n'
        "</body>\n"
        "</html>\n"
    )


if __name__ == "__main__":
    raise SystemExit(main())

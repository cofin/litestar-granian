"""Integration and behavioral tests for Sphinx documentation and docs tooling."""

from __future__ import annotations

import json
import logging.config
import os
import re
import shlex
import shutil
import subprocess
import tomllib
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, cast
from urllib.parse import unquote, urlsplit

import anyio
import httpx
import pytest
from click.testing import CliRunner
from docs.examples import proxy_headers, static_provider

import litestar_granian
from litestar_granian.cli import run_command
from litestar_granian.static import resolve_static_mounts
from tools.docs.generate_cli_docs import main as generate_cli_main
from tools.docs.generate_cli_docs import render_cli_reference

_ROOT = Path(__file__).parents[2]
_DOCS = _ROOT / "docs"
_EXAMPLES = _DOCS / "examples"
_CANONICAL_ARTIFACTS = {
    Path("__init__.py"),
    Path("app.py"),
    Path("logging.json"),
    Path("proxy_headers.py"),
    Path("static/index.html"),
    Path("static_provider.py"),
}
_ROOT_ICONS = (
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


def test_python_reference_covers_the_package_root_exports() -> None:
    """Verify docs/reference/plugin.rst documents every package root export and StaticMode."""
    plugin_rst = (_DOCS / "reference" / "plugin.rst").read_text(encoding="utf-8")

    for name in litestar_granian.__all__:
        assert f"litestar_granian.{name}" in plugin_rst
    assert "litestar_granian.plugin.StaticMode" in plugin_rst
    assert ":members: static" in plugin_rst
    assert ":no-inherited-members:" in plugin_rst


def test_cli_reference_is_up_to_date() -> None:
    """Verify docs/reference/cli.rst is in sync with run_command and hides Click sentinels."""
    cli_rst = (_DOCS / "reference" / "cli.rst").read_text(encoding="utf-8")
    assert cli_rst == render_cli_reference()
    assert ".. program:: litestar run" in cli_rst
    assert "Sentinel.UNSET" not in cli_rst
    assert generate_cli_main(["--check", "--output", str(_DOCS / "reference" / "cli.rst")]) == 0


def test_sphinx_config_and_css_follow_standards() -> None:
    """Verify Sphinx configuration and Shibuya stylesheets preserve required settings."""
    conf_text = (_DOCS / "conf.py").read_text(encoding="utf-8")
    css_text = (_DOCS / "_static" / "custom.css").read_text(encoding="utf-8")
    highlight_css = (_DOCS / "_static" / "syntax-highlighting.css").read_text(encoding="utf-8")

    assert "autosectionlabel_maxdepth = 2" in conf_text
    assert "viewcode_follow_imported_members = False" in conf_text
    assert "toc_object_entries = False" in conf_text
    assert 'html_theme = "shibuya"' in conf_text
    assert 'llms_txt_base_url = "https://litestar-org.github.io/litestar-granian/"' in conf_text
    assert '"tools.sphinx_ext.llms_txt"' in conf_text
    assert '"tools.sphinx_ext.redirects"' in conf_text
    assert ".sy-rside" in css_text
    assert ".sy-page .sy-main .yue" in css_text
    assert "filter: none !important;" in css_text
    assert ".granian-hero-banner--dark" in css_text
    assert ".highlight" in highlight_css


def _run_offline_sphinx(src_dir: Path, out_dir: Path, doctree_dir: Path) -> None:
    sphinx_bin = shutil.which("sphinx-build")
    if sphinx_bin is None:
        pytest.skip("sphinx-build is installed in the doc dependency group")
    env = os.environ.copy()
    env["_LITESTAR_GRANIAN_DOCS_OFFLINE"] = "1"
    env["PYTHONPATH"] = str(_ROOT)
    subprocess.run(
        [sphinx_bin, "-b", "html", "-d", str(doctree_dir), "-W", "--keep-going", str(src_dir), str(out_dir)],
        cwd=_ROOT,
        env=env,
        check=True,
    )


@pytest.fixture(scope="module")
def built_docs_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build the Sphinx HTML site once offline for documentation assertions."""
    root = tmp_path_factory.mktemp("sphinx_docs")
    out_dir = root / "html"
    doctree_dir = root / "doctrees"
    _run_offline_sphinx(_DOCS, out_dir, doctree_dir)
    return out_dir


class _LinkAndAnchorParser(HTMLParser):
    """Collect element IDs, named anchors, and href targets from an HTML page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.anchors: set[str] = set()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for key, value in attrs:
            if not value:
                continue
            if key == "id" or (tag == "a" and key == "name"):
                self.anchors.add(value)
            elif key == "href" and tag in {"a", "area"}:
                self.hrefs.append(value)


def _find_broken_section_links(site_dir: Path) -> list[str]:
    excluded = {"_modules", "_static", "_sources"}
    page_anchors: dict[Path, set[str]] = {}
    page_hrefs: dict[Path, list[str]] = {}
    for html_file in sorted(site_dir.rglob("*.html")):
        rel_parts = html_file.relative_to(site_dir).parts
        if rel_parts and rel_parts[0] in excluded:
            continue
        parser = _LinkAndAnchorParser()
        parser.feed(html_file.read_text(encoding="utf-8"))
        resolved = html_file.resolve()
        page_anchors[resolved] = parser.anchors
        page_hrefs[resolved] = parser.hrefs

    broken: list[str] = []
    for source_file, hrefs in page_hrefs.items():
        source_rel = source_file.relative_to(site_dir.resolve()).as_posix()
        for href in hrefs:
            parsed = urlsplit(href)
            if parsed.scheme or parsed.netloc or not parsed.fragment:
                continue
            fragment = unquote(parsed.fragment)
            if parsed.path:
                target = (source_file.parent / unquote(parsed.path)).resolve()
                if target.is_dir():
                    target /= "index.html"
            else:
                target = source_file
            anchors = page_anchors.get(target)
            if anchors is None:
                broken.append(f"{source_rel} -> {href} (missing page)")
            elif fragment not in anchors:
                broken.append(f"{source_rel} -> {href} (missing anchor #{fragment})")
    return broken


def test_rendered_sphinx_build_when_installed(built_docs_dir: Path) -> None:
    """Verify generated outputs from the offline Sphinx build."""
    out_dir = built_docs_dir

    rendered = (out_dir / "reference" / "plugin.html").read_text(encoding="utf-8")
    assert "GranianPlugin" in rendered
    assert "static" in rendered
    assert "on_cli_init" not in rendered
    assert "on_app_init" not in rendered

    cli_html = (out_dir / "reference" / "cli.html").read_text(encoding="utf-8")
    assert "UNSET" not in cli_html

    assert (out_dir / ".nojekyll").is_file()
    for icon in _ROOT_ICONS:
        assert (out_dir / icon).is_file(), icon

    redirect = (out_dir / "getting-started" / "quickstart" / "index.html").read_text(encoding="utf-8")
    assert 'url=../quickstart.html"' in redirect
    assert "window.location.hash" in redirect

    llms_raw = (out_dir / "llms.txt").read_bytes()
    llms_full_raw = (out_dir / "llms-full.txt").read_bytes()
    assert b"\x00" not in llms_raw
    assert b"\x00" not in llms_full_raw
    llms_text = llms_raw.decode("utf-8")
    llms_full_text = llms_full_raw.decode("utf-8")
    assert "## Guides" in llms_text
    assert "## Reference" in llms_text
    assert "GranianPlugin" in llms_full_text
    assert "--workers" in llms_full_text


def test_section_links_resolve(built_docs_dir: Path) -> None:
    """Verify every internal HTML link with a fragment resolves to an existing page and anchor."""
    assert _find_broken_section_links(built_docs_dir) == []


def test_llms_txt_updates_automatically_on_incremental_builds(tmp_path: Path) -> None:
    """Verify llms.txt and llms-full.txt add, update, and remove pages on incremental builds."""
    if shutil.which("sphinx-build") is None:
        pytest.skip("sphinx-build is installed in the doc dependency group")

    docs_copy = tmp_path / "docs"
    out_dir = tmp_path / "html"
    doctree_dir = tmp_path / "doctrees"
    shutil.copytree(_DOCS, docs_copy, ignore=shutil.ignore_patterns("_build"))
    shutil.copy2(_ROOT / "CONTRIBUTING.rst", tmp_path / "CONTRIBUTING.rst")

    _run_offline_sphinx(docs_copy, out_dir, doctree_dir)
    initial_llms = (out_dir / "llms.txt").read_text(encoding="utf-8")
    for rst_path in docs_copy.rglob("*.rst"):
        docname = rst_path.relative_to(docs_copy).with_suffix("").as_posix()
        if docname != "index":
            assert f"{docname}.html" in initial_llms

    index_path = docs_copy / "index.rst"
    original_index = index_path.read_text(encoding="utf-8")
    new_page = docs_copy / "guides" / "new-topic.rst"
    new_page.write_text("New Topic\n=========\n\nThis alpha-marker page explains a new topic.\n", encoding="utf-8")
    index_path.write_text(
        original_index.replace(
            "   Static Files <guides/static-files>\n",
            "   Static Files <guides/static-files>\n   New Topic <guides/new-topic>\n",
        ),
        encoding="utf-8",
    )
    _run_offline_sphinx(docs_copy, out_dir, doctree_dir)
    assert "guides/new-topic.html" in (out_dir / "llms.txt").read_text(encoding="utf-8")
    assert "alpha-marker" in (out_dir / "llms-full.txt").read_text(encoding="utf-8")

    new_page.write_text("New Topic\n=========\n\nThis beta-marker page explains a new topic.\n", encoding="utf-8")
    _run_offline_sphinx(docs_copy, out_dir, doctree_dir)
    updated_full = (out_dir / "llms-full.txt").read_text(encoding="utf-8")
    assert "alpha-marker" not in updated_full
    assert "beta-marker" in updated_full

    new_page.unlink()
    index_path.write_text(original_index, encoding="utf-8")
    _run_offline_sphinx(docs_copy, out_dir, doctree_dir)
    assert "guides/new-topic.html" not in (out_dir / "llms.txt").read_text(encoding="utf-8")
    assert "beta-marker" not in (out_dir / "llms-full.txt").read_text(encoding="utf-8")


def test_readme_quickstart_matches_the_canonical_app() -> None:
    """Verify the README quickstart block matches docs/examples/app.py."""
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")
    source = (_EXAMPLES / "app.py").read_text(encoding="utf-8").strip()
    match = re.search(
        r"<!-- quickstart-app:start -->\n```python\n(?P<source>.*?)\n```\n<!-- quickstart-app:end -->",
        readme,
        flags=re.DOTALL,
    )

    assert match is not None
    assert match.group("source").strip() == source


def test_readme_and_project_metadata_align_with_deployed_docs() -> None:
    """Verify pyproject.toml, README.md, and docs/conf.py align on description and URLs."""
    pyproject = tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")
    conf_text = (_DOCS / "conf.py").read_text(encoding="utf-8")
    description = pyproject["project"]["description"]
    urls = pyproject["project"]["urls"]

    assert description == (
        "Run Litestar apps on Granian's Rust ASGI server with HTTP/2, WebSockets, "
        "native static files, and free-threaded Python."
    )
    assert description in readme
    assert f'"description": "{description}"' in conf_text
    assert urls["Homepage"] == "https://litestar-org.github.io/litestar-granian/"
    assert urls["Documentation"] == "https://litestar-org.github.io/litestar-granian/"
    assert urls["Changelog"] == "https://litestar-org.github.io/litestar-granian/changelog.html"
    assert urls["Releases"] == "https://github.com/litestar-org/litestar-granian/releases"
    assert "https://litestar-org.github.io/litestar-granian/getting-started/quickstart.html" in readme
    assert "https://litestar-org.github.io/litestar-granian/reference/cli.html" in readme


def test_every_displayed_artifact_exists_is_referenced_and_is_exercisable() -> None:
    """Verify every file in docs/examples is referenced by RST docs and valid."""
    artifacts = {
        path.relative_to(_EXAMPLES)
        for path in _EXAMPLES.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    docs_source = "\n".join(path.read_text(encoding="utf-8") for path in _DOCS.rglob("*.rst"))

    assert artifacts >= _CANONICAL_ARTIFACTS
    for artifact in _CANONICAL_ARTIFACTS - {Path("__init__.py")}:
        assert f"examples/{artifact.as_posix()}" in docs_source

    config = json.loads((_EXAMPLES / "logging.json").read_text(encoding="utf-8"))
    logging.config.dictConfig(config)
    assert logging.getLogger("_granian").handlers
    assert (_EXAMPLES / "static" / "index.html").read_text(encoding="utf-8").strip() == "hello from static"


def test_documented_static_provider_example_resolves_mount() -> None:
    """Verify the static provider example app resolves its native mount."""
    resolved = resolve_static_mounts(static_provider.app, static_mode="auto")
    assert resolved is not None
    assert resolved.routes == ("/assets",)
    assert resolved.mounts == ((_EXAMPLES / "static").resolve(),)
    assert resolved.directory_index == "index.html"


@pytest.mark.parametrize(
    ("client_host", "expected_client", "expected_scheme"),
    [
        ("127.0.0.1", "203.0.113.7", "https"),
        ("192.0.2.1", "192.0.2.1", "http"),
    ],
)
def test_documented_proxy_headers_example_checks_trusted_hosts(
    client_host: str,
    expected_client: str,
    expected_scheme: str,
) -> None:
    """Verify proxy_headers example applies forwarded headers only for trusted clients."""

    async def request_info() -> dict[str, str]:
        transport = httpx.ASGITransport(app=cast("Any", proxy_headers.app), client=(client_host, 50000))
        async with httpx.AsyncClient(transport=transport, base_url="http://example.com") as client:
            response = await client.get(
                "/",
                headers={"X-Forwarded-For": "203.0.113.7", "X-Forwarded-Proto": "https"},
            )
            response.raise_for_status()
            data: dict[str, str] = response.json()
            return data

    assert anyio.run(request_info) == {"client": expected_client, "scheme": expected_scheme}


def test_documented_cli_recipes_parse(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify every documented litestar run CLI recipe parses cleanly through run_command."""
    monkeypatch.chdir(_ROOT)
    commands: list[str] = []
    for path in [*_DOCS.rglob("*.rst"), _ROOT / "README.md"]:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip().removeprefix("$ ").strip()
            if line.startswith("litestar --app ") and " run" in line:
                commands.append(line)

    assert commands
    for command in commands:
        arguments = shlex.split(command)
        run_arguments = arguments[arguments.index("run") + 1 :]
        result = CliRunner().invoke(run_command, [*run_arguments, "--help"], terminal_width=200)
        assert result.exit_code == 0, f"{command}\n{result.output}"


def test_llms_txt_unescapes_docutils_null_sentinel() -> None:
    """Verify inline Docutils Text nodes render via astext() without leaking NUL escape markers."""
    docutils_nodes = pytest.importorskip("docutils.nodes")
    docutils_utils = pytest.importorskip("docutils.utils")
    llms_ext = pytest.importorskip("tools.sphinx_ext.llms_txt")

    generator = llms_ext.SphinxLlmsGenerator(site_title="Litestar Granian", site_tagline="Granian plugin.")
    doc = docutils_utils.new_document("test")
    para = docutils_nodes.paragraph()
    para += docutils_nodes.literal("", "typing.Literal")
    para += docutils_nodes.Text("\x00 ['off', 'auto']")
    doc += para

    rendered = generator.render_doctree(doc)
    assert "\x00" not in rendered
    assert "`typing.Literal`['off', 'auto']" in rendered

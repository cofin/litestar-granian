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
import zlib
from pathlib import Path

import pytest
from click.testing import CliRunner

import litestar_granian
from litestar_granian.cli import run_command
from tools.docs.generate_cli_docs import main as generate_cli_main
from tools.docs.generate_cli_docs import render_cli_reference
from tools.docs.postbuild import build_postbuild_artifacts
from tools.docs.scan_public_docstrings import main as scan_docstrings_main
from tools.docs.scan_public_docstrings import (
    scan_overload_docstrings,
    scan_public_docstring_leaks,
    scan_undocumented_typeddicts,
)
from tools.docs.verify_docs_artifacts import (
    DocsVerificationError,
    parse_objects_inventory,
    verify_site_artifacts,
)

_ROOT = Path(__file__).parents[2]
_DOCS = _ROOT / "docs"
_EXAMPLES = _DOCS / "examples"
_CANONICAL_ARTIFACTS = {
    Path("__init__.py"),
    Path("app.py"),
    Path("logging.json"),
    Path("static/index.html"),
}


def _make_synthetic_inventory(entries: list[str]) -> bytes:
    """Create a valid Sphinx v2 binary objects.inv payload for synthetic tests."""
    header = (
        b"# Sphinx inventory version 2\n"
        b"# Project: Litestar Granian\n"
        b"# Version: 0.18.0\n"
        b"# The remainder of this file is compressed using zlib.\n"
    )
    body = ("\n".join(entries) + "\n").encode()
    return header + zlib.compress(body)


def test_python_reference_covers_the_package_root_exports() -> None:
    """Verify docs/reference/plugin.rst documents all package root exports and suppresses internal hooks."""
    reference = (_DOCS / "reference" / "plugin.rst").read_text(encoding="utf-8")

    assert litestar_granian.__all__ == ("GranianPlugin", "__project__", "__version__")
    for exported_name in litestar_granian.__all__:
        assert f"litestar_granian.{exported_name}" in reference
    assert "litestar_granian.plugin.StaticMode" in reference
    assert ":members: static" in reference
    assert ":exclude-members: on_cli_init, on_app_init" in reference
    assert ":no-inherited-members:" in reference
    assert ":no-index:" not in reference


def test_public_docstrings_and_cli_reference_are_up_to_date() -> None:
    """Verify public docstrings pass hygiene gates and docs/reference/cli.rst is in sync with run_command."""
    pkg_dir = _ROOT / "litestar_granian"
    assert scan_public_docstring_leaks([pkg_dir]) == []
    assert scan_overload_docstrings([pkg_dir]) == []
    assert scan_undocumented_typeddicts([pkg_dir]) == []
    assert scan_docstrings_main(["--check-leaks", "--check-overloads", "--check-typeddicts", str(pkg_dir)]) == 0

    cli_doc = _DOCS / "reference" / "cli.rst"
    rendered = render_cli_reference()
    assert cli_doc.read_text(encoding="utf-8") == rendered
    assert ".. program:: litestar run" in rendered
    assert "Sentinel.UNSET" not in rendered
    assert generate_cli_main(["--check", "--output", str(cli_doc)]) == 0


def test_sphinx_config_and_css_follow_standards() -> None:
    """Verify docs/conf.py and Shibuya CSS enforce ecosystem layout and hygiene invariants."""
    conf_text = (_DOCS / "conf.py").read_text(encoding="utf-8")
    css_text = (_DOCS / "_static" / "custom.css").read_text(encoding="utf-8")
    syntax_css = (_DOCS / "_static" / "syntax-highlighting.css").read_text(encoding="utf-8")

    assert 'html_theme = "shibuya"' in conf_text
    assert 'author = "Litestar Organization"' in conf_text
    assert 'html_baseurl = "https://cofin.github.io/litestar-granian/"' in conf_text
    assert 'llms_txt_base_url = "https://cofin.github.io/litestar-granian/"' in conf_text
    assert '"tools.sphinx_ext.llms_txt"' in conf_text
    assert "autosectionlabel_maxdepth = 2" in conf_text
    assert "viewcode_follow_imported_members = False" in conf_text
    assert "toc_object_entries = False" in conf_text

    assert ".sy-rside" in css_text
    assert ".sy-page .sy-main .yue" in css_text
    assert "html.dark .granian-hero-banner--dark" in css_text
    assert "html.dark pre.mermaid > svg" in css_text
    assert "filter: none !important;" in css_text
    assert "html.light .highlight" in syntax_css
    assert "html.dark .highlight" in syntax_css


def test_postbuild_and_verify_docs_artifacts_on_synthetic_site(tmp_path: Path) -> None:
    """Verify postbuild redirects/assets and verify_docs_artifacts gates on a synthetic Sphinx site."""
    assets_dir = tmp_path / "assets"
    site_dir = tmp_path / "site"
    (assets_dir).mkdir(parents=True)
    (site_dir / "getting-started").mkdir(parents=True)
    (site_dir / "guides").mkdir(parents=True)
    (site_dir / "reference").mkdir(parents=True)

    logo_svg = (_DOCS / "assets" / "logo.svg").read_text(encoding="utf-8")
    (assets_dir / "favicon.svg").write_text(logo_svg, encoding="utf-8")

    inv_bytes = _make_synthetic_inventory([
        "litestar_granian py:module 0 - -",
        "litestar_granian.GranianPlugin py:class 1 reference/plugin.html#$ -",
        "litestar_granian.__project__ py:data 1 reference/plugin.html#$ -",
        "litestar_granian.__version__ py:data 1 reference/plugin.html#$ -",
        "litestar_granian.plugin.StaticMode py:data 1 reference/plugin.html#$ -",
        "litestar-run.--host std:cmdoption 1 reference/cli.html#cmdoption-litestar-run-H -",
        "litestar-run.--port std:cmdoption 1 reference/cli.html#cmdoption-litestar-run-p -",
        "litestar-run.--workers std:cmdoption 1 reference/cli.html#cmdoption-litestar-run-W -",
        "litestar-run.--reload std:cmdoption 1 reference/cli.html#cmdoption-litestar-run-r -",
    ])
    (site_dir / "objects.inv").write_bytes(inv_bytes)
    (site_dir / ".nojekyll").write_text("", encoding="utf-8")
    (site_dir / "llms.txt").write_text("# Litestar Granian\n\n## Guides\n\n## Reference\n", encoding="utf-8")
    (site_dir / "llms-full.txt").write_text("GranianPlugin\n--workers\n", encoding="utf-8")
    (site_dir / "index.html").write_text(
        '<!doctype html><html><body><a href="guides/configuration.html#bindings">Bindings</a></body></html>',
        encoding="utf-8",
    )
    (site_dir / "getting-started" / "quickstart.html").write_text(
        '<!doctype html><html><body><h1 id="quickstart">Quickstart</h1></body></html>',
        encoding="utf-8",
    )
    (site_dir / "guides" / "configuration.html").write_text(
        '<!doctype html><html><body><div class="sy-rside"><ul><li><a href="#bindings">Bindings</a></li></ul></div>'
        '<h2 id="bindings">Bindings</h2></body></html>',
        encoding="utf-8",
    )
    (site_dir / "reference" / "plugin.html").write_text(
        '<!doctype html><html><body><h1 id="plugin">Plugin</h1></body></html>',
        encoding="utf-8",
    )

    redirects_written = build_postbuild_artifacts(site_dir=site_dir, assets_dir=assets_dir)
    assert redirects_written == 3
    assert (site_dir / "favicon.svg").is_file()
    redirect_stub = site_dir / "getting-started" / "quickstart" / "index.html"
    assert redirect_stub.is_file()
    assert "../quickstart.html" in redirect_stub.read_text(encoding="utf-8")

    assert verify_site_artifacts(site_dir=site_dir) == []

    (site_dir / "reference" / "plugin.html").write_text(
        "<!doctype html><html><body>Sentinel.UNSET</body></html>",
        encoding="utf-8",
    )
    with pytest.raises(DocsVerificationError, match=r"Sentinel\.UNSET"):
        verify_site_artifacts(site_dir=site_dir)

    (site_dir / "reference" / "plugin.html").write_text(
        '<!doctype html><html><body><a href="#missing">Broken</a></body></html>',
        encoding="utf-8",
    )
    with pytest.raises(DocsVerificationError, match="broken anchor"):
        verify_site_artifacts(site_dir=site_dir)


def test_rendered_sphinx_build_when_installed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Run an offline Sphinx build and verify rendered plugin/CLI reference when sphinx-build is installed."""
    sphinx_bin = shutil.which("sphinx-build")
    if sphinx_bin is None:
        pytest.skip("sphinx-build is installed in the doc dependency group")

    out_dir = tmp_path / "html"
    doctree_dir = tmp_path / "doctrees"
    env = os.environ.copy()
    env["_LITESTAR_GRANIAN_DOCS_OFFLINE"] = "1"
    monkeypatch.setenv("_LITESTAR_GRANIAN_DOCS_OFFLINE", "1")

    subprocess.run(
        [sphinx_bin, "-b", "html", "-d", str(doctree_dir), "-W", "--keep-going", str(_DOCS), str(out_dir)],
        cwd=_ROOT,
        env=env,
        check=True,
    )
    build_postbuild_artifacts(site_dir=out_dir, assets_dir=_DOCS / "assets")
    assert verify_site_artifacts(site_dir=out_dir, docs_dir=_DOCS) == []

    rendered = (out_dir / "reference" / "plugin.html").read_text(encoding="utf-8")
    assert "GranianPlugin" in rendered
    assert "static" in rendered
    assert "on_cli_init" not in rendered
    assert "on_app_init" not in rendered
    assert (out_dir / "getting-started" / "quickstart" / "index.html").is_file()
    inventory = parse_objects_inventory(out_dir / "objects.inv")
    assert "litestar_granian.GranianPlugin" in inventory.get("py:class", set())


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
    """Verify README banner/links, pyproject.toml, and docs/conf.py align with the deployed docs site."""
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")
    pyproject = tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    conf_text = (_DOCS / "conf.py").read_text(encoding="utf-8")
    project = pyproject["project"]
    urls = project["urls"]
    site_url = "https://cofin.github.io/litestar-granian/"

    assert "banner-inline-dark.svg" in readme
    assert "banner-inline-light.svg" in readme
    assert f"({site_url})" in readme
    assert f"({site_url}contribution-guide.html)" in readme
    assert "(docs/" not in readme

    assert f'"description": "{project["description"]}"' in conf_text
    assert urls["Homepage"] == site_url
    assert urls["Documentation"] == site_url
    assert urls["Changelog"] == f"{site_url}changelog.html"
    assert urls["Discord"] == "https://discord.gg/litestar"
    assert urls["Funding"] == "https://github.com/sponsors/litestar-org"
    assert "litestar" in project["keywords"]
    assert "granian" in project["keywords"]
    assert "litestar-plugin" in project["keywords"]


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

    generator = llms_ext.SphinxLlmsGenerator(
        llms_ext.LlmsConfig(site_title="Litestar Granian", site_tagline="Granian plugin.")
    )
    doc = docutils_utils.new_document("test")
    para = docutils_nodes.paragraph()
    para += docutils_nodes.literal("", "typing.Literal")
    para += docutils_nodes.Text("\x00 ['off', 'auto']")
    doc += para

    rendered = generator.render_doctree(doc)
    assert "\x00" not in rendered
    assert "`typing.Literal`['off', 'auto']" in rendered


@pytest.mark.parametrize(
    ("rel_path", "payload"),
    [
        ("llms.txt", b"# Litestar Granian\n\n## Guides\n\n## Reference\n\x00"),
        ("llms-full.txt", b"GranianPlugin\n--workers\n\x00"),
        ("reference/plugin.html", b'<!doctype html><html><body><h1 id="plugin">Plugin\x00</h1></body></html>'),
    ],
)
def test_verify_docs_artifacts_rejects_nul_bytes_in_text_outputs_only(
    tmp_path: Path, rel_path: str, payload: bytes
) -> None:
    """Verify NUL-byte checks fail on llms and HTML text outputs while ignoring binary .inv files."""
    site_dir = tmp_path / "site"
    cache_dir = site_dir / ".doctrees" / "__intersphinx_cache__"
    (site_dir / "reference").mkdir(parents=True)
    cache_dir.mkdir(parents=True)

    inv_bytes = _make_synthetic_inventory([
        "litestar_granian py:module 0 - -",
        "litestar_granian.GranianPlugin py:class 1 reference/plugin.html#$ -",
        "litestar_granian.__project__ py:data 1 reference/plugin.html#$ -",
        "litestar_granian.__version__ py:data 1 reference/plugin.html#$ -",
        "litestar_granian.plugin.StaticMode py:data 1 reference/plugin.html#$ -",
        "litestar-run.--host std:cmdoption 1 reference/cli.html#cmdoption-litestar-run-H -",
        "litestar-run.--port std:cmdoption 1 reference/cli.html#cmdoption-litestar-run-p -",
        "litestar-run.--workers std:cmdoption 1 reference/cli.html#cmdoption-litestar-run-W -",
        "litestar-run.--reload std:cmdoption 1 reference/cli.html#cmdoption-litestar-run-r -",
    ])
    (site_dir / "objects.inv").write_bytes(inv_bytes)
    (cache_dir / "python.inv").write_bytes(b"# Sphinx inventory version 2\n\x00binary")
    (site_dir / ".nojekyll").write_text("", encoding="utf-8")
    (site_dir / "llms.txt").write_text("# Litestar Granian\n\n## Guides\n\n## Reference\n", encoding="utf-8")
    (site_dir / "llms-full.txt").write_text("GranianPlugin\n--workers\n", encoding="utf-8")
    (site_dir / "reference" / "plugin.html").write_text(
        '<!doctype html><html><body><h1 id="plugin">Plugin</h1></body></html>',
        encoding="utf-8",
    )
    assert verify_site_artifacts(site_dir=site_dir) == []

    (site_dir / rel_path).write_bytes(payload)
    with pytest.raises(DocsVerificationError, match=rf"{re.escape(rel_path)}: contains NUL byte"):
        verify_site_artifacts(site_dir=site_dir)

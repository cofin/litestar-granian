"""HTML quality, objects.inv, llms.txt, TOC budget, and anchor integrity verifier for Sphinx docs."""

import argparse
import re
import sys
import zlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

__all__ = (
    "BANNED_PHRASES",
    "DocsVerificationError",
    "main",
    "parse_objects_inventory",
    "verify_site_artifacts",
)

BANNED_PHRASES: tuple[str, ...] = (
    "Represent a PEP 604 union type",
    "str(object='') -> str",
    "mypyc segmentation",
    "ABI boundary violations",
    "NameError: name 'tmp_path'",
    "tmp_path /",
    "Made with Zensical",
    "--8<--",
    "--8 < --",
    "Sentinel.UNSET",
)

_UNEXPANDED_RST_DIRECTIVES: tuple[str, ...] = (
    ".. autoclass::",
    ".. autodata::",
    ".. literalinclude::",
    ".. toctree::",
)

_REQUIRED_ROOT_FILES: tuple[str, ...] = ("objects.inv", "llms.txt", "llms-full.txt", ".nojekyll")
_REQUIRED_INV_TARGETS: tuple[tuple[str, str], ...] = (
    ("py:module", "litestar_granian"),
    ("py:class", "litestar_granian.GranianPlugin"),
    ("py:data", "litestar_granian.__project__"),
    ("py:data", "litestar_granian.__version__"),
    ("py:data", "litestar_granian.plugin.StaticMode"),
    ("std:cmdoption", "litestar-run.--host"),
    ("std:cmdoption", "litestar-run.--port"),
    ("std:cmdoption", "litestar-run.--workers"),
    ("std:cmdoption", "litestar-run.--reload"),
)
_HEADING_CODE_PATTERN = re.compile(r"<h([234])\b[^>]*>(?:(?!</h\1>).)*?<code\b[^>]*>.*?</h\1>", re.DOTALL)
_EXEMPT_TOP_LEVEL: frozenset[str] = frozenset({"_static", "_modules", "_sources", "_images"})
_EXEMPT_PAGES: frozenset[str] = frozenset({
    "changelog.html",
    "404.html",
    "search.html",
    "genindex.html",
    "py-modindex.html",
})


class DocsVerificationError(RuntimeError):
    """Raised when built documentation artifacts violate structural or hygiene gates."""

    def __init__(self, violations: list[str]) -> None:
        self.violations = violations
        super().__init__("\n".join(violations))


def parse_objects_inventory(inv_path: Path) -> dict[str, set[str]]:
    """Parse a Sphinx v2 binary ``objects.inv`` file using only the standard library.

    Args:
        inv_path: Path to ``objects.inv``.

    Returns:
        Mapping of Sphinx domain role (such as ``py:class``) to indexed symbol names.

    Raises:
        ValueError: If the file header is not a valid Sphinx v2 inventory.
    """
    raw = inv_path.read_bytes()
    header_lines = raw.split(b"\n", 4)
    if len(header_lines) < 5 or not header_lines[0].startswith(b"# Sphinx inventory version 2"):
        msg = f"Invalid Sphinx inventory v2 header in {inv_path}"
        raise ValueError(msg)

    decompressed = zlib.decompress(header_lines[4]).decode("utf-8", errors="replace")
    entries: dict[str, set[str]] = {}
    for line in decompressed.splitlines():
        parts = line.split(" ", 4)
        if len(parts) < 5:
            continue
        name, role = parts[0], parts[1]
        entries.setdefault(role, set()).add(name)
    return entries


def verify_site_artifacts(
    site_dir: Path,
    *,
    docs_dir: Path | None = None,
    max_page_bytes: int = 180_000,
    max_reference_bytes: int = 120_000,
    max_toc_items: int = 14,
) -> list[str]:
    """Verify built Sphinx site artifacts and raise DocsVerificationError on violations.

    Args:
        site_dir: Built Sphinx HTML output directory.
        docs_dir: Optional Sphinx source directory for RST source checks.
        max_page_bytes: Maximum HTML byte size for guide pages.
        max_reference_bytes: Maximum HTML byte size for reference pages.
        max_toc_items: Maximum top-level ``.sy-rside`` local TOC link count.

    Returns:
        Empty violation list when verification succeeds.

    Raises:
        DocsVerificationError: If any verification gate fails.
    """
    violations: list[str] = []

    if not site_dir.is_dir():
        raise DocsVerificationError([f"Missing site directory: {site_dir}"])

    for required_name in _REQUIRED_ROOT_FILES:
        artifact = site_dir / required_name
        if not artifact.is_file() or (required_name != ".nojekyll" and artifact.stat().st_size == 0):
            violations.append(f"Missing or empty required artifact: {artifact}")

    violations.extend(_check_objects_inventory(site_dir / "objects.inv"))
    violations.extend(_check_llms_files(site_dir))
    violations.extend(_check_viewcode_modules(site_dir))

    html_files = sorted(site_dir.rglob("*.html"))
    if not html_files:
        violations.append(f"No built HTML files found under {site_dir}")

    page_ids: dict[Path, set[str]] = {}
    page_hrefs: dict[Path, list[str]] = {}

    for html_file in html_files:
        rel_path = html_file.relative_to(site_dir)
        parts = rel_path.parts
        if parts and parts[0] in _EXEMPT_TOP_LEVEL:
            continue

        rel_posix = rel_path.as_posix()
        raw_bytes = html_file.read_bytes()
        if b"\x00" in raw_bytes:
            violations.append(f"{rel_posix}: contains NUL byte")
        byte_len = len(raw_bytes)
        text = raw_bytes.decode("utf-8", errors="replace")

        if not _is_size_exempt(rel_posix):
            limit = max_reference_bytes if rel_posix.startswith("reference/") else max_page_bytes
            if byte_len > limit:
                violations.append(f"{rel_posix}: HTML size {byte_len} bytes exceeds limit of {limit} bytes")

        violations.extend(
            f"{rel_posix}: contains banned documentation leak phrase {phrase!r}"
            for phrase in BANNED_PHRASES
            if phrase in text
        )

        if rel_posix.startswith("guides/") and _HEADING_CODE_PATTERN.search(text):
            violations.append(f"{rel_posix}: guide h2/h3/h4 heading must not contain inline <code> tags")

        parser = _PageArtifactParser()
        parser.feed(text)
        parser.close()

        resolved = html_file.resolve()
        page_ids[resolved] = parser.element_ids
        page_hrefs[resolved] = parser.hrefs

        if not _is_toc_exempt(rel_posix) and parser.top_level_toc_count > max_toc_items:
            violations.append(
                f"{rel_posix}: local TOC has {parser.top_level_toc_count} top-level items (limit: {max_toc_items})"
            )

    violations.extend(_check_internal_fragments(site_dir=site_dir, page_ids=page_ids, page_hrefs=page_hrefs))
    if docs_dir is not None:
        violations.extend(_check_rst_sources(docs_dir))

    if violations:
        raise DocsVerificationError(violations)
    return violations


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for built Sphinx documentation verification.

    Args:
        argv: Optional command-line arguments.

    Returns:
        Process exit status code.
    """
    parser = argparse.ArgumentParser(description="Verify built Sphinx site artifacts.")
    parser.add_argument("--site-dir", type=Path, default=Path("docs/_build/html"), help="Built site directory.")
    parser.add_argument("--docs-dir", type=Path, default=Path("docs"), help="Sphinx source directory.")
    parser.add_argument("--max-page-bytes", type=int, default=180_000, help="Max HTML byte budget for guide pages.")
    parser.add_argument(
        "--max-reference-bytes", type=int, default=120_000, help="Max HTML byte budget for API reference pages."
    )
    parser.add_argument(
        "--max-toc-items", type=int, default=14, help="Max top-level links allowed in the local .sy-rside TOC."
    )
    args = parser.parse_args(argv)

    try:
        verify_site_artifacts(
            site_dir=args.site_dir,
            docs_dir=args.docs_dir,
            max_page_bytes=args.max_page_bytes,
            max_reference_bytes=args.max_reference_bytes,
            max_toc_items=args.max_toc_items,
        )
    except DocsVerificationError as exc:
        sys.stderr.write("Documentation artifact verification failed:\n")
        for item in exc.violations:
            sys.stderr.write(f"  - {item}\n")
        return 1

    sys.stdout.write(f"Verified documentation artifacts in {args.site_dir}.\n")
    return 0


def _check_objects_inventory(inv_path: Path) -> list[str]:
    """Verify required Python and CLI symbols exist in ``objects.inv``.

    Args:
        inv_path: Path to ``objects.inv``.

    Returns:
        List of inventory violation messages.
    """
    if not inv_path.is_file() or inv_path.stat().st_size == 0:
        return []
    try:
        inventory = parse_objects_inventory(inv_path)
    except (ValueError, zlib.error) as exc:
        return [f"objects.inv: failed to parse inventory ({exc})"]

    violations: list[str] = []
    for role, target in _REQUIRED_INV_TARGETS:
        if target not in inventory.get(role, set()):
            violations.append(f"objects.inv: missing required entry {role} -> {target}")
    return violations


def _check_llms_files(site_dir: Path) -> list[str]:
    """Verify ``llms.txt`` and ``llms-full.txt`` structure and directive expansion.

    Args:
        site_dir: Built site directory.

    Returns:
        List of ``llms.txt`` violation messages.
    """
    violations: list[str] = []
    llms_path = site_dir / "llms.txt"
    llms_full_path = site_dir / "llms-full.txt"

    if llms_path.is_file() and llms_path.stat().st_size > 0:
        llms_raw = llms_path.read_bytes()
        if b"\x00" in llms_raw:
            violations.append("llms.txt: contains NUL byte")
        llms_text = llms_raw.decode("utf-8")
        violations.extend(
            f"llms.txt: missing section heading {heading!r}"
            for heading in ("## Guides", "## Reference")
            if heading not in llms_text
        )
        violations.extend(
            f"llms.txt: unexpanded RST directive {directive!r}"
            for directive in _UNEXPANDED_RST_DIRECTIVES
            if directive in llms_text
        )

    if llms_full_path.is_file() and llms_full_path.stat().st_size > 0:
        full_raw = llms_full_path.read_bytes()
        if b"\x00" in full_raw:
            violations.append("llms-full.txt: contains NUL byte")
        full_text = full_raw.decode("utf-8")
        violations.extend(
            f"llms-full.txt: missing expected symbol {symbol!r}"
            for symbol in ("GranianPlugin", "--workers")
            if symbol not in full_text
        )
        violations.extend(
            f"llms-full.txt: unexpanded RST directive {directive!r}"
            for directive in _UNEXPANDED_RST_DIRECTIVES
            if directive in full_text
        )

    return violations


def _check_viewcode_modules(site_dir: Path) -> list[str]:
    """Verify ``_modules/`` does not emit third-party package viewcode pages.

    Args:
        site_dir: Built site directory.

    Returns:
        List of viewcode violation messages.
    """
    modules_dir = site_dir / "_modules"
    if not modules_dir.is_dir():
        return []
    return [
        f"_modules/{entry.name}: unexpected third-party viewcode directory"
        for entry in sorted(modules_dir.iterdir())
        if entry.is_dir() and entry.name != "litestar_granian"
    ]


def _check_internal_fragments(
    *,
    site_dir: Path,
    page_ids: dict[Path, set[str]],
    page_hrefs: dict[Path, list[str]],
) -> list[str]:
    """Verify internal ``#fragment`` links resolve to existing ``id`` or ``name`` attributes.

    Args:
        site_dir: Built site directory.
        page_ids: Mapping of resolved HTML page paths to element ID sets.
        page_hrefs: Mapping of resolved HTML page paths to extracted hrefs.

    Returns:
        List of broken anchor violation messages.
    """
    violations: list[str] = []
    build_root = site_dir.resolve()
    for src_page, hrefs in page_hrefs.items():
        rel_src = src_page.relative_to(build_root).as_posix()
        for href in hrefs:
            if href.startswith(("http://", "https://", "mailto:", "javascript:")) or "#" not in href:
                continue
            path_part, _, fragment = href.partition("#")
            fragment = unquote(fragment)
            if not fragment or fragment == "__top":
                continue
            if not path_part:
                target_page = src_page
            else:
                clean_path = path_part.split("?", 1)[0]
                candidate = (src_page.parent / clean_path).resolve()
                if candidate.is_dir():
                    candidate = (candidate / "index.html").resolve()
                elif not candidate.suffix and candidate.with_suffix(".html").is_file():
                    candidate = candidate.with_suffix(".html").resolve()
                target_page = candidate

            if not target_page.is_relative_to(build_root):
                continue
            rel_target_parts = target_page.relative_to(build_root).parts
            if rel_target_parts and rel_target_parts[0] in _EXEMPT_TOP_LEVEL:
                continue
            if target_page not in page_ids:
                continue
            if fragment not in page_ids[target_page]:
                violations.append(f"{rel_src}: broken anchor '{href}' (missing '#{fragment}' in {target_page.name})")
    return violations


def _check_rst_sources(docs_dir: Path) -> list[str]:
    """Verify RST source files avoid fragile ``:lines:`` slices in ``literalinclude`` directives.

    Args:
        docs_dir: Sphinx source directory.

    Returns:
        List of RST source violation messages.
    """
    if not docs_dir.is_dir():
        return []
    violations: list[str] = []
    for rst_file in sorted(docs_dir.rglob("*.rst")):
        text = rst_file.read_text(encoding="utf-8")
        if ".. literalinclude::" in text and ":lines:" in text:
            rel_posix = rst_file.relative_to(docs_dir).as_posix()
            violations.append(f"{rel_posix}: avoid fragile :lines: option in literalinclude directives")
    return violations


def _is_size_exempt(rel_posix: str) -> bool:
    """Return whether rel_posix is exempt from standard HTML byte budgets.

    Args:
        rel_posix: Site-relative POSIX path.

    Returns:
        ``True`` if exempt from byte budgets.
    """
    return rel_posix in _EXEMPT_PAGES or rel_posix.startswith("changelog/")


def _is_toc_exempt(rel_posix: str) -> bool:
    """Return whether rel_posix is exempt from the local TOC item cap.

    Args:
        rel_posix: Site-relative POSIX path.

    Returns:
        ``True`` if exempt from the TOC cap.
    """
    return rel_posix == "changelog.html" or rel_posix.startswith("changelog/")


class _PageArtifactParser(HTMLParser):
    """Single-pass HTML parser extracting element IDs, hrefs, and top-level ``.sy-rside`` TOC counts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.element_ids: set[str] = set()
        self.hrefs: list[str] = []
        self.top_level_toc_count: int = 0
        self._in_rside: bool = False
        self._rside_div_depth: int = 0
        self._rside_ul_depth: int = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        raw_id = attr_map.get("id")
        if raw_id:
            self.element_ids.add(raw_id)
        if tag == "a":
            raw_name = attr_map.get("name")
            if raw_name:
                self.element_ids.add(raw_name)
            href = attr_map.get("href")
            if href:
                self.hrefs.append(href)

        classes = set((attr_map.get("class") or "").split())
        if not self._in_rside and "sy-rside" in classes:
            self._in_rside = True
            self._rside_div_depth = 1
            self._rside_ul_depth = 0
            return

        if self._in_rside:
            if tag in {"div", "aside"}:
                self._rside_div_depth += 1
            elif tag == "ul":
                self._rside_ul_depth += 1
            elif tag == "li" and self._rside_ul_depth == 1:
                self.top_level_toc_count += 1

    def handle_endtag(self, tag: str) -> None:
        if not self._in_rside:
            return
        if tag in {"div", "aside"}:
            self._rside_div_depth -= 1
            if self._rside_div_depth <= 0:
                self._in_rside = False
        elif tag == "ul" and self._rside_ul_depth > 0:
            self._rside_ul_depth -= 1


if __name__ == "__main__":
    raise SystemExit(main())

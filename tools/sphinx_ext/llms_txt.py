"""Sphinx extension for generating llms.txt and llms-full.txt from resolved doctrees."""

from __future__ import annotations

import inspect
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urljoin

from docutils import nodes
from sphinx import addnodes

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sphinx.application import Sphinx
    from sphinx.environment import BuildEnvironment

__all__ = ("SphinxLlmsGenerator", "on_build_finished", "setup")

_DEFAULT_BASE_URL = "https://litestar-org.github.io/litestar-granian/"
_DEFAULT_TITLE = "Litestar Granian"
_DEFAULT_TAGLINE = "Run Litestar apps on Granian's Rust ASGI server with HTTP/2, WebSockets, native static files, and free-threaded Python."
_EXCLUDED_DOCS = frozenset({"genindex", "modindex", "py-modindex", "search"})
_SECTION_GROUPS: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("Overview & Getting Started", ("getting-started/", "migration/"), ("index",)),
    ("Guides", ("guides/",), ()),
    ("Reference", ("reference/",), ()),
    ("Project", (), ("contribution-guide", "changelog")),
)
_MIN_SUMMARY_LENGTH = 12
_MAX_SUMMARY_LENGTH = 220
_SUMMARY_TRUNCATE_AT = 217
_SKIPPED_BLOCK_NODES = (nodes.comment, nodes.substitution_definition, nodes.target, nodes.raw)
_HTML_BUILDERS = frozenset({"html", "dirhtml", "singlehtml", "dummy"})


class SphinxLlmsGenerator:
    """Resolved Sphinx Docutils doctree-to-Markdown renderer and llms.txt builder."""

    __slots__ = ("base_url", "site_tagline", "site_title")

    def __init__(
        self,
        *,
        site_title: str = _DEFAULT_TITLE,
        site_tagline: str = _DEFAULT_TAGLINE,
        base_url: str = _DEFAULT_BASE_URL,
    ) -> None:
        self.site_title = site_title
        self.site_tagline = site_tagline
        self.base_url = base_url.rstrip("/") + "/"

    def resolve_doc_url(self, docname: str) -> str:
        """Resolve a Sphinx document name to its canonical published HTML URL.

        Args:
            docname: Sphinx document name without extension.

        Returns:
            Canonical absolute URL for the built page.
        """
        return self.base_url if docname == "index" else urljoin(self.base_url, f"{docname}.html")

    def resolve_href(self, refuri: str, current_docname: str = "") -> str:
        """Resolve an internal or external reference URI against ``base_url``.

        Args:
            refuri: Raw URI from a Docutils reference node.
            current_docname: Document containing the reference.

        Returns:
            Resolved absolute or external URL.
        """
        if not refuri or refuri.startswith(("http://", "https://", "mailto:")):
            return refuri
        if refuri.startswith("#"):
            return f"{self.resolve_doc_url(current_docname or 'index')}{refuri}"
        if current_docname and "/" in current_docname and not refuri.startswith("/"):
            return urljoin(urljoin(self.base_url, current_docname.rsplit("/", 1)[0] + "/"), refuri)
        return urljoin(self.base_url, refuri.lstrip("/"))

    @staticmethod
    def resolve_section_group(docname: str) -> str:
        """Map a Sphinx docname to its section group title.

        Args:
            docname: Sphinx document name.

        Returns:
            Matching section group title, defaulting to ``"Project"``.
        """
        for title, _prefixes, exact in _SECTION_GROUPS:
            if docname in exact:
                return title
        for title, prefixes, _exact in _SECTION_GROUPS:
            if any(docname.startswith(prefix) for prefix in prefixes):
                return title
        return "Project"

    def extract_title_and_summary(self, doctree: nodes.document, fallback_title: str) -> tuple[str, str]:
        """Extract the primary heading and first descriptive paragraph from a doctree.

        Args:
            doctree: Resolved Docutils document tree.
            fallback_title: Title used when no section title exists.

        Returns:
            Pair of ``(title, summary)``.
        """
        title = fallback_title
        for title_node in doctree.findall(nodes.title):
            if isinstance(title_node.parent, (nodes.section, nodes.document)) and (
                candidate := self._clean_whitespace(title_node.astext())
            ):
                title = candidate
                break

        summary = ""
        for para in doctree.findall(nodes.paragraph):
            if self._is_inside_admonition_or_table(para):
                continue
            text = self._clean_whitespace(para.astext())
            if len(text) >= _MIN_SUMMARY_LENGTH:
                summary = text
                break
        if not summary:
            summary = f"Documentation for {title}."
        if len(summary) > _MAX_SUMMARY_LENGTH:
            summary = summary[:_SUMMARY_TRUNCATE_AT].rstrip() + "..."
        return title, summary

    def render_doctree(self, doctree: nodes.document, docname: str = "") -> str:
        """Render a resolved Sphinx Docutils document tree into Markdown.

        Args:
            doctree: Resolved Docutils document tree.
            docname: Sphinx document name for relative link resolution.

        Returns:
            Normalized Markdown string.
        """
        blocks = self._render_block_children(doctree.children, depth=1, docname=docname)
        return re.sub(r"\n{3,}", "\n\n", "\n\n".join(blocks)).strip()

    @staticmethod
    def collect_ordered_docnames(env: BuildEnvironment) -> list[str]:
        """Collect all non-excluded docnames in toctree order.

        Args:
            env: Sphinx build environment.

        Returns:
            Ordered list of Sphinx document names.
        """
        ordered: list[str] = []
        seen: set[str] = set()

        def visit(docname: str) -> None:
            if docname in seen or docname in _EXCLUDED_DOCS or docname not in env.found_docs:
                return
            seen.add(docname)
            ordered.append(docname)
            for child in env.toctree_includes.get(docname, []):
                visit(child)

        visit(env.config.root_doc or "index")
        ordered.extend(name for name in sorted(env.found_docs) if name not in seen and name not in _EXCLUDED_DOCS)
        return ordered

    def write_llms_files(self, app: Sphinx, output_dir: Path) -> None:
        """Generate and write ``llms.txt`` and ``llms-full.txt`` to ``output_dir``.

        Args:
            app: Active Sphinx application instance.
            output_dir: Destination directory for Markdown exports.
        """
        env = app.env
        resolve_kwargs: dict[str, Any] = (
            {"tags": app.tags} if "tags" in inspect.signature(env.get_and_resolve_doctree).parameters else {}
        )
        grouped: dict[str, list[tuple[str, str, str]]] = {}
        full_chunks = [f"# {self.site_title} - Complete Documentation", "", f"> {self.site_tagline}"]

        for docname in self.collect_ordered_docnames(env):
            doctree = env.get_and_resolve_doctree(docname, app.builder, **resolve_kwargs)
            fallback_title = (
                self.site_title
                if docname == "index"
                else docname.rsplit("/", 1)[-1].replace("-", " ").replace("_", " ").title()
            )
            title, summary = self.extract_title_and_summary(doctree, fallback_title)
            if docname == "index":
                title = self.site_title
            markdown = self.render_doctree(doctree, docname=docname)
            if not markdown.startswith("# "):
                markdown = f"# {title}\n\n{markdown}".strip()
            url = self.resolve_doc_url(docname)
            grouped.setdefault(self.resolve_section_group(docname), []).append((title, url, summary))
            full_chunks.append(f"Source: {url}\n\n{markdown}")

        index_lines = [
            f"# {self.site_title}",
            "",
            f"> {self.site_tagline}",
            "",
            f"Full documentation corpus: {self.resolve_href('llms-full.txt')}",
            "",
        ]
        ordered_titles = [title for title, _p, _e in _SECTION_GROUPS]
        ordered_titles.extend(title for title in grouped if title not in ordered_titles)
        for section_title in ordered_titles:
            section_entries = grouped.get(section_title)
            if not section_entries:
                continue
            index_lines.extend((f"## {section_title}", ""))
            index_lines.extend(f"- [{title}]({url}): {summary}" for title, url, summary in section_entries)
            index_lines.append("")

        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "llms.txt").write_text("\n".join(index_lines).strip() + "\n", encoding="utf-8")
        (output_dir / "llms-full.txt").write_text("\n\n".join(full_chunks).strip() + "\n", encoding="utf-8")

    def _render_block_children(self, children: Sequence[nodes.Node], *, depth: int, docname: str) -> list[str]:
        blocks: list[str] = []
        for child in children:
            rendered = self._render_block_node(child, depth=depth, docname=docname).strip()
            if rendered:
                blocks.append(rendered)
        return blocks

    def _render_block_node(self, node: nodes.Node, *, depth: int, docname: str) -> str:
        if isinstance(node, _SKIPPED_BLOCK_NODES):
            return ""
        if isinstance(node, nodes.section):
            return self._render_section(node, depth=depth, docname=docname)
        if isinstance(node, (nodes.title, nodes.paragraph)):
            text = self._render_inline_children(node.children, docname=docname).strip()
            if isinstance(node, nodes.title):
                return f"{'#' * min(max(depth, 1), 6)} {text}" if text else ""
            return text
        if isinstance(node, nodes.literal_block) or type(node).__name__ == "mermaid":
            return self._render_literal_block(node)
        if isinstance(node, (nodes.bullet_list, nodes.enumerated_list)):
            return self._render_list(node, ordered=isinstance(node, nodes.enumerated_list), docname=docname)
        if isinstance(node, nodes.definition_list):
            return self._render_definition_list(node, docname=docname)
        if isinstance(node, nodes.field_list):
            return self._render_field_list(node, docname=docname)
        if isinstance(node, nodes.table):
            return self._render_table(node, docname=docname)
        if isinstance(node, addnodes.desc):
            return self._render_desc(node, depth=depth, docname=docname)
        if isinstance(node, nodes.Admonition):
            return self._render_admonition(node, depth=depth, docname=docname)
        if isinstance(node, nodes.block_quote):
            inner = "\n\n".join(self._render_block_children(node.children, depth=depth, docname=docname))
            return self._prefix_blockquote(inner) if inner else ""
        if isinstance(node, nodes.Element):
            return "\n\n".join(self._render_block_children(node.children, depth=depth, docname=docname))
        return ""

    def _render_section(self, section: nodes.section, *, depth: int, docname: str) -> str:
        parts: list[str] = []
        for child in section.children:
            if isinstance(child, nodes.title):
                heading_text = self._render_inline_children(child.children, docname=docname).strip()
                if heading_text:
                    parts.append(f"{'#' * min(max(depth, 1), 6)} {heading_text}")
            elif rendered := self._render_block_node(child, depth=depth + 1, docname=docname).strip():
                parts.append(rendered)
        return "\n\n".join(parts)

    @staticmethod
    def _render_literal_block(node: nodes.Node) -> str:
        language = "text"
        if isinstance(node, nodes.Element):
            if type(node).__name__ == "mermaid" or "mermaid" in node.get("classes", []):
                language = "mermaid"
            else:
                lang_attr = node.get("language")
                if isinstance(lang_attr, str) and lang_attr.strip():
                    language = lang_attr.strip()
        return f"```{language}\n{node.astext().rstrip(chr(10))}\n```"

    def _render_list(
        self,
        list_node: nodes.bullet_list | nodes.enumerated_list,
        *,
        ordered: bool,
        docname: str,
        indent: int = 0,
    ) -> str:
        lines: list[str] = []
        prefix = "  " * indent
        for idx, item in enumerate(list_node.children, start=1):
            if not isinstance(item, nodes.list_item):
                continue
            item_blocks: list[str] = []
            nested: list[str] = []
            for child in item.children:
                if isinstance(child, (nodes.bullet_list, nodes.enumerated_list)):
                    nested.append(
                        self._render_list(
                            child,
                            ordered=isinstance(child, nodes.enumerated_list),
                            docname=docname,
                            indent=indent + 1,
                        )
                    )
                elif rendered := self._render_block_node(child, depth=4, docname=docname).strip():
                    item_blocks.append(rendered)
            if first_block := " ".join(item_blocks):
                marker = f"{idx}. " if ordered else "- "
                lines.append(f"{prefix}{marker}{first_block}")
            lines.extend(block for block in nested if block)
        return "\n".join(lines)

    def _render_definition_list(self, node: nodes.definition_list, *, docname: str) -> str:
        lines: list[str] = []
        for item in node.findall(nodes.definition_list_item):
            terms = [
                self._render_inline_children(term.children, docname=docname).strip()
                for term in item.children
                if isinstance(term, nodes.term)
            ]
            defs = [
                block
                for child in item.children
                if isinstance(child, nodes.definition)
                for block in self._render_block_children(child.children, depth=4, docname=docname)
            ]
            term_label = ", ".join(t for t in terms if t)
            def_text = " ".join(d for d in defs if d)
            if term_label and def_text:
                lines.append(f"- **{term_label}**: {def_text}")
            elif term_label:
                lines.append(f"- **{term_label}**")
        return "\n".join(lines)

    def _render_field_list(self, node: nodes.field_list, *, docname: str) -> str:
        lines: list[str] = []
        for field in node.children:
            if not isinstance(field, nodes.field):
                continue
            name_node = next((c for c in field.children if isinstance(c, nodes.field_name)), None)
            body_node = next((c for c in field.children if isinstance(c, nodes.field_body)), None)
            if name_node is None or body_node is None:
                continue
            field_name = self._clean_whitespace(name_node.astext())
            body_text = "\n  ".join(self._render_block_children(body_node.children, depth=4, docname=docname))
            if field_name and body_text:
                lines.append(f"- **{field_name}**: {body_text}")
        return "\n".join(lines)

    def _render_table(self, table: nodes.table, *, docname: str) -> str:
        header_rows = [
            self._extract_table_row(row, docname=docname)
            for thead in table.findall(nodes.thead)
            for row in thead.findall(nodes.row)
        ]
        body_rows = [
            self._extract_table_row(row, docname=docname)
            for tbody in table.findall(nodes.tbody)
            for row in tbody.findall(nodes.row)
        ]
        if not header_rows and body_rows:
            header_rows = [body_rows.pop(0)]
        if not header_rows:
            return ""
        col_count = max(len(row) for row in [*header_rows, *body_rows])
        if col_count == 0:
            return ""

        def fmt(cells: list[str]) -> str:
            return "| " + " | ".join(cells + [""] * (col_count - len(cells))) + " |"

        lines = [fmt(header_rows[0]), "| " + " | ".join(["---"] * col_count) + " |"]
        lines.extend(fmt(row) for row in header_rows[1:] + body_rows)
        return "\n".join(lines)

    def _extract_table_row(self, row: nodes.row, *, docname: str) -> list[str]:
        return [
            self._clean_whitespace(
                " ".join(self._render_block_children(entry.children, depth=4, docname=docname))
            ).replace("|", r"\|")
            for entry in row.children
            if isinstance(entry, nodes.entry)
        ]

    def _render_admonition(self, node: nodes.Admonition, *, depth: int, docname: str) -> str:
        title_map = {"Admonition": "Note", "Seealso": "See Also"}
        raw_title = type(node).__name__.capitalize()
        admonition_title = title_map.get(raw_title, raw_title)
        body_children: list[nodes.Node] = []
        admonition_children: Sequence[nodes.Node] = getattr(node, "children", ())
        for child in admonition_children:
            if isinstance(child, nodes.title):
                if extracted := self._clean_whitespace(child.astext()):
                    admonition_title = extracted
            else:
                body_children.append(child)
        rendered_blocks = self._render_block_children(body_children, depth=depth + 1, docname=docname)
        if not rendered_blocks:
            return ""
        return self._prefix_blockquote(
            "\n\n".join([f"**{admonition_title}**: {rendered_blocks[0]}", *rendered_blocks[1:]])
        )

    def _render_desc(self, node: addnodes.desc, *, depth: int, docname: str) -> str:
        domain = str(node.get("domain", "py"))
        objtype = str(node.get("objtype", "object"))
        heading_level = (
            min(max(depth + 1, 4), 6)
            if objtype in {"method", "attribute", "property", "option"}
            else min(max(depth, 3), 5)
        )
        signatures: list[str] = []
        primary_name = ""
        content_blocks: list[str] = []
        for child in node.children:
            if isinstance(child, addnodes.desc_signature):
                if sig_text := self._clean_whitespace(child.astext()):
                    signatures.append(sig_text)
                if not primary_name:
                    primary_name = self._extract_desc_name(child, fallback=sig_text)
            elif isinstance(child, addnodes.desc_content):
                content_blocks.extend(
                    self._render_block_children(child.children, depth=heading_level + 1, docname=docname)
                )
        parts: list[str] = []
        if primary_name:
            parts.append(f"{'#' * heading_level} `{primary_name}`")
        if signatures:
            fence_lang = "python" if domain == "py" else "text"
            parts.append(f"```{fence_lang}\n" + "\n".join(signatures) + "\n```")
        parts.extend(content_blocks)
        return "\n\n".join(parts)

    @staticmethod
    def _extract_desc_name(sig_node: addnodes.desc_signature, *, fallback: str) -> str:
        combined = "".join(
            [n.astext().strip() for n in sig_node.findall(addnodes.desc_addname)]
            + [n.astext().strip() for n in sig_node.findall(addnodes.desc_name)]
        ).strip()
        if combined:
            return combined
        raw_ids: object = sig_node.get("ids")
        return str(raw_ids[0]) if isinstance(raw_ids, list) and raw_ids else fallback

    def _render_inline_children(self, children: Sequence[nodes.Node], *, docname: str) -> str:
        return re.sub(r"[ \t]+", " ", "".join(self._render_inline_node(child, docname=docname) for child in children))

    def _render_inline_node(self, node: nodes.Node, *, docname: str) -> str:
        if isinstance(node, nodes.Text):
            return node.astext().replace("\u00b6", "")
        if isinstance(node, (nodes.literal, nodes.title_reference)):
            text = self._clean_whitespace(node.astext())
            return f"`{text}`" if text else ""
        if isinstance(node, (nodes.strong, nodes.emphasis)):
            text = self._render_inline_children(node.children, docname=docname).strip()
            wrapper = "**" if isinstance(node, nodes.strong) else "*"
            return f"{wrapper}{text}{wrapper}" if text else ""
        if isinstance(node, nodes.reference):
            return self._render_reference_node(node, docname=docname)
        if isinstance(node, nodes.Element):
            return self._render_inline_children(node.children, docname=docname)
        return self._clean_whitespace(node.astext())

    def _render_reference_node(self, node: nodes.reference, *, docname: str) -> str:
        raw_classes: Sequence[str] = node.get("classes", [])
        if "headerlink" in {str(c) for c in raw_classes}:
            return ""
        label = self._render_inline_children(node.children, docname=docname).strip() or self._clean_whitespace(
            node.astext()
        )
        refuri = str(node.get("refuri", ""))
        refid = str(node.get("refid", ""))
        target = refuri or (f"#{refid}" if refid else "")
        if not target:
            return label
        resolved = self.resolve_href(target, current_docname=docname)
        return f"[{label}]({resolved})" if label else resolved

    @staticmethod
    def _prefix_blockquote(text: str) -> str:
        return "\n".join(f"> {line}" if line.strip() else ">" for line in text.splitlines())

    @staticmethod
    def _clean_whitespace(text: str) -> str:
        return re.sub(r"\s+", " ", text.replace("\u00b6", "")).strip()

    @staticmethod
    def _is_inside_admonition_or_table(node: nodes.Node) -> bool:
        current = node.parent
        while current is not None:
            if isinstance(current, (nodes.Admonition, nodes.table, addnodes.desc)):
                return True
            current = current.parent
        return False


def on_build_finished(app: Sphinx, exception: Exception | None) -> None:
    """Sphinx build-finished callback writing ``llms.txt`` and ``llms-full.txt``.

    Args:
        app: Active Sphinx application instance.
        exception: Build exception if the build failed.
    """
    if exception is not None or getattr(app.builder, "name", "") not in _HTML_BUILDERS:
        return
    html_meta = getattr(app.config, "html_meta", {}) or {}
    SphinxLlmsGenerator(
        site_title=str(getattr(app.config, "html_title", None) or app.config.project),
        site_tagline=str(html_meta.get("description", _DEFAULT_TAGLINE)),
        base_url=str(getattr(app.config, "llms_txt_base_url", _DEFAULT_BASE_URL)),
    ).write_llms_files(app, Path(app.outdir))


def setup(app: Sphinx) -> dict[str, str | bool]:
    """Register the ``llms_txt`` Sphinx extension.

    Args:
        app: Active Sphinx application instance.

    Returns:
        Extension metadata dictionary.
    """
    if "llms_txt_base_url" not in app.config.values:
        app.add_config_value("llms_txt_base_url", _DEFAULT_BASE_URL, "html")
    app.connect("build-finished", on_build_finished)
    return {"version": "1.0.0", "parallel_read_safe": True, "parallel_write_safe": True}

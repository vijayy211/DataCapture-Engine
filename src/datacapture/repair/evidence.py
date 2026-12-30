"""Reduce whatever a site returned to something a model can read.

A page is mostly markup that explains nothing. What a config refers to is the
STRUCTURE: JSON keys, ids and classes, link targets, sheet rows. Keep that,
trim the values, and say so when something was cut -- a model that does not
know it saw half a page will reason as if it saw all of it.
"""
from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urljoin, urlparse

from lxml import etree
from lxml import html as LH

from .. import settings
from ..models import ParseSpec, Source, SourceKind
from ..parsers import excel_parser, table_parser
from ..parsers.text_parser import to_markdown

_KEEP_ATTRS = {"id", "class", "role", "name", "type", "href", "formcontrolname",
               "itemprop", "aria-label", "data-field", "data-name"}
_API_PATH = re.compile(r"""["'`](/[^"'`\s<>$\\]*api[^"'`\s<>$\\]*)""", re.I)


def cut(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n[TRUNCATED: {limit:,} of {len(text):,} characters shown]"


def _outline(value: Any, depth: int = 0) -> Any:
    """Every key, two records per list, short values."""
    if isinstance(value, dict):
        return "{...}" if depth > 7 else {k: _outline(v, depth + 1)
                                          for k, v in value.items()}
    if isinstance(value, list):
        shown = [_outline(v, depth + 1) for v in value[:2]]
        return shown + ([f"... {len(value)} items in this list"] if len(value) > 2 else [])
    return value[:80] if isinstance(value, str) else value


def links(content: bytes, base_url: str) -> str:
    """Links, plus API paths named in inline scripts: how a moved endpoint is
    found when only the page that uses it is still where it was."""
    doc = LH.fromstring(content)
    out = [f"{urljoin(base_url, a.get('href'))}  <- "
           f"{' '.join(a.text_content().split())[:80]}"
           for a in doc.cssselect("a[href]")]
    out += [f"{urljoin(base_url, p)}  <- named in a script"
            for p in api_paths(content)]
    return "\n".join(dict.fromkeys(out))


def api_paths(content: bytes) -> list[str]:
    return list(dict.fromkeys(_API_PATH.findall(content.decode("utf-8", "replace"))))


def sitemap_pages(content: bytes) -> list[str]:
    return [u.strip() for u in re.findall(
        r"<loc>([^<]+)</loc>", content.decode("utf-8", "replace"))]


def addresses(content: bytes, base_url: str) -> tuple[list[str], list[str]]:
    """(pages linked, script files loaded), on this same host only."""
    doc = LH.fromstring(content)

    def local(nodes: list, attr: str) -> list[str]:
        full = (urljoin(base_url, n.get(attr)).split("#")[0] for n in nodes)
        return list(dict.fromkeys(
            u for u in full if urlparse(u).netloc == urlparse(base_url).netloc))
    return local(doc.cssselect("a[href]"), "href"), local(doc.cssselect("script[src]"), "src")


def _dom(content: bytes) -> str:
    doc = LH.fromstring(content)
    etree.strip_elements(doc, "script", "style", "noscript", "svg", etree.Comment,
                         with_tail=False)
    for node in doc.iter():
        for name in list(node.attrib):
            if name not in _KEEP_ATTRS:
                del node.attrib[name]
    return re.sub(r"\s+", " ", LH.tostring(doc, encoding="unicode"))


def _sheet(content: bytes, source: Source) -> str:
    try:
        rows = excel_parser.parse(content, ParseSpec(sheet=source.parse.sheet))
    except Exception:                     # the sheet itself may have been renamed
        rows = excel_parser.parse(content, ParseSpec(sheet=0))
    head = [rows[0].available_locators()] if rows else []
    head += [list(r.as_dict().values()) for r in rows[:14]]
    return "\n".join(f"row {i}: {json.dumps(r, default=str, ensure_ascii=False)}"
                     for i, r in enumerate(head))


def describe(source: Source, content: bytes) -> str:
    """`content` as evidence, shaped by what it IS rather than by what the
    config expected: a config expecting JSON may well be holding HTML."""
    limit = settings.llm_max_evidence_chars()
    if not content.strip():
        return "(the response body was empty)"
    try:
        return "JSON structure:\n" + cut(json.dumps(
            _outline(json.loads(content)), indent=1, ensure_ascii=False), limit)
    except ValueError:
        pass

    if content.startswith((excel_parser.XLS_MAGIC, excel_parser.XLSX_MAGIC)):
        try:
            return "Workbook, first rows:\n" + cut(_sheet(content, source), limit)
        except Exception as exc:
            return f"(a workbook that could not be read: {exc})"

    if not content.lstrip().startswith(b"<"):
        return "Text:\n" + cut(content.decode(source.parse.encoding or "utf-8",
                                              "replace"), limit)
    try:
        parts = []
        if source.fetch.download:
            parts.append(("Links on the page", links(content, source.fetch.url)))
        if source.parse.shape == "table":
            parts.append(("Tables on the page. A field's `source` is one of these "
                          "column names, copied whole",
                          table_parser.outline(content, source.parse)))
        elif source.kind is SourceKind.TEXT:
            parts.append(("Page as the row_pattern sees it, one record per line",
                          to_markdown(content, source.parse.row_container)))
        parts.append(("HTML, scripts and styling removed", _dom(content)))
        share = limit // len(parts)
        return "\n\n".join(f"{title}:\n{cut(text, share)}" for title, text in parts)
    except (etree.LxmlError, ValueError):
        return "Raw body:\n" + cut(content.decode("utf-8", "replace"), limit)

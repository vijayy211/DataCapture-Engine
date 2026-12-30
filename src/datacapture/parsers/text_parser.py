"""Extract by reading the page as TEXT and matching a regex, not by locating
elements in markup.

Why this exists alongside the HTML parser
-----------------------------------------
A CSS selector addresses an element by its position in a tree, so a redesign
that moves the element breaks it even when the visible words are unchanged.
Reading the text sidesteps that: `Policy Repo Rate : 6.00%` says the same thing
whether it was a <th>, a <div> or a <span>.

The catch, measured on rbi.org.in: a plain text dump DESTROYS the row. lxml's
text_content() yields

    'Policy Repo Rate'
    ':'
    '6.00%'

on three separate lines, because the markup has newlines between the cells, and
nothing then ties the label to its value. So before matching, table rows are
flattened to one Markdown-style line each:

    | Policy Repo Rate | : 6.00% |

That keeps the label and the value adjacent -- which is the whole point -- and
makes the row addressable by a regex with named groups. Each named group
becomes a locator, so synonyms, patterns, repair and validation all work
exactly as they do for any other parser.
"""
from __future__ import annotations

import re

from ..models import ParseSpec
from . import sentence_parser, table_parser
from .base import DictRow, ParseError, Place, RawRow

_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6", "caption"}
_BLOCK = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "section"}


def to_markdown(content: bytes, row_container: str = "") -> str:
    """HTML -> text, with every record kept on ONE line as `| a | b |`.

    `row_container` names the repeating element when the records are NOT a
    <table>. Plenty of AMC sites are built that way -- taurusmutualfund.com
    renders its AAUM listing as 153 <div class="views-row">, with no table in
    the page at all -- and without it they flatten to nothing.

    This is the useful middle ground between the two extremes: ONE selector
    marks where a record starts and ends, and the regex does the rest. A row
    boundary is far more stable than a per-field position, and when it does
    break there are few enough candidates for the repairer to choose between.
    """
    return "\n".join(text for text, _ in _lines(content, row_container))


def _clean(node) -> str:
    return re.sub(r"\s+", " ", node.text_content()).strip()


def _places(doc, rows: list) -> dict:
    """Heading and table of each row, read BEFORE flattening takes the rows out
    of the page and with them the order of things."""
    wanted, found, tables = set(rows), {}, {}
    heading = ""
    for order, node in enumerate(doc.iter()):
        if not isinstance(node.tag, str):
            continue
        if node.tag in _HEADINGS:
            heading = _clean(node) or heading
        elif node in wanted:
            cells = [c for c in (_clean(c) for c in node if isinstance(c.tag, str)) if c]
            if node.tag == "tr" and len(cells) == 1 and len(cells[0]) <= 80:
                heading = cells[0]          # a one-cell row titles what follows
            table = next(node.iterancestors("table"), None)
            table = node.getparent() if table is None else table
            tags = [c.tag for c in node if isinstance(c.tag, str)]
            found[node] = Place(heading, tables.setdefault(table, len(tables)),
                                bool(tags) and all(t == "th" for t in tags), order=order)
    return found


def _lines(content: bytes, row_container: str = "") -> list[tuple[str, Place]]:
    from lxml import html as LH

    doc = LH.fromstring(content)
    for junk in doc.cssselect("script, style, noscript"):
        junk.getparent().remove(junk)

    boxes = doc.cssselect(row_container) if row_container else []
    places = _places(doc, boxes + doc.cssselect("tr"))
    lines: list[tuple[str, Place]] = []
    for row in boxes:
        cells = [re.sub(r"\s+", " ", c.text_content()).strip()
                 for c in row if isinstance(c.tag, str)]
        cells = [c for c in cells if c]
        if cells:
            lines.append(("| " + " | ".join(cells) + " |", places[row]))
        row.getparent().remove(row)

    for row in doc.cssselect("tr"):
        cells = [re.sub(r"\s+", " ", c.text_content()).strip()
                 for c in row.cssselect("td, th")]
        if any(cells):
            lines.append(("| " + " | ".join(cells) + " |", places[row]))
        # Flattened here, so it must not be emitted again as loose block text.
        row.getparent().remove(row)

    seen = {text for text, _ in lines}
    for node in doc.iter():
        if isinstance(node.tag, str) and node.tag in _BLOCK:
            text = _clean(node)
            if text and text not in seen:
                seen.add(text)
                lines.append((text, Place()))
    return lines


def parse(content: bytes, spec: ParseSpec) -> list[RawRow]:
    if spec.shape == "table":
        return table_parser.parse(content, spec)
    if not spec.row_pattern:
        raise ParseError("a text source needs parse.row_pattern: a regex whose "
                         "NAMED GROUPS become the locators, e.g. "
                         r"'^\|\s*(?P<name>[^|]+?)\s*\|'")
    try:
        pattern = re.compile(spec.row_pattern, re.I)
    except re.error as exc:
        raise ParseError(f"parse.row_pattern is not a valid regex: {exc}") from exc
    if not pattern.groupindex:
        raise ParseError("parse.row_pattern has no named groups, so it offers "
                         "no locators. Use (?P<column>...) for each value.")

    lines = (_lines(content, spec.row_container) if spec.to_markdown
             else [(line, Place()) for line in content.decode(
                 spec.encoding or "utf-8", errors="replace").splitlines()])

    rows: list[RawRow] = []
    for line, place in lines:
        line = line.strip()
        if not line or (spec.shape == "single" and place.header):
            continue
        match = pattern.search(line)
        if match:
            rows.append(DictRow({k: v for k, v in match.groupdict().items()
                                 if v is not None}, place))
    if spec.sentences:
        rows += sentence_parser.parse(content, spec, "label", "value")
        rows.sort(key=lambda row: row.place.order)
    return rows

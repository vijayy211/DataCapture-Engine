"""HTML -> rows, addressed by CSS selector.

Locator syntax matches the rest of the toolchain:
    .price::text            text content of the first match
    a::attr(href)           an attribute
    td:nth-child(3)::text   positional, for header-less tables
"""
from __future__ import annotations

import re

from lxml import html as lxml_html

from ..models import ParseSpec
from .base import ParseError


def split_locator(locator: str) -> tuple[str, str]:
    """('.price::attr(href)') -> ('.price', 'href'); '' attribute means text."""
    if "::attr(" in locator:
        selector, _, rest = locator.partition("::attr(")
        return selector.strip(), rest.rstrip(")").strip()
    if locator.endswith("::text"):
        return locator[:-6].strip(), ""
    return locator.strip(), ""


class HtmlRow:
    def __init__(self, element) -> None:
        self._el = element

    def get(self, locator: str):
        selector, attribute = split_locator(locator)
        try:
            found = self._el.cssselect(selector) if selector else [self._el]
        except Exception:
            return None
        if not found:
            return None
        node = found[0]
        value = node.get(attribute) if attribute else node.text_content()
        return value.strip() if isinstance(value, str) else value

    def available_locators(self) -> list[str]:
        """Selectors this row genuinely offers -- the raw material for repair."""
        out: list[str] = []
        for node in self._el.iter():
            if node is self._el:
                continue
            tag = str(node.tag)
            for cls in (node.get("class") or "").split():
                if re.fullmatch(r"[A-Za-z][\w-]*", cls):
                    for cand in (f"{tag}.{cls}", f".{cls}"):
                        if cand not in out:
                            out.append(cand)
            for attr in ("itemprop", "data-field", "data-name", "id"):
                if node.get(attr):
                    cand = f"[{attr}='{node.get(attr)}']"
                    if cand not in out:
                        out.append(cand)

        # Government and exchange tables routinely carry NO classes at all
        # (rbi.org.in is one). Without a positional fallback the repairer would
        # be handed an empty list and could never fix a column that moved, so
        # offer tag and nth-child selectors as well.
        position = 0
        for child in self._el:
            if not isinstance(child.tag, str):
                continue                      # comments, processing instructions
            position += 1
            for cand in (f"{child.tag}:nth-child({position})", str(child.tag)):
                if cand not in out:
                    out.append(cand)
        return out

    @property
    def element(self):
        return self._el


def parse(content: bytes, spec: ParseSpec) -> list[HtmlRow]:
    if not spec.row_selector:
        raise ParseError("html source needs parse.row_selector")
    try:
        doc = lxml_html.fromstring(content)
    except Exception as exc:
        raise ParseError(f"could not parse HTML: {exc}") from exc
    return [HtmlRow(el) for el in doc.cssselect(spec.row_selector)]

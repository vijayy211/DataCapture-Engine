"""Values that do not stand in the row itself.

    page_pattern: 'as on (\\d+ \\w+ \\d{4})'   found once in the page, same for every row
    value: "{yyyy_mm_dd}"                     written in the YAML, dates allowed
    source: "@heading"                        the heading above the row
    source: "@title"                          the title row inside the table, e.g. 'Equity Schemes'

A row is wrapped only when a field asks for one of these, so every other source
runs exactly as before.
"""
from __future__ import annotations

import re
from typing import Any, Callable

from ..models import FieldSpec, Source
from .base import DictRow, Place, RawRow

PLACE = {"@heading": "heading", "@title": "title"}
SHEET_LINES = 15            # the title block of a workbook is at the top


class RowOnPage:
    """A row that also answers for the page it stands on."""

    def __init__(self, inner: RawRow, extra: dict[str, Any]) -> None:
        self._inner, self._extra = inner, extra

    def get(self, locator: str) -> Any | None:
        if locator in PLACE:
            return getattr(self.place, PLACE[locator]) or None
        return self._extra[locator] if locator in self._extra else self._inner.get(locator)

    def with_value(self, name: str, value: Any) -> "RowOnPage":
        return RowOnPage(self._inner.with_value(name, value), self._extra)

    @property
    def place(self) -> Place:
        return getattr(self._inner, "place", Place())

    def __getattr__(self, name: str) -> Any:        # available_locators, as_dict
        return getattr(self._inner, name)


def outside_row(spec: FieldSpec) -> bool:
    return bool(spec.page_pattern or spec.value or spec.source in PLACE)


def page_text(content: bytes) -> str:
    from . import excel_parser
    from .text_parser import to_markdown
    if content.startswith((excel_parser.XLSX_MAGIC, excel_parser.XLS_MAGIC)):
        return "\n".join(" ".join(str(c) for c in line if c not in (None, ""))
                         for line in excel_parser.matrix(content, 0)[:SHEET_LINES])
    if content.lstrip().startswith(b"<"):
        return to_markdown(content)
    return content.decode("utf-8", "replace")


def add(source: Source, rows: list[RawRow], content: bytes,
        render: Callable[[str], str]) -> list[RawRow]:
    wanted = [f for f in source.fields if outside_row(f)]
    if not wanted or not rows:
        return rows
    text = page_text(content) if any(f.page_pattern for f in wanted) else ""
    extra: dict[str, Any] = {}
    for spec in wanted:
        if spec.value:
            extra[spec.source] = render(spec.value)
        elif spec.page_pattern:
            found = re.search(spec.page_pattern, text, re.I)
            extra[spec.source] = found.group(1) if found else None
    return [RowOnPage(row, extra) for row in rows]

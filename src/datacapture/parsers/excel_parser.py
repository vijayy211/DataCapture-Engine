"""Spreadsheet -> rows, keyed by header name.

Handles a trap common to Indian exchange and AMC sites: a download named
`file.xls` that is really an HTML table. Content is sniffed by magic bytes, not
by file extension, and an HTML body is routed to the table reader rather than
failing with a misleading "not a valid Excel file".
"""
from __future__ import annotations

import io

from ..models import ParseSpec
from .base import DictRow, ParseError

XLSX_MAGIC = b"PK\x03\x04"
XLS_MAGIC = b"\xd0\xcf\x11\xe0"


def looks_like_html(content: bytes) -> bool:
    head = content[:1024].lstrip().lower()
    return head.startswith(b"<") and (b"<table" in content[:8192].lower()
                                      or b"<html" in head)


def _rows_from_matrix(matrix: list[list], spec: ParseSpec) -> list[DictRow]:
    if not matrix:
        return []
    body = matrix[spec.skip_rows:] if spec.skip_rows else matrix
    if not body:
        return []
    header_index = min(spec.header_row, len(body) - 1)
    headers = ["" if c is None else str(c).strip() for c in body[header_index]]
    # Unnamed columns still need a stable locator, or a shifted column would
    # silently collide with its neighbour.
    headers = [h or f"column_{i + 1}" for i, h in enumerate(headers)]

    out: list[DictRow] = []
    for raw in body[header_index + 1:]:
        if all(c is None or str(c).strip() == "" for c in raw):
            continue
        record = {}
        for i, head in enumerate(headers):
            record[head] = raw[i] if i < len(raw) else None
        out.append(DictRow(record))
    return out


def _html_table(content: bytes, spec: ParseSpec) -> list[DictRow]:
    from lxml import html as lxml_html
    doc = lxml_html.fromstring(content)
    tables = doc.cssselect("table")
    if not tables:
        raise ParseError("content looked like HTML but carried no <table>")
    index = spec.sheet if isinstance(spec.sheet, int) else 0
    table = tables[min(index, len(tables) - 1)]
    matrix = [[cell.text_content().strip() for cell in row.cssselect("td, th")]
              for row in table.cssselect("tr")]
    return _rows_from_matrix([r for r in matrix if r], spec)


def matrix(content: bytes, sheet: str | int) -> list[list]:
    """Every cell of one sheet of a real workbook."""
    if content.startswith(XLSX_MAGIC):
        import openpyxl
        book = openpyxl.load_workbook(io.BytesIO(content), read_only=True,
                                      data_only=True)
        try:
            page = book[sheet if isinstance(sheet, str) else book.sheetnames[sheet]]
            return [list(r) for r in page.iter_rows(values_only=True)]
        finally:
            book.close()
    import xlrd
    book = xlrd.open_workbook(file_contents=content)
    page = book.sheet_by_name(sheet) if isinstance(sheet, str) else book.sheet_by_index(sheet)
    return [page.row_values(i) for i in range(page.nrows)]


def parse(content: bytes, spec: ParseSpec) -> list[DictRow]:
    if content.startswith((XLSX_MAGIC, XLS_MAGIC)):
        return _rows_from_matrix(matrix(content, spec.sheet), spec)

    if looks_like_html(content):
        return _html_table(content, spec)

    head = content[:80]
    raise ParseError("not a recognised spreadsheet (and not an HTML table). "
                     f"First bytes: {head!r}")

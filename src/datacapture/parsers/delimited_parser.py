"""CSV / pipe-delimited text -> rows. AMFI's NAV text files land here."""
from __future__ import annotations

import csv
import io

from ..models import ParseSpec
from .base import DictRow, ParseError


def parse(content: bytes, spec: ParseSpec) -> list[DictRow]:
    text = content.decode(spec.encoding or "utf-8", "replace")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if spec.skip_rows:
        lines = lines[spec.skip_rows:]
    if not lines:
        return []

    reader = csv.reader(lines, delimiter=spec.delimiter)
    matrix = [row for row in reader if any(c.strip() for c in row)]
    if not matrix:
        return []

    header_index = min(spec.header_row, len(matrix) - 1)
    headers = [h.strip() or f"column_{i + 1}"
               for i, h in enumerate(matrix[header_index])]
    if len(set(headers)) != len(headers):
        raise ParseError(f"duplicate column headers: {headers}")

    out = []
    for raw in matrix[header_index + 1:]:
        # AMFI's NAV file interleaves scheme rows with bare category headings;
        # a row with fewer columns than the header is one of those, not data.
        if len(raw) < len(headers):
            continue
        out.append(DictRow({h: raw[i].strip() for i, h in enumerate(headers)}))
    return out

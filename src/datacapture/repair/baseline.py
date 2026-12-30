"""Does repaired data still look like the data we published last time?

Validation proves a repair is WELL-FORMED: enough rows, right types, few nulls.
It cannot tell Regular TER from Direct TER, or the CAMS NAV table from its
dividend table -- both validate perfectly. The last published CSV can. This is
the check on a model's proposal that does not depend on the model.
"""
from __future__ import annotations

from typing import Any, Iterable

from ..models import FieldType, Source
from ..store.output import _cell, read_last

MIN_ROWS_KEPT = 0.50        # fewer than half the usual rows is a partial read
MIN_KEY_OVERLAP = 0.20      # share of known key values that must reappear
MIN_AGREEMENT = 0.50        # same record, same column -> mostly the same value
MIN_SHARED = 5              # below this, a comparison proves nothing


def other_records(source: Source, rows: list[dict[str, Any]],
                  dates: bool = False) -> str:
    """Why these are not the records we know, or '' when they are or there is
    nothing to compare. A key that is only a DATE may be new every day, so it
    counts only when asked: after a repair, never on an ordinary run."""
    old = read_last(source)
    keys = [k for k in source.validation.unique_key if old and k in old[0]]
    overlaps = []
    for key in keys:
        spec = source.field_by_target(key)
        known = {r[key] for r in old if r[key]}
        if known and (dates or len(keys) > 1 or not spec or spec.type is not FieldType.DATE):
            overlaps.append(len(known & {_cell(r.get(key)) for r in rows}) / len(known))
    if overlaps and max(overlaps) < MIN_KEY_OVERLAP:
        return (f"only {max(overlaps):.0%} of the known {' / '.join(keys)} values "
                "are in the new data, so it may be a different table")
    return ""


def doubt(source: Source, rows: list[dict[str, Any]],
          columns: Iterable[str] = ()) -> str:
    """Why this data should not publish unseen, or '' when nothing objects.
    `columns` are the ones the repair re-pointed."""
    old = read_last(source)
    if not old:
        return ""                       # first run: nothing to compare with
    if len(rows) < MIN_ROWS_KEPT * len(old):
        return f"only {len(rows)} row(s), against {len(old)} last time"

    keys = [k for k in source.validation.unique_key if k in old[0]]
    if not keys:
        return ""
    new = [{c: _cell(v) for c, v in row.items()} for row in rows]

    others = other_records(source, rows, dates=True)
    if others:
        return others

    # Values can only be compared when the key pins them to a DATE. Without one
    # (RBI: key is the rate's name) today's value is supposed to differ.
    if not any(f.type is FieldType.DATE for f in source.fields if f.target in keys):
        return ""
    before = {tuple(r[k] for k in keys): r for r in old}
    for column in columns:
        pairs = [(before[k].get(column) or "", r.get(column, "")) for r in new
                 if (k := tuple(r.get(c, "") for c in keys)) in before]
        pairs = [(a, b) for a, b in pairs if a]
        if len(pairs) >= MIN_SHARED:
            same = sum(a == b for a, b in pairs) / len(pairs)
            if same < MIN_AGREEMENT:
                return (f"'{column}' agrees with the last published value on "
                        f"only {same:.0%} of {len(pairs)} shared records")
    return ""

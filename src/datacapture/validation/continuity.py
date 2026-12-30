"""Is this still the data we published last time?

Validation proves the rows are WELL-FORMED. It cannot see that the site put
another table with the same columns in the same spot. This compares today with
the last publish:

    column names        most of the site's column names are still there
    kind of value       a percent column still holds percents, a date dates
    heading             the words above the table say the same
    lines around it     2 lines before and 2 after, with numbers and dates removed
    records             the names / codes we know still appear (last output file)

The position on the page is NOT compared: a table may move freely.
An answer here is a doubt, not a verdict. The pipeline hands it to Claude.

Single figures (`match:`) have their own version of this, per name, in
mapping/places.py. First run: nothing to compare, the page is simply learned.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from ..mapping.alike import alike
from ..mapping.mapper import PROBE_ROWS, MappingResult
from ..mapping.places import kind_of
from ..models import Source, SourceKind
from ..parsers.base import RawRow, normalise_key
from ..parsers import table_parser
from ..parsers.table_parser import Reading
from ..repair import baseline
from ..store import snapshot
from ..store.snapshot import Snapshot

MIN_HEADER_KEPT = 0.60      # share of the old column names still on the page
MIN_HEADING = 0.50
MIN_AROUND = 0.30           # low: banners and news lines change every day
MIN_CLEAR_KIND = 0.80       # below this a column holds a mix, and says nothing


@dataclass
class Comparison:
    last: Snapshot | None = None
    now: Snapshot | None = None
    doubts: list[str] = field(default_factory=list)     # ask before publishing
    kind_doubts: list[str] = field(default_factory=list)    # ...those about values
    remarks: list[str] = field(default_factory=list)    # worth reading, no more


def _kind(name: str, values: list) -> str:
    kinds = Counter(k for v in values if (k := kind_of(name, str(v))) != "blank")
    if not kinds:
        return ""
    kind, count = kinds.most_common(1)[0]
    return kind if count / kinds.total() >= MIN_CLEAR_KIND else ""


def take(source: Source, rows: list[RawRow], mapping: MappingResult,
         table: Reading | None = None) -> Snapshot:
    """`table` is given for shape: table and knows what stood around the rows."""
    # CSS rows offer selectors and a regex offers our own group names. Neither
    # is a name the SITE gave a column.
    header: list[str] = []
    if table:
        header = table.header
    elif source.kind not in (SourceKind.HTML, SourceKind.TEXT):
        header = list(dict.fromkeys(name for row in rows[:PROBE_ROWS]
                                    for name in row.available_locators()))
    kinds = {}
    for target, locator in mapping.resolved.items():
        values = [v for row in rows if (v := row.get(locator)) is not None]
        if kind := _kind(target, values):
            kinds[target] = kind
    return Snapshot(header=header, heading=table.heading if table else "",
                    around=table.around if table else [], kinds=kinds, rows=len(rows))


def check(source: Source, content: bytes, rows: list[RawRow],
          mapping: MappingResult) -> Comparison:
    table = table_parser.read(content, source.parse) if source.parse.shape == "table" else None
    return compare(source, snapshot.load(source.key), take(source, rows, mapping, table),
                   mapping)


def compare(source: Source, last: Snapshot | None, now: Snapshot,
            mapping: MappingResult) -> Comparison:
    out = Comparison(last, now)
    if not source.compare.enabled or last is None:
        return out

    old, new = ({normalise_key(n) for n in s.header} for s in (last, now))
    if old:
        kept = len(old & new) / len(old)
        gone = [n for n in last.header if normalise_key(n) not in new]
        fresh = [n for n in now.header if normalise_key(n) not in old]
        if kept < MIN_HEADER_KEPT:
            out.doubts.append(f"only {kept:.0%} of the column names are the same. Gone: "
                              f"{gone[:8]}. New: {fresh[:8]}")
        elif gone or fresh:
            out.remarks.append(f"columns on the site: {len(last.header)} last time, "
                               f"{len(now.header)} now. Gone: {gone[:8]}. New: {fresh[:8]}")

    for column, kind in last.kinds.items():
        today = now.kinds.get(column)
        if today and today != kind:
            out.kind_doubts.append(f"'{column}' held a {kind} last time and holds a "
                                   f"{today} now")
    out.doubts += out.kind_doubts

    if last.heading and alike(last.heading, now.heading) < MIN_HEADING:
        out.doubts.append(f"the heading was '{last.heading}' and is now "
                          f"'{now.heading or 'gone'}'")
    # Alone this proves little, so it only speaks when the heading changed too,
    # or when there is no heading to go by.
    elif (last.around and (not last.heading or alike(last.heading, now.heading) < 1)
          and alike(" ".join(last.around), " ".join(now.around)) < MIN_AROUND):
        out.doubts.append(f"the text around the table was {last.around} and is now "
                          f"{now.around}")

    if source.compare.same_records:
        others = baseline.other_records(source, mapping.rows)
        if others:
            out.doubts.append(others)
    if now.rows < last.rows * baseline.MIN_ROWS_KEPT:
        out.remarks.append(f"{now.rows} row(s), against {last.rows} last time")
    return out

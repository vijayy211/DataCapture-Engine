"""Raw rows -> our fixed columns.

The mapper resolves each field's locator ONCE against the first rows that carry
data, then applies the winning locator to every row. Resolving per row would
let a feed drift mid-file without anyone noticing; resolving once means the
whole run agrees on where a column came from, and that decision is reported.
"""
from __future__ import annotations

from dataclasses import dataclass, field as dc_field
from typing import Any

from ..models import FieldSpec, Source
from ..parsers.base import RawRow
from .coercion import clean, coerce, is_null

PROBE_ROWS = 25


@dataclass
class MappingResult:
    rows: list[dict[str, Any]] = dc_field(default_factory=list)
    resolved: dict[str, str] = dc_field(default_factory=dict)
    unresolved: list[str] = dc_field(default_factory=list)
    coverage: dict[str, float] = dc_field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.unresolved


def _resolve(spec: FieldSpec, rows: list[RawRow]) -> str | None:
    """Pick the first declared locator that actually yields a value.

    Trying the primary first and synonyms after is what absorbs a renamed
    source field with no code change -- the rename is already anticipated in
    the config.
    """
    probe = rows[:PROBE_ROWS]
    for locator in spec.locators():
        if any(not is_null(row.get(locator)) for row in probe):
            return locator
    # A column that is legitimately empty in this batch should not be reported
    # as broken, so accept a locator that resolves structurally.
    for locator in spec.locators():
        if any(row.get(locator) is not None for row in probe):
            return locator
    return None


def map_rows(source: Source, rows: list[RawRow],
             overrides: dict[str, str] | None = None) -> MappingResult:
    """`overrides` force a locator for a column -- how a repair proposal is
    tried without touching the config file on disk."""
    result = MappingResult()
    if not rows:
        result.unresolved = [f.target for f in source.fields if f.required]
        return result

    overrides = overrides or {}
    chosen: dict[str, str] = {}
    for spec in source.fields:
        locator = overrides.get(spec.target) or _resolve(spec, rows)
        if locator is None:
            result.unresolved.append(spec.target)
        else:
            chosen[spec.target] = locator
    result.resolved = chosen

    non_null = {t: 0 for t in chosen}
    for row in rows:
        record: dict[str, Any] = {}
        for spec in source.fields:
            locator = chosen.get(spec.target)
            value = (coerce(clean(row.get(locator), spec), spec.type, spec.date_formats)
                     if locator else None)
            record[spec.target] = value
            if locator is not None and value is not None:
                non_null[spec.target] += 1
        result.rows.append(record)

    total = len(rows)
    result.coverage = {t: round(n / total, 4) for t, n in non_null.items()}
    for target in result.unresolved:
        result.coverage[target] = 0.0
    return result

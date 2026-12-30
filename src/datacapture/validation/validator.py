"""The gate between extraction and publication.

Every path in the design goes through here before data reaches a consumer.
Checks are ordered cheapest-first and each returns a coded Issue, so the alert
an analyst receives names the column and the rule rather than "job failed".
"""
from __future__ import annotations

from collections import Counter
from typing import Any

from ..mapping.mapper import MappingResult
from ..models import Issue, Source


def _row_count(source: Source, rows: list[dict]) -> list[Issue]:
    spec = source.validation
    issues = []
    if len(rows) < spec.min_rows:
        issues.append(Issue("ROW_COUNT_LOW",
                            f"got {len(rows)} row(s), expected at least {spec.min_rows}"))
    if spec.max_rows and len(rows) > spec.max_rows:
        issues.append(Issue("ROW_COUNT_HIGH",
                            f"got {len(rows)} row(s), expected at most {spec.max_rows}"))
    return issues


def _unresolved(source: Source, mapping: MappingResult) -> list[Issue]:
    issues = []
    for target in mapping.unresolved:
        spec = source.field_by_target(target)
        severity = "FIELD_MISSING_REQUIRED" if spec and spec.required else "FIELD_MISSING"
        issues.append(Issue(severity, "no locator in the config resolved against "
                                      "this payload", field=target))
    return issues


def _completeness(source: Source, mapping: MappingResult) -> list[Issue]:
    issues = []
    default_limit = source.validation.max_null_ratio
    for spec in source.fields:
        if spec.target in mapping.unresolved:
            continue
        limit = spec.max_null_ratio if spec.max_null_ratio is not None else default_limit
        coverage = mapping.coverage.get(spec.target, 0.0)
        null_ratio = round(1.0 - coverage, 4)
        if spec.required and null_ratio > 0:
            issues.append(Issue("REQUIRED_NULL",
                                f"{null_ratio:.1%} of rows have no value, but the "
                                "field is required", field=spec.target))
        elif null_ratio > limit:
            issues.append(Issue("NULL_RATIO_HIGH",
                                f"{null_ratio:.1%} of rows are empty "
                                f"(limit {limit:.0%})", field=spec.target))
    return issues


def _uniqueness(source: Source, rows: list[dict]) -> list[Issue]:
    key = source.validation.unique_key
    if not key or not rows:
        return []
    counts = Counter(tuple(str(r.get(k)) for k in key) for r in rows)
    repeated = [k for k, n in counts.items() if n > 1]
    if not repeated:
        return []
    sample = ", ".join("|".join(k) for k in repeated[:3])
    return [Issue("DUPLICATE_KEY",
                  f"{len(repeated)} duplicate value(s) for key {list(key)}. "
                  f"Examples: {sample}")]


def _ranges(source: Source, rows: list[dict]) -> list[Issue]:
    issues = []
    for name, (low, high) in source.validation.numeric_ranges.items():
        offenders = []
        for row in rows:
            value = row.get(name)
            if value is None:
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            if number < low or number > high:
                offenders.append(number)
        if offenders:
            issues.append(Issue("OUT_OF_RANGE",
                                f"{len(offenders)} value(s) outside [{low}, {high}]. "
                                f"Examples: {offenders[:3]}", field=name))
    return issues


def validate(source: Source, mapping: MappingResult) -> list[Issue]:
    rows = mapping.rows
    issues: list[Issue] = []
    issues += _unresolved(source, mapping)
    issues += _row_count(source, rows)
    issues += _completeness(source, mapping)
    issues += _uniqueness(source, rows)
    issues += _ranges(source, rows)
    return issues


def is_blocking(issues: list[Issue]) -> bool:
    """Which issues stop publication.

    A duplicate key or an out-of-range value is a data-quality warning worth an
    alert, but it does not mean the extraction is wrong. A missing field does.
    """
    blocking = {"FIELD_MISSING_REQUIRED", "FIELD_MISSING", "ROW_COUNT_LOW",
                "REQUIRED_NULL", "NULL_RATIO_HIGH"}
    return any(i.code in blocking for i in issues)

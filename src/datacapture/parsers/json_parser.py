"""JSON payload -> rows."""
from __future__ import annotations

import json
from typing import Any

from ..models import ParseSpec
from .base import DictRow, ParseError


def walk(payload: Any, path: str) -> Any:
    """Follow a dotted path. An empty path returns the payload untouched."""
    if not path:
        return payload
    current = payload
    for part in path.split("."):
        if isinstance(current, list):
            try:
                current = current[int(part)]
                continue
            except (ValueError, IndexError):
                raise ParseError(f"path '{path}': cannot index a list with '{part}'")
        if not isinstance(current, dict) or part not in current:
            available = sorted(current)[:12] if isinstance(current, dict) else type(current).__name__
            raise ParseError(f"path '{path}': '{part}' not found. Available: {available}")
        current = current[part]
    return current


def parse(content: bytes, spec: ParseSpec) -> list[DictRow]:
    try:
        payload = json.loads(content.decode(spec.encoding or "utf-8", "replace"))
    except json.JSONDecodeError as exc:
        head = content[:160].decode("utf-8", "replace")
        raise ParseError(f"response is not JSON ({exc.msg}). First bytes: {head!r}") from exc

    rows = walk(payload, spec.root)
    if isinstance(rows, dict):
        # {"USD": 92.8} or {"USD": {"bid": 1}}: the names are data, not columns
        rows = ([{"key": k, **(v if isinstance(v, dict) else {"value": v})}
                 for k, v in rows.items()] if spec.entries else [rows])
    if not isinstance(rows, list):
        raise ParseError(f"path '{spec.root}' resolved to {type(rows).__name__}, "
                         "expected a list of records")
    out = []
    for row in rows:
        if isinstance(row, dict):
            out.append(DictRow(row))
        elif isinstance(row, list):             # records without names
            out.append(DictRow({f"column_{i}": v for i, v in enumerate(row, 1)}))
    return out

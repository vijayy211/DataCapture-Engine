"""Writing the fixed-column table, and reading back the last one published.

A new format is one writer and one reader in `_FORMATS`; nothing else changes.
"""
from __future__ import annotations

import csv
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

from .. import settings
from ..models import Source


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


def write_csv(source: Source, rows: list[dict[str, Any]],
              path: Path | None = None) -> Path:
    target = path or (settings.OUTPUT_DIR / f"{source.key}.csv")
    target.parent.mkdir(parents=True, exist_ok=True)
    columns = list(source.target_columns)
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({c: _cell(row.get(c)) for c in columns})
    return target


def _write_xlsx(source: Source, rows: list[dict[str, Any]], target: Path) -> Path:
    from openpyxl import Workbook
    book = Workbook()
    sheet = book.active
    sheet.title = "data"
    sheet.append(list(source.target_columns))
    for row in rows:
        values = [row.get(c) for c in source.target_columns]
        sheet.append([float(v) if isinstance(v, Decimal) else v for v in values])
        for cell in sheet[sheet.max_row]:
            if cell.data_type == "f":           # a site's '=...' is text, not a formula
                cell.data_type = "s"
    book.save(target)
    return target


def _write_json(source: Source, rows: list[dict[str, Any]], target: Path) -> Path:
    target.write_text(json.dumps(
        [{c: None if row.get(c) is None else _cell(row[c])
          for c in source.target_columns} for row in rows],
        indent=1, ensure_ascii=False), encoding="utf-8")
    return target


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _read_xlsx(path: Path) -> list[dict[str, str]]:
    from openpyxl import load_workbook
    book = load_workbook(path, read_only=True)
    try:
        head, *rows = book.active.iter_rows(values_only=True)
    finally:
        book.close()
    return [{str(k): _cell(v.date() if isinstance(v, datetime) else v)
             for k, v in zip(head, row)} for row in rows]


def _read_json(path: Path) -> list[dict[str, str]]:
    return [{k: v or "" for k, v in row.items()}
            for row in json.loads(path.read_text(encoding="utf-8"))]


_FORMATS: dict[str, tuple[Callable, Callable]] = {
    "csv": (lambda source, rows, path: write_csv(source, rows, path), _read_csv),
    "xlsx": (_write_xlsx, _read_xlsx),
    "json": (_write_json, _read_json),
}


def path_for(source: Source) -> Path:
    return settings.OUTPUT_DIR / (source.output.file
                                  or f"{source.key}.{source.output.format}")


def write(source: Source, rows: list[dict[str, Any]]) -> Path:
    target = path_for(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    return _FORMATS[source.output.format][0](source, rows, target)


def read_last(source: Source) -> list[dict[str, str]]:
    """The rows published last time as text, or [] when there are none."""
    try:
        return _FORMATS[source.output.format][1](path_for(source))
    except (OSError, ValueError, KeyError):
        return []


def write_quarantine(source: Source, rows: list[dict[str, Any]],
                     reason: str, directory: Path | None = None) -> Path:
    """Rows that did not pass validation. Deliberately NOT the output path --
    nothing downstream reads this folder."""
    folder = directory or settings.QUARANTINE_DIR
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = folder / f"{source.key}__{stamp}.jsonl"
    with target.open("w", encoding="utf-8") as handle:
        handle.write(json.dumps({"_reason": reason, "_source": source.key}) + "\n")
        for row in rows:
            handle.write(json.dumps({k: _cell(v) for k, v in row.items()}) + "\n")
    return target

"""What the page looked like at the last publish: data/memory/<source>.page.json.

The capture report (data/capture/<source>.md) is written on EVERY run, good or
bad, and cut at 400 lines. Comparing with it would compare today with
yesterday's failure. This keeps the part of the text that matters -- heading,
the lines around the table, column names, kind of value per column -- and is
written only when the data was published.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .. import settings


@dataclass
class Snapshot:
    header: list[str] = field(default_factory=list)     # column names on the site
    heading: str = ""
    around: list[str] = field(default_factory=list)     # 2 lines before, 2 after
    kinds: dict[str, str] = field(default_factory=dict)  # our column -> kind of value
    rows: int = 0


def _path(key: str) -> Path:
    return settings.MEMORY_DIR / f"{key}.page.json"


def load(key: str) -> Snapshot | None:
    try:
        return Snapshot(**json.loads(_path(key).read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return None


def save(key: str, snapshot: Snapshot) -> None:
    """Never fails a good run: without it the next run just learns again."""
    try:
        settings.MEMORY_DIR.mkdir(parents=True, exist_ok=True)
        _path(key).write_text(json.dumps(asdict(snapshot), indent=1, ensure_ascii=False),
                              encoding="utf-8")
    except OSError:
        pass

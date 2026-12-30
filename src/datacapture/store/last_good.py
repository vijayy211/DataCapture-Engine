"""The config that last published, kept in data/last_good/<source>.yaml.

It answers the one question a dead address cannot: did the SITE break, or did
the CONFIG change? Same address as last time and a 503 means "down, wait". An
address that never worked and a 503 means "wrong address", which a config edit
can fix. It also shows the healer exactly what was different when it worked.
"""
from __future__ import annotations

import difflib

import yaml

from .. import settings
from ..config.loader import parse_source
from ..models import Source


def _path(key: str):
    return settings.LAST_GOOD_DIR / f"{key}.yaml"


def _text(path) -> str:
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def record(source: Source) -> None:
    """Called after a publish. Skipped when the file on disk is not what just
    ran (a repair still waiting for approval). Never fails a good run."""
    current = settings.SOURCE_DIR / f"{source.key}.yaml"
    text = _text(current)
    try:
        if text and parse_source(text, current) == source:
            settings.LAST_GOOD_DIR.mkdir(parents=True, exist_ok=True)
            _path(source.key).write_bytes(text.encode("utf-8"))
    except (OSError, ValueError, yaml.YAMLError):
        pass


def load(key: str) -> Source | None:
    text = _text(_path(key))
    try:
        return parse_source(text, _path(key)) if text else None
    except (ValueError, yaml.YAMLError):
        return None


def address_edited(source: Source) -> bool:
    good = load(source.key)
    return good is not None and any(
        getattr(good.fetch, name) != getattr(source.fetch, name)
        for name in ("url", "params", "download"))


def diff(key: str, current: str) -> str:
    """What was edited since it last worked; '' when nothing was."""
    old = _text(_path(key))
    if not old:
        return ""
    return "\n".join(list(difflib.unified_diff(
        old.splitlines(), current.splitlines(), lineterm="", n=0))[2:])

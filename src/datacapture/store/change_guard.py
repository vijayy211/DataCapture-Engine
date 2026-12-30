"""A YAML that has to be changed again and again is a source that lives on Claude.

Every run in which the engine changed a YAML is written to the fix log. More than
MAX_YAML_CHANGES of them in 30 days, and the source is switched off in its own YAML
(`enabled: false`) with an alert, so that a person decides how to go on.

Counting starts anew after a registration and after a switch-off, so that a person
who sets `enabled: true` again does not see it go off at the next change.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from .. import settings
from ..models import Issue
from . import config_writer, fixlog

DAYS = 30
_FRESH_START = {"registered", "source_disabled"}


def changes(source_key: str) -> int:
    since = (datetime.now(timezone.utc) - timedelta(days=DAYS)).isoformat(timespec="seconds")
    count = 0
    for entry in fixlog.read_all():
        if entry["source"] != source_key or entry["at"] < since:
            continue
        if entry["event"] in _FRESH_START:
            count = 0
        count += entry["event"] == "yaml_changed"
    return count


def note_change(source_key: str, by: str) -> Issue | None:
    """Record one change. Returns the alert when it was one too many."""
    fixlog.record(source_key, "yaml_changed", {"by": by})
    count, limit = changes(source_key), settings.max_yaml_changes()
    if not limit or count <= limit:
        return None
    why = f"its YAML was changed {count} times in {DAYS} days, more than {limit}"
    try:
        config_writer.update(source_key, lambda text: _switched_off(text, why))
    except config_writer.ConfigWriteError as exc:
        return Issue("SOURCE_UNSTABLE", f"{why}. It should be switched off, but the YAML could "
                                        f"not be written: {exc}")
    fixlog.record(source_key, "source_disabled", {"why": why})
    return Issue("SOURCE_DISABLED",
                 f"{why}. This page changes too often for fixed rules, it depends mostly on "
                 "Claude. It is switched off and will be skipped. Look at the site, then set "
                 "enabled: true; for single figures consider llm_dependency: high")


def _switched_off(text: str, why: str) -> str:
    eol = "\r\n" if "\r\n" in text else "\n"
    text = config_writer.set_value(text, "enabled", False)
    line = f"# Switched off by the engine on {datetime.now():%Y-%m-%d}: {why}.{eol}"
    return re.sub(r"^enabled:", lambda m: line + m.group(), text, count=1, flags=re.M)

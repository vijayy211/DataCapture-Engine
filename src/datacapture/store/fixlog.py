"""Append-only record of every repair, automatic or manual.

Two jobs. Today it is the audit trail: what changed, when, on whose authority.
In Phase 3 it is the training set for the in-house SLM -- which is why it
records the REJECTED candidates and the evidence too, not just the answer. A
log of correct answers alone teaches a model nothing about the near misses.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .. import settings
from ..models import utc_now


def record(source_key: str, event: str, payload: dict[str, Any],
           path: Path | None = None) -> Path:
    target = path or settings.FIXLOG_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    entry = {"at": utc_now(), "source": source_key, "event": event, **payload}
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, default=str) + "\n")
    return target


def read_all(path: Path | None = None) -> list[dict[str, Any]]:
    target = path or settings.FIXLOG_PATH
    if not target.exists():
        return []
    out = []
    for line in target.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def pending_approvals(path: Path | None = None) -> list[dict[str, Any]]:
    """Repairs applied but not yet signed off, newest per source."""
    latest: dict[str, dict[str, Any]] = {}
    for entry in read_all(path):
        key = entry["source"]
        if entry["event"] == "repair_applied":
            # Already written to the YAML by auto-apply: nothing left to sign.
            if entry.get("status") == "auto_applied":
                latest.pop(key, None)
            else:
                latest[key] = entry
        elif entry["event"] in ("repair_approved", "repair_rejected"):
            latest.pop(key, None)
    return list(latest.values())

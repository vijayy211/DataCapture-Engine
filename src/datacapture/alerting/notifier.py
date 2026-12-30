"""Alerting.

Console today. The interface is what matters: the pipeline calls `notify`, so
wiring the existing ADE mail path in Phase 1 means implementing one function,
not editing the pipeline.
"""
from __future__ import annotations

from typing import Protocol

from ..models import RunResult


class Notifier(Protocol):
    def notify(self, result: RunResult) -> None: ...


class ConsoleNotifier:
    name = "console"

    def notify(self, result: RunResult) -> None:
        print(f"\n  ALERT  {result.source_key}: {result.outcome.value}")
        for issue in result.issues:
            print(f"         {issue}")
        if result.output_path:
            # On a repaired run the data IS published; it is the config change
            # that waits. Saying "held" about a published file sends an analyst
            # looking in the wrong folder.
            from ..models import Outcome
            label = ("data published to" if result.outcome in
                     (Outcome.PUBLISHED, Outcome.HELD_FOR_APPROVAL)
                     else "data held at")
            print(f"         {label}: {result.output_path}")


class EmailNotifier:
    """Phase 1 wiring point for the ADE mail path.

    Intentionally unimplemented: sending from an unconfigured host would fail
    at 06:00 inside a scheduled job, where nobody is reading stdout.
    """
    name = "email"

    def __init__(self, to: list[str] | None = None) -> None:
        self.to = to or []

    def notify(self, result: RunResult) -> None:
        raise NotImplementedError(
            "Wire this to the ADE mail sender used by the existing jobs. "
            "Subject: f'{result.source_key} held -- {result.outcome.value}'.")

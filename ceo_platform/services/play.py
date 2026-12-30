"""One demo from start to end. The pages keep a Play in the session and draw it."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from data.scenarios import Option, Scenario

from .engine import Box, Report

READY, FAILED, RAN, DECIDED = range(4)


@dataclass
class Play:
    scenario: Scenario
    session: str
    stage: int = READY
    normal: Report | None = None        # the last good day
    broken: Report | None = None        # the day of the change
    final: Report | None = None         # after a person decided
    decision: str = ""
    trail: list[tuple[str, str, str]] = field(default_factory=list)     # time, who, what

    @property
    def box(self) -> Box:
        box = Box(self.scenario.key, self.session)
        box.site = self.scenario.before if self.stage == READY else self.scenario.after
        return box

    def note(self, who: str, what: str) -> None:
        self.trail.append((datetime.now().strftime("%H:%M:%S"), who, what))

    def start(self) -> "Play":
        box = self.box
        box.reset()
        box.site = self.scenario.before
        box.register(self.scenario.source, self.scenario.yaml)
        self.stage, self.broken, self.final, self.decision, self.trail = READY, None, None, "", []
        self.normal = box.run(self.scenario.source)
        self.note("Engine", f"Normal day: {len(self.normal.rows)} records published")
        return self

    def fail(self) -> None:
        self.stage = FAILED
        if self.scenario.live:
            box = self.box
            box.register(self.scenario.source, self.scenario.yaml_after)
            box.forget_good(self.scenario.source)
            self.note("Demo", "Outdated setting put into our settings file")
        else:
            self.note("Website", self.scenario.title)

    def detect(self, auto_apply: bool = True) -> Report:
        if self.stage == READY:
            self.fail()
        self.broken = self.box.run(self.scenario.source, auto_apply)
        self.stage = RAN
        self.note("Engine", {
            "published": "Data checked and published",
            "held_for_approval": "Data published. The new setting waits for approval",
            "held_for_ops": "Data held back. A person must decide",
            "fetch_failed": "No data. Nothing published, nothing changed",
        }[self.broken.outcome])
        return self.broken

    # -- a person decides ----------------------------------------------------
    @property
    def needs_person(self) -> bool:
        return self.stage == RAN and self.broken is not None and (
            self.broken.outcome != "published")

    @property
    def options(self) -> tuple[Option, ...]:
        """The engine's own proposal when it only waits for a signature."""
        if self.broken and self.broken.outcome == "held_for_approval":
            return (Option("Accept the proposed change", "The engine tested it on today's data."),)
        return self.scenario.options

    def try_out(self, option: Option) -> Report:
        if self.broken.outcome == "held_for_approval":
            return self.broken
        return self.box.try_out(self.scenario.source, option.edits, option.site)

    def approve(self, option: Option, user: str) -> Report:
        box, key = self.box, self.scenario.source
        before = box.yaml(key)
        if self.broken.outcome == "held_for_approval":
            box.approve(key, user)
        elif option.edits:
            box.approve(key, user, option.edits)
        self.note(user, f"Approved: {option.label}")
        if option.site:
            box.site = option.site
        report = box.run(key)
        report.yaml_before = before
        if report.delivered:
            self.note("Engine", f"Run again: {len(report.rows)} records published")
        elif option.edits:
            box.restore(key, before, "Engine", "the run after the approval did not pass")
            report.yaml_after = before
            self.note("Engine", "Run again: the data did not pass. Settings put back, "
                                "nothing published")
        self.final, self.decision, self.stage = report, option.label, DECIDED
        return report

    def reject(self, user: str, why: str) -> None:
        self.box.reject(self.scenario.source, user, why)
        self.final, self.decision, self.stage = None, "Rejected", DECIDED
        self.note(user, f"Rejected{': ' + why if why else ''}")

    def reopen(self) -> None:
        """Decide again, after a choice that did not pass or a rejection."""
        self.final, self.decision, self.stage = None, "", RAN
        self.note("Demo", "Decision opened again")
        if self.broken.outcome == "held_for_approval":      # a rejected proposal is closed
            self.broken = self.box.run(self.scenario.source, auto_apply=False)

    # -- summary -------------------------------------------------------------
    @property
    def status(self) -> str:
        if self.stage < RAN:
            return "Not run"
        if self.stage == RAN:
            return {"published": "Solved automatically", "held_for_approval": "Waiting for approval",
                    }.get(self.broken.outcome, "Waiting for a person")
        if self.final is None:
            return "Rejected"
        return "Solved by a person" if self.final.delivered else "Choice did not pass"

    @property
    def result(self) -> Report | None:
        return self.final or self.broken


def difference(old: list[dict[str, str]], new: list[dict[str, str]],
               key: str) -> dict[str, Any]:
    """How the new records compare with the last published ones."""
    before = {r.get(key): r for r in old}
    same = [r for r in new if r.get(key) in before]
    moves: dict[str, float] = {}
    for column in (new[0] if new else {}):
        pairs = [(_number(before[r[key]].get(column)), _number(r.get(column))) for r in same]
        pairs = [(a, b) for a, b in pairs if a and b is not None]
        if pairs:
            moves[column] = sum((b - a) / a for a, b in pairs) / len(pairs) * 100
    return {"known": len(same), "before": len(old), "now": len(new), "moves": moves}


def _number(text: Any) -> float | None:
    try:
        return float(str(text).replace(",", ""))
    except ValueError:
        return None

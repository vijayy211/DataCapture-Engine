"""Repair interface.

Phase 1 ships ONE repairer (synonyms + regex). Phase 3 adds an SLM repairer.
Adding it means appending a class to the chain -- the pipeline, the configs and
every other module stay untouched. That is the whole point of this seam.

A repairer NEVER writes data and NEVER updates a config. It returns a proposal.
Whether that proposal is trusted is decided by validation, and whether it is
kept is decided by a human. An engine that silently re-maps a column onto the
wrong source field is worse than one that stops.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from ..mapping.mapper import MappingResult
from ..models import Issue, Source
from ..parsers.base import RawRow


# A column can fail in two different ways, and both need repairing:
#   the locator resolves to nothing   -> mapping.unresolved
#   the locator resolves but is empty -> a blocking validation issue
# The second happens whenever a publisher renames a field and leaves the old
# key behind as an empty column, which is common. Looking only at `unresolved`
# would let that case skip the repair step entirely.
FIELD_LEVEL_FAILURES = {"FIELD_MISSING", "FIELD_MISSING_REQUIRED",
                        "NULL_RATIO_HIGH", "REQUIRED_NULL"}


@dataclass
class RepairContext:
    source: Source
    rows: list[RawRow]
    mapping: MappingResult
    issues: list[Issue]

    @property
    def broken_targets(self) -> list[str]:
        out = list(self.mapping.unresolved)
        for issue in self.issues:
            if issue.code in FIELD_LEVEL_FAILURES and issue.field and issue.field not in out:
                out.append(issue.field)
        return out


@dataclass
class RepairProposal:
    """A suggested config change, with the evidence that produced it."""
    by: str
    locators: dict[str, str] = field(default_factory=dict)
    confidence: dict[str, float] = field(default_factory=dict)
    evidence: dict[str, Any] = field(default_factory=dict)
    unrepaired: list[str] = field(default_factory=list)
    notes: str = ""
    # Structural changes, {"parse.root": "result.items"}. Locators cover a
    # renamed column; these cover everything around the columns.
    edits: dict[str, Any] = field(default_factory=dict)
    needs_review: str = ""     # why this must not be applied or published unseen
    model: str = ""            # which LLM proposed this; blank = deterministic

    @property
    def empty(self) -> bool:
        return not (self.locators or self.edits)

    def as_dict(self) -> dict[str, Any]:
        return {"by": self.by, "locators": dict(self.locators),
                "confidence": dict(self.confidence), "evidence": dict(self.evidence),
                "unrepaired": list(self.unrepaired), "notes": self.notes,
                "edits": dict(self.edits), "model": self.model,
                "needs_review": self.needs_review}


@runtime_checkable
class Repairer(Protocol):
    name: str
    enabled: bool

    def propose(self, ctx: RepairContext) -> RepairProposal | None:
        ...

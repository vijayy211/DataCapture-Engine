"""The repair chain: cheapest and most certain first.

Order is the cost policy. Synonym+regex is free and deterministic, so it runs
first and usually ends the matter. The SLM is a fallback for what deterministic
matching genuinely cannot place -- not the default path.
"""
from __future__ import annotations

from .base import RepairContext, RepairProposal, Repairer
from .slm_repair import SlmRepairer
from .synonym_repair import SynonymRepairer


def default_chain() -> list[Repairer]:
    return [SynonymRepairer(), SlmRepairer()]


def run_chain(ctx: RepairContext,
              repairers: list[Repairer] | None = None) -> RepairProposal | None:
    """First repairer that places at least one column wins.

    A repairer that places nothing but explains why still returns a proposal;
    it is carried forward only if no later repairer does better, so the alert
    an analyst sees always contains the best available explanation.
    """
    best: RepairProposal | None = None
    for repairer in (repairers or default_chain()):
        if not getattr(repairer, "enabled", True):
            continue
        proposal = repairer.propose(ctx)
        if proposal is None:
            continue
        if proposal.locators:
            return proposal
        best = best or proposal
    return best

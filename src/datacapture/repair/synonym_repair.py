"""Automatic re-mapping by synonym and regex -- Step 1 of the design.

Answers one question per broken field: of the locators this payload ACTUALLY
offers, which one is this column now called? Candidates are scored by how they
matched, then verified by applying them to every row. No model, no API call,
no per-row cost.
"""
from __future__ import annotations

import re

from ..mapping.coercion import coerce, is_null
from ..mapping.mapper import PROBE_ROWS
from ..models import FieldSpec
from ..parsers.base import normalise_key
from .base import RepairContext, RepairProposal

MIN_COVERAGE = 0.80
MIN_TOKEN_OVERLAP = 0.60


def _tokens(text: str) -> set[str]:
    return {t for t in normalise_key(text).split() if len(t) > 1}


def _overlap(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _score(spec: FieldSpec, candidate: str) -> tuple[float, str]:
    """How strongly does this candidate locator look like our column?"""
    norm = normalise_key(candidate)

    for synonym in spec.synonyms:
        if norm == normalise_key(synonym):
            return 1.0, f"declared synonym '{synonym}'"
    if norm == normalise_key(spec.source):
        return 0.99, "matches the configured source name"
    if spec.pattern:
        try:
            if re.search(spec.pattern, candidate, re.I):
                return 0.90, f"matches pattern /{spec.pattern}/"
        except re.error:
            pass
    if norm == normalise_key(spec.target):
        return 0.85, "matches our own column name"

    best = max(_overlap(candidate, spec.target), _overlap(candidate, spec.source))
    if best >= MIN_TOKEN_OVERLAP:
        return 0.50 + 0.30 * best, f"shares {best:.0%} of its words with the column name"
    return 0.0, ""


def _coverage(rows, locator: str, spec: FieldSpec) -> tuple[float, list[str]]:
    hits, sample = 0, []
    for row in rows:
        value = coerce(row.get(locator), spec.type, spec.date_formats)
        if value is not None and not is_null(value):
            hits += 1
            if len(sample) < 3:
                sample.append(str(value))
    return (hits / len(rows) if rows else 0.0), sample


class SynonymRepairer:
    name = "synonym+regex"
    enabled = True

    def propose(self, ctx: RepairContext) -> RepairProposal | None:
        if not ctx.broken_targets or not ctx.rows:
            return None

        proposal = RepairProposal(by=self.name,
                                  notes="deterministic; no model and no per-row cost")
        probe = ctx.rows[:PROBE_ROWS]

        # Locators already serving a healthy column are off limits: re-mapping
        # one column onto another column's data is the worst possible outcome.
        # A broken column's own (empty) locator is not "taken" -- it is the
        # thing being replaced.
        broken = set(ctx.broken_targets)
        taken = {loc for tgt, loc in ctx.mapping.resolved.items() if tgt not in broken}

        offered: list[str] = []
        for row in probe:
            for locator in row.available_locators():
                if locator not in offered:
                    offered.append(locator)

        for target in ctx.broken_targets:
            spec = ctx.source.field_by_target(target)
            if spec is None:
                continue

            ranked = []
            for candidate in offered:
                if candidate in taken:
                    continue
                score, reason = _score(spec, candidate)
                if score > 0:
                    ranked.append((score, candidate, reason))
            ranked.sort(key=lambda r: -r[0])

            chosen = None
            ambiguous: list[str] = []
            for score, candidate, reason in ranked:
                coverage, sample = _coverage(probe, candidate, spec)
                if coverage < MIN_COVERAGE:
                    continue
                if chosen is None:
                    chosen = (candidate, score, reason, coverage, sample)
                    continue
                # A score two candidates SHARE is not evidence. A loose pattern
                # is the usual cause: /th/ also matches "td:nth-child(2)",
                # because "nth-child" contains "th". Picking by list order would
                # be a coin flip, and coverage cannot catch it -- the wrong
                # column holds values of the right TYPE, so it verifies fine and
                # publishes silently. Refuse, and say which ones collided.
                if score == chosen[1] and sample != chosen[4]:
                    ambiguous = [chosen[0], candidate]
                    break

            if ambiguous:
                proposal.unrepaired.append(target)
                proposal.evidence[target] = {
                    "why": "two candidates scored the same and carry different "
                           "data, so the rule cannot tell them apart",
                    "tied": ambiguous,
                    "reason": chosen[2] if chosen else "",
                    "hint": "tighten the field's pattern (anchor it with ^) "
                            "or name the right locator in synonyms",
                }
                continue

            if chosen is None:
                proposal.unrepaired.append(target)
                if ranked:
                    proposal.evidence[target] = {
                        "rejected": ranked[0][1],
                        "why": "no candidate produced a usable value on enough rows",
                        "considered": [c for _, c, _ in ranked[:5]],
                    }
                else:
                    proposal.evidence[target] = {
                        "why": "payload offered no locator resembling this column",
                        "offered": offered[:12],
                    }
                continue

            candidate, score, reason, coverage, sample = chosen
            taken.add(candidate)
            proposal.locators[target] = candidate
            proposal.confidence[target] = round(min(score, coverage), 3)
            proposal.evidence[target] = {"reason": reason,
                                         "coverage": round(coverage, 3),
                                         "sample": sample}

        return proposal if (proposal.locators or proposal.unrepaired) else None

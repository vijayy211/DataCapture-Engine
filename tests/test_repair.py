"""Step 1 repair, and the guards that stop it doing harm."""
import dataclasses
import json

from datacapture.mapping.mapper import map_rows
from datacapture.models import ParseSpec, SourceKind
from datacapture.parsers import registry
from datacapture.repair.base import RepairContext
from datacapture.repair.chain import default_chain, run_chain
from datacapture.repair.slm_repair import SlmRepairer, build_prompt
from datacapture.repair.synonym_repair import SynonymRepairer
from datacapture.validation.validator import validate


def context(source, payload):
    rows = registry.parse(SourceKind.JSON_API, json.dumps(payload).encode(),
                          ParseSpec(root="data"))
    mapping = map_rows(source, rows)
    return RepairContext(source, rows, mapping, validate(source, mapping))


def test_regex_pattern_places_an_undeclared_rename(ter_source):
    """R_TER -> R_GrandTotalTER is in no synonym list, but matches ^r_.*ter$."""
    payload = {"data": [
        {"SchemeCode": "A1", "Scheme_Name": "a", "R_GrandTotalTER": "1.25",
         "TER_Date": "2026-12-01"},
        {"SchemeCode": "A2", "Scheme_Name": "b", "R_GrandTotalTER": "2.50",
         "TER_Date": "2026-12-01"}]}
    proposal = SynonymRepairer().propose(context(ter_source, payload))
    assert proposal.locators["TER"] == "R_GrandTotalTER"
    assert proposal.confidence["TER"] >= 0.8
    assert "pattern" in proposal.evidence["TER"]["reason"]


def test_repair_will_not_steal_a_healthy_column(ter_source):
    """The classic failure: 'fix' TER by pointing it at the Name column.
    A locator already serving another field must never be proposed."""
    payload = {"data": [
        {"SchemeCode": "A1", "Scheme_Name": "1.25", "TER_Date": "2026-12-01"},
        {"SchemeCode": "A2", "Scheme_Name": "2.50", "TER_Date": "2026-12-01"}]}
    proposal = SynonymRepairer().propose(context(ter_source, payload))
    assert proposal.locators.get("TER") != "Scheme_Name"
    assert "TER" in proposal.unrepaired


def test_unrepairable_field_returns_evidence_not_a_guess(ter_source):
    payload = {"data": [
        {"SchemeCode": "A1", "Scheme_Name": "a", "TER_Date": "2026-12-01"},
        {"SchemeCode": "A2", "Scheme_Name": "b", "TER_Date": "2026-12-01"}]}
    proposal = SynonymRepairer().propose(context(ter_source, payload))
    assert "TER" in proposal.unrepaired
    assert proposal.evidence["TER"]["why"]


def test_candidate_must_actually_yield_values(ter_source):
    """A plausible NAME is not enough -- the locator has to produce data on
    most rows, or it is not a repair."""
    payload = {"data": [
        {"SchemeCode": "A1", "Scheme_Name": "a", "R_TotalTER": None,
         "TER_Date": "2026-12-01"},
        {"SchemeCode": "A2", "Scheme_Name": "b", "R_TotalTER": "",
         "TER_Date": "2026-12-01"}]}
    proposal = SynonymRepairer().propose(context(ter_source, payload))
    assert "TER" in proposal.unrepaired


def test_nothing_broken_means_no_proposal(ter_source, payload_ok):
    assert SynonymRepairer().propose(context(ter_source, payload_ok)) is None


# ---- the SLM seam --------------------------------------------------------

def test_slm_is_registered_but_off_without_a_key():
    chain = default_chain()
    assert [r.name for r in chain] == ["synonym+regex", "slm"]
    assert dict((r.name, r.enabled) for r in chain)["slm"] is False


def test_disabled_slm_is_skipped_by_the_chain(ter_source):
    payload = {"data": [{"SchemeCode": "A1", "Scheme_Name": "a",
                         "TER_Date": "2026-12-01"}]}
    proposal = run_chain(context(ter_source, payload))
    assert proposal.by == "synonym+regex"


def test_slm_prompt_asks_for_a_locator_not_for_data(ter_source):
    """The cost model depends on this: one call per breakage, not per row."""
    payload = {"data": [{"SchemeCode": "A1", "Scheme_Name": "a",
                         "TER_Date": "2026-12-01"}]}
    prompt = build_prompt(context(ter_source, payload))
    assert "Do NOT return the data itself" in prompt
    assert "TER" in prompt and "available" in prompt


def test_an_slm_that_cannot_answer_fails_safe(ter_source):
    payload = {"data": [{"SchemeCode": "A1", "Scheme_Name": "a",
                         "TER_Date": "2026-12-01"}]}
    repairer = SlmRepairer()
    repairer.enabled = True          # but .env holds no key
    proposal = repairer.propose(context(ter_source, payload))
    assert proposal.locators == {}
    assert "ANTHROPIC_API_KEY" in proposal.notes


class Answers:
    model = "stub"

    def __init__(self, **locators):
        self.columns = [{"column": c, "locator": l, "confidence": 0.99, "reason": ""}
                        for c, l in locators.items()]

    def ask_json(self, *args):
        return {"columns": self.columns}


def test_the_slm_cannot_invent_steal_or_pick_an_empty_locator(ter_source):
    """A confident wrong answer must fail the same guards as a bad synonym."""
    payload = {"data": [{"SchemeCode": "A1", "Scheme_Name": "1.25", "empty": None,
                         "good": "2.5", "TER_Date": "2026-12-01"}]}
    ctx = context(ter_source, payload)
    for wrong in ("made_up", "Scheme_Name", "empty"):
        repairer = SlmRepairer(client=Answers(TER=wrong))
        repairer.enabled = True
        assert repairer.propose(ctx).locators == {}, wrong
    repairer = SlmRepairer(client=Answers(TER="good"))
    repairer.enabled = True
    assert repairer.propose(ctx).locators == {"TER": "good"}



def test_a_pattern_matching_two_different_columns_refuses(ter_source):
    """A loose pattern that matches two candidates carrying DIFFERENT data is
    not evidence. Coverage cannot catch this -- the wrong column holds values
    of the right type -- so the repairer must refuse rather than coin-flip.

    Real case: the RBI config carried pattern /th/, which also matches
    "td:nth-child(2)", because "nth-child" contains "th"."""
    loose = dataclasses.replace(ter_source.fields[2],
                                source="R_Gone", synonyms=(), pattern="ter")
    source = dataclasses.replace(
        ter_source, fields=ter_source.fields[:2] + (loose,) + ter_source.fields[3:])
    payload = {"data": [
        {"SchemeCode": "A1", "Scheme_Name": "a", "R_BaseTER": "1.25",
         "R_OtherTER": "9.99", "TER_Date": "2026-12-01"},
        {"SchemeCode": "A2", "Scheme_Name": "b", "R_BaseTER": "2.50",
         "R_OtherTER": "8.88", "TER_Date": "2026-12-01"}]}
    proposal = SynonymRepairer().propose(context(source, payload))
    assert "TER" not in proposal.locators, "must not guess between tied candidates"
    assert "TER" in proposal.unrepaired
    assert set(proposal.evidence["TER"]["tied"]) == {"R_BaseTER", "R_OtherTER"}


def test_an_anchored_pattern_resolves_cleanly(ter_source):
    """The same payload with a pattern that matches only one candidate."""
    tight = dataclasses.replace(ter_source.fields[2],
                                source="R_Gone", synonyms=(), pattern="^r_base")
    source = dataclasses.replace(
        ter_source, fields=ter_source.fields[:2] + (tight,) + ter_source.fields[3:])
    payload = {"data": [
        {"SchemeCode": "A1", "Scheme_Name": "a", "R_BaseTER": "1.25",
         "R_OtherTER": "9.99", "TER_Date": "2026-12-01"},
        {"SchemeCode": "A2", "Scheme_Name": "b", "R_BaseTER": "2.50",
         "R_OtherTER": "8.88", "TER_Date": "2026-12-01"}]}
    proposal = SynonymRepairer().propose(context(source, payload))
    assert proposal.locators["TER"] == "R_BaseTER"

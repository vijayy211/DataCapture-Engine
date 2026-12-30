"""The run, end to end, against a fake fetcher -- no network."""
import json

import pytest

from datacapture import settings
from datacapture.models import Outcome
from datacapture.pipeline import run_source
from datacapture.store import fixlog


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    """Keep every test's output, quarantine and fix log out of the real dirs."""
    for name in ("OUTPUT_DIR", "QUARANTINE_DIR", "RAW_DIR", "LOG_DIR"):
        monkeypatch.setattr(settings, name, tmp_path / name.lower())
    monkeypatch.setattr(settings, "FIXLOG_PATH", tmp_path / "fix_log.jsonl")
    return tmp_path


def body(payload):
    return json.dumps(payload).encode()


def test_clean_run_publishes(ter_source, payload_ok, fake_fetcher, notifier, isolate):
    result = run_source(ter_source, fetcher=fake_fetcher(body(payload_ok)),
                        notifier=notifier)
    assert result.outcome is Outcome.PUBLISHED
    assert len(result.rows) == 2
    assert result.output_path.endswith("demo.csv")
    assert notifier.alerts == []


def test_declared_synonym_publishes_without_a_repair(ter_source, payload_renamed,
                                                     fake_fetcher, notifier):
    """A rename the config already anticipated is not an incident."""
    result = run_source(ter_source, fetcher=fake_fetcher(body(payload_renamed)),
                        notifier=notifier)
    assert result.outcome is Outcome.PUBLISHED
    assert result.repaired_by == ""


def test_undeclared_rename_is_repaired_and_queued_for_approval(
        ter_source, fake_fetcher, notifier):
    payload = {"data": [
        {"SchemeCode": "A1", "Scheme_Name": "a", "R_GrandTotalTER": "1.25",
         "TER_Date": "2026-12-01"},
        {"SchemeCode": "A2", "Scheme_Name": "b", "R_GrandTotalTER": "2.50",
         "TER_Date": "2026-12-01"}]}
    result = run_source(ter_source, fetcher=fake_fetcher(body(payload)),
                        notifier=notifier)

    assert result.outcome is Outcome.HELD_FOR_APPROVAL
    assert result.repaired_by == "synonym+regex"
    assert float(result.rows[0]["TER"]) == 1.25
    # The data published; it is the CONFIG CHANGE that waits for a human.
    assert any(i.code == "CONFIG_CHANGE_PENDING" for i in result.issues)
    assert notifier.alerts, "a repaired run must alert somebody"
    pending = fixlog.pending_approvals()
    assert pending and pending[0]["source"] == "demo"


def test_hold_repaired_keeps_data_back(ter_source, fake_fetcher, notifier):
    payload = {"data": [
        {"SchemeCode": "A1", "Scheme_Name": "a", "R_GrandTotalTER": "1.25",
         "TER_Date": "2026-12-01"}]}
    result = run_source(ter_source, fetcher=fake_fetcher(body(payload)),
                        notifier=notifier, publish_repaired=False)
    assert result.outcome is not Outcome.PUBLISHED


def test_unrepairable_breakage_is_held_and_quarantined(ter_source, fake_fetcher,
                                                       notifier, isolate):
    payload = {"data": [{"SchemeCode": "A1", "Scheme_Name": "a",
                         "TER_Date": "2026-12-01"}]}
    result = run_source(ter_source, fetcher=fake_fetcher(body(payload)),
                        notifier=notifier)

    assert result.outcome is Outcome.HELD_FOR_OPS
    assert "quarantine" in result.output_path
    assert not (isolate / "output_dir" / "demo.csv").exists(), \
        "held data must never reach the published output"
    assert notifier.alerts


def test_http_error_is_reported_as_a_fetch_failure_not_a_selector_problem(
        ter_source, fake_fetcher, notifier):
    result = run_source(ter_source, fetcher=fake_fetcher(b"Access Denied", status=403),
                        notifier=notifier)
    assert result.outcome is Outcome.FETCH_FAILED
    assert "403" in str(result.issues[0])


def test_pagination_walks_until_page_count(ter_source, notifier, monkeypatch):
    from dataclasses import replace
    source = replace(ter_source, fetch=replace(
        ter_source.fetch, pagination={"enabled": True, "param": "page",
                                      "size_param": "pageSize", "default_size": 2,
                                      "page_count_path": "meta.pageCount"}))

    class Pager:
        name = "pager"
        def __init__(self): self.pages = []
        def available(self): return True, ""
        def fetch(self, src, url, params=None):
            from datacapture.models import FetchResult
            page = int((params or {}).get("page", 1))
            self.pages.append(page)
            payload = {"meta": {"pageCount": 3},
                       "data": [{"SchemeCode": f"P{page}", "Scheme_Name": "n",
                                 "R_TER": "1.0", "TER_Date": "2026-12-01"}]}
            return FetchResult(src.key, url, 200, body(payload), "pager", 0.0)

    pager = Pager()
    result = run_source(source, fetcher=pager, notifier=notifier, write_output=False)
    assert pager.pages == [1, 2, 3]
    assert len(result.rows) == 3


def test_source_declares_its_own_fetcher(ter_source, monkeypatch, notifier):
    """A blocked feed must not depend on someone remembering a CLI flag."""
    from dataclasses import replace
    import datacapture.pipeline as pipeline

    chosen = {}

    def fake_get(name=None):
        chosen["name"] = name
        return FakeByName()

    class FakeByName:
        name = "stub"
        def available(self): return True, ""
        def fetch(self, src, url, params=None):
            from datacapture.models import FetchResult
            return FetchResult(src.key, url, 200, body({"data": []}), "stub", 0.0)

    monkeypatch.setattr(pipeline, "get_fetcher", fake_get)
    source = replace(ter_source, fetch=replace(ter_source.fetch, fetcher="zyte"))
    run_source(source, notifier=notifier, write_output=False)
    assert chosen["name"] == "zyte"


def test_explicit_fetcher_overrides_the_config(ter_source, fake_fetcher, notifier):
    from dataclasses import replace
    source = replace(ter_source, fetch=replace(ter_source.fetch, fetcher="zyte"))
    forced = fake_fetcher(body({"data": []}))
    result = run_source(source, fetcher=forced, notifier=notifier, write_output=False)
    assert result.fetch.fetcher == "fake"

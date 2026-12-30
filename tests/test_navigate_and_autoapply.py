"""Interactive navigation, and applying a repair with no human in the loop."""
import dataclasses

import pytest

from datacapture import settings
from datacapture.fetchers.zyte import ZyteFetcher
from datacapture.models import FetchSpec, NavStep
from datacapture.store import config_writer


def _with_nav(source, steps, **fetch_kw):
    return dataclasses.replace(
        source, fetch=dataclasses.replace(source.fetch, navigate=tuple(steps), **fetch_kw))


def test_navigation_forces_a_real_browser(ter_source):
    """Clicking needs a browser, whatever `render` says."""
    src = _with_nav(ter_source, [NavStep(action="click", selector="#go")], render=False)
    payload = ZyteFetcher(api_key="x")._payload(src, src.fetch.url, {})
    assert payload["browserHtml"] is True
    assert "httpResponseBody" not in payload


def test_each_step_maps_to_a_zyte_action(ter_source):
    src = _with_nav(ter_source, [
        NavStep(action="wait_for", selector="table", timeout=12),
        NavStep(action="click", selector="//tr[contains(.,'X')]", selector_type="xpath"),
        NavStep(action="select", selector="#amc", value="Sundaram"),
        NavStep(action="type", selector="#q", value="hello"),
    ])
    actions = ZyteFetcher(api_key="x")._payload(src, src.fetch.url, {})["actions"]
    assert [a["action"] for a in actions] == [
        "waitForSelector", "click", "select", "type"]
    assert actions[0]["timeout"] == 12
    assert actions[1]["selector"] == {"type": "xpath",
                                      "value": "//tr[contains(.,'X')]"}
    assert actions[2]["values"] == ["Sundaram"]
    assert actions[3]["text"] == "hello"


def test_an_optional_step_does_not_abort_the_run(ter_source):
    src = _with_nav(ter_source, [NavStep(action="click", selector="#x", optional=True)])
    action = ZyteFetcher(api_key="x")._payload(src, src.fetch.url, {})["actions"][0]
    assert action["onError"] == "continue"


def test_an_unknown_action_is_refused_loudly(ter_source):
    src = _with_nav(ter_source, [NavStep(action="teleport", selector="#x")])
    with pytest.raises(Exception, match="unknown navigate action"):
        ZyteFetcher(api_key="x")._payload(src, src.fetch.url, {})


# --- auto-apply -----------------------------------------------------------

CONFIG = '''key: demo
fields:
  - { target: "TER", source: "R_TER", type: decimal, synonyms: ["R_TotalTER"] }
  - { target: "Name", source: "Scheme_Name" }
'''


def test_applying_a_locator_keeps_the_old_name_as_a_synonym(tmp_path):
    """A publisher who reverts must be absorbed without a second repair."""
    (tmp_path / "demo.yaml").write_text(CONFIG, encoding="utf-8")
    config_writer.apply_locators("demo", {"TER": "R_GrandTotalTER"}, tmp_path)
    out = (tmp_path / "demo.yaml").read_text(encoding="utf-8")
    assert 'source: "R_GrandTotalTER"' in out
    assert '"R_TER"' in out, "the old locator must survive as a synonym"
    assert '"R_TotalTER"' in out, "existing synonyms must not be lost"
    assert 'source: "Scheme_Name"' in out, "other fields must be untouched"


def test_a_field_with_no_synonyms_gains_one(tmp_path):
    (tmp_path / "demo.yaml").write_text(CONFIG, encoding="utf-8")
    config_writer.apply_locators("demo", {"Name": "SchemeName"}, tmp_path)
    out = (tmp_path / "demo.yaml").read_text(encoding="utf-8")
    assert 'source: "SchemeName", synonyms: ["Scheme_Name"]' in out


def test_comments_survive_an_automated_edit(tmp_path):
    """The comments carry the hard-won knowledge. A YAML round-trip would
    delete every one of them, which would cost more than the automation saves."""
    text = '# WHY: AMFI renamed this twice in 2026\n' + CONFIG
    (tmp_path / "demo.yaml").write_text(text, encoding="utf-8")
    config_writer.apply_locators("demo", {"TER": "R_New"}, tmp_path)
    assert "# WHY: AMFI renamed this twice in 2026" in \
        (tmp_path / "demo.yaml").read_text(encoding="utf-8")


def test_an_unknown_target_is_refused(tmp_path):
    (tmp_path / "demo.yaml").write_text(CONFIG, encoding="utf-8")
    with pytest.raises(config_writer.ConfigWriteError, match="no field with target"):
        config_writer.apply_locators("demo", {"Ghost": "x"}, tmp_path)


def test_auto_apply_is_off_unless_explicitly_switched_on(monkeypatch):
    monkeypatch.delenv("DC_AUTO_APPLY", raising=False)
    assert settings.auto_apply() is False
    monkeypatch.setenv("DC_AUTO_APPLY", "true")
    assert settings.auto_apply() is True


def test_auto_apply_confidence_floor_defaults_high(monkeypatch):
    monkeypatch.delenv("DC_AUTO_APPLY_MIN_CONFIDENCE", raising=False)
    assert settings.auto_apply_min_confidence() == 0.95


def test_action_timeouts_are_clamped_to_zytes_limit(ter_source):
    """Zyte rejects any action timeout over 15s with HTTP 400 and no partial
    result, so an over-long wait does not wait longer -- it loses the run."""
    src = _with_nav(ter_source, [
        NavStep(action="wait_for", selector="table", timeout=30),
        NavStep(action="wait", value="45"),
    ])
    actions = ZyteFetcher(api_key="x")._payload(src, src.fetch.url, {})["actions"]
    assert actions[0]["timeout"] == 15.0
    assert actions[1]["timeout"] == 15.0


def test_navigation_that_yields_no_rows_says_so(ter_source, monkeypatch):
    """A navigate step matching nothing returns HTTP 200 and an unchanged page.
    Without this the run looks like a bad regex, which is where the hours go."""
    from datacapture import pipeline
    from tests.conftest import FakeFetcher

    src = _with_nav(ter_source, [NavStep(action="click", selector="#nope")])
    result = pipeline.run_source(src, fetcher=FakeFetcher(b'{"data": []}'),
                                 write_output=False)
    codes = [i.code for i in result.issues]
    assert "NAVIGATION_PRODUCED_NOTHING" in codes

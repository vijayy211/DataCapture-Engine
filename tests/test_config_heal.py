"""Healing the YAML at run time: what gets through, and what must not.

The model is a stub that returns canned answers. What is under test is
everything around it -- the guards, the live re-test, the write and the reload.
"""
import json
from types import SimpleNamespace

import pytest

from datacapture import cli, settings
from datacapture.config.loader import ConfigError, load_source
from datacapture.fetchers.base import FetchError
from datacapture.llm.client import ClaudeClient, LlmError
from datacapture.models import FetchResult, Outcome
from datacapture.pipeline import run_source
from datacapture.repair.config_heal import ConfigHealer
from datacapture.repair.slm_repair import SlmRepairer
from datacapture.store import config_writer, fixlog

YAML = '''# WHY: hard-won knowledge that must survive
key: demo
name: "Demo"
kind: json_api
fetch:
  url: "https://example.test/api/v1?m={mm_yyyy}"
  params: { size: "10" }
parse:
  root: "data"     # moved once already
fields:
  - { target: "Code", source: "SchemeCode", required: true }
  - { target: "Regular", source: "R_TER", type: decimal, required: true }
  - { target: "Direct", source: "D_TER", type: decimal, required: true }
  - { target: "AsOn", source: "Date", type: date }
validation:
  min_rows: 1
  unique_key: ["Code", "AsOn"]
'''


def records(regular="R_TER", direct="D_TER", n=8):
    return [{"SchemeCode": f"S{i}", regular: f"{i}.5", direct: f"{i}.1",
             "Date": "2026-12-01"} for i in range(n)]


OLD = {"data": records()}
MOVED = {"result": {"items": records()}}


class Site:
    """url substring -> payload; anything else is a 404."""
    name = "site"

    def __init__(self, **pages):
        self.pages, self.urls = pages, []

    def fetch(self, source, url, params=None):
        self.urls.append(url)
        body = next((p for k, p in self.pages.items() if k in url), None)
        status = 404 if body is None else 200
        content = body if isinstance(body, bytes) else json.dumps(body or {}).encode()
        return FetchResult(source.key, url, status, content, self.name, 0.0)


class Model:
    """Returns the next canned answer and keeps the prompts it was sent."""
    model = "stub-model"

    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    def ask_json(self, source_key, system, prompt, schema):
        self.prompts.append(prompt)
        return self.answers.pop(0)


def edits(*pairs, confidence=0.99):
    return {"diagnosis": "moved", "edits": [
        {"path": p, "value": v, "confidence": confidence, "reason": "r"} for p, v in pairs]}


@pytest.fixture
def config(tmp_path, monkeypatch):
    folder = tmp_path / "sources"
    folder.mkdir()
    path = folder / "demo.yaml"
    path.write_bytes(YAML.encode())
    monkeypatch.setattr(settings, "SOURCE_DIR", folder)
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("DC_AUTO_APPLY", "true")
    return path


def go(path, site, model, notifier, **kw):
    healer = ConfigHealer(client=model, look=lambda s, u: b"<a href='/api/v2'>API</a>")
    return run_source(load_source(path), fetcher=site, notifier=notifier,
                      repairers=[SlmRepairer(client=model)], healer=healer, **kw)


def codes(result):
    return {i.code for i in result.issues}


# --- the loop closes ------------------------------------------------------

def test_a_moved_record_list_heals_and_the_next_run_needs_no_model(config, notifier):
    site, model = Site(v1=MOVED), Model(edits(("parse.root", "result.items")))
    result = go(config, site, model, notifier)
    assert result.outcome is Outcome.PUBLISHED and len(result.rows) == 8
    assert "CONFIG_AUTO_UPDATED" in codes(result)
    assert load_source(config).parse.root == "result.items"

    again = go(config, site, Model(), notifier)        # a call would raise
    assert again.outcome is Outcome.PUBLISHED and not again.repaired_by


def test_only_the_value_changes_and_the_old_file_is_kept(config, notifier):
    go(config, Site(v1=MOVED), Model(edits(("parse.root", "result.items"))), notifier)
    assert config.read_bytes().decode() == YAML.replace('"data"', '"result.items"')
    backup, = settings.CONFIG_HISTORY_DIR.glob("demo__*.yaml")
    assert backup.read_bytes().decode() == YAML


def test_a_moved_url_heals_from_the_links_around_it(config, notifier):
    model = Model(edits(("fetch.url", "https://example.test/api/v2?m={mm_yyyy}")))
    result = go(config, Site(v2=OLD), model, notifier)
    assert result.outcome is Outcome.PUBLISHED
    assert "https://example.test/api/v2" in model.prompts[0]


def test_a_failed_proposal_is_explained_to_the_next_attempt(config, notifier):
    model = Model(edits(("parse.root", "wrong")), edits(("parse.root", "result.items")))
    assert go(config, Site(v1=MOVED), model, notifier).outcome is Outcome.PUBLISHED
    assert "'wrong' not found" in model.prompts[1]


def test_an_unrecognisable_rename_is_placed_by_the_model(config, notifier):
    site = Site(v1={"data": records(regular="expense_pct")})
    model = Model({"columns": [{"column": "Regular", "locator": "expense_pct",
                                "confidence": 0.97, "reason": "r"}]})
    result = go(config, site, model, notifier)
    assert result.outcome is Outcome.PUBLISHED and result.repaired_by == "slm"
    field = load_source(config).field_by_target("Regular")
    assert field.source == "expense_pct" and "R_TER" in field.synonyms


def test_a_new_yaml_needs_only_a_link_and_described_columns(config, notifier):
    """The onboarding case: no parse block, no source names."""
    config.write_text('''key: demo
kind: json_api
fetch:
  url: "https://example.test/api/v1"
fields:
  - { target: "Scheme", required: true, description: "scheme code" }
  - target: "Regular"
    type: decimal
    description: "regular plan total expense ratio"
''', encoding="utf-8")
    # With no root the whole response is one record, so the column step is
    # asked first and rightly places nothing.
    model = Model({"columns": []},
                  edits(("parse.root", "result.items"),
                        ("fields[Scheme].source", "SchemeCode"),
                        ("fields[Regular].source", "R_TER")))
    result = go(config, Site(v1=MOVED), model, notifier)
    assert result.outcome is Outcome.PUBLISHED, result.issues
    healed = load_source(config)
    assert healed.parse.root == "result.items"
    assert [f.source for f in healed.fields] == ["SchemeCode", "R_TER"]


# --- and refuses to close when it should not ------------------------------

@pytest.mark.parametrize("path, value, why", [
    ("fetch.url", "https://evil.test/api?m={mm_yyyy}", "not one this source uses"),
    ("fetch.url", "http://example.test/api/v1?m={mm_yyyy}", "https"),
    ("fetch.url", "https://example.test/api/v1?m=12-2026", "stale"),
    ("validation.min_rows", "0", "may not be edited"),
    ("fetch.fetcher", "zyte", "may not be edited"),
    ("fields[Code].required", "false", "may not be edited"),
    ("fetch.params.extra", "1", "existing"),
    ("parse.row_pattern", "(?P<a>(x+)+)$", "nested repetition"),
    ("parse.header_row", "two", "whole number"),
])
def test_a_forbidden_edit_never_reaches_the_site_or_the_file(
        config, notifier, monkeypatch, path, value, why):
    monkeypatch.setenv("LLM_MAX_ATTEMPTS", "1")
    site = Site(v1=MOVED)
    result = go(config, site, Model(edits((path, value))), notifier)
    assert result.outcome is Outcome.FETCH_FAILED
    assert why in str(result.issues[-1])
    assert len(site.urls) == 1
    assert config.read_bytes().decode() == YAML


def test_an_outage_or_block_never_asks_the_model(config, notifier):
    class Down(Site):
        def fetch(self, *a, **k):
            raise FetchError("timed out")
    assert go(config, Down(), Model(), notifier).outcome is Outcome.FETCH_FAILED


def test_swapped_columns_validate_but_are_not_published(config, notifier):
    """Regular and Direct TER have the same type and range. Only last month's
    published file can tell them apart."""
    go(config, Site(v1=OLD), Model(), notifier)
    site = Site(v1={"data": records(regular="alpha", direct="beta")})
    model = Model({"columns": [
        {"column": "Regular", "locator": "beta", "confidence": 0.99, "reason": "r"},
        {"column": "Direct", "locator": "alpha", "confidence": 0.99, "reason": "r"}]})
    result = go(config, site, model, notifier)
    assert result.outcome is Outcome.HELD_FOR_OPS
    assert "REPAIR_NEEDS_REVIEW" in codes(result)
    assert "quarantine" in result.output_path
    assert config.read_bytes().decode() == YAML


def test_a_partial_read_is_not_published(config, notifier):
    go(config, Site(v1=OLD), Model(), notifier)
    site = Site(v1={"top": records(n=2)})
    result = go(config, site, Model(edits(("parse.root", "top"))), notifier)
    assert result.outcome is Outcome.HELD_FOR_OPS
    assert "against 8 last time" in str(result.issues)


def test_clicking_a_different_scheme_needs_a_human(config, notifier):
    config.write_text(YAML.replace("  params:", '''  navigate:
    - { action: click, selector: "//span[.='Tata Large Cap - IDCW Payout']" }
  params:'''), encoding="utf-8")
    model = Model(edits(("parse.root", "result.items"),
                        ("fetch.navigate[0].selector", "//b[.='Tata Large Cap - Growth']")))
    result = go(config, Site(v1=MOVED), model, notifier)
    assert result.outcome is Outcome.HELD_FOR_OPS
    assert "no longer names 'Tata Large Cap - IDCW Payout'" in str(result.issues[0])


@pytest.mark.parametrize("sure", [0.6, 0.94])
def test_below_95_nothing_is_published_and_approve_writes_it(config, notifier, capsys, sure):
    model = Model(edits(("parse.root", "result.items"), confidence=sure))
    result = go(config, Site(v1=MOVED), model, notifier)
    assert result.outcome is Outcome.HELD_FOR_OPS and not result.published
    assert "95% is needed" in str(result.issues)
    assert config.read_bytes().decode() == YAML
    assert cli.main(["approve", "demo"]) == 0
    assert load_source(config).parse.root == "result.items"
    assert fixlog.pending_approvals() == []


def test_a_dry_run_does_not_touch_the_yaml(config, notifier):
    go(config, Site(v1=MOVED), Model(edits(("parse.root", "result.items"))),
       notifier, write_output=False)
    assert config.read_bytes().decode() == YAML


def test_a_source_can_opt_out(config, notifier):
    config.write_text(YAML + "heal: { enabled: false }\n", encoding="utf-8")
    assert go(config, Site(v1=MOVED), Model(), notifier).outcome is Outcome.FETCH_FAILED


# --- evidence from the shapes that fail before there is a payload ----------

def test_a_lost_download_link_shows_the_model_the_links_that_exist(config):
    import responses
    from datacapture.fetchers.base import StaleConfigError
    from datacapture.fetchers.download_fetcher import DownloadFetcher
    from datacapture.repair import evidence
    config.write_text(YAML.replace("  params:", '''  download:
    link_selector: "div.old a"
  params:'''), encoding="utf-8")
    source = load_source(config)
    with responses.RequestsMock() as web:
        web.get("https://example.test/i",
                body="<div class='new'><a href='/f/Nov.xls'>Nov</a></div>")
        with pytest.raises(StaleConfigError) as exc:
            DownloadFetcher().fetch(source, "https://example.test/i")
    shown = evidence.describe(source, exc.value.content)
    assert "https://example.test/f/Nov.xls" in shown and 'class="new"' in shown


def test_a_missing_control_hands_over_the_page_as_it_was(config):
    from selenium.common.exceptions import NoSuchElementException
    from datacapture.fetchers.base import StaleConfigError
    from datacapture.fetchers.selenium_fetcher import SeleniumFetcher

    class Driver:
        page_source, current_url, quits = "<p id='renamed'>x</p>", "u", 0
        def set_page_load_timeout(self, s): pass
        def get(self, url): pass
        def execute_script(self, *a): return True
        def find_element(self, *a): raise NoSuchElementException()
        def quit(self): self.quits += 1

    config.write_text(YAML.replace("  params:", '''  navigate:
    - { action: click, selector: "#gone", timeout: 0.1 }
  params:'''), encoding="utf-8")
    driver = Driver()
    with pytest.raises(StaleConfigError) as exc:
        SeleniumFetcher(driver_factory=lambda: driver).fetch(load_source(config), "u")
    assert b"renamed" in exc.value.content and driver.quits == 1


# --- the writer -----------------------------------------------------------

def test_edits_keep_windows_line_endings():
    text = YAML.replace("\n", "\r\n")
    out = config_writer.set_value(text, "parse.root", "x")
    assert out == text.replace('"data"', '"x"')


def test_a_config_that_would_not_load_is_never_written(config):
    with pytest.raises(config_writer.ConfigWriteError):
        config_writer.update("demo", lambda t: t.replace("json_api", "nonsense"))
    assert config.read_bytes().decode() == YAML


def test_a_field_with_neither_source_nor_description_is_still_refused(config):
    config.write_text(YAML.replace('source: "SchemeCode", ', ""), encoding="utf-8")
    with pytest.raises(ConfigError, match="source"):
        load_source(config)


# --- the client -----------------------------------------------------------

def sdk(stop="end_turn", text='{"ok": 1}'):
    sent = []

    def create(**request):
        sent.append(request)
        return SimpleNamespace(
            model="m", stop_reason=stop, content=[SimpleNamespace(type="text", text=text)],
            usage=SimpleNamespace(input_tokens=1, output_tokens=2))
    return SimpleNamespace(sent=sent, beta=SimpleNamespace(
        messages=SimpleNamespace(create=create)))


def test_every_llm_setting_comes_from_the_environment(config, monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "some-model")
    monkeypatch.setenv("LLM_EFFORT", "high")
    monkeypatch.setenv("LLM_REFUSAL_FALLBACK", "off")
    fake = sdk()
    assert ClaudeClient(fake).ask_json("demo", "s", "p", {}) == {"ok": 1}
    request, = fake.sent
    assert request["model"] == "some-model"
    assert request["output_config"]["effort"] == "high"
    assert "fallbacks" not in request


@pytest.mark.parametrize("bad", [dict(stop="refusal"), dict(stop="max_tokens"),
                                 dict(text="{cut")])
def test_an_unusable_answer_is_an_error_and_is_logged(config, bad):
    with pytest.raises(LlmError):
        ClaudeClient(sdk(**bad)).ask_json("demo", "s", "p", {})
    assert fixlog.read_all()[-1]["error"]


def test_the_daily_cap_stops_a_broken_feed_from_spending(config, monkeypatch):
    monkeypatch.setenv("LLM_MAX_CALLS_PER_DAY", "2")
    fake = sdk()
    for _ in range(2):
        ClaudeClient(fake).ask_json("demo", "s", "p", {})
    with pytest.raises(LlmError, match="daily cap"):
        ClaudeClient(fake).ask_json("demo", "s", "p", {})
    ClaudeClient(fake).ask_json("other", "s", "p", {})
    assert len(fake.sent) == 3


def test_without_a_key_nothing_is_called(config, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    assert not ConfigHealer().enabled and not SlmRepairer().enabled


# --- a dead address: the site's fault, or the config's? -------------------

class Down(Site):
    """The right address works; any other host answers 503."""
    def fetch(self, source, url, params=None):
        if "example.test" in url:
            return super().fetch(source, url, params)
        return FetchResult(source.key, url, 503, b"", self.name, 0.0)


def test_a_wrong_address_is_healed_even_when_it_answers_503(config, notifier):
    go(config, Down(v1=OLD), Model(), notifier)                 # publishes, remembered
    config.write_text(YAML.replace("example.test/api/v1?m={mm_yyyy}", "exmple.test/"),
                      encoding="utf-8")
    good = "https://example.test/api/v1?m={mm_yyyy}"
    model = Model(edits(("fetch.url", good)))
    result = go(config, Down(v1=OLD), model, notifier)
    assert result.outcome is Outcome.PUBLISHED, result.issues
    assert load_source(config).fetch.url == good
    assert f'-  url: "{good}"' in model.prompts[0]


def test_an_outage_at_the_address_that_worked_asks_nobody(config, notifier):
    go(config, Site(v1=OLD), Model(), notifier)

    class Outage(Site):
        def fetch(self, source, url, params=None):
            return FetchResult(source.key, url, 503, b"", self.name, 0.0)
    result = go(config, Outage(), Model(), notifier)            # a call would raise
    assert result.outcome is Outcome.FETCH_FAILED


def test_a_config_awaiting_approval_is_not_remembered_as_good(config, notifier, monkeypatch):
    monkeypatch.setenv("DC_AUTO_APPLY", "false")
    go(config, Site(v1=MOVED), Model(edits(("parse.root", "result.items"))), notifier)
    assert not (settings.LAST_GOOD_DIR / "demo.yaml").exists()


def test_a_moved_api_is_found_in_the_script_of_a_related_page(config):
    pages = {"https://example.test/": b"<a href='/other'>y</a>",
             "https://example.test/sitemap.xml":
                 b"<loc>https://example.test/demo-page</loc><loc>https://evil.test/demo</loc>",
             "https://example.test/demo-page": b"<p>x</p><script src='/js/page.js'></script>",
             "https://example.test/js/page.js": b"fetch(`/api/v9?m=${m}`)"}
    asked = []

    def look(source, url):
        asked.append(url)
        return pages.get(url, b"")
    seen = ConfigHealer(client=Model(), look=look)._surroundings(load_source(config))
    assert "https://example.test/api/v9?m=" in seen
    assert "https://example.test/other" not in asked
    assert "https://evil.test/demo" not in asked

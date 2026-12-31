"""A form in, a tested YAML out. The agents are stubs; everything else is real."""
import pytest

from datacapture import cli, settings
from datacapture.agents.builder import Builder
from datacapture.agents.reviewer import Verdict
from datacapture.config.loader import load_source
from datacapture.fetchers import registry
from datacapture.llm.agent import ToolError
from datacapture.models import FetchResult
from datacapture.registration import form, registrar, trial
from datacapture.store import fixlog

PAGE = b"""<html><body><h2>Policy Rates</h2><table>
<tr><th>Rate</th><th>Now</th></tr><tr><td>Repo</td><td>6.00%</td></tr>
<tr><td>Bank</td><td>6.25%</td></tr></table></body></html>"""

YAML = """key: demo_rates
name: "Demo"
kind: text
fetch:
  url: "https://a.test/rates"
parse:
  shape: table
fields:
  - { target: "Name", source: "Rate", required: true }
  - { target: "Value", source: "Now", type: decimal, required: true }
validation:
  min_rows: 1
  unique_key: ["Name"]
"""
SITE = {"name": "Demo rates", "url": "https://a.test/rates", "wanted": "all rates"}
COLUMNS = [{"target": "Name", "meaning": "the rate", "type": "string", "required": "yes",
            "example": "Repo"},
           {"target": "Value", "meaning": "percent", "type": "decimal", "required": "yes",
            "example": "5.00%"}]


@pytest.fixture
def filled(tmp_path):
    def make(columns=COLUMNS, steps=None, **site):
        return form.write_template(tmp_path / "f.xlsx", {**SITE, **site}, columns, steps)
    return make


@pytest.fixture
def request_(filled):
    return form.read(filled())


@pytest.fixture
def site(tmp_path, monkeypatch):
    """The website, for whichever fetcher is asked."""
    class Site:
        name, content, asked = "direct", PAGE, []

        def available(self):
            return True, ""

        def fetch(self, source, url, params=None):
            Site.asked.append(url)
            return FetchResult(source.key, url, 200, Site.content, "direct", 0.0)
    monkeypatch.setitem(registry._BUILDERS, "direct", Site)
    folder = tmp_path / "sources"
    folder.mkdir()
    monkeypatch.setattr(settings, "SOURCE_DIR", folder)
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    return Site


# --- the form -----------------------------------------------------------------------

def test_the_template_is_what_the_form_reader_expects(tmp_path):
    empty = form.write_template(tmp_path / "t.xlsx")
    with pytest.raises(form.FormError) as wrong:
        form.read(empty)
    for label in ("'Name' is empty", "'Link' is empty", "at least one column"):
        assert label in str(wrong.value)
    assert len(str(wrong.value).splitlines()) == 4          # defaults fill the rest


def test_a_filled_form(filled):
    got = form.read(filled(only="Repo; Bank", headers="Accept: text/html"))
    assert got.key == "demo_rates" and got.format == "csv" and got.paid == "yes"
    assert got.listed("only") == ["Repo", "Bank"] and got.headers == {"Accept": "text/html"}
    assert "all rates" in got.as_text() and "the rate" in got.as_text()


@pytest.mark.parametrize("change, says", [
    ({"url": "a.test"}, "must start with https"), ({"key": "../x"}, "only small letters"),
    ({"format": "pdf"}, "must be one of"), ({"min_rows": "many"}, "not a whole number"),
    ({"room": "0"}, "from 1 to 20"), ({"room": "three"}, "from 1 to 20"),
    ({"browser": "yes"}, "sheet '3 Steps' is empty"),
    ({"headers": "Authorization: Bearer abc"}, "looks like a secret")])
def test_a_wrong_answer_is_named(filled, change, says):
    with pytest.raises(form.FormError, match=says):
        form.read(filled(**change))


def test_the_shipped_forms_are_complete():
    folder = settings.ROOT / "register"
    assert (folder / "TEMPLATE.xlsx").exists()
    forms = list((folder / "examples").glob("*.xlsx"))
    assert len(forms) == 4 and all(form.read(f).columns for f in forms)


# --- the trial ----------------------------------------------------------------------

def test_a_good_yaml_passes_and_saves_nothing(request_, site):
    result = trial.run(request_, YAML)
    assert result.passed, result.problems
    assert [r["Name"] for r in result.rows] == ["Repo", "Bank"]
    assert "example '5.00%' is in no row" in " ".join(result.remarks)    # for the reviewer
    assert not list(settings.SOURCE_DIR.iterdir()) and not settings.MEMORY_DIR.exists()


@pytest.mark.parametrize("old, new, says", [
    ("https://a.test/rates", "https://evil.test/", "not on the site of the form"),
    ("key: demo_rates", "key: other", "key must be"),
    ('target: "Value"', 'target: "Val"', "columns must be exactly"),
    ("type: decimal, ", "", "must have type decimal"),
    ('"Now", type: decimal, required: true', '"Now", type: decimal', "required must be true"),
    ("  shape: table", "  shape: table\n  haeding: x", "unknown key 'parse.haeding'"),
    ("  shape: table", "  shape: table\n  heading: Nowhere", "no matching table"),
    ("validation:", "heal: { allowed_hosts: [evil.test] }\nvalidation:", "not in the form"),
    ("validation:", "compare: { enabled: false }\nvalidation:", "compare.same_records"),
    ("validation:", "output: { format: json }\nvalidation:", "output.format must be csv"),
    ("fetch:", "fetch:\n  headers: { X: '{env:SRC_OTHER}' }", "only the form may name"),
    ("fetch:", "fetch: [", "does not load"),
])
def test_a_yaml_that_leaves_the_form_or_the_site_is_refused(request_, site, old, new, says):
    assert old in YAML
    result = trial.run(request_, YAML.replace(old, new))
    assert not result.passed and says in " ".join(result.problems)


def test_a_name_seen_by_the_user_must_be_in_the_data(filled, site):
    columns = [{**COLUMNS[0], "example": "Reverse Repo"}, COLUMNS[1]]
    result = trial.run(form.read(filled(columns)), YAML)
    assert "'Reverse Repo' from the form is in no row" in " ".join(result.problems)


def test_single_figures_must_say_how_often_each_name_is_there(filled, site):
    request = form.read(filled(only="Repo", shape="single figures"))
    single = YAML.replace("shape: table", "shape: single").replace("Rate", "label").replace(
        '"Now"', '"value"').replace("fields:", "match: { name: label, value: value, "
                                               'only: ["Repo"] }\nfields:')
    first = trial.run(request, single)
    assert "{'Repo': '1 of 1'}" in " ".join(first.problems)
    assert trial.run(request, single.replace(
        'only: ["Repo"]', 'only: ["Repo"], seen: { "Repo": "1 of 1" }, order: true, confidence: 90')).passed


def test_a_repeated_name_needs_a_decision_about_the_order(filled, site):
    site.content = PAGE.replace(b"</body>", b"<h2>Old rates</h2><table><tr><td>Repo</td>"
                                            b"<td>7.00%</td></tr></table></body>")
    single = YAML.replace("shape: table", "shape: single").replace("Rate", "label").replace(
        '"Now"', '"value"').replace("fields:", "match: { name: label, value: value, only: "
                                    '["Repo"], seen: { "Repo": "1 of 2" } }\nfields:')
    request = form.read(filled(only="Repo", shape="single figures"))
    assert "decide match.order" in " ".join(trial.run(request, single).problems)
    order_only = single.replace('"1 of 2" }', '"1 of 2" }, order: false')
    first = trial.run(request, order_only)
    asked = " ".join(first.problems + first.remarks)
    assert "decide match.confidence" in asked and "the wrong place with 7.00% = " in asked
    assert "from 60 to 95, not 50" in " ".join(trial.run(request, order_only.replace(
        "order: false", "order: false, confidence: 50")).problems)
    decided = order_only.replace("order: false", "order: false, confidence: 85")
    assert trial.run(request, decided).passed, trial.run(request, decided).problems
    fixed = form.read(filled(only="Repo", shape="single figures", order="yes"))
    assert "match.order must be true" in " ".join(trial.run(fixed, decided).problems)


def test_sites_related_and_not(filled):
    request = form.read(filled(url="https://www.rbi.org.in/x", hosts="api.partner.com"))
    for url, ok in (("https://api.rbi.org.in/", True), ("https://api.partner.com/a", True),
                    ("https://other.org.in/", False), ("https://partner.com/", False),
                    ("http://www.rbi.org.in/", False), ("file:///etc/passwd", False)):
        assert (trial.allowed(request, url) == "") is ok, url


# --- the builder's tools ---------------------------------------------------------------

def test_the_builder_can_only_do_what_the_form_allows(request_, site, filled):
    tools = {t.name: t.run for t in Builder(request_, client=object()).tools()}
    with pytest.raises(ToolError, match="not on the site"):
        tools["open_page"]("https://evil.test/", "direct", "GET", "", "", "")
    with pytest.raises(ToolError, match="try direct on this host first"):
        tools["open_page"]("https://a.test/", "zyte", "GET", "", "", "")
    with pytest.raises(ToolError, match="no source '../../.env'"):
        tools["read_example"]("../../.env")
    assert "Policy Rates" in tools["open_page"]("https://a.test/rates", "direct", "GET", "", "", "")
    free = Builder(form.read(filled(paid="no")), client=object())
    with pytest.raises(ToolError, match="does not allow the paid"):
        free.open_page("https://a.test/", "zyte", "GET", "", "", "")


# --- the whole way ----------------------------------------------------------------------

class Claude:
    """A builder's model: tests the given YAMLs, one per round, then answers."""
    model = "stub"

    def __init__(self, *yamls, ready=True):
        self.yamls, self.ready, self.prompts = list(yamls), ready, []

    def ask_json(self, key, system, prompt, schema):
        self.prompts.append(prompt)
        assert "# Every key a source YAML may have" in system
        self.builder.test_yaml(self.yamls.pop(0))
        return {"ready": self.ready, "summary": "done", "confidence": 0.97, "open_points": []}


def build(request, claude):
    claude.builder = Builder(request, client=claude)
    return claude.builder


def yes(*args, **kw):
    return Verdict(True, "fine")


def test_registered_and_from_then_on_without_claude(request_, site, capsys):
    report = registrar.register(request_, builder=build(request_, Claude(YAML)), review=yes)
    assert report.ok, report.message
    assert report.rows == 2 and (settings.OUTPUT_DIR / "demo_rates.csv").exists()
    path = settings.SOURCE_DIR / "demo_rates.yaml"
    assert "Registered" in path.read_text(encoding="utf-8")
    assert load_source(path).data_requirement == request_.wanted != ""       # kept for later questions
    assert fixlog.read_all()[-1]["event"] == "registered"
    assert not [e for e in fixlog.read_all() if e["event"] == "llm_call"]
    assert cli.main(["run", "demo_rates"]) == 0 and "published" in capsys.readouterr().out


@pytest.mark.parametrize("wish", ['India: "current" rate, not Japan\'s', "Zeile 1\nline 2: # no", "रेपो रेट \\ {x}"])
def test_any_wish_survives_in_the_yaml(filled, site, wish):
    request = form.read(filled(wanted=wish))
    assert registrar.register(request, builder=build(request, Claude(YAML)), review=yes).ok
    assert load_source(settings.SOURCE_DIR / "demo_rates.yaml").data_requirement == request.wanted


def test_the_builder_may_not_write_the_wish_itself(request_, site):
    assert "unknown key 'data_requirement'" in " ".join(
        trial.run(request_, YAML + 'data_requirement: "something else"\n').problems)


def test_what_the_reviewer_refuses_goes_back_to_the_builder_once(request_, site):
    answers = [Verdict(False, "wrong table"), Verdict(True, "now right")]
    claude = Claude(YAML, YAML)
    report = registrar.register(request_, builder=build(request_, claude),
                                review=lambda *a, **k: answers.pop(0))
    assert report.ok and "wrong table" in claude.prompts[1]
    again = registrar.register(request_, replace=True, builder=build(request_, Claude(YAML, YAML)),
                               review=lambda *a, **k: Verdict(False, "still wrong"))
    assert not again.ok and "still wrong" in again.message
    assert load_source(settings.SOURCE_DIR / "demo_rates.yaml")      # the old one stays


def test_a_builder_that_never_passed_registers_nothing(request_, site):
    bad = YAML.replace('"Now"', '"Nope"')
    report = registrar.register(request_, builder=build(request_, Claude(bad)), review=yes)
    assert not report.ok and not list(settings.SOURCE_DIR.iterdir())


def test_a_failing_proof_run_takes_the_source_back(request_, site):
    def break_the_site(*args, **kw):
        site.content = b"<html><body>down</body></html>"
        return Verdict(True, "fine")
    report = registrar.register(request_, builder=build(request_, Claude(YAML)),
                                review=break_the_site)
    assert not report.ok and "proof run" in report.message
    assert not list(settings.SOURCE_DIR.iterdir()) and report.yaml_path.exists()


def test_an_existing_source_is_only_replaced_when_asked(request_, site):
    registrar.register(request_, builder=build(request_, Claude(YAML)), review=yes)
    report = registrar.register(request_, builder=object(), review=yes)
    assert not report.ok and "--replace" in report.message
    assert registrar.register(request_, replace=True, builder=build(request_, Claude(YAML)),
                              review=yes).ok
    assert list(settings.CONFIG_HISTORY_DIR.glob("demo_rates__*.yaml"))


def test_without_a_key_nothing_starts(request_, site, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    assert "needs Claude" in registrar.register(request_).message


def test_the_check_command_is_free(filled, site, capsys):
    assert cli.main(["register", str(filled()), "--check"]) == 0
    assert "The form is complete" in capsys.readouterr().out and not site.asked
    assert cli.main(["register", "no_such.xlsx"]) == 2


def test_a_high_dependency_source_is_proved_with_claude(filled, site, monkeypatch):
    from datacapture.agents import reader
    asked = []

    class Reads:
        def ask_json(self, key, *rest):
            asked.append(key)
            return {"figures": [{"name": "Repo", "value": "6.00%", "confidence": 0.99,
                                 "reason": "the current one"}]}
    monkeypatch.setattr(reader, "ClaudeClient", Reads)
    text = YAML.replace("shape: table", "shape: single").replace('"Rate"', '"label"').replace(
        '"Now"', '"value"') + ('match: { name: label, value: value, only: ["Repo"] }\n'
                               "llm_dependency: high\n")
    low = form.read(filled(only="Repo", shape="single figures"))
    assert "llm_dependency must be low" in " ".join(trial.run(low, text).problems)
    request = form.read(filled(only="Repo", shape="single figures", llm="high"))
    report = registrar.register(request, builder=build(request, Claude(text)), review=yes)
    assert report.ok, report.message
    assert report.rows == 1 and asked and set(asked) == {"register:demo_rates"}


def test_side_and_distance_are_measured_when_the_yaml_is_built(filled, site):
    site.content = (b"<html><body><h2>Rates</h2><p>The repo for Nov 2026 is 6.00%.</p>"
                    b"</body></html>")
    text = YAML.replace("shape: table", "shape: single\n  sentences: { type: percent }").replace(
        '"Rate"', '"label"').replace('"Now"', '"value"') + (
        'match: { name: label, value: value, only: ["Repo"], seen: { "Repo": "1 of 1" }, '
        'order: true, confidence: 90 }\n')
    request = form.read(filled(only="Repo", shape="single figures"))
    told = " ".join(trial.run(request, text).problems)
    assert all(f"decide match.{key}" in told for key in ("topic", "words", "turn_words"))
    text = text.replace("confidence: 90", "confidence: 90, topic: 40, words: 140, turn_words: {}")
    remarks = " ".join(trial.run(request, text).remarks)
    assert "words around it" in remarks and "not in the dictionary" in remarks
    wanted = '{ "Repo": { occurrence: after, len: 20 } }'          # 4 words, times 5
    assert f"find: {wanted}" in " ".join(trial.run(request, text).problems)
    done = trial.run(request, text.replace("type: percent", f"type: percent, find: {wanted}"))
    assert done.passed, done.problems
    for room, words in (("3", 12), ("20", 80)):                     # the form says otherwise
        other = form.read(filled(only="Repo", shape="single figures", room=room))
        assert f"len: {words} }}" in " ".join(trial.run(other, text).problems)

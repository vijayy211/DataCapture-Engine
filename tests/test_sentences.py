"""Single figures in running text: found by name, value close to it, never a guess."""
import json

import pytest

from datacapture import settings
from datacapture.config.loader import ConfigError, load_source, parse_source
from datacapture.models import FetchResult, FindSpec, Outcome, ParseSpec, SentenceSpec
from datacapture.mapping.places import Answer
from datacapture.parsers import sentence_parser as sp
from datacapture.pipeline import run_source
from datacapture.repair.config_heal import ConfigHealer
from pathlib import Path

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
PAGE = (SAMPLES / "sentence_page.html").read_text(encoding="utf-8")
YAML = (SAMPLES / "sample_sentence.yaml").read_text(encoding="utf-8").replace("{port}", "1")


def read(text, kind="percent", others=("bank rate",), **kw):
    spec = ParseSpec(sentences=SentenceSpec(
        type=kind, others=others, names={"Policy Rate": "Policy Rate"}, **kw))
    rows = sp.parse(f"<html><body><p>{text}</p></body></html>".encode(), spec, "label", "value")
    return [(r.get("value"), r.place.loose) for r in rows]


@pytest.mark.parametrize("text, found", [
    ("Policy rate for Nov 2026 is 20%.", [("20%", False)]),
    ("The policy   rate is 6.5 per cent.", [("6.5%", False)]),
    ("Policy rate <b>20%</b>", [("20%", False)]),
    ("Policy rate<b>20%</b>", [("20%", False)]),
    ("Policy rate is 6.<b>50</b>%", [("6.50%", False)]),
    ("Policy rate is 5.25-5.50%", [("5.25-5.50%", False)]),
    ("20% is the policy rate.", [("20%", True)]),
    ("Policy rate was discussed. Inflation is 7%.", []),
    ("Policy rate is unchanged, bank rate is 6%.", []),
    ("Policy rate raised from 5% to 20%.", [("5%", False), ("20%", False)]),
    ("Policy rate is unchanged and inflation is 7%.", [("7%", True)]),
    ("Policy rate " + "x" * 101 + " 7%", []),
    ("The policy rates committee met. 7%", []),
    ("Policy rate is Rs. 5 higher at 7%", [("7%", False)])])
def test_which_value_belongs_to_the_name(text, found):
    assert read(text) == found


@pytest.mark.parametrize("kind, text, value", [
    ("number", "Policy rate on 24 Dec 2026 is 1,234.50 today", "1,234.50"),
    ("number", "Policy rate of Dec 24, 2026: 92.83, up 0.5%", "92.83"),
    ("ratio", "Policy rate is 16:1 now", "16:1"),
    ("date", "Policy rate changed on 24 December 2026 to 5%", "24 December 2026"),
    ("date", "Policy rate changed on 2026-12-24.", "2026-12-24")])
def test_kinds_of_value(kind, text, value):
    assert [v for v, _ in read(text, kind)] == [value]


def test_a_longer_name_that_is_not_ours_is_passed_over():
    assert read("Reverse policy rate is 3%. Policy rate is 6%.",
                others=("reverse policy rate",)) == [("6%", False)]


def test_distance_can_be_set():
    assert read("Policy rate as decided is 7%", after=5) == []


@pytest.mark.parametrize("text, side, words, found", [
    ("Policy rate for Nov 2026 is 20%", "after", 4, ["20%"]),
    ("Policy rate for Nov 2026 is 20%", "after", 3, []),            # one word too far
    ("Policy rate 20%", "after", 1, ["20%"]),
    ("20% is the policy rate", "after", 20, []),                    # the other side: not looked at
    ("20% is the policy rate", "before", 2, ["20%"]),
    ("20% is the policy rate", "before", 1, []),
    ("20% is the policy rate, up from 5%", "before", 5, ["20%"]),
    ("Policy rate stays, bank rate is 6%", "after", 20, []),        # another name in between
    ("Policy rate was discussed. It is 7%", "after", 20, [])])      # another sentence
def test_the_side_and_the_words_are_kept_to(text, side, words, found):
    assert [v for v, _ in read(text, find={"Policy Rate": FindSpec(side, words)})] == found


def test_the_distance_is_measured_in_words():
    spec = ParseSpec(sentences=SentenceSpec(names={"Policy Rate": "Policy Rate"}))
    rows = sp.parse(b"<p>The policy rate for Nov 2026 is 6.00%.</p><p>5% is the policy rate</p>",
                    spec, "label", "value")
    assert [(r.place.side, r.place.words) for r in rows] == [("after", 4), ("before", 2)]
    assert [sp.distance(n) for n in (0, 1, 4)] == [5, 5, 20]
    assert sp.distance(4, 3) == 12 and sp.distance(30) == 100       # never above the limit


def test_hidden_text_and_context():
    spec = parse_source(YAML, Path("sample_sentence.yaml")).parse
    rows = sp.parse(PAGE.encode(), spec, "label", "value")
    assert [(r.get("label"), r.get("value")) for r in rows] == [
        ("Policy Rate", "6.00%"), ("Bank Rate", "6.25%"), ("Policy Rate", "6.50%")]
    place = rows[0].place
    assert place.heading == "Monetary Policy Statement"
    # Never the heading itself, nor anything under another heading.
    assert place.around == ("The Committee met on 24 December 2026.",
                            "All members voted for this decision.",
                            "Inflation eased to 4.10% in November.")


@pytest.mark.parametrize("old, new, says", [
    ("type: percent", "type: colour", "is not one of"),
    ("type: percent", "type: percent\n    after: 5000", "at most 300"),
    ("len: 20", "len: 0", "at most 100 words"),
    ("occurrence: after, len: 20", "occurrence: near, len: 20", "after or before"),
    ('"Policy Rate": { occ', '"Other Rate": { occ', "match.only does not have"),
    ("shape: single", "row_pattern: '(?P<label>a)(?P<value>b)'", "only for parse.shape 'single'"),
    ('  only: ["Policy Rate", "Bank Rate", "Cash Reserve Ratio"]\n', "", "needs match.only"),
    ("type: percent", "type: { Policy Rate: percent }", "has no entry for")])
def test_a_wrong_block_does_not_load(old, new, says):
    assert old in YAML
    with pytest.raises(ConfigError, match=says):
        parse_source(YAML.replace(old, new), Path("x.yaml"))


# --- whole runs -----------------------------------------------------------------

class Site:
    name = "site"

    def __init__(self, page):
        self.page = page

    def fetch(self, source, url, params=None):
        return FetchResult(source.key, url, 200, self.page.encode(), "site", 0.0)


class Model:
    model = "stub"

    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    def ask_json(self, key, system, prompt, schema):
        self.prompts.append(prompt)
        return self.answers.pop(0)


@pytest.fixture
def go(tmp_path, monkeypatch, notifier):
    path = tmp_path / "sample_sentence.yaml"
    path.write_text(YAML, encoding="utf-8")
    monkeypatch.setattr(settings, "SOURCE_DIR", tmp_path)
    monkeypatch.setenv("DC_AUTO_APPLY", "true")

    def run(page, ask=None, healer=None):
        run.asked = []

        def never(source, doubts):
            run.asked += doubts
            return ask(doubts) if ask else ["not in this test"] * len(doubts)
        return run_source(load_source(path), fetcher=Site(page), notifier=notifier,
                          ask=never, healer=healer)
    run.path = path
    return run


def figures(result):
    return {r["Rate_Name"]: r["Rate_Text"] for r in result.rows}


GOOD = {"Policy Rate": "6.00%", "Bank Rate": "6.25%", "Cash Reserve Ratio": "3.00%"}


def test_rows_and_sentences_in_one_source_without_claude(go):
    result = go(PAGE)
    assert result.outcome is Outcome.PUBLISHED and figures(result) == GOOD and not go.asked
    tomorrow = PAGE.replace("Nov 2026 is <b>6.00%", "Dec 2026 is <b>5.75%")
    assert figures(go(tomorrow))["Policy Rate"] == "5.75%" and not go.asked


def test_one_more_mention_with_a_value_goes_to_claude(go):
    go(PAGE)
    page = PAGE.replace("<!--EXTRA-->", "<p>Analysts expect a policy rate of 20% next year.</p>")
    result = go(page)
    assert result.outcome is Outcome.HELD_FOR_OPS
    assert "found 3 time(s) on the page, 2 time(s) before" in go.asked[0].why
    assert [o.value for o in go.asked[0].options][0] == "6.00%"     # most like last time


def test_the_same_count_in_another_order_goes_to_claude(go):
    go(PAGE)
    first = PAGE.split("<h2>Monetary")[1].split("<!--EXTRA-->")[0]
    last = "<p>Last year the policy rate was 6.50%. Growth was 7.20% at that time.</p>"
    page = PAGE.replace("<h2>Monetary" + first, "").replace(
        last, last + "<h2>Monetary" + first)
    assert go(page).outcome is Outcome.HELD_FOR_OPS
    assert "Policy Rate" in [d.name for d in go.asked]


def test_a_value_that_may_be_anothers_is_asked_about(go):
    go(PAGE)
    page = PAGE.replace("The bank rate is 6.25 per cent.",
                        "The bank rate stays and wages rose by 9%.")
    result = go(page)
    assert result.outcome is Outcome.HELD_FOR_OPS and go.asked[0].name == "Bank Rate"


def test_a_new_wording_is_healed_into_the_yaml_and_then_free(go, monkeypatch):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    go(PAGE)
    page = PAGE.replace("The bank rate is", "The standing lending rate is")

    def edit(value, path="match.aliases[standing lending rate]"):
        return {"diagnosis": "renamed", "edits": [
            {"path": path, "value": value, "confidence": 0.97, "reason": "same item"}]}
    model = Model(edit("Repo"), edit("Bank Rate"))
    result = go(page, healer=ConfigHealer(client=model))
    assert "must be one of the names" in model.prompts[1]
    assert result.published and figures(result) == GOOD, result.issues
    assert load_source(go.path).match.aliases == {"standing lending rate": "Bank Rate"}
    again = go(page, healer=ConfigHealer(client=Model()))
    assert again.outcome is Outcome.PUBLISHED and figures(again) == GOOD


def test_a_value_on_the_other_side_is_healed_into_the_yaml(go, monkeypatch):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    go(PAGE)
    page = PAGE.replace("The bank rate is 6.25 per cent.", "At 6.25 per cent stands the bank rate.")
    model = Model({"diagnosis": "turned round", "edits": [
        {"path": "parse.sentences.find[Bank Rate].occurrence", "value": "before",
         "confidence": 0.97, "reason": "the value now stands in front"},
        {"path": "parse.sentences.find[Bank Rate].len", "value": "10",
         "confidence": 0.97, "reason": "two words"}]})
    result = go(page, healer=ConfigHealer(client=model), ask=lambda s, d: [
        Answer(0, "the same rate") for _ in d])
    assert result.published and figures(result) == GOOD, result.issues
    assert load_source(go.path).parse.sentences.find["Bank Rate"] == FindSpec("before", 10)


def test_a_name_that_is_gone_is_held_when_claude_cannot_help(go):
    go(PAGE)
    result = go(PAGE.replace("The bank rate is 6.25 per cent.", ""))
    assert result.outcome is Outcome.HELD_FOR_OPS and "Bank Rate" in str(result.issues)


def test_the_capture_report_shows_the_sentences(go):
    result = go(PAGE)
    text = Path(result.capture_path).read_text(encoding="utf-8")
    assert "Policy Rate = 6.00%" in text and "Policy Rate = 6.50%" in text

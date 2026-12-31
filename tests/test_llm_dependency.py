"""match.count, match.count_by, the switch-off after too many changes, and
llm_dependency: high."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from datacapture import settings
from datacapture.agents import reader
from datacapture.config.loader import ConfigError, load_source, parse_source
from datacapture.models import FetchResult, Outcome
from datacapture.pipeline import run_source
from datacapture.repair.config_heal import ConfigHealer
from datacapture.store import change_guard

YAML = """\
key: repo
name: "Repo page"
kind: text
fetch:
  url: "https://a.test/"
parse:
  shape: single
  sentences: { type: percent }
match:
  name: label
  value: value
  only: ["Repo rate"]
  order: true
  count: true
  seen: { "Repo rate": "1 of 2" }
fields:
  - { target: "Name", source: "label", required: true }
  - { target: "Value", source: "value", type: decimal, required: true }
validation:
  min_rows: 1
"""
# The three sentences: two give a figure, one only uses the word.
NOW, OLD, TALK = ("<h2>Today</h2><p>The repo rate is 20% now.</p>",
                  "<h2>History</h2><p>Repo rate one year ago was 15% only.</p>",
                  "<h2>Opinion</h2><p>The repo rate is important for all.</p>")


class Page:
    name = "page"

    def __init__(self, *parts):
        self.show(*parts)

    def show(self, *parts):
        self.content = ("<html><body>" + "".join(parts) + "</body></html>").encode()

    def fetch(self, source, url, params):
        return FetchResult(source.key, url, 200, self.content, "page", 0.0)


class Quiet:
    def __init__(self):
        self.codes = []

    def notify(self, result):
        self.codes += [i.code for i in result.issues]


class Claude:
    def __init__(self, *figures):
        self.figures, self.asked = figures, []

    def ask_json(self, key, system, prompt, schema):
        self.asked.append((key, prompt))
        return {"figures": [dict(zip(("name", "value", "confidence", "reason"), f))
                            for f in self.figures]}


@pytest.fixture(autouse=True)
def folders(tmp_path, monkeypatch):
    for name in ("SOURCE_DIR", "CONFIG_HISTORY_DIR", "MEMORY_DIR"):
        monkeypatch.setattr(settings, name, tmp_path / name)
    settings.SOURCE_DIR.mkdir()
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setenv("DC_AUTO_APPLY", "true")


def go(page, text=YAML, **kw):
    path = settings.SOURCE_DIR / "repo.yaml"
    if not path.exists():
        path.write_text(text, encoding="utf-8")
    notifier = Quiet()
    result = run_source(load_source(path), fetcher=page, notifier=notifier,
                        healer=ConfigHealer(), **kw)
    result.codes = notifier.codes
    return result


def value(result):
    assert result.outcome is Outcome.PUBLISHED, result.issues
    return str(result.rows[0]["Value"])


# --- count_by ---------------------------------------------------------------------

def test_a_mention_without_a_figure_is_not_counted():
    page = Page(NOW, OLD, TALK)
    assert value(go(page)) == "20"              # 2 places, not 3, and ours is the 1st
    page.show(NOW, OLD, TALK, TALK)             # more talk changes nothing
    assert value(go(page)) == "20"


def test_count_by_keyword_counts_every_mention():
    text = YAML.replace("count: true", "count: true\n  count_by: keyword").replace(
        "1 of 2", "1 of 3")
    page = Page(NOW, OLD, TALK)
    assert value(go(page, text)) == "20"
    page.show(NOW, OLD, TALK, TALK)
    result = go(page)
    assert result.outcome is Outcome.HELD_FOR_OPS and "4 time(s)" in str(result.issues)


def test_a_mention_without_a_figure_is_never_ours():
    text = YAML.replace("count: true", "count: true\n  count_by: keyword").replace(
        "1 of 2", "3 of 3")
    assert go(Page(NOW, OLD, TALK), text).outcome is Outcome.HELD_FOR_OPS


# --- count ------------------------------------------------------------------------

LOOSE = YAML.replace("  order: true\n  count: true\n", "  order: false\n")


@pytest.mark.parametrize("text, published", [(YAML, False), (LOOSE, True)])
def test_one_place_more(text, published):
    """order: true needs the same count. order: false does not look at it."""
    page = Page(NOW, OLD)
    assert value(go(page, text)) == "20"
    page.show(NOW, OLD, "<h2>Abroad</h2><p>In Japan the repo rate is 1%.</p>")
    result = go(page)
    assert result.published is published
    if published:
        assert value(result) == "20"
        assert '"1 of 2"' in (settings.SOURCE_DIR / "repo.yaml").read_text()   # no rewrite


@pytest.mark.parametrize("left, published", [(NOW, True), (OLD, False)])
def test_without_order_the_one_that_is_left_must_read_like_ours(left, published):
    page = Page(NOW, OLD)
    go(page, LOOSE)
    page.show(left)
    assert go(page).published is published


# --- order: false compares what we remember of ours with every place of today -------

STORY = ("<h2>Bank</h2><p>The board met in Mumbai for three days.</p>"
         "<p>The repo rate is {} for all banks{}. Home loans stay as they are.</p>")
OURS, FORECAST = STORY.format("6.00%", " now"), STORY.format("5.75%", " by spring")


def test_two_that_read_alike_are_a_question_also_when_both_were_there_before():
    page = Page(FORECAST, OURS)
    go(page, LOOSE.replace("1 of 2", "2 of 2"))
    page.show(OURS.replace("6.00", "5.75"), FORECAST.replace("5.75", "5.50"), OLD)
    result = go(page)
    assert not result.published and "two places read almost alike" in str(result.issues)


def test_a_look_alike_that_is_new_is_a_question():
    page = Page(OURS, OLD)
    go(page, LOOSE)
    page.show(OURS, FORECAST, OLD)
    result = go(page)
    assert not result.published and "two places read almost alike" in str(result.issues)


def test_the_highest_score_wins_wherever_it_stands():
    page = Page(OURS, OLD)
    go(page, LOOSE)
    page.show(OLD, OURS.replace("three days", "two long days"))
    assert value(go(page)) == "6.00"


JAPAN = "<h2>Japan</h2><p>In Japan the repo rate is 1.00% after a debate.</p>"


@pytest.mark.parametrize("before, seen", [((OURS,), "1 of 1"), ((OURS, JAPAN), "1 of 2")])
def test_ours_is_gone_and_only_another_one_is_left(before, seen):
    page = Page(*before)
    assert value(go(page, LOOSE.replace("1 of 2", seen))) == "6.00"
    page.show(JAPAN)
    result = go(page)
    assert not result.published and "1.00%" in str(result.issues)


@pytest.mark.parametrize("places", [(), (OLD,)])          # ours alone, or one of two
@pytest.mark.parametrize("order", ["true", "false"])
@pytest.mark.parametrize("meaning, published", [(0.39, False), (0.40, True), (0.99, True)])
def test_another_topic_goes_to_claude_whatever_the_words_score(
        monkeypatch, meaning, published, order, places):
    from datacapture.mapping import semantic
    text = (YAML if order == "true" else LOOSE).replace("1 of 2", f"1 of {1 + len(places)}")
    page = Page(OURS, *places)
    go(page, text)
    monkeypatch.setattr(semantic, "available", lambda: True)
    monkeypatch.setattr(semantic, "similarity", lambda name, others: [meaning] * len(others))
    page.show(OURS.replace("three days", "two long days"), *places)
    result = go(page)
    assert result.published is published
    assert ("another topic: meaning 39, 40 is needed" in str(result.issues)) is not published


@pytest.mark.parametrize("order", ["true", "false"])
@pytest.mark.parametrize("places", [(), (OLD,)])
@pytest.mark.parametrize("today, swap", [
    ("The repo rate is 5.75% for all banks now", ""),
    ("The repo rate is now cut to 5.75% for all the banks", ""),
    ("The repo rate stays unchanged at 6.00% for all banks now", ""),
    ("The repo rate could be 5.75% for all banks now", "is -> could, be"),
    ("The repo rate was 6.50% for all banks", "is, now -> was"),
    # Only added: nothing stands against it.
    ("The repo rate is not 6.50% for all banks now", "added at place 1: not"),
    ("The repo rate is 6.50% for all banks now, unlike one year ago", "added at place 1: ago"),
    # Known limit: a word that the dictionary does not have.
    ("The repo rate is 6.50% for all banks in Nepal now", "")])
def test_a_swapped_word_that_carries_the_meaning_is_a_question(today, swap, places, order):
    text = (YAML if order == "true" else LOOSE).replace("1 of 2", f"1 of {1 + len(places)}")
    page = Page(OURS, *places)
    go(page, text)
    before = "The repo rate is 6.00% for all banks now"
    assert before in OURS
    page.show(OURS.replace(before, today), *places)
    result = go(page)
    assert result.published is not bool(swap), result.issues
    assert not swap or (swap if "added" in swap else f"swapped at place 1: {swap} (") in str(result.issues)


def test_a_close_meaning_never_raises_the_score(monkeypatch):
    from datacapture.mapping import semantic
    page = Page(OURS)
    go(page, LOOSE.replace("1 of 2", "1 of 1"))
    monkeypatch.setattr(semantic, "available", lambda: True)
    monkeypatch.setattr(semantic, "similarity", lambda name, others: [0.99] * len(others))
    page.show(JAPAN)
    assert not go(page).published


# --- confidence: each site has its own ----------------------------------------------

CHANGED = OURS.replace("Home loans stay as they are", "Home loans will not get cheaper")


@pytest.mark.parametrize("order", ["true", "false"])
@pytest.mark.parametrize("limit, published", [("70", True), ("95", False),
                                              ('{ "Repo rate": 95 }', False), ('{ "X": 95 }', True)])
def test_the_yaml_says_how_much_must_be_the_same(order, limit, published):
    text = (YAML if order == "true" else LOOSE).replace(
        "  seen:", f"  confidence: {limit}\n  seen:")
    page = Page(OURS, OLD)
    go(page, text)
    page.show(CHANGED, OLD)
    assert go(page).published is published


@pytest.mark.parametrize("line, says", [
    ("count: maybe", "match.count must be true or false"),
    ("count: false", "match.count must be the same as match.order"),
    ("confidence: 30", "match.confidence must be a whole number from 50"),
    ("confidence: high", "match.confidence must be a whole number"),
    ("topic: 10", "match.topic must be a whole number from 30"),
    ("words: 500", "match.words must be a whole number from 20 to 180"),
    ("turn_words: [stood]", "match.turn_words must look like"),
    ('turn_words: { "was": ["is"] }', "'is' is in the dictionary already"),
    ('turn_words: { "was": ["stood"], "is": ["stood"] }', "'stood' is in the dictionary already"),
    ('turn_words: { "was": ["used to"] }', "'used to': one word"),
    ('turn_words: { "was": ["may"] }', "'may' is never compared"),
    ('only: ["Repo rate"]\n  turn_words: { "was": ["repo"] }', "'repo' is part of the name"),
    ("count_by: rows", "match.count_by 'rows'")])
def test_wrong_settings_are_named(line, says):
    from pathlib import Path
    with pytest.raises(ConfigError, match=says):
        parse_source(YAML.replace("count: true", line), Path("repo.yaml"))


@pytest.mark.parametrize("line, published", [
    ("turn_words: {}", True),                                   # 'stood' is not known
    ('turn_words: { "was": ["stood"] }', False),
    ('turn_words: { "is": ["stood"] }', True),                  # this site means 'is' by it
    ('turn_words: { "at that time": ["stood"] }', False)])      # a meaning of its own
def test_a_site_adds_its_own_words_to_the_dictionary(line, published):
    page = Page(OURS)
    text = YAML.replace("1 of 2", "1 of 1").replace("  seen:", f"  {line}\n  seen:")
    go(page, text)
    page.show(OURS.replace("The repo rate is 6.00%", "The repo rate stood 6.50%"))
    assert go(page).published is published


@pytest.mark.parametrize("topic, published", [("35", True), ("50", False), ('{ "Repo rate": 50 }', False),
                                              ('{ "X": 50 }', True)])
def test_a_site_has_its_own_limit_for_the_meaning(monkeypatch, topic, published):
    from datacapture.mapping import semantic
    read = []
    monkeypatch.setattr(semantic, "available", lambda: True)
    monkeypatch.setattr(semantic, "similarity",
                        lambda name, others: read.append(others[0]) or [0.45] * len(others))
    page = Page(OURS)
    go(page, YAML.replace("1 of 2", "1 of 1").replace(
        "  seen:", f"  topic: {topic}\n  words: 20\n  seen:"))
    page.show(OURS.replace("three days", "two long days"))
    assert go(page).published is published
    assert len(read[0].split()) <= 20


# --- too many changes ---------------------------------------------------------------

def changed(days_ago, event="yaml_changed", key="repo"):
    at = datetime.now(timezone.utc) - timedelta(days=days_ago)
    settings.FIXLOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with settings.FIXLOG_PATH.open("a", encoding="utf-8") as log:
        log.write(json.dumps({"at": at.isoformat(timespec="seconds"), "source": key,
                              "event": event}) + "\n")


def test_only_changes_of_this_source_in_the_last_month_count():
    for _ in range(3):
        changed(40), changed(5, key="other")
    changed(5), changed(4)
    assert change_guard.changes("repo") == 2
    changed(3, "source_disabled")               # a person switched it on again: from zero
    changed(2)
    assert change_guard.changes("repo") == 1


def test_the_eleventh_change_switches_the_source_off(capsys, monkeypatch):
    page = Page(NOW, OLD)
    go(page, YAML.replace('  seen: { "Repo rate": "1 of 2" }\n', ""),
       ask=lambda source, doubts: [])           # nobody knows which: held, no change
    path = settings.SOURCE_DIR / "repo.yaml"
    path.write_text("# my note\n" + YAML, encoding="utf-8")
    go(page)
    for _ in range(10):
        changed(1)

    from datacapture.mapping.places import Answer
    page.show(NOW, OLD, "<h2>Abroad</h2><p>In Japan the repo rate is 1%.</p>")
    result = go(page, ask=lambda source, doubts: [Answer(0, "the current one")])
    assert value(result) == "20"                # today's data is good and goes out
    assert "SOURCE_DISABLED" in result.codes
    text = path.read_text(encoding="utf-8")
    assert "enabled: false" in text and "# my note" in text and '"1 of 3"' in text
    assert not load_source(path).enabled

    from datacapture import cli
    monkeypatch.setattr(cli, "run_source", lambda *a, **k: pytest.fail("it must be skipped"))
    monkeypatch.setattr(cli, "_sources", lambda: {"repo": load_source(path)})
    assert cli.main(["run", "repo"]) == 0
    assert "disabled, skipped" in capsys.readouterr().out


def test_a_limit_of_zero_switches_nothing_off(monkeypatch):
    monkeypatch.setenv("MAX_YAML_CHANGES", "0")
    for _ in range(30):
        changed(1)
    assert change_guard.note_change("repo", "test") is None


# --- llm_dependency: high --------------------------------------------------------------

HIGH = YAML.replace("  sentences: { type: percent }\n", "").replace(
    '"Repo rate": "1 of 2" }', '"Repo rate": "1 of 2" }\n  aliases: { "key rate": "Repo rate" }'
) + "llm_dependency: high\n"


def by(claude):
    return lambda source, content: reader.read(source, content, claude)


def test_claude_reads_five_lines_above_and_below():
    lines = "".join(f"<p>line {n} here</p>" for n in range(1, 21))
    lines = lines.replace("line 10 here", "The KEY  RATE is 6.00% as of now")
    claude = Claude(("Repo rate", "6.00%", 0.98, "stated as current"))
    before = HIGH
    result = go(Page(lines), HIGH, read=by(claude))
    assert value(result) == "6.00"
    prompt = claude.asked[0][1]
    assert "line 5 here" in prompt and "line 15 here" in prompt
    assert "line 4 here" not in prompt and "line 16 here" not in prompt
    assert (settings.SOURCE_DIR / "repo.yaml").read_text(encoding="utf-8") == before
    assert not (settings.MEMORY_DIR / "repo.json").exists()     # nothing is compared


def test_a_table_row_is_one_line():
    page = Page("<table><tr><td>Repo rate</td><td>6.00%</td></tr>"
                "<tr><td>Bank rate</td><td>6.25%</td></tr></table>")
    parts, found = reader.excerpts(parse_source(HIGH, settings.SOURCE_DIR / "repo.yaml"),
                                   page.content)
    assert "| Repo rate | 6.00% |\n| Bank rate | 6.25% |" in parts[0]
    assert found == {"Repo rate"}


@pytest.mark.parametrize("figure, says", [
    (("Repo rate", "20%", 0.90, "two figures"), "only 90% sure"),
    (("Repo rate", "21%", 0.99, "sure"), "not in the text"),
    (("Repo rate", "0%", 0.99, "sure"), "not in the text"),       # a part of 20%
    (("Repo rate", "", 0.99, "only a forecast"), "no current figure"),
    (("Bank rate", "20%", 0.99, "another name"), "no current figure")])
def test_what_claude_says_is_checked(figure, says):
    result = go(Page(NOW, OLD), HIGH, read=by(Claude(figure)))
    assert result.outcome is Outcome.HELD_FOR_OPS and says in str(result.issues[0])


def test_a_name_that_is_not_there_costs_no_call():
    claude = Claude()
    result = go(Page("<p>Nothing today.</p>"), HIGH, read=by(claude))
    assert result.outcome is Outcome.HELD_FOR_OPS and not claude.asked


def test_without_a_key_it_is_held_and_says_why():
    result = go(Page(NOW), HIGH)
    assert result.outcome is Outcome.HELD_FOR_OPS and "Claude could not read" in str(result.issues)


@pytest.mark.parametrize("change", [
    ("shape: single", "shape: table"), ('  only: ["Repo rate"]\n', ""),
    ("llm_dependency: high", "llm_dependency: some")])
def test_high_is_only_for_named_single_figures(change):
    with pytest.raises(ConfigError):
        parse_source(HIGH.replace(*change), settings.SOURCE_DIR / "repo.yaml")

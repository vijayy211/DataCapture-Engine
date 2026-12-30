"""A run without any error can still read the wrong table. These are those runs."""
import pytest

from datacapture import settings
from datacapture.agents.reviewer import Verdict
from datacapture.config.loader import load_source
from datacapture.mapping.alike import alike
from datacapture.models import FetchResult, Outcome
from datacapture.pipeline import run_source
from datacapture.store import snapshot

YAML = '''key: funds
kind: text
fetch: { url: "https://example.test/" }
parse: { shape: table }
fields:
  - { target: "Scheme", source: "Scheme", required: true }
  - { target: "TER", source: "TER", required: true }
  - { target: "On", source: "Date", type: date }
validation: { min_rows: 1, unique_key: ["Scheme"] }
'''
HEAD = ["Scheme", "TER", "Date", "Plan"]
ROWS = [[f"Fund {c}", f"{n}.5%", "24-Dec-2026", "Direct"] for n, c in enumerate("ABCDE", 1)]


def page(rows=ROWS, head=HEAD, heading="Total Expense Ratio as on 24 Dec 2026",
         before="<p>Rates of all schemes</p>", after="<p>Source: the fund house</p>"):
    cells = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in [head, *rows])
    return f"<html><body><h2>{heading}</h2>{before}<table>{cells}</table>{after}</body></html>"


@pytest.fixture
def go(tmp_path, monkeypatch, notifier):
    path = tmp_path / "funds.yaml"
    path.write_text(YAML, encoding="utf-8")
    monkeypatch.setattr(settings, "SOURCE_DIR", tmp_path)

    def run(html, judge=None, **kw):
        asked = []

        def ask(source, content, rows, last, now, doubts):
            assert judge is not None, f"Claude was asked: {doubts}"
            asked.extend(doubts)
            return judge

        class Page:
            name = "page"

            def fetch(self, source, url, params=None):
                return FetchResult(source.key, url, 200, html.encode(), "page", 0.0)
        result = run_source(load_source(path), fetcher=Page(), notifier=notifier, judge=ask, **kw)
        result.asked = "; ".join(asked)
        return result
    run.path = path
    return run


def codes(result):
    return {i.code for i in result.issues}


def test_the_first_run_learns_and_asks_nobody(go):
    assert go(page()).outcome is Outcome.PUBLISHED
    learned = snapshot.load("funds")
    assert learned.header == HEAD and learned.kinds == {
        "Scheme": "text", "TER": "percent", "On": "date"}
    assert learned.around == ["Total Expense Ratio as on 24 Dec 2026", "Rates of all schemes",
                              "Source: the fund house"]


@pytest.mark.parametrize("today", [
    page(rows=[[r[0], "9.9%", "25-Dec-2026", r[3]] for r in ROWS]),
    page(heading="Total Expense Ratio as on 25 Jan 2027"),
    page(before="<p>Office closed on Monday</p>", after="<p>News: a new fund</p>"),
    page(rows=ROWS[::-1]).replace("<h2>", "<table><tr><td>Menu</td><td>Home</td></tr></table><h2>"),
    page(head=HEAD + ["AUM"], rows=[r + ["12"] for r in ROWS]),
], ids=["new values", "new date in the heading", "other text around", "moved", "one more column"])
def test_ordinary_change_is_published_without_claude(go, today):
    go(page())
    assert go(today).outcome is Outcome.PUBLISHED


@pytest.mark.parametrize("today, why", [
    (page(heading="Forecast of the Total Expense Ratio"), "the heading was"),
    (page(rows=[[r[0], r[2], r[2], r[3]] for r in ROWS]), "'TER' held a percent"),
    (page(rows=[[f"Bond {n}", *r[1:]] for n, r in enumerate(ROWS)]), "known Scheme values"),
], ids=["heading", "kind of value", "records"])
def test_other_data_in_the_same_shape_is_never_published_unseen(go, today, why):
    go(page())
    before = (settings.OUTPUT_DIR / "funds.csv").read_bytes()
    result = go(today, Verdict(False, "another table"))
    assert why in result.asked
    assert result.outcome is Outcome.HELD_FOR_OPS and "NOT_THE_SAME_DATA" in codes(result)
    assert (settings.OUTPUT_DIR / "funds.csv").read_bytes() == before


def test_most_column_names_gone_is_a_doubt_even_when_ours_are_all_found(go):
    go.path.write_text(YAML.replace('source: "Date"', 'source: "Date", synonyms: ["Day"]'),
                       encoding="utf-8")
    go(page())
    result = go(page(head=["Scheme", "TER", "Day", "Other"]), Verdict(False, "no"))
    assert "only 50% of the column names" in result.asked


def test_once_claude_accepts_a_change_the_next_run_is_free(go):
    go(page())
    new = page(heading="What our funds cost you")
    result = go(new, Verdict(True, "same table, new title"))
    assert result.outcome is Outcome.PUBLISHED and "PAGE_CHANGED" in codes(result)
    assert go(new).outcome is Outcome.PUBLISHED         # asking would fail the test


def test_without_claude_a_doubt_is_held(go):
    go(page())
    source = load_source(go.path)

    class Page:
        name = "page"

        def fetch(self, source, url, params=None):
            return FetchResult(source.key, url, 200, page(heading="Forecast").encode(), "p", 0.0)
    result = run_source(source, fetcher=Page())         # the real reviewer, LLM off
    assert result.outcome is Outcome.HELD_FOR_OPS and "LLM is off" in str(result.issues)


def test_a_list_that_is_new_every_day_says_so_in_the_yaml(go):
    go.path.write_text(YAML + "compare: { same_records: false }\n", encoding="utf-8")
    go(page())
    new = page(rows=[[f"Notice {n}", *r[1:]] for n, r in enumerate(ROWS)])
    assert go(new).outcome is Outcome.PUBLISHED


def test_hidden_text_is_not_remembered_as_context(go):
    go(page(before="<div style='display:none'><p>Session expired</p></div><p>Rates</p>"))
    assert snapshot.load("funds").around[:2] == ["Total Expense Ratio as on 24 Dec 2026", "Rates"]


def test_held_data_teaches_nothing(go):
    go(page())
    go(page(heading="Forecast"), Verdict(False, "no"))
    assert snapshot.load("funds").heading.startswith("Total Expense Ratio")


@pytest.mark.parametrize("a, b, same", [
    ("NAV as on 24-Dec-2026", "NAV as on 3 Jan 2027", True),
    ("Policy Rates", "Policy Rates", True),
    ("Current Day NAV", "Previous Day NAV", False),
    ("Fixed Deposit Rates", "Variable Deposit Rates", False),
    ("2026", "2025", False)])
def test_alike(a, b, same):
    assert (alike(a, b) >= 0.5) is same


def test_a_turning_word_beats_the_meaning_model(monkeypatch):
    from datacapture.mapping import semantic
    monkeypatch.setattr(semantic, "available", lambda: True)
    monkeypatch.setattr(semantic, "similarity", lambda name, others: [0.95] * len(others))
    assert alike("Cost of our funds", "Expense ratio") == 0.95
    assert alike("Current rates", "Previous rates") <= 0.4
    # Only a year: the model finds all years alike, so it is not asked.
    assert alike("2026", "2025") == 0


def test_small_words_are_not_compared():
    from datacapture.mapping.alike import SKIP_WORDS
    figure = {"skip": SKIP_WORDS, "meaning": False}         # as places.py calls it
    assert alike("The rate for all banks", "A rate of all the banks", **figure) == 1
    assert alike("The rate for all banks", "A rate of all the banks") < 1    # a table: every word
    # These can change what a figure means, so they must keep counting.
    for word in "is was be has could not or about from to by now".split():
        assert alike("Repo rate 6%", f"Repo rate {word} 6%", **figure) < 1
    assert alike("in the", "of a", **figure) == 0         # nothing else to compare


def test_the_model_never_removes_a_rename_suggestion(monkeypatch):
    from datacapture.mapping import semantic
    names = ["RBI Key Lending Rate"]
    monkeypatch.setattr(semantic, "similarity", lambda name, others: [0.29])
    assert semantic.closest("Policy Repo Rate", names)[0] >= 0.5
    monkeypatch.setattr(semantic, "similarity", lambda name, others: [0.95])
    assert semantic.closest("Policy Repo Rate", names) == [0.95]


@pytest.mark.parametrize("today, share", [
    ("The repo rate is 5.75% for all banks", 0),            # only the number
    ("The repo rate was 6.50% for all banks", 1),           # is -> was: 1 of 1 gone
    ("The repo rate could be 5.50% for all banks", 1),      # is -> could, be
    ("The repo rate was 6.50% for some lenders", 1 / 3),    # is, all, banks are gone
    ("The repo rate stays at 6.00% for all banks", 0),      # stays carries no turn
    ("The repo rate has been cut to 5.75% for all banks", 0),
    ("The repo rate is not 6.50% for all banks", 0)])       # added only: no swap
def test_a_swapped_word_that_carries_the_meaning(today, share):
    from datacapture.mapping.alike import turned
    assert turned("The repo rate is 6.00% for all banks", today)[0] == pytest.approx(share)

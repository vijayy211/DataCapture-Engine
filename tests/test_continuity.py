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
    assert turned("The repo rate is 6.00% for all banks", today).share == pytest.approx(share)


def test_every_word_of_the_dictionary_has_one_number():
    from datacapture.mapping.alike import SKIP_WORDS, TURN_GROUPS, TURN_NUMBERS
    assert sum(map(len, TURN_GROUPS.values())) == len(TURN_NUMBERS)
    assert not SKIP_WORDS & set(TURN_NUMBERS)
    assert len(set(TURN_NUMBERS.values())) == len(TURN_GROUPS)
    assert TURN_NUMBERS["today"] == TURN_NUMBERS["now"] != TURN_NUMBERS["yesterday"]
    assert len({TURN_NUMBERS[w] for w in ("is", "was", "will", "could", "not")}) == 5


@pytest.mark.parametrize("before, today, m, n, synonyms, swapped", [
    ("The rate is 6% for banks", "The rate was 5% for banks", 1, 1, 0, True),
    ("The rate is 6% for banks", "The rate was 5% for banks one year ago", 1, 2, 0, True),
    ("The rate is 6% for banks", "The rate was not 5% for banks", 1, 2, 0, True),
    # another word for the same: counted on neither side
    ("The rate now is 6% for banks", "The rate today is 5% for banks", 0, 0, 1, False),
    ("The latest rate is 6% for banks", "The new rate was 5% for banks", 1, 1, 1, True),
    # 4 against 5 is about the same number, 1 against 3 is not
    ("is now about unless", "was yesterday average until not", 4, 5, 0, True),
    ("The rate is 6%", "The rate was not expected at 5%", 1, 3, 0, False),
    # only added, only removed
    ("The rate is 6% for banks", "The rate is not 6% for banks", 0, 1, 0, False),
    ("The rate is now 6% for banks", "The rate is 6% for banks", 1, 0, 0, False)])
def test_the_dictionary_counts_meanings_not_words(before, today, m, n, synonyms, swapped):
    from datacapture.mapping.alike import turned
    found = turned(before, today)
    assert (found.m, found.n, len(found.synonyms), found.swapped) == (m, n, synonyms, swapped)
    assert set(found.before) == set(found.both) | set(found.gone)
    assert set(found.today) == set(found.both) | set(found.new)


def test_the_meaning_model_gets_the_words_around_the_figure():
    from datacapture.mapping.places import MAX_WORDS, Spot, topic_text, window
    before, after = [f"b{c}" for c in "abcdefghij" * 12], [f"c{c}" for c in "abcdefghij" * 12]
    spot = Spot("Repo Rate", "6.00%", "percent", "Bank news", [" ".join(before), " ".join(after)],
                sentence="Today the repo rate is at 6.00% for all.", before=1)
    left, middle, right = window(spot)
    assert middle == "repo rate is at 6.00%".split()
    assert len(left) + len(middle) + len(right) + 2 == MAX_WORDS and abs(len(left) - len(right)) <= 1
    assert left[-2:] == ["Today", "the"] and right[:2] == ["for", "all."]
    # Few words on one side: the other side may have the rest.
    short = Spot("Repo Rate", "6.00%", "percent", "", [" ".join(after * 2)], before=0,
                 sentence="The repo rate is 6.00% now.")
    left, middle, right = window(short)
    assert left == ["The"] and len(left) + len(middle) + len(right) == MAX_WORDS
    # A short text is not touched.
    small = Spot("Repo Rate", "6.00%", "percent", "News", ["One.", "Two."], sentence="Repo rate is 6.00%.")
    assert topic_text(small) == "news repo rate is one two"


@pytest.mark.parametrize("today, added", [
    ("The rate is 6% for banks one year ago", ["ago"]),
    ("The rate is not 6% for banks", ["not"]),
    ("The rate was not expected at 6% for banks", ["not", "expected"]),     # 1 against 3
    ("The rate is now 6% for banks", []),                                   # harmless
    ("The rate is 6% for banks after a review", []),
    ("The rate is 6% for banks in Nepal", []),                              # not in the dictionary
    ("The rate 6% for banks", [])])                                         # only removed
def test_a_word_that_was_only_added(today, added):
    from datacapture.mapping.alike import turned
    found = turned("The rate is 6% for banks", today)
    assert not found.swapped and [w for w in found.added if w != "was"] == added


def two_days(tmp_path, monkeypatch, day1, day2, order, period="", ask=None, right=0):
    """(day 1, where a person says which option is right, day 2 without Claude)."""
    from datetime import date

    from datacapture.config.loader import parse_source
    from datacapture.mapping import places
    from datacapture.parsers import periods, sentence_parser
    monkeypatch.setattr(settings, "MEMORY_DIR", tmp_path)
    monkeypatch.setattr(places.semantic, "available", lambda: False)
    monkeypatch.setattr(periods, "today", lambda: date(2026, 12, 31))
    source = parse_source(f"""
key: rise
name: x
kind: text
fetch: {{ url: "https://a.test/" }}
parse: {{ shape: single, sentences: {{ type: percent, find: {{ Inflation: {{ occurrence: after, len: 60 }} }} }} }}
match: {{ name: label, value: value, only: [Inflation], order: {str(order).lower()}, confidence: 80
          {", period: " + period if period else ""} }}
fields:
  - {{ target: Name, source: label, required: true }}
  - {{ target: Value, source: value, required: true }}
""", tmp_path / "rise.yaml")

    def rows(lines):
        page = "<html><body><h1>News</h1>" + "".join(f"<p>{x}</p>" for x in lines) + "</body></html>"
        return sentence_parser.parse(page.encode(), source.parse, "label", "value")
    first = places.resolve(source, rows(day1), lambda *_: [places.Answer(right)])
    places.save("rise", first.memory)
    return first, places.resolve(source, rows(day2), ask)


PERU = "<h1>World</h1><p>Inflation was 4.1% in Peru.</p><h1>News</h1>"
RISE = "Inflation in India increased to 6.27% in November from 6.09% in October."


@pytest.mark.parametrize("order, today, taken", [
    # the 1st of the two, wherever the sentence stands on the page
    (False, ["Inflation in India increased to 6.40% in December from 6.27% in November."], "6.40%"),
    (False, [PERU,
             "Inflation in India increased to 6.40% in December from 6.27% in November."], "6.40%"),
    (True, ["Inflation in India increased to 6.40% in December from 6.27% in November."], "6.40%"),
    # with order: true the page must have as many places as before
    (True, [PERU,
            "Inflation in India increased to 6.40% in December from 6.27% in November."], None),
    # the same words, but the 1st is the old one now
    (False, ["Inflation in India increased from 6.27% in November to 6.40% in December."], None),
    (True, ["Inflation in India increased from 6.27% in November to 6.40% in December."], None),
    # every other check still comes after the order
    (False, ["Inflation in India is not increased to 6.40% in December from 6.27% in November."], None),
    # a third figure: nobody knows which one is ours
    (False, ["Inflation in India increased to 6.40% in December from 6.27% in November and 6.1% in May."],
     None)])
def test_two_figures_in_one_sentence(tmp_path, monkeypatch, order, today, taken):
    first, found = two_days(tmp_path, monkeypatch, [RISE], today, order)
    assert (first.memory["Inflation"].nth, first.memory["Inflation"].among) == (1, 2)
    assert [r.get("value") for r in found.rows] == ([taken] if taken else [])


def test_a_memory_from_before_knows_no_turn():
    from datacapture.mapping.places import Spot, same_turn, traded
    old, new = Spot("a", "1%", "percent"), Spot("a", "2%", "percent", nth=2, among=2, lead="from")
    assert same_turn(old, new) and not traded(old, new)


LIST = "Inflation in India was 6.27% in November, 6.09% in October."
LATEST = "{ enabled: true, keyword: latest }"


@pytest.mark.parametrize("order", [True, False])
@pytest.mark.parametrize("period, today, taken", [
    ("", "Inflation in India was 6.27% in November, 6.40% in December.", "6.27%"),      # nobody notices
    ("{ enabled: false, keyword: latest }",
     "Inflation in India was 6.27% in November, 6.40% in December.", "6.27%"),
    (LATEST, "Inflation in India was 6.40% in December, 6.27% in November.", "6.40%"),
    (LATEST, "Inflation in India was 6.27% in November, 6.40% in December.", "6.40%"),
    (LATEST, "Inflation in India was 6.27% in November, 6.40% in December, 6.09% in October.", "6.40%"),
    ("{ Inflation: { enabled: true, keyword: latest } }",
     "Inflation in India was 6.27% in November, 6.40% in December.", "6.40%"),
    (LATEST, "Inflation in India was 6.40% in December, 6.5% in January 2027.", "6.40%"),   # a forecast
    (LATEST, "Inflation in India was 6.40% in December, 6.27%.", None),             # one has no date
    (LATEST, "Inflation in India was 5.9% in September, 6.09% in October.", None),  # older than last time
    ("{ enabled: true, keyword: November 2026 }",
     "Inflation in India was 6.40% in December, 6.27% in November.", "6.27%"),
    ("{ enabled: true, keyword: November 2026 }",
     "Inflation in India was 6.40% in December, 6.5% in January 2027.", None)])
def test_the_date_says_which_figure_is_ours(tmp_path, monkeypatch, order, period, today, taken):
    if order and today.count("%") == 3:
        taken = None                            # a figure more: the place is not certain
    first, found = two_days(tmp_path, monkeypatch, [LIST], [today], order, period)
    assert first.rows[0].get("value") == "6.27%"
    assert [r.get("value") for r in found.rows] == ([taken] if taken else [])
    assert not taken or not order or found.seen == {"Inflation": "1 of 2"}      # the place in the YAML does not move with the date


def test_the_oldest_and_a_page_with_a_sentence_per_month(tmp_path, monkeypatch):
    say = "Inflation in India was {} in {}.".format
    _, found = two_days(tmp_path, monkeypatch, [say("6.27%", "November")],
                        [say("6.27%", "November"), say("6.40%", "December")], False, LATEST)
    assert [r.get("value") for r in found.rows] == ["6.40%"]
    _, found = two_days(tmp_path, monkeypatch, [LIST],
                        ["Inflation in India was 6.09% in October, 6.27% in November."], False,
                        "{ enabled: true, keyword: oldest }", right=1)
    assert [r.get("value") for r in found.rows] == ["6.09%"]


def test_claude_sees_every_figure_of_the_sentence(tmp_path, monkeypatch):
    seen = []
    two_days(tmp_path, monkeypatch, [RISE],
             ["Inflation in India increased from 6.27% in November to 6.40% in December."], False,
             ask=lambda _, doubts: seen.extend(doubts) or ["no"])
    assert [o.value for o in seen[0].options] == ["6.27%", "6.40%"]


@pytest.mark.parametrize("text, dates", [
    ("6.27% in November, 6.09% in October", ["2026-11", "2026-10"]),
    ("in October 6.09%, in November 6.27%", ["2026-10", "2026-11"]),
    ("6.27% (Nov-26) vs 6.09% (Oct 2026)", ["2026-11", "2026-10"]),
    ("In 2026 it rose to 6.27% in November from 6.09% in October", ["2026-11", "2026-10"]),
    ("8.25% for FY 2024-25 and 8.15% for FY24", ["2024-04", "2023-04"]),
    ("8% in Q3 FY27, 7.8% in Q2 2026", ["2026-10", "2026-04"]),
    ("7.9% in the third quarter of 2026, 7.1% for July 2025 to September 2025", ["2026-07", "2025-07"]),
    ("5.5% on 05/12/2026, 5.75% on August 6, 2026", ["2026-12", "2026-08"]),
    ("5% in December 2024 from 4.8% in November", ["2024-12", "2024-11"]),
    ("6.27% in November, up from 6.09% a year ago", ["2026-11", "earlier"]),
    ("prices may rise 6% and march on by 5%", [None, None]),
    ("6.27% and 6.09% in October", [None, "2026-10"])])
def test_the_date_of_a_figure(monkeypatch, text, dates):
    import re
    from datetime import date

    from datacapture.parsers import periods
    monkeypatch.setattr(periods, "today", lambda: date(2026, 12, 31))
    found = periods.of_figures(text, [m.span() for m in re.finditer(r"\d[\d.]*%", text)])
    assert [str(p)[:7] if p else None for p in found] == dates
    assert all(p is None or periods.read(str(p)) == p for p in found)


@pytest.mark.parametrize("period", ["latest", "{ enabled: true, keyword: newest }", "{ keyword: latest }",
                                    "{ enabled: true, keyword: November }", "{ on: true }"])
def test_a_period_that_cannot_be_used(tmp_path, monkeypatch, period):
    from datacapture.config.loader import ConfigError
    with pytest.raises(ConfigError, match="match.period"):
        two_days(tmp_path, monkeypatch, [LIST], [LIST], False, period)

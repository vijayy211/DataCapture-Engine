"""The same name in several places on a page. Nothing is broken in any of these,
which is why no repair would run: the wrong number would simply be published.
"""
import json

import pytest

from datacapture import settings
from datacapture.config.loader import ConfigError, load_source, parse_source
from datacapture.mapping import places
from datacapture.models import FetchResult, Outcome
from datacapture.pipeline import run_source
from datacapture.repair import pick_row
from datacapture.store import config_writer

YAML = r'''# keep this comment
key: rates
kind: text
fetch:
  url: "https://example.test/"
parse:
  row_pattern: '^\|\s*(?P<label>[^|]*[A-Za-z][^|]*?)\s*\|\s*:?\s*(?P<value>[^|]*?)\s*\|$'
match:
  name: label
  value: value
fields:
  - { target: "Rate_Name", source: "label", required: true }
  - { target: "Rate_Text", source: "value", required: true }
validation:
  min_rows: 3
  unique_key: ["Rate_Name"]
'''
POLICY = [("Policy Repo Rate", "6.00%"), ("Standing Deposit Facility Rate", "5.75%"),
          ("Bank Rate", "6.25%"), ("Fixed Reverse Repo Rate", "3.35%")]
RATIOS = [("CRR", "3.00%"), ("SLR", "18.00%")]
MONEY = [("INR / 1 USD", "92.83"), ("Nifty 50", "25526.00 *")]


def table(heading, rows):
    return f"<h3>{heading}</h3><table>" + "".join(
        f"<tr><th>{n}</th><td>: {v}</td></tr>" for n, v in rows) + "</table>"


def page(*blocks):
    return "<html><body>" + "".join(blocks) + "</body></html>"


def with_repo(value, rows=POLICY):
    return [(n, value if n == "Policy Repo Rate" else v) for n, v in rows]


NORMAL = page(table("Policy Rates", POLICY), table("Reserve Ratios", RATIOS),
              table("Market", MONEY))


class Page:
    name = "page"

    def __init__(self, html):
        self.html = html

    def fetch(self, source, url, params=None):
        return FetchResult(source.key, url, 200, self.html.encode(), self.name, 0.0)


class Claude:
    """Answers with (option, confidence) per question and keeps the prompts."""
    model = "stub"

    def __init__(self, *answers, value=None):
        self.answers, self.value, self.prompts = answers, value, []

    def ask_json(self, key, system, prompt, schema):
        self.prompts.append(prompt)
        text = prompt.split("questions: ", 1)[1].split("\n\n`heading`")[0]
        out = []
        for q, (option, confidence) in zip(json.loads(text), self.answers):
            value = q["options"][option - 1]["value"] if option else ""
            out.append({"question": q["question"], "option": option,
                        "value": self.value or value, "confidence": confidence,
                        "reason": "because"})
        return {"answers": out}


@pytest.fixture
def go(tmp_path, monkeypatch, notifier):
    folder = tmp_path / "sources"
    folder.mkdir()
    path = folder / "rates.yaml"
    path.write_text(YAML, encoding="utf-8")
    monkeypatch.setattr(settings, "SOURCE_DIR", folder)
    monkeypatch.setenv("DC_AUTO_APPLY", "true")

    def run(html, claude=None, **kw):
        def ask(source, doubts):
            assert claude is not None, f"Claude was asked: {[d.why for d in doubts]}"
            return pick_row.ask(source, doubts, claude)
        return run_source(load_source(path), fetcher=Page(html), notifier=notifier,
                          ask=ask, **kw)
    run.path = path
    return run


def rates(result):
    return {r["Rate_Name"]: r["Rate_Text"] for r in result.rows}


def codes(result):
    return {i.code for i in result.issues}


# --- found once -----------------------------------------------------------

def test_found_once_is_taken_only_when_it_reads_like_last_time(go):
    assert go(NORMAL).outcome is Outcome.PUBLISHED
    moved = page(table("Something New", with_repo("9.00%")), table("Reserve Ratios", RATIOS),
                 table("Market", MONEY))
    claude = Claude(*[(1, 0.6)] * 4)
    assert go(moved, claude).outcome is Outcome.HELD_FOR_OPS
    assert "does not read like ours: 9.00% under 'Something New'" in claude.prompts[0]
    assert len(claude.prompts) == 1                         # one call for all four names
    same_place = page(table("Policy Rates", with_repo("9.00%")), table("Reserve Ratios", RATIOS),
                      table("Market", MONEY))
    assert rates(go(same_place))["Policy Repo Rate"] == "9.00%"     # a call would fail the test


def test_found_once_but_a_percentage_became_a_plain_number_asks_claude(go):
    go(NORMAL)
    html = page(table("Policy Rates", with_repo("1,250")), table("Reserve Ratios", RATIOS),
                table("Market", MONEY))
    result = go(html, Claude((1, 0.60)))
    assert result.outcome is Outcome.HELD_FOR_OPS and "MATCH_UNSURE" in codes(result)


def test_a_sentence_about_the_rate_is_never_a_row(go):
    go(NORMAL)
    html = NORMAL.replace("</body>", "<p>Policy Repo Rate can be 7% after one month</p></body>")
    assert rates(go(html))["Policy Repo Rate"] == "6.00%"


def test_ours_is_gone_and_a_wrong_one_is_left_alone_on_a_fixed_page(go):
    """The only one, once as before, a percentage as before. And still not ours."""
    go(NORMAL)
    alone = page(table("Highlights", [("Policy Repo Rate", "20%"), ("Growth", "7%")]),
                 table("Policy Rates", POLICY[1:]), table("Reserve Ratios", RATIOS),
                 table("Market", MONEY))
    assert go(alone, Claude((0, 0.99))).outcome is Outcome.HELD_FOR_OPS
    assert places.load("rates")["Policy Repo Rate"].heading == "Policy Rates"


# --- found several times --------------------------------------------------

HIGHLIGHTS = table("Highlights", [("Policy Repo Rate", "20%"), ("Fixed Reverse Repo Rate", "20%")])


TWICE = page(HIGHLIGHTS, table("Policy Rates", with_repo("5.00%")),
             table("Reserve Ratios", RATIOS), table("Market", MONEY))


def test_found_more_often_than_last_time_goes_straight_to_claude(go):
    """However clear the scores are: the count no longer matches."""
    go(NORMAL)
    claude = Claude((1, 0.97), (1, 0.97))
    result = go(TWICE, claude)
    assert result.outcome is Outcome.PUBLISHED and len(claude.prompts) == 1
    assert "2 time(s) on the page, 1 time(s) before" in claude.prompts[0]
    assert rates(result)["Policy Repo Rate"] == "5.00%"
    assert len(result.rows) == 8 and "DUPLICATE_KEY" not in codes(result)


def test_count_and_order_are_kept_in_the_yaml_and_the_next_run_is_free(go):
    go(NORMAL)
    go(TWICE, Claude((1, 0.97), (1, 0.97)))
    assert load_source(go.path).match.seen == {
        "Policy Repo Rate": "2 of 2", "Fixed Reverse Repo Rate": "2 of 2"}
    assert "# keep this comment" in go.path.read_text(encoding="utf-8")
    result = go(TWICE.replace("5.00%", "5.25%"))
    assert result.outcome is Outcome.PUBLISHED
    assert rates(result)["Policy Repo Rate"] == "5.25%"
    assert any("still number 2" in n for n in result.notes)


def test_found_less_often_than_last_time_asks_claude_too(go):
    go(NORMAL)
    go(TWICE, Claude((1, 0.97), (1, 0.97)))
    claude = Claude((1, 0.97), (1, 0.97))
    result = go(NORMAL, claude)
    assert result.outcome is Outcome.PUBLISHED and len(claude.prompts) == 1
    assert set(load_source(go.path).match.seen.values()) == {"1 of 1"}


def test_same_count_but_the_two_tables_changed_places_asks_claude(go):
    """Order alone would now take the 20%."""
    go(NORMAL)
    go(TWICE, Claude((1, 0.97), (1, 0.97)))
    swapped = page(table("Policy Rates", with_repo("5.00%")), HIGHLIGHTS,
                   table("Reserve Ratios", RATIOS), table("Market", MONEY))
    claude = Claude((1, 0.97), (1, 0.97))
    result = go(swapped, claude)
    assert "place 2 no longer reads like last time" in claude.prompts[0]
    assert rates(result)["Policy Repo Rate"] == "5.00%"


def test_the_yaml_settles_a_first_run_without_claude(go):
    go.path.write_text(YAML.replace("  value: value\n", """  value: value
  seen: { "Policy Repo Rate": "2 of 2", "Fixed Reverse Repo Rate": "2 of 2" }
"""), encoding="utf-8")
    assert rates(go(TWICE))["Policy Repo Rate"] == "5.00%"


def test_only_the_names_asked_for_and_a_missing_one_is_held(go):
    def only(names):
        go.path.write_text(YAML.replace("  value: value\n", f"  value: value\n  only: {names}\n")
                           .replace("min_rows: 3", "min_rows: 1"), encoding="utf-8")
    only('["Policy Repo Rate", "SLR"]')
    assert rates(go(NORMAL)) == {"Policy Repo Rate": "6.00%", "SLR": "18.00%"}
    only('["Policy Repo Rate", "No Such Rate"]')
    result = go(NORMAL)
    assert result.outcome is Outcome.HELD_FOR_OPS and "No Such Rate" in str(result.issues[-1])


def test_an_old_figure_close_to_last_time_scores_lower(go):
    """Why history must not choose: the stale number IS the closest one."""
    go(NORMAL)
    claude = Claude((1, 0.97))              # options are sorted best score first
    html = page(table("Previous Rates", [("Policy Repo Rate", "6.00%"), ("Growth", "7%")]),
                table("Policy Rates", with_repo("5.75%")), table("Reserve Ratios", RATIOS),
                table("Market", MONEY))
    assert rates(go(html, claude))["Policy Repo Rate"] == "5.75%"


# Both places changed: heading gone, neighbours gone.
UNCLEAR = page(table("Table A", [("Policy Repo Rate", "20%")]),
               table("Table B", [("Policy Repo Rate", "5.00%")]),
               table("Other", POLICY[1:]), table("Reserve Ratios", RATIOS),
               table("Market", MONEY))


def test_no_clear_winner_asks_claude_once_and_then_remembers(go):
    go(NORMAL)
    claude = Claude(*[(1, 0.99)] * 5)
    result = go(UNCLEAR, claude)            # options are sorted best score first
    assert result.outcome is Outcome.PUBLISHED and len(claude.prompts) == 1
    chosen = rates(result)["Policy Repo Rate"]
    assert "MATCH_CHANGED" in codes(result)
    assert rates(go(UNCLEAR.replace("Table A</h3>", "Table A</h3><p>x</p>")))[
        "Policy Repo Rate"] == chosen       # a call would fail the test


def test_an_unsure_claude_holds_the_data_and_the_old_csv_stays(go):
    go(NORMAL)
    csv = settings.OUTPUT_DIR / "rates.csv"
    before = csv.read_bytes()
    result = go(UNCLEAR, Claude((1, 0.90)))
    assert result.outcome is Outcome.HELD_FOR_OPS and csv.read_bytes() == before
    assert places.load("rates")["Policy Repo Rate"].value == "6.00%"


def test_claude_cannot_make_up_a_value(go):
    go(NORMAL)
    result = go(UNCLEAR, Claude((1, 0.99), value="6.10%"))
    assert result.outcome is Outcome.HELD_FOR_OPS


def test_a_big_jump_in_a_percentage_is_not_taken_on_score_alone(go):
    go(NORMAL)
    go(TWICE, Claude((1, 0.97), (1, 0.97)))
    claude = Claude((0, 0.99))
    result = go(TWICE.replace("5.00%", "60.0%"), claude)
    assert result.outcome is Outcome.HELD_FOR_OPS and "a big jump" in claude.prompts[0]


def test_a_plain_number_may_move_as_it_likes(go):
    """The closeness rule is for percentages and ratios only."""
    go(NORMAL)
    html = NORMAL.replace("92.83", "140.00")
    assert rates(go(html))["INR / 1 USD"] == "140.00"


def test_twice_on_the_very_first_run_asks_claude(go):
    html = page(HIGHLIGHTS, table("Policy Rates", POLICY), table("Reserve Ratios", RATIOS))
    assert go(html, Claude((2, 0.99), (2, 0.99))).outcome is Outcome.PUBLISHED


def test_a_person_can_name_the_heading_in_the_yaml(go):
    go(NORMAL)
    go.path.write_text(YAML.replace(
        "  value: value\n", '  value: value\n  under: { "Policy Repo Rate": "Table B" }\n'),
        encoding="utf-8")
    claude = Claude(*[(1, 0.99)] * 5)       # for the other names, which moved too
    assert rates(go(UNCLEAR, claude))["Policy Repo Rate"] == "5.00%"
    assert '"name": "Policy Repo Rate",\n  "problem"' not in claude.prompts[0]


# --- the name is gone -----------------------------------------------------

def renamed(name, value="6.00%"):
    return page(table("Policy Rates", [(name, value), *POLICY[1:]]),
                table("Reserve Ratios", RATIOS), table("Market", MONEY))


def test_a_rename_is_confirmed_once_and_kept_in_the_yaml(go):
    go(NORMAL)
    html = renamed("RBI Key Lending Rate", "5.75%")
    result = go(html, Claude((1, 0.99)))
    assert result.outcome is Outcome.PUBLISHED
    assert rates(result)["Policy Repo Rate"] == "5.75%"
    assert "RBI Key Lending Rate" not in rates(result)
    assert load_source(go.path).match.aliases == {"RBI Key Lending Rate": "Policy Repo Rate"}
    assert "# keep this comment" in go.path.read_text(encoding="utf-8")
    assert rates(go(html))["Policy Repo Rate"] == "5.75%"       # no call this time


def test_another_rate_in_the_same_row_is_not_a_rename(go):
    go(NORMAL)
    html = renamed("Variable Repo Rate", "5.10%")
    result = go(html, Claude((0, 0.99)))
    assert result.outcome is Outcome.PUBLISHED
    assert "Policy Repo Rate" not in rates(result)
    assert rates(result)["Variable Repo Rate"] == "5.10%"


def test_a_different_number_in_the_name_is_a_different_item(go):
    bonds = [("6.20% GS 2029", "6.84%"), ("6.53% GS 2031", "7.12%")]
    go(page(table("Policy Rates", POLICY), table("Bonds", bonds)))
    result = go(page(table("Policy Rates", POLICY),
                     table("Bonds", [("6.33% GS 2035", "6.90%"), bonds[1]])))
    assert result.outcome is Outcome.PUBLISHED and rates(result)["6.33% GS 2035"] == "6.90%"


def test_an_unconfirmed_rename_is_held(go):
    go(NORMAL)
    result = go(renamed("RBI Key Lending Rate"), Claude((1, 0.70)))
    assert result.outcome is Outcome.HELD_FOR_OPS
    assert load_source(go.path).match.aliases == {}


def test_a_dry_run_learns_and_writes_nothing(go):
    go(NORMAL, write_output=False)
    assert places.load("rates") == {}


# --- the small parts ------------------------------------------------------

@pytest.mark.parametrize("name, value, kind", [
    ("Repo", "6.00%", "percent"), ("Base", "8.40% - 10.00%", "percent"),
    ("T-bill", "-%*", "percent"), ("Debt ratio", "1.25", "ratio"), ("Mix", "3:1", "ratio"),
    ("USD", "92.8311", "number"), ("Nifty", "25,526.00 *", "number"),
    ("Date", "22-Dec-2026", "date"), ("Note", "see below", "text"), ("Gone", "-", "blank")])
def test_the_kind_of_value_is_read_off_the_value(name, value, kind):
    assert places.kind_of(name, value) == kind


@pytest.mark.parametrize("block, expected", [
    ("match:\n  name: label\n  value: value\n", {"New": "Old"}),
    ("match: { name: label, value: value }\n", {"New": "Old"}),
    ("match:\n  name: label\n  value: value\n  aliases: {}\n", {"New": "Old"}),
    ("match:\n  name: label\n  value: value\n  aliases: { \"A\": \"B\" }\n", {"New": "Old", "A": "B"}),
    ("match:\n  name: label\n  value: value\n  aliases:\n    \"A\": \"B\"\n", {"New": "Old", "A": "B"}),
])
def test_an_alias_is_written_whatever_the_block_looks_like(block, expected, tmp_path):
    text = YAML.replace("match:\n  name: label\n  value: value\n", block)
    source = parse_source(config_writer.with_alias(text, "New", "Old"), tmp_path / "rates.yaml")
    assert source.match.aliases == expected


@pytest.mark.parametrize("old, new, why", [
    ("name: label", "name: nope", "not a named group"),
    ("kind: text", "kind: json_api", "only for kind 'text'")])
def test_a_wrong_match_block_does_not_load(old, new, why, tmp_path):
    with pytest.raises(ConfigError, match=why):
        parse_source(YAML.replace(old, new), tmp_path / "rates.yaml")


@pytest.mark.parametrize("row, around", [
    (0, ["B", "C"]), (1, ["A", "C", "D"]), (2, ["A", "B", "D", "E"]), (4, ["C", "D"])])
def test_neighbours_are_two_above_and_two_below_in_the_same_table(tmp_path, row, around):
    from datacapture.parsers.registry import parse
    source = parse_source(YAML, tmp_path / "rates.yaml")
    html = page(table("Before", [("X", "1%")]), table("Ours", [(n, "2%") for n in "ABCDE"]),
                table("After", [("Y", "3%")]))
    memory = places.resolve(source, parse(source.kind, html.encode(), source.parse)).memory
    assert memory["ABCDE"[row]].neighbours == around


# --- match.order: does the place on the page matter? -------------------------------

HIGH = table("Highlights", [("Policy Repo Rate", "20%"), ("Growth", "7%")])
OURS_1ST = page(table("Policy Rates", POLICY), HIGH, table("Market", MONEY))
OURS_2ND = page(HIGH, table("Policy Rates", with_repo("5.75%")), table("Market", MONEY))


def with_order(go, text):
    go.path.write_text(YAML.replace("  value: value\n", '  value: value\n  seen: { "Policy Repo Rate": '
                                    f'"1 of 2" }}\n  order: {text}\n', 1), encoding="utf-8")


@pytest.mark.parametrize("text", ["true", '{ "Policy Repo Rate": true }', '{ "Bank Rate": false }'])
def test_order_true_a_moved_place_goes_to_claude(go, text):
    with_order(go, text)
    assert rates(go(OURS_1ST))["Policy Repo Rate"] == "6.00%"
    claude = Claude((1, 0.99))
    assert rates(go(OURS_2ND, claude))["Policy Repo Rate"] == "5.75%" and claude.prompts


@pytest.mark.parametrize("text", ["false", '{ "Policy Repo Rate": false }'])
def test_order_false_a_moved_place_is_found_without_claude(go, text):
    with_order(go, text)
    go(OURS_1ST)
    before = go.path.read_bytes()
    for html, value in ((OURS_2ND, "5.75%"), (OURS_1ST, "6.00%"), (OURS_2ND, "5.75%")):
        assert rates(go(html))["Policy Repo Rate"] == value     # a call would fail the test
    assert go.path.read_bytes() == before       # and the YAML is not rewritten every day


def test_order_false_ignores_the_count_but_not_the_surroundings(go):
    with_order(go, "false")
    go(OURS_1ST)
    more = page(table("Policy Rates", POLICY), HIGH, table("Old", [("Policy Repo Rate", "7%")]))
    assert go(more).outcome is not Outcome.HELD_FOR_OPS         # a call would fail the test
    gone = page(table("One", [("Policy Repo Rate", "20%")]), table("Two", [("Policy Repo Rate", "5%")]),
                table("Market", MONEY))
    asked = Claude((1, 0.5))
    assert go(gone, asked).outcome is Outcome.HELD_FOR_OPS
    assert '"order_matters": false' in asked.prompts[0]


def test_the_wish_of_the_user_reaches_claude_and_changes_nothing_else(go):
    prompts, results = [], []
    plain = go.path.read_text(encoding="utf-8")
    for wish in ("", 'data_requirement: "The rate of India, not of Japan"\n'):
        settings.MEMORY_DIR.joinpath("rates.json").unlink(missing_ok=True)
        go.path.write_text(plain + wish, encoding="utf-8")
        with_order_text = go.path.read_text(encoding="utf-8")
        go(NORMAL)                                      # a call would fail the test
        assert go.path.read_text(encoding="utf-8") == with_order_text
        asked = Claude((1, 0.5))
        results.append(go(page(table("Policy Rates", with_repo("1,250")),
                               table("Reserve Ratios", RATIOS), table("Market", MONEY)), asked))
        prompts.append(asked.prompts[0])
    old, new = prompts
    assert "The rate of India, not of Japan" in new and "request" not in old
    start, end = new.index("what the user asked for"), new.index("questions: ")
    assert new[:start] + new[end:] == old               # not a letter more
    assert results[0].outcome is results[1].outcome is Outcome.HELD_FOR_OPS


def test_order_false_never_picks_between_two_that_read_alike(go):
    with_order(go, "false")
    go(OURS_1ST)
    twins = page(table("Policy Rates", POLICY), table("Policy Rates", with_repo("5.75%")),
                 table("Market", MONEY))
    asked = Claude(*[(1, 0.5)] * 4)
    assert go(twins, asked).outcome is Outcome.HELD_FOR_OPS
    assert "read almost alike" in asked.prompts[0]


@pytest.mark.parametrize("text", ["maybe", '{ "Policy Repo Rate": 2 }'])
def test_a_wrong_order_does_not_load(go, text):
    with_order(go, text)
    with pytest.raises(ConfigError, match="match.order"):
        load_source(go.path)

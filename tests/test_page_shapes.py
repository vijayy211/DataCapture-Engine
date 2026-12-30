"""parse.shape: a page is a table, or single figures. Rules: docs/ARCHITECTURE.md, 5.

The difficult page is samples/complex_page.html, which `run.bat demo-ceo` shows too.
Its changed versions are in page_cases.py.
"""
import sys
from pathlib import Path

import pytest

from datacapture import settings
from datacapture.config.loader import ConfigError, load_source, parse_source
from datacapture.models import (FetchResult, FieldSpec, FieldType, Outcome, ParseSpec)
from datacapture.parsers import table_parser, text_parser
from datacapture.pipeline import run_source
from datacapture.repair.chain import default_chain
from datacapture.repair.config_heal import ConfigHealer
from datacapture.repair.slm_repair import SlmRepairer
from datacapture.repair.synonym_repair import SynonymRepairer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import page_cases as demo  # noqa: E402

CASES = {name.split()[0]: (key, page) for name, key, page in demo.CASES}
COLUMNS = (FieldSpec("Name", "Scheme"), FieldSpec("NAV", "NAV", FieldType.DECIMAL),
           FieldSpec("Date", "Date", FieldType.DATE))
HEAD = ["Scheme", "NAV", "Date"]


def html(*rows, before=""):
    def row(cells):
        if isinstance(cells, str):
            return f"<tr><td colspan='3'>{cells}</td></tr>"
        return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    return f"{before}<table>{''.join(map(row, rows))}</table>"


def read(*blocks, columns=COLUMNS, **spec):
    page = f"<html><body>{''.join(blocks)}</body></html>".encode()
    return table_parser.read(page, ParseSpec(shape="table", columns=columns, **spec))


def names(reading):
    return [r.get("Scheme") for r in reading.rows]


A, B, C = (["Fund A", "10.5", "24-Dec-2026"], ["Fund B", "11.5", "24-Dec-2026"],
           ["Fund C", "12.5", "24-Dec-2026"])


# --- the header, and where the data ends -------------------------------------

def test_header_is_found_below_a_title_and_without_th():
    assert names(read(html("Daily NAV report", HEAD, A, B))) == ["Fund A", "Fund B"]


def test_data_ends_at_a_footnote_and_at_another_header():
    office = ["Office", "Phone", "Opened"], ["Mumbai", "222", "01-Jan-2020"]
    reading = read(html(HEAD, A, B, "* declared by 11 pm", *office))
    assert names(reading) == ["Fund A", "Fund B"] and not reading.warnings


def test_an_unreadable_value_is_left_empty_and_the_table_goes_on():
    reading = read(html(HEAD, A, ["Fund B", "See note 1", "24-Dec-2026"], C))
    assert names(reading) == ["Fund A", "Fund B", "Fund C"]
    assert reading.rows[1].get("NAV") == "" and "See note 1" in reading.warnings[0]


def test_a_total_is_not_a_record_but_a_fund_called_total_is():
    reading = read(html(HEAD, ["Total Return Fund", "9.1", "24-Dec-2026"], A,
                        ["Grand Total", "19.6", ""]))
    assert names(reading) == ["Total Return Fund", "Fund A"]


def test_rows_left_out_below_a_doubtful_end_are_reported():
    two = COLUMNS[:2]
    reading = read(html(HEAD[:2], A[:2], "Debt", ["Fund B", "Suspended"], C[:2]), columns=two)
    assert names(reading) == ["Fund A"] and "1 row(s) below" in reading.warnings[0]


def test_a_second_table_glued_on_without_a_gap_is_at_least_reported():
    """With ONE number column 'Office, Phone' reads like a fund whose value is
    missing. A known limit: the rows are taken, so there must be a warning."""
    reading = read(html(HEAD[:2], A[:2], ["Office", "Phone"], ["Mumbai", "222"]),
                   columns=COLUMNS[:2])
    assert len(reading.rows) == 3 and "'Phone' is not a valid NAV" in reading.warnings[0]


def test_header_and_rows_in_two_tables_as_scrolling_grids_do():
    assert names(read(html(HEAD), html(A, B))) == ["Fund A", "Fund B"]


def test_two_columns_with_one_name_answer_to_neither():
    reading = read(html(["Scheme", "NAV", "NAV", "Date"], ["Fund A", "1", "2", "24-Dec-2026"]))
    assert reading.rows[0].get("NAV") is None and reading.rows[0].get("NAV (2)") == "2"


# --- which table ---------------------------------------------------------------

def test_a_category_title_with_the_header_again_is_still_the_same_table():
    assert names(read(html("Equity", HEAD, A, B, "Debt", HEAD, C))) == [
        "Fund A", "Fund B", "Fund C"]


def test_the_same_records_again_under_another_title_are_never_mixed():
    page = html("Today", HEAD, A, B, "Previous day", HEAD, A, B)
    with pytest.raises(table_parser.TableError, match="2 tables"):
        read(page)
    assert len(read(page, heading="Today").rows) == 2


def test_the_heading_decides_between_equal_tables():
    page = html(HEAD, A, before="<h2>Previous NAV</h2>"), html(HEAD, B, before="<h2>NAV</h2>")
    assert names(read(*page, heading="NAV")) == ["Fund B"]
    assert names(read(*page, heading="Previous")) == ["Fund A"]
    with pytest.raises(table_parser.TableError, match="no matching table under"):
        read(*page, heading="Closing")


# --- the config -----------------------------------------------------------------

@pytest.mark.parametrize("change, message", [
    (("shape: table", "shape: grid"), "not one of"),
    (("shape: table", "shape: table\n  row_pattern: '(?P<a>x)'"), "remove parse.row_pattern"),
    (("shape: table", "shape: single"), "only for parse.shape 'table'"),
    (("kind: text", "kind: json_api"), "only for kind 'text'"),
])
def test_a_contradicting_yaml_does_not_load(change, message):
    text = (ROOT / "samples/sample_table.yaml").read_text(encoding="utf-8")
    with pytest.raises(ConfigError, match=message):
        parse_source(text.replace(*change), Path("x.yaml"))


def test_single_needs_match_and_brings_its_own_row_pattern():
    text = (ROOT / "samples/sample_single.yaml").read_text(encoding="utf-8")
    assert "label" in parse_source(text, Path("x.yaml")).parse.row_pattern
    with pytest.raises(ConfigError, match="needs a match"):
        parse_source(text.replace("match:\n  name: label\n  value: value\n", ""), Path("x.yaml"))


def test_single_skips_a_row_of_column_names():
    spec = ParseSpec(shape="single", row_pattern=r"^\| (?P<label>[^|]+) \| (?P<value>[^|]+) \|$")
    page = (b"<table><tr><th>Regular</th><th>Direct</th></tr>"
            b"<tr><th>Repo</th><td>6%</td></tr></table>")
    assert [r.get("label") for r in text_parser.parse(page, spec)] == ["Repo"]


# --- the difficult page, end to end ----------------------------------------------

class Model:
    """Stands in for Claude and counts how often it was needed."""
    model = "stub"

    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    def ask_json(self, key, system, prompt, schema):
        self.prompts.append(prompt)
        return self.answers.pop(0)


@pytest.fixture
def run(tmp_path, monkeypatch, notifier):
    monkeypatch.setattr(settings, "SOURCE_DIR", tmp_path)
    monkeypatch.setenv("DC_AUTO_APPLY", "true")

    def go(case, model=None):
        key, broken = CASES[case]
        path = tmp_path / f"{key}.yaml"
        path.write_text((ROOT / "samples" / path.name).read_text(encoding="utf-8")
                        .replace("{port}", "1"), encoding="utf-8")
        model = model or Model()
        slm, healer = SlmRepairer(model), ConfigHealer(client=model)
        slm.enabled = healer.enabled = True

        class Page:
            name = "page"

            def fetch(self, source, url, params=None):
                return FetchResult(source.key, url, 200, self.html.encode(), "page", 0.0)
        page = Page()
        for page.html in (demo.PAGE, broken):
            result = run_source(load_source(path), fetcher=page, notifier=notifier,
                                repairers=[SynonymRepairer(), slm], healer=healer)
        result.yaml, result.model = path.read_text(encoding="utf-8"), model
        return result
    return go


@pytest.mark.parametrize("case", ["table-1", "table-2", "table-3", "single-1"])
def test_these_need_no_model(run, case):
    result = run(case)
    assert result.outcome is Outcome.PUBLISHED and not result.model.prompts
    assert demo.wrong(result.source_key, result.rows) == []


def test_one_unknown_column_goes_to_the_model_as_a_column_question(run):
    result = run("table-4", Model({"columns": [{
        "column": "NAV", "locator": "Price per Unit", "confidence": 0.97, "reason": "r"}]}))
    assert result.outcome is Outcome.PUBLISHED and result.repaired_by == "slm"
    assert demo.wrong("sample_table", result.rows) == []
    assert 'source: "Price per Unit"' in result.yaml


def test_rows_are_read_again_once_the_only_number_column_is_known(run):
    """Until NAV is found nothing says where this table ends."""
    page = html(["Scheme Name", "Scheme Code", "NAV (Rs.)"], *([f"Fund {n}", f"A{n}", "10.5"] for n in range(12)), "* a note",
                ["Office", "Pin", "Phone"], ["Mumbai", "400001", "222"])
    text = (ROOT / "samples/sample_table.yaml").read_text(encoding="utf-8")
    keep = [l for l in text.splitlines() if not any(
        w in l for w in ("AMC", "TER_", "expense", "NAV_Date", "heading"))]
    small = "\n".join(keep).replace("min_rows: 6", "min_rows: 1")
    path = settings.SOURCE_DIR / "sample_table.yaml"
    path.write_text(small, encoding="utf-8")
    slm = SlmRepairer(Model({"columns": [{"column": "NAV", "locator": "Price", "confidence": 1,
                                          "reason": "r"}]}))
    slm.enabled = True

    class Page:
        name = "page"

        def fetch(self, source, url, params=None):
            body = page.replace("NAV (Rs.)", "Price").encode()
            return FetchResult(source.key, url, 200, body, "page", 0.0)
    result = run_source(load_source(path), fetcher=Page(), repairers=[slm])
    assert [r["Code"] for r in result.rows] == [f"A{n}" for n in range(12)]


def test_a_renamed_heading_goes_to_the_model_which_sees_all_tables(run):
    result = run("table-6", Model({"diagnosis": "d", "edits": [{
        "path": "parse.heading", "value": "Scheme Prices", "confidence": 0.96, "reason": "r"}]}))
    assert result.outcome is Outcome.PUBLISHED and demo.wrong("sample_table", result.rows) == []
    assert "Expense Ratio (%) Regular" in result.model.prompts[0]
    assert 'heading: "Scheme Prices"' in result.yaml


def test_a_table_that_is_gone_is_held_and_the_yaml_stays(run):
    result = run("table-7", Model({"diagnosis": "not published yet", "edits": []}))
    assert result.outcome is Outcome.HELD_FOR_OPS and result.rows == []
    assert "TABLE_NOT_FOUND" in {i.code for i in result.issues}
    assert 'heading: "Daily NAV"' in result.yaml and result.capture_path


def test_the_default_chain_is_the_one_tested_here():
    assert [type(r) for r in default_chain()] == [SynonymRepairer, SlmRepairer]

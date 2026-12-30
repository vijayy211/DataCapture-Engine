"""Output formats, and the values that do not stand in the row itself."""
import json
from pathlib import Path

import pytest

from datacapture import settings
from datacapture.config.loader import ConfigError, load_all, parse_source
from datacapture.models import FetchResult, Outcome
from datacapture.pipeline import fetch_rows, run_source
from datacapture.store import output
from datacapture.templating import with_secrets

BASE = '''key: x
kind: %s
fetch: { url: "https://example.test/" }
%s
fields:
%s
'''


def source(fields, kind="json_api", rest=""):
    return parse_source(BASE % (kind, rest, "\n".join(f"  - {{ {f} }}" for f in fields)),
                        Path("x.yaml"))


class Serve:
    name = "serve"

    def __init__(self, *bodies):
        self.bodies, self.asked = list(bodies), []

    def fetch(self, source, url, params=None):
        self.asked.append((dict(params or {}), source.fetch.body))
        body = self.bodies.pop(0) if len(self.bodies) > 1 else self.bodies[0]
        body = body if isinstance(body, (str, bytes)) else json.dumps(body)
        return FetchResult(source.key, url, 200, body if isinstance(body, bytes)
                           else body.encode(), "serve", 0.0)


def rows(src, *bodies):
    (settings.MEMORY_DIR / "x.page.json").unlink(missing_ok=True)       # each a first run
    result = run_source(src, fetcher=Serve(*bodies))
    assert result.outcome is Outcome.PUBLISHED, result.issues
    return result.rows


N, V = 'target: "N", source: "n"', 'target: "V", source: "v", type: decimal'


@pytest.mark.parametrize("fmt", ["csv", "xlsx", "json"])
def test_every_format_can_be_read_back(fmt):
    src = source([N, V + ", max_null_ratio: 1.0",
                  'target: "D", source: "d", type: date, max_null_ratio: 1.0'], rest=f"output: {{ format: {fmt}, file: my_file }}")
    rows(src, [{"n": "=1+1", "v": "1.50", "d": "2026-12-24"}, {"n": "b", "v": None, "d": None}])
    assert (settings.OUTPUT_DIR / f"my_file.{fmt}").exists()
    first, second = output.read_last(src)
    assert first["N"] == "=1+1" and float(first["V"]) == 1.5 and first["D"] == "2026-12-24"
    assert second["V"] == "" and second["N"] == "b"


@pytest.mark.parametrize("block", ["format: pdf", "file: ../secret", "file: C:\\\\x"])
def test_a_wrong_output_block_does_not_load(block):
    with pytest.raises(ConfigError, match="output"):
        source([N], rest="output: { " + block + " }")


def test_two_sources_may_not_write_one_file(tmp_path):
    for key in ("a", "b"):
        (tmp_path / f"{key}.yaml").write_text(
            (BASE % ("json_api", "output: { file: same }", "  - { target: N, source: n }"))
            .replace("key: x", f"key: {key}"), encoding="utf-8")
    with pytest.raises(ConfigError, match="both write same.csv"):
        load_all(tmp_path)


def test_what_the_site_writes_for_no_value():
    got = rows(source([N, V + ', null_values: ["0"], max_null_ratio: 1.0']),
               [{"n": "a", "v": "0"}, {"n": "b", "v": 0}, {"n": "c", "v": 0.0}, {"n": "d", "v": "20"}])
    assert [r["V"] for r in got[:3]] == [None] * 3 and got[3]["V"] == 20


def test_part_of_a_cell():
    got = rows(source([N, 'target: "Plan", source: "n", extract: "- (Direct|Regular) Plan"']),
               [{"n": "Fund A - Direct Plan"}])
    assert got[0]["Plan"] == "Direct"


def test_nested_json_nameless_records_and_names_as_data():
    assert rows(source(['target: "C", source: "p.close.0", type: decimal']),
                [{"p": {"close": [5, 6]}}])[0]["C"] == 5
    assert rows(source(['target: "B", source: "column_2"']), [["a", "b"]])[0]["B"] == "b"
    pairs = ['target: "N", source: "key"', 'target: "V", source: "value", type: decimal']
    got = rows(source(pairs, rest="parse: { root: rates, entries: true }"),
               {"rates": {"USD": 92.5, "EUR": 100}})
    assert [(r["N"], float(r["V"])) for r in got] == [("USD", 92.5), ("EUR", 100.0)]


PAGE = '''<html><body><p>NAV as on 24 December 2026</p><h2>Prices</h2><table>
<tr><th>Scheme</th><th>NAV</th></tr><tr><td colspan="2">Equity</td></tr>
<tr><td>A</td><td>1.5</td></tr><tr><td colspan="2">Debt</td></tr><tr><td>B</td><td>2.5</td></tr>
</table></body></html>'''


def test_values_from_the_page_around_the_row():
    src = source(['target: "S", source: "Scheme"', 'target: "V", source: "NAV", type: decimal',
                  r"target: 'On', page_pattern: 'as on (\d+ \w+ \d{4})', type: date",
                  'target: "Type", source: "@title"', 'target: "Under", source: "@heading"',
                  'target: "Src", value: "site {year}"'], "text", "parse: { shape: table }")
    got = rows(src, PAGE)
    assert [(r["S"], r["Type"]) for r in got] == [("A", "Equity"), ("B", "Debt")]
    assert str(got[1]["On"]) == "2026-12-24" and got[0]["Under"] == "Prices"
    assert got[0]["Src"].startswith("site 20")


def test_a_page_value_that_is_gone_stops_a_required_column():
    src = source([N, "target: 'On', page_pattern: 'as on (.+)', required: true"])
    assert run_source(src, fetcher=Serve([{"n": "a"}])).outcome is Outcome.HELD_FOR_OPS


@pytest.mark.parametrize("bad", ["page_pattern: 'as on .+'", "page_pattern: '(('",
                                 "source: a, value: b"])
def test_a_wrong_page_value_does_not_load(bad):
    with pytest.raises(ConfigError):
        source(["target: T, " + bad])


# --- requests ---------------------------------------------------------------------

PAGED = 'fetch: { url: "https://example.test/", %s pagination: { enabled: true, param: from, ' \
        'size_param: "", start: 0, step: 2, page_count_path: "" } }'


def paged(more=""):
    return parse_source('key: x\nkind: json_api\n' + PAGED % more
                        + "\nfields:\n  - { target: N, source: n }\n", Path("x.yaml"))


def test_an_api_that_counts_records_until_a_page_is_empty():
    site = Serve([{"n": 1}, {"n": 2}], [{"n": 3}], [])
    assert len(fetch_rows(paged(), site)[0]) == 3
    assert [p["from"] for p, _ in site.asked] == [0, 2, 4]


def test_a_site_that_ignores_the_page_number_is_read_once():
    assert len(fetch_rows(paged(), Serve([{"n": 1}]))[0]) == 1


def test_a_post_that_carries_page_and_date_in_its_body():
    site = Serve([{"n": 1}], [])
    fetch_rows(paged('method: POST, body: { from: 9, day: "{year}" },'), site)
    assert [b["from"] for _, b in site.asked] == [0, 2] and len(site.asked[0][1]["day"]) == 4


def test_a_header_secret_comes_from_env_and_never_the_engines_own(monkeypatch):
    monkeypatch.setenv("SRC_DEMO", "s3cret")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "mine")
    assert with_secrets({"X": "Bearer {env:SRC_DEMO}"}) == {"X": "Bearer s3cret"}
    assert "mine" not in str(with_secrets({"X": "{env:ANTHROPIC_API_KEY}"}))
    with pytest.raises(ValueError, match="SRC_NOPE"):
        with_secrets({"X": "{env:SRC_NOPE}"})

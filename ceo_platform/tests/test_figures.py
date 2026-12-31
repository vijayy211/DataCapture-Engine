"""The single figure test, with the real engine and its meaning model. The website is a
small server on this computer. No Claude, no internet."""
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

HOME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME))

from components import flow, labs                                  # noqa: E402
from services import control, figures, page_text             # noqa: E402

RIGHT = "The current repo rate is 5.50% for all banks."
HTML = f"""<html><head><script>repo rate 1%</script></head><body><h1>Rates &amp; more</h1><p>Welcome.</p>
<h2>RBI policy</h2><div>{RIGHT} The central bank reviews it every two months.</div>
<h2>Table</h2><table><tr><th>Name</th><th>Rate</th></tr><tr><td>Repo Rate</td><td>5.50%</td></tr>
<tr><td>Bank Rate</td><td>5.75%</td></tr><tr><td>Reverse Repo Rate</td><td>3.35%</td></tr></table>
<h2>History</h2><p>In 2020 the repo rate was 4.00%. The reverse repo rate is 3.35%.</p>
<p>The repo rate matters for loans.</p></body></html>"""


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/" else 404)
        self.end_headers()
        self.wfile.write(HTML.encode())

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module", autouse=True)
def site():
    server = HTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    control.TERMINAL_ENV["NO_PROXY"] = "127.0.0.1"
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()
    shutil.rmtree(control.DATA / "figure_test", ignore_errors=True)


@pytest.fixture(scope="module")
def lines(site):
    return figures.open_page(site)["lines"]


def form(**new):
    return {"url": "https://x.org/", "name": "repo rate", "others": ["reverse repo rate"], "kind": "percent",
            "order": False, "confidence": 80, **new}


def test_places_and_sections(lines):
    found = figures.find(form(), lines)
    assert [(p.section, p.value) for p in found] == [
        ("RBI policy", "5.50%"), ("Table", "5.50%"), ("History", "4.00%")]
    assert all("epo" in lines[p.line] for p in found) and figures.mentioned(form(), lines) == 4
    assert page_text.from_html(page_text.to_html(lines)) == lines
    parts = figures.windows(found, lines)
    old = ["\n".join(lines[w.start:w.stop]) for w in parts]
    assert figures.edited(lines, parts, old) == lines
    new = figures.edited(lines, parts, [old[0] + "\nOne more.", *old[1:]])
    assert len(new) == len(lines) + 1 and "One more." in new


@pytest.mark.parametrize("text, taken", [
    (RIGHT, ["5.50%"]),
    (RIGHT.replace("5.50%", "5.25%"), ["5.25%"]),
    (RIGHT.replace("is 5.50%", "was 4.90%"), []),
    ("The repo rate was 4.90% one year ago for all banks.", []),
    (RIGHT.replace("is 5.50%", "could be 6.00%"), []),
    (RIGHT.replace("5.50%", "4.90% one year ago"), []),
    ("", []),
])
def test_edits(lines, text, taken):
    day2 = [text if line == RIGHT else line for line in lines]
    r = figures.test(form(day1=lines, day2=[x for x in day2 if x], place=1, claude=False))
    assert "error" not in r, r
    assert r["second"]["values"] == taken and r["second"]["claude"] == 0, r["second"]
    # The picture must say what the engine did: all checks green only when it took the figure.
    states = [s["state"] for s in flow.stages(r)]
    assert states[6] == ("good" if taken else "bad") and ("bad" not in states[:5]) == bool(taken), states
    if "was 4.90% for" in text:
        assert states[:6] == ["good", "good", "bad", "good", "good", "warn"], states


def test_what_can_be_opened_says_the_same_as_the_engine(lines):
    r = figures.test(form(day1=lines, day2=[x.replace("is 5.50% for", "was 4.90% for") for x in lines],
                          place=1, claude=False))
    items = flow.stages(r)
    run = items[2]["lab"]["cases"][0]
    assert (run["label"], run["gone"], run["new"], run["m"], run["n"], run["swapped"]) == (
        "This run", ["is"], ["was"], 1, 1, True)
    weights = items[3]["lab"]
    assert sum(i["points"] for i in weights["items"]) == pytest.approx(weights["score"], abs=0.06)
    day = items[1]["lab"]["days"][1]
    assert day["middle"] == "repo rate was 4.90%" and day["cut"] == [0, 0]


def test_the_rules_of_a_website(lines):
    own, wrong = figures.own_words("was: stood, hovered\nprovisional: provisional", "repo rate")
    assert own == {"was": ["stood", "hovered"], "provisional": ["provisional"]} and not wrong
    assert figures.own_words("stood", "repo rate")[1] and figures.own_words("was: is", "repo rate")[1]
    day2 = [x.replace("is 5.50% for", "stood 4.90% for") for x in lines]
    given = form(day1=lines, day2=day2, place=1, claude=False)
    assert figures.test(given)["second"]["values"] == ["4.90%"]          # nobody told it what 'stood' means
    r = figures.test({**given, "turn_words": own, "topic": 45, "words": 60})
    assert not r["second"]["published"] and (r["limits"]["meaning"], r["limits"]["words"]) == (45, 60)
    items = flow.stages(r, own=own)
    assert items[2]["chip"] == "is → stood" and items[2]["lab"]["groups"][1]["own"] == ["stood", "hovered"]
    assert len(items[2]["lab"]["groups"]) == len(labs.words(None, None)["groups"]) + 1


@pytest.mark.parametrize("order", [True, False])
def test_the_date_of_a_figure(order):
    day1 = ["# Prices", "The repo rate was 6.27% in November 2025, 6.09% in October 2025."]
    day2 = ["# Prices", "The repo rate was 6.27% in November 2025, 6.40% in December 2025."]
    given = form(day1=day1, day2=day2, place=1, claude=False, order=order)
    assert figures.test(given)["second"]["values"] == ["6.27%"]          # nobody looked at the date
    r = figures.test({**given, "period": "latest"})
    assert r["second"]["values"] == ["6.40%"]
    items = flow.stages(r, order=order)
    assert [s["state"] for s in items if s["title"] != "AI agent"] == ["good"] * 6
    assert "2025-12-01" in items[4]["html"]


def test_the_examples_show_every_outcome():
    cases = {c["label"]: c for c in labs.words(None, None)["cases"]}
    seen = [(c["m"], c["n"], len(c["synonyms"]), c["swapped"]) for c in cases.values()]
    assert seen == [(1, 1, 0, True), (0, 0, 1, False), (0, 1, 0, False), (4, 5, 0, True), (1, 1, 0, False)]


def test_the_flow_shows_website_text_as_text(lines):
    evil = "The current repo rate is 5.50% </script><img src=x onerror=alert(1)>."
    r = figures.test(form(day1=lines, day2=[evil if x == RIGHT else x for x in lines], place=1, claude=False))
    assert "<img" not in "".join(s["html"] + s["chip"] for s in flow.stages(r))


def test_one_click_changes(lines):
    place = figures.find(form(), lines)[0]
    assert [figures.tried(place, RIGHT, t) for t in figures.TRIES] == [
        RIGHT.replace("5.50", "5.75"), RIGHT.replace("is 5.50", "was 4.90"),
        RIGHT.replace("5.50%", "4.90% one year ago"), RIGHT.replace("is 5.50", "could be 6.00"), ""]
    row = figures.find(form(), lines)[1]
    assert [figures.tried(row, lines[row.line], t) for t in figures.TRIES][1:] == [None, None, None, ""]


def test_the_presentation_page():
    at = AppTest.from_file(str(HOME / "app.py"), default_timeout=60).run()
    at.switch_page("views/presentation.py").run()
    assert not at.exception and len(at.get("iframe")) == 1


def test_a_table_row_can_be_ours(lines):
    day2 = [line.replace("| Repo Rate | 5.50% |", "| Repo Rate | 5.60% |") for line in lines]
    r = figures.test(form(day1=lines, day2=day2, place=2, claude=False))
    assert r["second"]["values"] == ["5.60%"], r


def test_a_page_that_is_not_there(site):
    assert "404" in figures.open_page(site + "x")["error"]


def test_page(site):
    at = AppTest.from_file(str(HOME / "app.py"), default_timeout=90).run()
    at.switch_page("views/figure_test.py").run()

    def press(label):
        next(b for b in at.button if b.label == label).click()
        at.run()
        assert not at.exception, at.exception
    next(t for t in at.text_input if t.label == "Address").set_value(site)
    press("Open the website")
    box = next(t for t in at.text_area if RIGHT in t.value)
    box.set_value(box.value.replace("5.50%", "5.75%")).run()
    press("Run the engine on the changed text")
    assert "Taken: 5.75%" in " ".join(h.proto.body for h in at.get("html"))
    press("It becomes an old figure: is → was")
    press("Run the engine on the changed text")
    assert "Held, nothing was taken. The best place says 4.90%" in " ".join(h.proto.body for h in at.get("html"))
    press("Undo my changes")
    assert any(RIGHT in t.value for t in at.text_area)

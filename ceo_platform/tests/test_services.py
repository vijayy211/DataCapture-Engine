import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data import demo_data as d                                     # noqa: E402
from data.scenarios import ALL                                      # noqa: E402
from services import candidates, onboarding, quality                # noqa: E402
from services.engine import PROJECT                                 # noqa: E402
from services.play import Play, difference                          # noqa: E402

PERSON = [k for k, s in ALL.items() if s.options]


@pytest.mark.parametrize("key", PERSON)
def test_a_person_can_solve_it(key):
    play = Play(ALL[key], "tests").start()
    play.detect()
    assert play.needs_person
    before = play.box.yaml(play.scenario.source)
    play.try_out(play.options[0])
    assert play.box.yaml(play.scenario.source) == before, "trying must change nothing"
    assert play.approve(play.options[0], "Tester").outcome == "published"
    assert play.status == "Solved by a person"


def test_a_wrong_choice_is_caught_and_undone():
    play = Play(ALL["url_two"], "tests").start()
    play.detect()
    before = play.box.yaml("portfolio")
    assert not play.approve(play.options[1], "Tester").delivered
    assert play.box.yaml("portfolio") == before
    play.reopen()
    assert play.approve(play.options[0], "Tester").delivered


def test_the_other_plan_shows_as_a_difference():
    play = Play(ALL["header_two"], "tests").start()
    play.detect()
    moved = [difference(play.normal.rows, play.try_out(o).rows, "Scheme_Code")["moves"]["NAV"]
             for o in play.options]
    assert moved[0] == 0 and 6 < moved[1] < 6.2


def test_policy_always_ask():
    play = Play(ALL["url_moved"], "tests").start()
    before = play.box.yaml("portfolio")
    assert play.detect(auto_apply=False).outcome == "held_for_approval"
    assert play.box.yaml("portfolio") == before
    assert play.approve(play.options[0], "Tester").changes


def test_candidates():
    fits = {}
    for key in ("url_moved", "url_api", "url_two", "url_foreign"):
        play = Play(ALL[key], "tests").start()
        play.fail()
        fits[key] = [(c["allowed"], c["fits"]) for c in candidates.examine(play)]
    assert fits == {"url_moved": [(True, True), (True, False)],
                    "url_api": [(True, True)],
                    "url_two": [(True, False), (True, True)], "url_foreign": [(False, False)]}


@pytest.mark.parametrize("fault", quality.FAULTS)
def test_faults(fault):
    report, _, _ = quality.run([fault], "tests")
    warns = {"Duplicate record", "Value out of range", "New field added"}
    assert report.delivered == (fault in warns), report.issues
    assert report.issues


def test_all_faults_together():
    assert not quality.run(list(quality.FAULTS), "tests")[0].delivered


@pytest.mark.parametrize("sample", onboarding.SAMPLES)
def test_register(sample):
    category, name, url, make = onboarding.SAMPLES[sample]
    layout = onboarding.analyse(make())
    mapping = onboarding.suggest(layout, onboarding.CATEGORIES[category])
    assert all(m["Column on the site"] for m in mapping), mapping
    text = onboarding.build(name, url, layout, mapping, 5, mapping[0]["Our column"])
    assert not ("AUM_Cr" in text and "weight" in text), "wordings of another column"
    first, second = onboarding.prove(name, url, text, make(), "tests")
    assert first.outcome == second.outcome == "published", first.issues + second.issues
    assert not second.issues and not second.questions


@pytest.mark.parametrize("bad", [b"", b"%PDF-1.7", b"hello", b"PK\x03\x04broken",
                                 b"<html><body>no table</body></html>", b"a,b\n1,2", bytes(200),
                                 b"{}", b"{broken", b'{"a": [1, 2]}', b'{"a": [{"b": []}]}', b"<"])
def test_bad_samples(bad):
    with pytest.raises(onboarding.CannotRead):
        onboarding.analyse(bad)


def test_details():
    assert onboarding.check_details("", "http://x", []) and not onboarding.check_details(
        "A b", "https://a.example/x", ["c"])
    assert onboarding.check_details("A b", "https://a.example/x", ["a_b"])


def test_nothing_outside_runtime():
    """A demo writes to runtime/ only."""
    folders = [PROJECT / "configs", PROJECT / "data"]
    look = lambda: {p: p.stat().st_mtime_ns for f in folders for p in f.rglob("*") if p.is_file()}
    before = look()
    Play(ALL["url_moved"], "tests").start().detect()
    assert look() == before


def test_no_files_in_the_demo():
    """For now the demo is about websites and APIs only."""
    home = Path(__file__).resolve().parents[1]
    text = "".join(p.read_text(encoding="utf-8") for f in ("data", "components", "services")
                   for p in (home / f).glob("*.py"))
    assert not [w for w in ("xlsx", "openpyxl", "excel_parser", "%PDF") if w in text]
    for s in ALL.values():
        for site in (s.before, s.after):
            for page in site.pages.values():
                assert isinstance(page, int) or page.lstrip()[:1] in (b"<", b"{")

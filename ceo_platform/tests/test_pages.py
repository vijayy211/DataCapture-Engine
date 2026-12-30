"""Every page opens and its buttons work, without a browser."""
import os
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

os.environ["DEMO_WEBSITES"] = "offline"       # no test goes to the internet
HOME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME))
VIEWS = sorted(p.stem for p in (HOME / "views").glob("*.py") if p.stem != "__init__")


def open_page(name):
    at = AppTest.from_file(str(HOME / "app.py"), default_timeout=40).run()
    at.switch_page(f"views/{name}.py").run()
    assert not at.exception, at.exception
    return at


def click(at, label):
    next(b for b in at.button if b.label == label).click()
    at.run()
    assert not at.exception, at.exception
    return at


@pytest.mark.parametrize("name", VIEWS)
def test_opens(name):
    open_page(name)


@pytest.mark.parametrize("name", ["url_fix", "header_fix", "change", "api_change", "figure"])
def test_every_scenario(name):
    at = open_page(name)
    keys = at.session_state.plays.keys()
    picker = next(c for c in at.button_group if c.label == "Scenario")
    for option in list(picker.options):
        key = option if isinstance(option, str) else option.content
        from data.scenarios import ALL
        scenario = next(s for s in ALL.values() if key in (s.key, s.title))
        at.session_state[picker.key] = scenario.key
        at.run()
        click(at, "Simulate failure")
        click(at, "Detect and repair")
        play = at.session_state.plays[scenario.key]
        assert play.status == ("Solved automatically" if scenario.ends == "auto"
                               else "Waiting for a person")
        if scenario.options:
            click(at, "Approve and run again")
            assert play.status == "Solved by a person"
        click(at, "Reset demo")
        assert play.status == "Not run"
    assert keys


def test_policy_and_reject():
    at = open_page("url_fix")
    at.sidebar.radio[0].set_value("Always ask a person").run()
    click(at, "Run full demo")
    assert at.session_state.plays["url_moved"].status == "Waiting for approval"
    click(at, "Reject")
    assert at.session_state.plays["url_moved"].status == "Rejected"
    click(at, "Decide again")
    click(at, "Approve and run again")
    assert at.session_state.plays["url_moved"].status == "Solved by a person"
    at.switch_page("views/header_fix.py").run()
    assert at.session_state.policy == "Always ask a person", "kept on a page change"


def test_own_headers():
    at = open_page("header_fix")
    at.session_state.header_mode = "Try your own column names"
    at.run()
    click(at, "Run full demo")
    assert at.session_state.plays["header_own"].status == "Solved automatically"
    at.text_input[3].set_value("Blue sky").run()
    click(at, "Run full demo")
    assert at.session_state.plays["header_own"].status == "Waiting for a person"
    click(at, "Approve and run again")
    assert at.session_state.plays["header_own"].status == "Solved by a person"


def test_exceptions():
    at = open_page("exceptions")
    click(at, "Load sample exceptions")
    assert sum(p.needs_person for p in at.session_state.plays.values()) == 6
    click(at, "Approve and run again")
    at.switch_page("views/operations.py").run()
    assert not at.exception
    at.switch_page("views/exceptions.py").run()
    click(at, "Clear the list")
    click(at, "Reset all demos")
    assert "plays" not in at.session_state or not at.session_state.plays


def test_quality():
    at = open_page("quality")
    click(at, "Validate the data")
    assert not at.session_state.quality[1].delivered
    click(at, "Reset demo")
    assert "quality" not in at.session_state


@pytest.mark.parametrize("sample", ["API with nested records", "Web page with two tables",
                                    "Web page with one table"])
def test_register(sample):
    at = open_page("register")
    at.session_state.reg_sample = sample
    at.run()
    for label in ("Analyse", "Looks right, map the columns", "Set the rules",
                  "Create the settings and test", "Send for approval", "Approve and register"):
        click(at, label)
    assert len(at.session_state.registered) == 1
    click(at, "Register another")
    at.session_state.reg_sample = sample
    at.run()
    click(at, "Analyse")
    assert at.session_state.wizard["step"] == 0, "the same name twice is refused"


def test_register_bad_input():
    at = open_page("register")
    at.text_input[0].set_value("")
    click(at, "Analyse")
    assert at.session_state.wizard["step"] == 0

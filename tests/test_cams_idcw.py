"""The CAMS IDCW source: navigation parsing, and the regex that guards it.

Every test here is a bug that actually shipped during the live build, kept so
it cannot come back. None of them starts a browser.
"""
import re
import pytest
from datacapture.config import loader


@pytest.fixture(scope="module")
def cams():
    return loader.load_all()["cams_idcw"]


def test_navigate_steps_are_parsed(cams):
    # They were silently dropped once: the loader edit missed its anchor, so
    # every step vanished, the fetch "succeeded" in 6s and the failure
    # surfaced as a missing field. Steps of 0 must never pass unnoticed.
    assert cams.fetch.fetcher == "selenium"
    assert cams.fetch.visible_browser is True
    assert len(cams.fetch.navigate) >= 10


def test_the_scheme_option_is_chosen_by_exact_text(cams):
    # Typing a prefix and pressing ENTER picked a GROWTH plan, which has no
    # IDCW tab at all. The plan must be named in full.
    clicks = [s.selector for s in cams.fetch.navigate if s.action == "click"]
    assert any("IDCW Payout" in s for s in clicks)


def test_tab_is_matched_on_role_not_class_substring(cams):
    # contains(@class,'mat-tab-label') also matches mat-tab-label-container,
    # which comes first and swallows the click.
    tab = [s.selector for s in cams.fetch.navigate
           if s.action == "click" and "IDCW" in s.selector and "tab" in s.selector]
    assert tab, "no tab click step found"
    assert "@role='tab'" in tab[0]
    assert "contains(@class,'mat-tab-label')" not in tab[0]


def test_wait_check_is_idcw_specific(cams):
    # "mat-tab-body table" is always satisfied by the Details tab's NAV table,
    # so it greenlights a run that never switched tabs.
    waits = [s.selector for s in cams.fetch.navigate if s.action == "wait_for"]
    assert any("IDCW DATE" in s for s in waits)
    assert "mat-tab-body table" not in waits


# --- the row pattern, against the page as it really renders ----------------

IDCW_ROWS = [
    "| IDCW DATE | IDCW PER UNIT(RETAIL) | IDCW PER UNIT(CORPORATE) |",
    "| 23-Apr-2026 | 8.64 | 8.64 |",
    "| 16-Feb-2018 | 4 | 4 |",
    "| 22-Feb-2013 | 3 | 3 |",
]
NAV_ROWS = [                      # the Details tab, which must NOT match
    "| NAV DATE | NAV | CHANGE | PREVIOUS DAY'S NAV |",
    "| 22-Dec-2026 | 130.6516 | (0.8659) | 131.5175 |",
    "| 21-Dec-2026 | 131.5175 | (0.9995) | 132.517 |",
]


def test_pattern_takes_the_three_idcw_rows(cams):
    rx = re.compile(cams.parse.row_pattern)
    hits = [l for l in IDCW_ROWS if rx.match(l)]
    assert len(hits) == 3
    first = rx.match(IDCW_ROWS[1]).groupdict()
    assert first == {"idcw_date": "23-Apr-2026", "retail": "8.64", "corporate": "8.64"}


def test_pattern_rejects_the_nav_table(cams):
    # Without the trailing \s*$ this swallowed all 61 NAV rows and published
    # them as dividends -- and the run reported success.
    rx = re.compile(cams.parse.row_pattern)
    assert [l for l in NAV_ROWS if rx.match(l)] == []

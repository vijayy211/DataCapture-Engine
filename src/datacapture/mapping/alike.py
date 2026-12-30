"""Do two short texts from a page say the same thing?

Shared by the two "is this still the same place?" checks: places.py (one
figure) and validation/continuity.py (a table). Words are compared first; the
local meaning model, when installed, can only raise the result.
"""
from __future__ import annotations

import re

from ..parsers.base import normalise_key
from . import semantic

# Texts that differ by one of these are never "the same in other words",
# however close a meaning model finds them.
_TURNS = {"previous", "current", "today", "yesterday", "old", "historical", "history",
          "archive", "archived", "forecast", "projected", "projection", "expected",
          "estimate", "estimated", "example", "sample", "proposed", "fixed", "variable",
          "reverse", "direct", "regular", "opening", "closing", "last", "next"}
# Stored with the text, but not compared: they hardly ever change what a sentence
# means. Do not add words that do, such as is, was, be, has, could, not, or,
# about (= roughly), from, to, by.
SKIP_WORDS = frozenset("a an the in on at of for with into onto and".split())
# Words that turn a sentence round when one takes the place of another: 'is' became
# 'was', 'today' became 'yesterday'. Not here on purpose: has, have, been ('has been
# cut to' is still today's figure), currently (the same as now) and cut, raised, up,
# down (the news itself).
# 'may' cannot be here: it is read as the month and left out.
TURN_WORDS = _TURNS | frozenset(
    # tense
    "is are am was were be being had did does do will would shall should can could might "
    "must "
    # yes or no
    "not no never none nor neither cannot without unless if "
    # when
    "now tomorrow tonight ago earlier before after later until since previously "
    "formerly former recent recently latest new past future upcoming soon already yet still "
    # not certain
    "likely unlikely possible possibly probably perhaps maybe expect expects forecasts "
    "predicted planned proposes seen hoped rumoured "
    # not exact
    "about around nearly almost roughly approximately over under above below least most "
    "minimum maximum average".split())
MAX_TURNED = 0.2            # of last time's words that are gone, how many may be swapped
_MOVING = re.compile(
    r"\b\w*\d\w*\b|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec|january|"
    r"february|march|april|june|july|august|september|october|november|december|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b")


def words(text: str) -> set[str]:
    return set(normalise_key(text).split())


def steady(text: str) -> str:
    """The text without what changes every day: numbers, dates, month names."""
    return " ".join(_MOVING.sub(" ", normalise_key(text)).split())


def overlap(a: str, b: str, skip: frozenset[str] = frozenset()) -> float:
    one, two = words(a), words(b)
    # A text of nothing but such words is still compared, by those words.
    one, two = one - skip or one, two - skip or two
    return len(one & two) / len(one | two) if one | two else 0.0


def turned(before: str, today: str, ignore: frozenset[str] = frozenset()
           ) -> tuple[float, list[str], list[str]]:
    """Was a word that carries the meaning swapped for another one? Without the
    small words and the words both have:

        gone, new = what only last time had, what only today has
        share = min(TURN_WORDS in gone, TURN_WORDS in new) / all words in gone

    Returns the share and the two lists. 0 when a word was only added ('is' became
    'is not') or only removed: that is not a swap, and nothing else notices it."""
    then, now = (words(steady(t)) - SKIP_WORDS - ignore for t in (before, today))
    gone, new = then - now, now - then
    lost, came = sorted(gone & TURN_WORDS), sorted(new & TURN_WORDS)
    return min(len(lost), len(came)) / len(gone) if gone else 0.0, lost, came


def alike(a: str, b: str, skip: frozenset[str] = frozenset(),
          meaning: bool = True) -> float:
    """0..1: shared words, or closeness of meaning when that is higher. Words in
    `skip` do not count as shared or different; `meaning` False: words only."""
    # Only numbers or dates: to a meaning model '2025' and '2026' are the same.
    has_words = bool(steady(a) and steady(b))
    a, b = steady(a) or normalise_key(a), steady(b) or normalise_key(b)
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    if (words(a) ^ words(b)) & _TURNS:
        return min(overlap(a, b, skip), 0.4)
    shared = overlap(a, b, skip)
    if not meaning or not has_words or not semantic.available():
        return shared
    return max(shared, semantic.similarity(a, [b])[0])

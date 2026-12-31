"""Do two short texts from a page say the same thing?

Shared by the two "is this still the same place?" checks: places.py (one
figure) and validation/continuity.py (a table). Words are compared first; the
local meaning model, when installed, can only raise the result.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import Iterable, Mapping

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
# The dictionary of words that turn a sentence round when one takes the place of another:
# 'is' became 'was'. Words of one line mean about the same and share its number; one for
# the other changes nothing ('today' for 'now'). Every line has another number.
# Not here on purpose: has, have, been ('has been cut to' is still today's figure),
# currently (the same as now) and cut, raised, up, down (the news itself).
# 'may' cannot be here: it is read as the month and left out.
TURN_GROUPS = {name: line.split() for name, line in {
    "is": "is are am do does",
    "was": "was were had did",
    "now": "now today tonight current latest new recent recently already still",
    "earlier": "yesterday ago earlier before previous previously former formerly last past old "
               "historical history archive archived",
    "later": "will shall tomorrow next upcoming future soon later yet",
    "not certain": "would should can could might must be being likely possible possibly probably "
                   "perhaps maybe expect expects expected forecast forecasts predicted projected "
                   "projection estimate estimated planned proposed proposes seen hoped rumoured",
    "example": "example sample",
    "no": "no not never none nor neither cannot without unlikely",
    "condition": "if unless",
    "since": "after since",
    "until": "until",
    "roughly": "about around nearly almost roughly approximately",
    "more than": "over above least minimum",
    "less than": "under below most maximum",
    "average": "average",
    "fixed": "fixed", "variable": "variable", "reverse": "reverse", "direct": "direct",
    "regular": "regular", "opening": "opening", "closing": "closing"}.items()}
TURN_NUMBERS = {word: number for number, group in enumerate(TURN_GROUPS.values(), 1)
                for word in group}
TURN_WORDS = frozenset(TURN_NUMBERS)
# Lines that change nothing when they are only added: 'now', 'after the RBI raised it'.
HARMLESS = ("is", "now", "since")
MAX_TURNED = 0.2            # of last time's words that are gone, how many may be swapped
MAX_GAP = 0.2               # up to here m and n count as the same number of words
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


@dataclass(frozen=True)
class Turned:
    """Two sentences as sets of words, and what the dictionary finds in the difference."""
    before: list[str]               # A, last time's words in their order
    today: list[str]                # B
    both: list[str]                 # X
    gone: list[str]                 # A - X
    new: list[str]                  # B - X
    lost: dict[str, int]            # the words of A - X in the dictionary, with their number
    came: dict[str, int]            # the same for B - X
    synonyms: list[int]             # numbers on both sides: the same said in other words
    m: int                          # numbers only A - X has
    n: int                          # numbers only B - X has
    gap: float                      # |m - n| / the larger of A - X and B - X
    share: float                    # min(m, n) / A - X
    swapped: bool
    extra: int                      # numbers only B - X has, without the harmless lines
    added: list[str]                # their words, when `extra` is more than m

    @property
    def words(self) -> tuple[list[str], list[str]]:
        """The words that count: without the synonyms."""
        return tuple([w for w, n in side.items() if n not in self.synonyms]
                     for side in (self.lost, self.came))


def groups(own: Mapping[str, Iterable[str]] = MappingProxyType({})) -> dict[str, list[str]]:
    """The dictionary with the words one site adds to it (`match.turn_words`)."""
    out = {name: list(group) for name, group in TURN_GROUPS.items()}
    for name, added in own.items():
        out.setdefault(name, []).extend(added)
    return out


def numbers(own: Mapping[str, Iterable[str]] = MappingProxyType({})) -> dict[str, int]:
    return {word: n for n, group in enumerate(groups(own).values(), 1) for word in group}


def wrong_words(own: Mapping[str, Iterable[str]], names: Iterable[str] = ()) -> list[str]:
    """What is wrong with the words a site adds. One word has one number, so a word that
    is in the dictionary already cannot get a second one."""
    out, seen, ours = [], dict(TURN_NUMBERS), set().union(*(words(n) for n in names))
    for name, added in own.items():
        for word in added:
            if not re.fullmatch(r"[a-z]{2,}", word):
                out.append(f"'{word}': one word in small letters, please")
            elif word in seen:
                out.append(f"'{word}' is in the dictionary already")
            elif word in SKIP_WORDS or not steady(word):
                out.append(f"'{word}' is never compared (a small word, or a month or day)")
            elif word in ours:
                out.append(f"'{word}' is part of the name we look for")
            seen[word] = 0
    return out


def turned(before: str, today: str, ignore: frozenset[str] = frozenset(),
           dictionary: Mapping[str, int] = MappingProxyType(TURN_NUMBERS)) -> Turned:
    """Was a word that carries the meaning swapped for another one? A and B are the words
    of last time and of today, without numbers, dates, the small words and the name; X is
    what both have.

        U, V  = the dictionary numbers found in A - X and in B - X
        a number in both: a synonym took its place, it counts on neither side
        m, n  = how many numbers are left in U and in V
        gap   = |m - n| / max(|A - X|, |B - X|)     m and n must be about the same:
                                                    gap <= MAX_GAP, or a difference of 1
        share = min(m, n) / |A - X|                 above MAX_TURNED: swapped

    A word that was only added is no swap (m is 0): 'is 6%' became 'is 6% one year ago'.
    So the numbers of today that have no partner count too: when V has more of them than U,
    without the harmless lines, their words are in `added`. Words that were only removed
    are not noticed."""
    a, b = (list(dict.fromkeys(w for w in steady(t).split()
                               if w not in SKIP_WORDS and w not in ignore))
            for t in (before, today))
    gone, new = [w for w in a if w not in b], [w for w in b if w not in a]
    lost, came = ({w: dictionary[w] for w in side if w in dictionary}
                  for side in (gone, new))
    u, v = set(lost.values()), set(came.values())
    m, n = len(u - v), len(v - u)
    gap = abs(m - n) / max(len(gone), len(new), 1)
    share = min(m, n) / len(gone) if gone else 0.0
    calm = {n for n, name in enumerate(TURN_GROUPS, 1) if name in HARMLESS}
    extra = v - u - calm
    added = [w for w, number in came.items() if number in extra] if len(extra) > m else []
    return Turned(a, b, [w for w in a if w in b], gone, new, lost, came, sorted(u & v), m, n,
                  gap, share, (gap <= MAX_GAP or abs(m - n) <= 1) and share > MAX_TURNED, len(extra), added)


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

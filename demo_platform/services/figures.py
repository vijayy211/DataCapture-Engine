"""The single figure test, the page's side: what stands where, and what was edited."""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import control, page_text
from datacapture.mapping.alike import MAX_TURNED, wrong_words
from datacapture.mapping.places import MAX_WORDS, MIN_LEAD, MIN_TOPIC, WEIGHTS, number
from datacapture.parsers.base import normalise_key
from datacapture.parsers.sentence_parser import MAX_SENTENCE, mentions

SCRIPT = Path(__file__).with_name("figure_test.py")
LIMITS = {"meaning": MIN_TOPIC, "words": MAX_WORDS, "share": MAX_TURNED, "lead": MIN_LEAD}
# match.period: what the page calls it -> the keyword
DATES = {"Off: the order decides": "", "The latest": "latest", "The oldest": "oldest",
         "The next one, in the future": "next"}
AROUND = 4                      # lines shown above and below a place

# Real pages, tried on 31 December 2026: (address, name, names that are not ours)
PAGES = {
    "BankBazaar, repo rate in text": (
        "https://www.bankbazaar.com/home-loan/repo-rate.html", "repo rate", "reverse repo rate"),
    "Trading Economics, news text": (
        "https://tradingeconomics.com/india/interest-rate", "repo rate", "reverse repo rate"),
    "RBI home page, table": ("https://www.rbi.org.in/", "Policy Repo Rate", ""),
}


@dataclass
class Found:
    """One place on the page where the name stands with a figure."""
    line: int
    section: str
    text: str
    value: str


@dataclass
class Window:
    """Some lines of one section, to be edited."""
    start: int
    stop: int
    section: str
    places: list[int]           # numbers of the places in it, from 1


def _ask(what: str, form: dict[str, Any]) -> dict[str, Any]:
    try:
        done = subprocess.run(
            [str(control.python()), str(SCRIPT), str(control.PROJECT), what],
            input=json.dumps(form).encode(), capture_output=True, timeout=300,
            env={**control.TERMINAL_ENV, "PYTHONIOENCODING": "utf-8"},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"error": str(exc)}
    out = done.stdout.decode("utf-8", "replace")
    if "\n@@" not in out:
        return {"error": done.stderr.decode("utf-8", "replace")[-1500:] or "no answer"}
    return json.loads(out.rpartition("\n@@")[2])


def open_page(url: str, browser: bool = False) -> dict[str, Any]:
    return _ask("open", {"url": url, "browser": browser})


def test(form: dict[str, Any]) -> dict[str, Any]:
    return _ask("run", form)


def sections(lines: list[str]) -> list[str]:
    """For each line the heading it stands under."""
    out, heading = [], ""
    for line in lines:
        heading = line[2:].strip() if line.startswith("# ") else heading
        out.append(heading)
    return out


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip("|").split("|") if c.strip()] if line[:1] == "|" else []


def find(form: dict[str, Any], lines: list[str]) -> list[Found]:
    """In the engine's own order, so that number 3 here is number 3 there."""
    under, out, last = sections(lines), [], {}
    for spot, _ in page_text.spots(form, lines):
        def here(line: str) -> bool:
            if spot.sentence:
                return line.removeprefix("# ")[:MAX_SENTENCE] == spot.sentence
            cells = _cells(line)
            return bool(cells) and normalise_key(cells[0]) == normalise_key(spot.name) and (
                spot.value in cells[-1])
        what = (spot.sentence or spot.name, spot.value)
        hits = [n for n, line in enumerate(lines) if here(line)]
        if not hits:
            hits = [0]
        # the same sentence twice on a page: take them one after the other
        nth = last.get(what, -1) + 1
        last[what] = nth
        at = hits[min(nth, len(hits) - 1)]
        out.append(Found(at, spot.heading or under[at], spot.sentence or lines[at], spot.value))
    return out


def mentioned(form: dict[str, Any], lines: list[str]) -> int:
    """Lines with the name, with or without a figure."""
    ours = normalise_key(form["name"])
    pattern = mentions([form["name"], *form["others"]])
    return sum(any(normalise_key(m.group()) == ours for m in pattern.finditer(line))
               for line in lines)


def windows(places: list[Found], lines: list[str]) -> list[Window]:
    """The lines around every place, joined when they touch, never across sections."""
    under, out = sections(lines), []
    for number, place in sorted(enumerate(places, 1), key=lambda p: p[1].line):
        start = stop = place.line
        while start > 0 and place.line - start < AROUND and not lines[start].startswith("# "):
            start -= 1
        while stop + 1 < len(lines) and stop - place.line < AROUND and not lines[stop + 1].startswith("# "):
            stop += 1
        if out and start < out[-1].stop:
            out[-1].stop = max(out[-1].stop, stop + 1)
            out[-1].places.append(number)
        else:
            out.append(Window(start, stop + 1, under[place.line], [number]))
    return out


# What a website may do to the line overnight: label -> (new wording of "is", step of the figure)
TRIES = {"Only the figure changes": ("is", 0.25), "It becomes an old figure: is → was": ("was", -0.6),
         "Only words are added: one year ago": ("is", -0.6),
         "It becomes a guess: is → could be": ("could be", 0.5), "The line is removed": (None, 0.0)}


def tried(place: Found, line: str, what: str) -> str | None:
    """The line after such a change. None: this line has nothing to change like that."""
    word, step = TRIES[what]
    if word is None:
        return ""
    old = number(place.value)
    if old is None or place.value not in line:
        return None
    if word != "is":
        line, found = re.subn(r"\bis\b", word, line, count=1)
        if not found:
            return None
    digits = re.search(r"-?\d[\d,]*\.?\d*", place.value).group()
    places = max(2, len(digits.partition(".")[2]))
    new = place.value.replace(digits, f"{old + step:.{places}f}")
    if "added" in what:
        if line.startswith("|"):
            return None
        new += " one year ago"
    return line.replace(place.value, new, 1)


def own_words(text: str, name: str) -> tuple[dict[str, list[str]], list[str]]:
    """'was: stood, hovered' line by line -> match.turn_words, and what is wrong with it."""
    out: dict[str, list[str]] = {}
    for line in filter(str.strip, text.splitlines()):
        group, colon, given = line.partition(":")
        if not colon or not group.strip():
            return {}, [f"'{line.strip()}' must look like  was: stood"]
        out.setdefault(group.strip(), []).extend(w.strip() for w in given.split(",") if w.strip())
    return out, wrong_words(out, [name])


def edited(lines: list[str], parts: list[Window], texts: list[str]) -> list[str]:
    out = list(lines)
    for part, text in sorted(zip(parts, texts), key=lambda p: -p[0].start):
        out[part.start:part.stop] = [x.strip() for x in text.splitlines() if x.strip()]
    return out

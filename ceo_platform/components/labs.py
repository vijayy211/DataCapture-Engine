"""What can be opened inside a stage of the flow: the sets of words, the dictionary, the
weights. Everything is computed by the engine's own functions, the examples too; the drawing
is in assets/flow.html, which puts every text in as text."""
from __future__ import annotations

from typing import Any

from services import figures                                 # makes the engine importable
from datacapture.mapping import places
from datacapture.mapping.alike import (HARMLESS, MAX_GAP, MAX_TURNED, SKIP_WORDS, groups, numbers, steady,
                                       turned, words as word_set)
from datacapture.mapping.places import WEIGHTS, Spot

NAME = "Repo rate"
EXAMPLES = {                    # label -> (day 1, day 2)
    "is → was": ("The current repo rate is 5.50% for all banks in India.",
                 "The current repo rate was 4.90% for all banks in India."),
    "Synonym: now → today": ("The repo rate is now 5.50% for all banks.",
                             "The repo rate is today 5.75% for all banks."),
    "Only added: one year ago": ("The repo rate is 5.50% for all banks.",
                                 "The repo rate is 4.90% for all banks one year ago."),
    "4 against 5": ("Unless inflation rises, the repo rate is now about 5.50%.",
                    "Until yesterday, inflation rises, the repo rate was not 4.90% on average."),
    "One of many words": ("The repo rate is 5.50% for all large public banks and lenders.",
                          "The repo rate was 5.50% for some small private firms, traders."),
}
PARTS = {
    "heading": ("The heading above it", "The words of both headings are compared. All the same: 100%."),
    "neighbours": ("The words around it", "The sentence, up to 2 sentences before it and 2 after it. In a table: the "
                                          "2 names above and the 2 below."),
    "name": ("The name itself", "The words of the name on day 1 and on day 2."),
    "position": ("The place on the page", "1st place yesterday and 1st place today: 100%. Another place: 0%. Only used "
                                          "when the page has a fixed layout."),
    "value": ("The size of the figure", "Close to yesterday: 100%. Not close: 0%. Close means at most a quarter up or "
                                        "down, and always at least 1. Only for percentages and ratios."),
}


def _found(day1: str, day2: str, found: dict[str, Any]) -> dict[str, Any]:
    size = max(len(found["before"]), len(found["today"]), 1)
    return {**found, "day1": day1, "day2": day2, "common": len(found["both"]) / size}


def _example(day1: str, day2: str, own: dict) -> dict[str, Any]:
    return _found(day1, day2, vars(turned(day1, day2, frozenset(word_set(NAME)), numbers(own))))


def counted(found: dict[str, Any]) -> tuple[list[str], list[str]]:
    """The dictionary words that count: without the synonyms."""
    return tuple([w for w, n in found[side].items() if n not in found["synonyms"]]
                 for side in ("lost", "came"))


def words(r: dict | None, best: dict | None, own: dict | None = None) -> dict[str, Any]:
    cases = [{"label": f"Example: {label}", **_example(*days, own or {})} for label, days in EXAMPLES.items()]
    if best and best["text"]:
        cases.insert(0, {"label": "This run", **_found(r["last"]["sentence"], best["sentence"], best["turned"])})
    return {"kind": "words", "cases": cases, "share": MAX_TURNED, "gap": MAX_GAP, "calm": list(HARMLESS), "skip": sorted(SKIP_WORDS),
            "groups": [{"n": n, "name": name, "words": group, "own": (own or {}).get(name, [])}
                       for n, (name, group) in enumerate(groups(own or {}).items(), 1)]}


def reading(r: dict | None, best: dict | None, limit: int) -> dict[str, Any]:
    days = []
    if best and best["text"]:
        for spot in (_spot(r["last"]), _spot(best)):
            whole = places.window(spot, 10**6)
            short = len(spot.heading.split()) + sum(map(len, whole)) <= limit
            a, b, c = whole if short else places.window(spot, limit)
            days.append({"left": " ".join(a), "middle": " ".join(b), "right": " ".join(c),
                         "count": [len(a), len(b), len(c)],
                         "cut": [len(whole[0]) - len(a), len(whole[2]) - len(c)]})
    return {"kind": "reading", "limit": limit, "days": days}


def _sets(a: str, b: str, skip: frozenset[str]) -> dict[str, Any]:
    one, two = (list(dict.fromkeys(w for w in (steady(t) or t.lower()).split() if w not in skip)) for t in (a, b))
    return {"before": one, "today": two, "both": [w for w in one if w in two],
            "gone": [w for w in one if w not in two], "new": [w for w in two if w not in one]}


def _spot(data: dict[str, Any]) -> Spot:
    return Spot(**{k: data[k] for k in Spot.__dataclass_fields__ if k in data})


def _example_spots() -> tuple[Spot, Spot]:
    around = ["The central bank met this week.", "Loans follow it."]
    day1, day2 = EXAMPLES["is → was"]
    return (Spot(NAME, "5.50%", "percent", "RBI policy", around, sentence=day1, before=1),
            Spot(NAME, "4.90%", "percent", "RBI policy rates", around, sentence=day2, before=1))


def weights(r: dict | None, best: dict | None, order: bool, limit: float) -> dict[str, Any]:
    if best:
        last, spot, got, score = _spot(r["last"]), _spot(best), best["parts"], best["score"]
    else:
        last, spot = _example_spots()
        got, score = places._parts(last, spot, set(), order), places.score(last, spot, set(), order)
    total = sum(WEIGHTS[k] for k in got)
    items = []
    for key in (k for k in WEIGHTS if k in got):
        label, rule = PARTS[key]
        item = {"label": label, "rule": rule, "weight": WEIGHTS[key], "match": got[key],
                "points": 100 * WEIGHTS[key] * got[key] / total}
        prose = bool(last.sentence or spot.sentence)
        if key == "neighbours" and not prose:
            item["lists"] = [last.neighbours, spot.neighbours]
        elif key in ("heading", "neighbours", "name"):
            pair = {"heading": (last.heading, spot.heading), "name": (last.name, spot.name),
                    "neighbours": (places._prose(last), places._prose(spot))}[key]
            sets = _sets(*pair, frozenset() if key == "name" else SKIP_WORDS)
            item["sets"] = sets
            every = len(sets["both"]) + len(sets["gone"]) + len(sets["new"])
            # 'previous', 'forecast' and the like: alike() gives such a pair 40% at most.
            item["capped"] = bool(every) and len(sets["both"]) / every - got[key] > 0.005
        elif key == "position":
            item["places"] = [last.position, spot.position]
        elif key == "value":
            old, new = places.number(last.value), places.number(spot.value)
            item["figures"] = {"old": old, "new": new, "room": max(1.0, abs(old) * 0.25),
                               "texts": [last.value, spot.value]}
        items.append(item)
    return {"kind": "weights", "items": items, "total": total, "score": score, "limit": limit,
            "example": best is None}

"""Data quality: put real faults into the answer of the API and let the engine judge it."""
from __future__ import annotations

from typing import Any, Callable

from data import demo_data as d

from .engine import Box, Report, Site

Rows = list[list[Any]]


def _empty(h: list[str], r: Rows) -> None:
    for i in (1, 4, 7):
        r[i][3] = None


def _double(h: list[str], r: Rows) -> None:
    r.insert(3, list(r[2]))


def _dates(h: list[str], r: Rows) -> None:
    for i in (0, 5):
        r[i][2] = "31-Feb-2026"


def _text(h: list[str], r: Rows) -> None:
    for i in (2, 6):
        r[i][3] = "see note"


def _range(h: list[str], r: Rows) -> None:
    r[8][3] = 2841607.5


def _short(h: list[str], r: Rows) -> None:
    del r[4:]


def _column(h: list[str], r: Rows) -> None:
    for row in (h, *r):
        del row[1]


def _schema(h: list[str], r: Rows) -> None:
    h.append("riskometer")
    for row in r:
        row.append("Very High")


# name -> (what a reader sees, how it is made)
FAULTS: dict[str, tuple[str, Callable[[list[str], Rows], None]]] = {
    "Mandatory field missing": ("The scheme name field is gone", _column),
    "Empty mandatory values": ("Three NAV values are empty", _empty),
    "Invalid dates": ("Two dates say 31 February", _dates),
    "Text in a number field": ("Two NAV values say 'see note'", _text),
    "Far fewer records": ("4 schemes in place of 12", _short),
    "Duplicate record": ("One scheme is sent twice", _double),
    "Value out of range": ("One NAV is 1,000 times too high", _range),
    "New field added": ("The publisher added a field", _schema),
}


def run(faults: list[str], session: str) -> tuple[Report, list[str], Rows]:
    """One normal day, then the same answer with these faults."""
    header, rows = list(d.NAV_KEYS), [list(r) for r in d.NAV_ROWS]
    for name in sorted(faults, key=lambda n: n in ("Mandatory field missing",
                                                   "Far fewer records")):
        FAULTS[name][1](header, rows)       # faults that remove cells come last
    box = Box("quality", session)
    box.reset()
    box.register("nav_api", d.NAV_API_YAML)
    box.site = Site({d.NAV_API_URL: d.api(d.NAV_KEYS, d.NAV_ROWS)})
    box.run("nav_api")
    box.site = Site({d.NAV_API_URL: d.api(header, rows)})
    report = box.run("nav_api")
    box.reset()
    return report, header, rows

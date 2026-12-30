"""Data quality: put real faults into the sample file and let the engine judge it."""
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
    h.append("Riskometer")
    for row in r:
        row.append("Very High")


# name -> (what a reader sees, how it is made)
FAULTS: dict[str, tuple[str, Callable[[list[str], Rows], None]]] = {
    "Mandatory column missing": ("The scheme name column is gone", _column),
    "Empty mandatory values": ("Three NAV values are empty", _empty),
    "Invalid dates": ("Two dates say 31 February", _dates),
    "Text in a number column": ("Two NAV values say 'see note'", _text),
    "Far fewer records": ("4 schemes in place of 12", _short),
    "Duplicate record": ("One scheme is in the file twice", _double),
    "Value out of range": ("One NAV is 1,000 times too high", _range),
    "New column added": ("The publisher added a column", _schema),
}


def run(faults: list[str], session: str) -> tuple[Report, list[str], Rows]:
    """One normal day, then the same file with these faults."""
    header, rows = list(d.NAV_HEADER), [list(r) for r in d.NAV_ROWS]
    for name in sorted(faults, key=lambda n: n in ("Mandatory column missing",
                                                   "Far fewer records")):
        FAULTS[name][1](header, rows)       # faults that remove cells come last
    box = Box("quality", session)
    box.reset()
    box.register("nav", d.nav_yaml())
    box.site = Site({d.NAV_URL: d.xlsx(d.NAV_HEADER, d.NAV_ROWS)})
    box.run("nav")
    box.site = Site({d.NAV_URL: d.xlsx(header, rows)})
    report = box.run("nav")
    box.reset()
    return report, header, rows

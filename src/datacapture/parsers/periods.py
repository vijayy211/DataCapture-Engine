"""Which month, year or day does a figure in a sentence belong to?

    '6.27% in November, 6.09% in October 2026'  ->  Nov 2026, Oct 2026

Plain rules, no model. Every date becomes a stretch of days, so a month, a quarter,
a financial year and a day can be compared. mapping/places.py uses it only for sources
with `match.period`. When a date cannot be read for certain the answer is None, and the
place is then settled by Claude, never by a guess.

Years of India: FY 2025-26 and FY26 are April 2025 to March 2026. 05/12/2026 is 5 December.
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date

KEYWORDS = ("latest", "oldest", "next")
MAX_MONTHS = 3              # a month without a year: so close to a month with one, at most
_MONTHS = {name: n for n in range(1, 13)
           for name in (calendar.month_name[n].lower(), calendar.month_abbr[n].lower())}
_MONTHS["sept"] = 9
_M = "(?P<month>" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + r")\b\.?"
_D = r"(?P<day>\d{1,2})(?:st|nd|rd|th)?"
_Y = r"(?P<year>(?:19|20)\d\d)(?![\d%]|\.\d)"
_Y2 = r"(?P<end>(?:20)?\d\d)(?![\d%]|\.\d)"
_QUARTERS = {"first": 1, "second": 2, "third": 3, "fourth": 4}
_Q = r"(?:Q(?P<q>[1-4])|(?P<nth>first|second|third|fourth)\s+quarter)"
_UNIT = r"(?:day|week|fortnight|month|quarter|year)"
_FORMS = [(kind, re.compile(pattern, re.I)) for kind, pattern in (
    ("day", r"(?<![\d.])(?P<year>(?:19|20)\d\d)-(?P<m>\d\d)-(?P<day>\d\d)(?!\d)"),
    ("day", r"(?<![\d./-])(?P<day>\d{1,2})[-/.](?P<m>\d{1,2})[-/.](?P<year>(?:19|20)\d\d)(?!\d)"),
    ("quarter", rf"\b{_Q}\s*(?:of\s+)?,?\s*(?P<fy>FY)\s*(?:(?:20)?\d\d\s*[-\u2013/]\s*)?'?{_Y2}"),
    ("quarter", rf"\b{_Q}\s*(?:of\s+)?,?\s*{_Y}"),
    ("fy", rf"\b(?:FY|financial year|fiscal year|fiscal)\s*'?(?:(?:20)?\d\d\s*[-\u2013/]\s*)?{_Y2}"),
    ("fy", r"(?<![\d.-])20(?P<start>\d\d)\s*[-\u2013/]\s*(?P<end>(?:20)?\d\d)(?![\d%]|[-./]\d)"),
    ("day", rf"(?<![\d.])\b{_D}(?:\s+of)?[-\s]+{_M}(?:[-,\s]+{_Y})?"),
    ("month", rf"\b{_M}(?:\s+of)?[-,\s]+{_Y}"),
    ("day", rf"\b{_M}\s+{_D}(?![\d%]|[.,]\d)(?:,?\s+{_Y})?"),
    ("month", rf"\b{_M}\s?[-']\s?(?P<end>\d\d)(?![\d%]|\.\d)"),
    ("bare", rf"\b{_M}"),
    ("earlier", rf"\b(?:last|previous|prior|preceding)\s+{_UNIT}\b|\byesterday\b|"
                rf"\b(?:an?|one|two|three|six|\d+)\s+{_UNIT}s?\s+(?:ago|earlier|before)\b"),
    ("year", rf"(?<![\d.,/-]){_Y}(?!,\d)"))]
_IN = re.compile(r"(?:\b(?:in|for|of|during|since|from|to|by|until|till|and|through|end|mid|early|late)|"
                 r"[(,|:])[\s-]*$", re.I)
_BREAK = re.compile(r"[,;)]|\b(?:and|but|while|whereas|vs|versus|against|compared|from|to|than|"
                    r"up|down|after|before)\b", re.I)


_TO = re.compile(r"\s*(?:to|till|until|-|\u2013)\s*", re.I)


def today() -> date:
    return date.today()


@dataclass(frozen=True)
class Period:
    start: date
    end: date

    def __str__(self) -> str:
        return "earlier" if self == EARLIER else f"{self.start} to {self.end}"

    def inside(self, other: "Period") -> bool:
        return other.start <= self.start and self.end <= other.end

    def before(self, other: "Period") -> bool:
        """All of it. Nov 2026 is neither before nor after the year 2026."""
        return self.end < other.start


EARLIER = Period(date.min, date.min)        # 'last month', 'a year ago': no date, but old


def read(text: str) -> Period | None:
    """Back from str(period)."""
    if text == "earlier":
        return EARLIER
    start, _, end = text.partition(" to ")
    try:
        return Period(date.fromisoformat(start), date.fromisoformat(end))
    except ValueError:
        return None


def _months(year: int, month: int, count: int = 1) -> Period:
    last = month + count - 1
    y, m = year + (last - 1) // 12, (last - 1) % 12 + 1
    return Period(date(year, month, 1), date(y, m, calendar.monthrange(y, m)[1]))


def _full(year: str) -> int:
    return int(year) if len(year) == 4 else 2000 + int(year)


@dataclass
class Found:
    start: int
    stop: int
    period: Period | None
    month: int = 0              # a month, and a day, without a year
    day: int = 0


def _period(kind: str, m: re.Match, text: str) -> Found | None:
    got = {k: v for k, v in m.groupdict().items() if v}
    found = Found(m.start(), m.end(), None)
    month = _MONTHS.get(got.get("month", "").lower(), 0)
    if month in (3, 5) and m["month"].lower() in ("march", "may", "mar") and "year" not in got and (
            not m["month"][0].isupper() or not _IN.search(text[:m.start()]) and "day" not in got):
        return None                     # 'prices may rise'
    if month and not m["month"][0].isupper() and kind == "bare":
        return None
    if kind == "earlier":
        found.period = EARLIER
    elif kind == "quarter":
        q = int(got["q"]) if "q" in got else _QUARTERS[got["nth"].lower()]
        found.period = (_months(_full(got["end"]) - (q < 4), q * 3 + 1 if q < 4 else 1, 3)
                        if "fy" in got else _months(int(got["year"]), q * 3 - 2, 3))
    elif kind == "fy":
        end = _full(got["end"])
        if "start" in got and end != 2000 + int(got["start"]) + 1:
            return None
        found.period = _months(end - 1, 4, 12)
    elif kind == "year":
        found.period = _months(int(got["year"]), 1, 12)
    elif "end" in got:
        found.period = _months(_full(got["end"]), month)
    elif kind == "month":
        found.period = _months(int(got["year"]), month)
    elif kind == "bare":
        found.month = month
    else:
        day, month = int(got["day"]), month or int(got["m"])
        if "m" in got and month > 12 >= day:
            day, month = month, day
        if not 1 <= month <= 12 or not 1 <= day <= 31:
            return None
        if "year" not in got:
            found.month, found.day = month, day
            return found
        try:
            only = date(int(got["year"]), month, day)
        except ValueError:
            return None
        found.period = Period(only, only)
    return found


def _with_day(year: int, one: Found) -> Period | None:
    if not one.day:
        return _months(year, one.month)
    try:
        only = date(year, one.month, one.day)
    except ValueError:
        return None
    return Period(only, only)


def _add_years(found: list[Found]) -> None:
    """'in November from 6.09% in October of 2026': the year that brings it closest to a
    date with one. No year in the sentence: the last such month that has begun."""
    known = [f.period.start for f in found if f.period and f.period != EARLIER
             and (f.period.end - f.period.start).days < 100]
    years = [f.period for f in found if f.period and f.period != EARLIER
             and (f.period.end - f.period.start).days >= 100]
    now = today()
    for one in found:
        if one.period or not one.month:
            continue
        if known:
            def far(year: int) -> int:
                return min(abs((year - k.year) * 12 + one.month - k.month) for k in known)
            year = min(range(min(known).year - 1, max(known).year + 2), key=far)
            one.period = _with_day(year, one) if far(year) <= MAX_MONTHS else None
        elif years:
            fits = {p for y in years for year in (y.start.year, y.end.year)
                    if (p := _with_day(year, one)) and p.inside(y)}
            one.period = fits.pop() if len(fits) == 1 else None
        else:
            this = _with_day(now.year, one)
            one.period = this if this and this.start <= now else _with_day(now.year - 1, one)


def dates(text: str) -> list[Found]:
    """Every date in the text, in its order. Longer forms first, nothing twice."""
    out: list[Found] = []
    for kind, pattern in _FORMS:
        for m in pattern.finditer(text):
            if any(m.start() < f.stop and f.start < m.end() for f in out):
                continue
            if one := _period(kind, m, text):
                out.append(one)
    out.sort(key=lambda f: f.start)
    _add_years(out)
    for a, b in zip(out[:], out[1:]):           # 'July to September 2026' is one stretch
        if a.period and b.period and EARLIER not in (a.period, b.period) and (
                _TO.fullmatch(text[a.stop:b.start]) and a.period.start <= b.period.start):
            b.start, b.period = a.start, Period(a.period.start, b.period.end)
            out.remove(a)
    return out


def parse(text: str) -> Period | None:
    """A period written in the YAML: 'November 2026', 'FY 2025-26', '2026'."""
    found = dates(text)
    whole = len(found) == 1 and found[0].start == 0 and found[0].stop == len(text)
    has_year = re.search(r"\d\d", text)
    return found[0].period if whole and has_year and found[0].period != EARLIER else None


def of_figures(text: str, figures: list[tuple[int, int]]) -> list[Period | None]:
    """The date of each figure, given as (start, stop). It stands behind the figure or before
    it; commas and words such as 'from' and 'and' show to which of two it belongs."""
    found = [f for f in dates(text)
             if not any(f.start < stop and start < f.stop for start, stop in figures)]
    if not found or not figures:
        return [None] * len(figures)
    edges = [0, *(x for pair in figures for x in pair), len(text)]
    gaps: list[list[list[Found]]] = []          # per gap, per piece between the breaks
    for start, stop in zip(edges[::2], edges[1::2]):
        inside = [f for f in found if start <= f.start and f.stop <= stop]
        masked = list(text[start:stop])
        for f in inside:
            masked[f.start - start:f.stop - start] = "#" * (f.stop - f.start)
        cuts = [start + m.start() for m in _BREAK.finditer("".join(masked))]
        if start and stop < len(text):
            pieces = [[f for f in inside if sum(c < f.start for c in cuts) == n]
                      for n in range(len(cuts) + 1)]
        else:
            pieces = [inside]
        gaps.append(pieces)
    first, last = gaps[0][0], gaps[-1][0]
    behind = bool(last) and not first           # how this sentence is written
    ahead = bool(first) and not last
    out: list[Period | None] = []
    sure = [True] * len(figures)
    after: list[Found | None] = [None] * len(figures)
    before: list[Found | None] = [None] * len(figures)
    before[0] = first[-1] if first else None
    after[-1] = last[0] if last else None
    for n, pieces in enumerate(gaps[1:-1]):
        if not any(pieces):
            continue
        if len(pieces) > 1 and pieces[0]:
            after[n] = pieces[0][0]
        if len(pieces) > 1 and pieces[-1]:
            before[n + 1] = pieces[-1][-1]
        if after[n] or before[n + 1]:
            continue
        middle = [f for piece in pieces for f in piece]
        if behind and not ahead:
            after[n] = middle[0]
        elif ahead and not behind:
            before[n + 1] = middle[-1]
        else:
            sure[n] = sure[n + 1] = False
    for n in range(len(figures)):
        one, two = (f.period if f else None for f in (after[n], before[n]))
        if after[n] and before[n] and one != two:
            # 'In 2026 it rose to 6% in November': the closer one. Else how it is written.
            if one and two and one.inside(two) or n == 0 or behind:
                two = None
            elif one and two and two.inside(one) or ahead:
                one = None
            else:
                one = two = None
        out.append((one or two) if sure[n] else None)
    return out


def choose(given: list[Period | None], keyword: str) -> int | None:
    """Which one is the `latest`, the `oldest`, the `next` or that of a fixed period?
    None: the dates do not say. A date in the future is never the latest."""
    now = today()
    if keyword not in KEYWORDS:
        wanted = parse(keyword)
        fits = [n for n, p in enumerate(given) if p and wanted and p.inside(wanted)]
        return fits[0] if len(fits) == 1 else None
    if None in given:
        return None
    if keyword == "latest":
        left = [n for n, p in enumerate(given) if p.start <= now]
    elif keyword == "next":
        left = [n for n, p in enumerate(given) if p.start > now]
    else:
        left = list(range(len(given)))
    if not left:
        return None
    pick = (max if keyword == "latest" else min)(left, key=lambda n: given[n].start)
    ours = given[pick]
    clear = all(given[n].before(ours) or ours.before(given[n])
                for n in range(len(given)) if n != pick)
    return pick if clear else None


def wrong(period: Period | None, last: Period | None, keyword: str) -> str:
    """Why a figure with this date cannot be ours, compared with last time's."""
    if keyword not in KEYWORDS:
        wanted = parse(keyword)
        return "" if period and wanted and period.inside(wanted) else (
            f"its date is {period or 'not given'}, not in {keyword}")
    if period is None:
        return ""
    if keyword == "latest" and period.start > today():
        return f"its date, {period}, is in the future"
    if keyword == "next" and period.start <= today():
        return f"its date, {period}, is not in the future"
    if last and keyword == "latest" and period.before(last):
        return f"its date, {period}, is older than last time's, {last}"
    if last and keyword == "oldest" and last.before(period):
        return f"its date, {period}, is newer than last time's, {last}"
    return ""

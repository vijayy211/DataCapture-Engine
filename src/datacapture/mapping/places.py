"""Which row is the right one when a name appears in more than one place?

Only for text sources whose YAML has a `match:` block. The regex finds rows by
their NAME, and a page may print the same name twice with different numbers:

    Highlights                  Policy Rates
    | Policy Repo Rate | 20% |  | Policy Repo Rate | 5% |

Nothing is broken, so no repair would ever run. This decides, in this order:

    match.order: true    the page has a fixed layout
        found as often as last time?  no -> ask Claude, nothing else counts
        ours was the 2nd: today's 2nd is compared with it, and with nothing else
    match.order: false   places move about, the count does not matter
        what is remembered of ours is compared with every place of today, and the
        highest score is ours, if no other place comes close. Two figures in one
        sentence read alike: there the order inside the sentence decides, ours was
        the 1st of 2, so today's 1st of 2 is compared
    running text, with the meaning model: the text around it is about another topic
                                    -> ask Claude, whatever the words score
    running text: a word that carries the meaning was swapped for another
                                    -> ask Claude ('is 6%' became 'was 6%')
    match.period: of several figures with a date the latest (oldest, next) is ours. The
        dates do not say it, or ours is older than last time -> ask Claude
    running text: ours has the word of the other figure in front of it now
                                    -> ask Claude ('to 6% from 5%', 'from 5% to 6%')
    the score is below match.confidence, or it is not clear -> ask Claude. Always,
        for a single place too: it may be another one than last time
    name is gone                    -> ask Claude (repair/pick_row.py)
    Claude not sure                 -> hold; nothing is published

What "last time" looked like is in data/memory/<source>.json, written after
every publish. How often a name was found, and which one was ours, is also in
the YAML (`match.seen`). docs/ARCHITECTURE.md, 6, has the rules.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Callable

from .. import settings
from ..models import MatchSpec, Source
from ..parsers import periods
from ..parsers.base import RawRow, normalise_key
from . import semantic
from .alike import MAX_TURNED, SKIP_WORDS, Turned, alike, numbers, overlap, steady, turned, words

WEIGHTS = {"heading": 35, "neighbours": 35, "name": 15, "position": 10, "value": 5}
MIN_LEAD = 20               # without the order: how far ahead of the next place
NEIGHBOURS = 2              # names remembered above the row, and as many below
RENAME_CHOICES = 3          # how many look-alikes Claude is shown
MIN_SIMILAR = 0.50
MIN_SAME_PLACE = 0.60
MIN_SAME_SENTENCE = 0.50
MAX_WORDS = MatchSpec.words     # the meaning model drops what is behind 256 tokens, about 200 words
MIN_TOPIC = MatchSpec.topic     # meaning, 0..100: below it the text is about something else
STEADY = {"percent", "ratio"}       # kinds of value that move slowly


@dataclass
class Spot:
    """One place on the page where a name was found, or was found last time."""
    name: str
    value: str
    kind: str
    heading: str = ""
    neighbours: list[str] = field(default_factory=list)
    position: int = 1               # 1st, 2nd... place this name appears
    count: int = 0                  # how often it was found; 0 = not known
    sentence: str = ""              # in running text; `neighbours` are then the
                                    # sentences before and after it
    before: int = -1                # how many of them stand before it; -1 = not known
    nth: int = 0                    # 1st, 2nd... figure of this name in its sentence,
    among: int = 0                  # of so many; 0 = no sentence, or not known
    lead: str = ""                  # the word before the figure, see parsers/base.Place
    leads: list[str] = field(default_factory=list)
    period: str = ""                # the date of the figure, see parsers/periods.py


@dataclass
class Doubt:
    """A question the scores could not settle."""
    name: str
    last: Spot | None
    options: list[Spot]
    why: str
    renamed: bool = False


@dataclass
class Answer:
    option: int | None              # index into Doubt.options; None = none of them
    reason: str = ""


@dataclass
class Picked:
    rows: list[RawRow]
    notes: list[str] = field(default_factory=list)      # for the terminal
    warnings: list[str] = field(default_factory=list)   # worth an alert
    unsure: list[str] = field(default_factory=list)     # must not publish
    aliases: dict[str, str] = field(default_factory=dict)   # new name -> ours
    seen: dict[str, str] = field(default_factory=dict)      # name -> '2 of 3', if new
    memory: dict[str, Spot] = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)    # names not on the page at all


# --- what kind of value is it ----------------------------------------------

_NUMBER = re.compile(r"-?\d[\d,]*\.?\d*")


def number(text: str) -> float | None:
    found = _NUMBER.search(text)
    return float(found.group().replace(",", "")) if found else None


def kind_of(name: str, value: str) -> str:
    """Read off the value itself, so nobody has to declare it."""
    text = value.strip()
    if "%" in text:
        return "percent"
    if not re.search(r"\w", text):
        return "blank"
    if re.fullmatch(r"\d+(\.\d+)?\s*:\s*\d+(\.\d+)?", text):
        return "ratio"
    if re.search(r"\d{1,4}[-/ ](\d{1,2}|[A-Za-z]{3,9})[-/ ,]+\d{2,4}", text):
        return "date"
    if re.fullmatch(r"[^\w-]*-?[\d,]+(\.\d+)?\W*", text):
        return "ratio" if "ratio" in name.lower().split() else "number"
    return "text"


def near(old: str, new: str) -> bool | None:
    """Has a slow-moving value moved only a little? None: cannot say."""
    a, b = number(old), number(new)
    return None if a is None or b is None else abs(a - b) <= max(1.0, abs(a) * 0.25)


# --- how much does this place look like last time ---------------------------

def _prose(spot: Spot) -> str:
    return " ".join([spot.sentence, *spot.neighbours])


def window(spot: Spot, limit: int = MAX_WORDS) -> tuple[list[str], list[str], list[str]]:
    """The heading and the text around a place, for the meaning model: at most `limit`
    words. The name, the value and what is between them stay in the middle; the same
    number of words is kept on both sides, more only when the other side has fewer.
    Returns (words before, the middle, words after); the heading is not in it."""
    text = spot.sentence
    name = re.search(r"\s+".join(map(re.escape, spot.name.split())) or r"(?!)", text, re.I)
    value = [m for m in re.finditer(re.escape(spot.value.rstrip("% ")) or r"(?!)", text)]
    if name and value:              # the same figure twice: the one closest to the name
        value.sort(key=lambda m: min(abs(m.start() - name.end()), abs(name.start() - m.end())))
    ends = [x for x in (name, *value[:1]) if x]
    start = min((x.start() for x in ends), default=0)
    stop = max((x.end() for x in ends), default=len(text))
    start = text.rfind(" ", 0, start) + 1                   # whole words
    stop = next((i for i in range(stop, len(text)) if text[i] == " "), len(text))
    split = spot.before if spot.before >= 0 else len(spot.neighbours) // 2
    left = [*" ".join(spot.neighbours[:split]).split(), *text[:start].split()]
    right = [*text[stop:].split(), *" ".join(spot.neighbours[split:]).split()]
    middle = text[start:stop].split()[:limit]
    room = max(0, limit - len(spot.heading.split()) - len(middle))
    each = room // 2
    first = min(len(left), max(each, room - len(right)))
    return left[len(left) - first:], middle, right[:room - first]


def topic_text(spot: Spot, limit: int = MAX_WORDS) -> str:
    """What the meaning model reads. A short text is left as it is."""
    whole = f"{spot.heading} {_prose(spot)}"
    if len(whole.split()) > limit:
        whole = " ".join([spot.heading, *(w for part in window(spot, limit) for w in part)])
    return steady(whole)


def _parts(last: Spot, spot: Spot, around: set[str], order: bool = True) -> dict[str, float]:
    """Each part 0..1. A part last time cannot speak to is left out, and the
    rest is scaled up to 100."""
    parts = {"name": overlap(last.name, spot.name)}
    if order:
        parts["position"] = float(last.position == spot.position)
    if last.heading:
        parts["heading"] = alike(last.heading, spot.heading, SKIP_WORDS, meaning=False)
    if last.sentence or spot.sentence:      # prose: compared by its words
        parts["neighbours"] = alike(_prose(last), _prose(spot), SKIP_WORDS, meaning=False)
    elif last.neighbours:
        # '6.20% GS 2029' becomes '6.33% GS 2035': still the row of a bond.
        now = {steady(a) or a for a in around}
        parts["neighbours"] = (sum((steady(n) or normalise_key(n)) in now
                                   for n in last.neighbours) / len(last.neighbours))
    if last.kind in STEADY:
        close = near(last.value, spot.value)
        if close is not None:
            parts["value"] = float(close)
    return parts


def score(last: Spot, spot: Spot, around: set[str], order: bool = True) -> float:
    parts = _parts(last, spot, around, order)
    return round(100 * sum(WEIGHTS[k] * v for k, v in parts.items())
                 / sum(WEIGHTS[k] for k in parts), 1)


def off_topic(last: Spot | None, spot: Spot, need: int = MIN_TOPIC,
              limit: int = MAX_WORDS) -> str:
    """Is the text here about something else than last time? The name alone may
    stand in a film review. The model can only stop a place, never recommend one:
    a forecast is close in meaning too. Empty: no, or it cannot be said."""
    if last is None or not last.sentence or not spot.sentence or not semantic.available():
        return ""
    then, now = topic_text(last, limit), topic_text(spot, limit)
    if not then or not now or then == now:
        return ""
    close = 100 * semantic.similarity(then, [now])[0]
    return "" if close >= need else (
        f"the text at place {spot.position} is about another topic: meaning {close:.0f}, "
        f"{need} is needed")


def compare_words(last: Spot, spot: Spot, match: MatchSpec) -> Turned:
    """The words of the name do not count, nor those of a new name that is in the YAML:
    that was settled before."""
    names = " ".join([spot.name, *(n for n, ours in match.aliases.items() if ours == spot.name)])
    return turned(last.sentence, spot.sentence, frozenset(words(names)),
                  numbers(match.turn_words))


def same_turn(last: Spot, spot: Spot) -> bool:
    """Ours was the 1st of 2 figures in its sentence: in a sentence with 2 only the 1st can
    be ours. With another number of figures nothing is known, all of them stay."""
    return not last.nth or spot.among != last.among or spot.nth == last.nth


def traded(last: Spot, spot: Spot) -> bool:
    """'to 6% from 5%' became 'from 5% to 6%': the same words, and the 1st is now the old one."""
    return bool(last.lead) and spot.lead != last.lead and spot.lead in last.leads


def swapped(last: Spot | None, spot: Spot, match: MatchSpec, dated: bool = False) -> str:
    """`dated`: match.period has chosen this figure, so its place in the sentence is free.
    One small word hardly moves the score, and 'was' is not 'is'. Empty: no such
    swap, or no sentence to compare. The rule is in alike.turned."""
    if last is None or not last.sentence or not spot.sentence:
        return ""
    found = compare_words(last, spot, match)
    lost, came = found.words
    if found.swapped:
        return (f"words that carry the meaning were swapped at place {spot.position}: "
                f"{', '.join(lost)} -> {', '.join(came)} ({found.share:.2f}, at most "
                f"{MAX_TURNED} is allowed)")
    if found.added:
        return (f"words that can change the meaning were added at place {spot.position}: "
                f"{', '.join(found.added)}")
    return (f"the figures of the sentence changed places at place {spot.position}: ours stood "
            f"behind '{last.lead}', this one stands behind '{spot.lead}'"
            if not dated and traded(last, spot) else "")


def by_date(spots: list[Spot], keyword: str) -> dict[int, int | None]:
    """For figures that differ only in number and date: which of them has the right date.
    The figures of one sentence; then of sentences with the same words under one heading, if
    their dates say it. When they do not, the text around them decides, as without a date.
    index -> index of the right one, None = the dates do not say. Single ones are left out."""
    one: dict[tuple[str, str], list[int]] = defaultdict(list)
    many: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i, spot in enumerate(spots):
        if keyword and spot.sentence and spot.kind not in ("none", "blank"):
            one[spot.heading, spot.sentence].append(i)
            many[normalise_key(spot.heading), steady(spot.sentence)].append(i)
    out: dict[int, int | None] = {}
    for wide, ids in [*((False, x) for x in one.values()), *((True, x) for x in many.values())]:
        given = {(spots[i].value, spots[i].period): i for i in reversed(ids)}   # printed twice
        if len(given) < 2:
            continue
        ids_ = sorted(given.values())
        found = periods.choose([periods.read(spots[i].period) for i in ids_], keyword)
        if found is not None or not wide:
            out |= dict.fromkeys(ids, None if found is None else ids_[found])
    return out


def wrong_date(last: Spot | None, spot: Spot, keyword: str, unclear: bool = False) -> str:
    """match.period says no to this figure. Empty: fine, or switched off."""
    if not keyword or not spot.sentence:
        return ""
    then = periods.read(last.period) if last else None
    if unclear and (then or keyword not in periods.KEYWORDS):
        return f"the dates in the text do not say which figure is ours ({keyword})"
    why = periods.wrong(periods.read(spot.period), then, keyword)
    return f"match.period is '{keyword}': {why}" if why else ""


# --- memory -----------------------------------------------------------------

def load(key: str) -> dict[str, Spot]:
    try:
        data = json.loads((settings.MEMORY_DIR / f"{key}.json").read_text(encoding="utf-8"))
        known = Spot.__dataclass_fields__
        return {n: Spot(**{k: v for k, v in s.items() if k in known}) for n, s in data.items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def save(key: str, memory: dict[str, Spot]) -> None:
    """Never fails a good run: without a memory the next run just learns again."""
    try:
        settings.MEMORY_DIR.mkdir(parents=True, exist_ok=True)
        (settings.MEMORY_DIR / f"{key}.json").write_text(
            json.dumps({n: asdict(s) for n, s in memory.items()}, indent=1,
                       ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


# --- the decision -----------------------------------------------------------

Seen = tuple[Spot, set[str]]        # a place, and every other name in its table


def _spots(source: Source, rows: list[RawRow]) -> list[Seen]:
    spec = source.match
    names = [str(r.get(spec.name) or "").strip() for r in rows]
    names = [spec.aliases.get(n, n) for n in names]
    tables: dict[Any, list[int]] = defaultdict(list)
    for i, row in enumerate(rows):
        tables[row.place.table].append(i)
    count: dict[str, int] = defaultdict(int)
    inside: dict[tuple[str, int], list[Spot]] = defaultdict(list)       # one sentence
    out = []
    kinds = [kind_of(n, str(r.get(spec.value) or "")) for n, r in zip(names, rows)]
    figures = {normalise_key(n) for n, k in zip(names, kinds) if k not in ("blank", "text")}
    values = {normalise_key(n) for n, k in zip(names, kinds) if k != "blank"}
    for i, row in enumerate(rows):
        key = normalise_key(names[i])
        # A place without a figure is not a place, when the name has one elsewhere.
        if spec.count_by == "value" and (
                kinds[i] == "blank" and key in values or kinds[i] == "text" and key in figures):
            out.append((Spot(names[i], "", "none"), set()))
            continue
        others = [j for j in tables[row.place.table] if names[j] != names[i]]
        closest = ([j for j in others if j < i][-NEIGHBOURS:]
                   + [j for j in others if j > i][:NEIGHBOURS])
        count[normalise_key(names[i])] += 1
        value = str(row.get(spec.value) or "").strip()
        if row.place.sentence:
            told = inside[normalise_key(names[i]), row.place.table]
            told.append(Spot(names[i], value, kind_of(names[i], value), row.place.heading,
                             list(row.place.around), count[normalise_key(names[i])],
                             sentence=row.place.sentence, before=row.place.before,
                             nth=len(told) + 1, lead=row.place.lead,
                             leads=list(row.place.leads), period=row.place.period))
            out.append((told[-1], set()))
            continue
        out.append((Spot(names[i], value, kind_of(names[i], value), row.place.heading,
                         [names[j] for j in closest], count[normalise_key(names[i])]),
                    {normalise_key(names[j]) for j in others}))
    for told in inside.values():
        for spot in told:
            spot.among = len(told)
    for spot, _ in out:
        spot.count = count[normalise_key(spot.name)]
    return out


def _expected(source: Source, name: str, last: Spot | None) -> tuple[int, int]:
    """(which place is ours, how often the name was found); (0, 0) when nothing
    is known. The YAML speaks first: a person can read and change it."""
    listed = {normalise_key(n): t for n, t in source.match.seen.items()}
    if text := listed.get(normalise_key(name)):
        place, _, count = text.partition(" of ")
        return int(place), int(count)
    return (last.position, last.count) if last and last.count else (0, 0)


def _where(spot: Spot) -> str:
    return f"{spot.value} under '{spot.heading or 'no heading'}' (place {spot.position})"


def _same_kind(last: Spot | None, spot: Spot) -> bool:
    return last is None or "blank" in (last.kind, spot.kind) or last.kind == spot.kind


def resolve(source: Source, rows: list[RawRow],
            ask: Callable[[Source, list[Doubt]], list[Answer | str]] | None = None
            ) -> Picked:
    """`ask` settles all doubts of a run in ONE call. It returns, per doubt, an
    Answer, or a string saying why there is none."""
    if source.match is None or not rows:
        return Picked(rows)
    wanted = {normalise_key(n): n for n in source.match.only}
    memory = {n: s for n, s in load(source.key).items()
              if not wanted or normalise_key(n) in wanted}
    known = {normalise_key(n): s for n, s in memory.items()}
    spots = _spots(source, rows)
    groups: dict[str, list[int]] = defaultdict(list)
    for i, (spot, _) in enumerate(spots):
        if spot.kind != "none":
            groups[normalise_key(spot.name)].append(i)

    out = Picked([])
    keep: dict[int, str] = {}           # row index -> the name it is published under
    doubts: list[tuple[Doubt, list[int]]] = []

    def doubt(name: str, last: Spot | None, ids: list[int], why: str,
              renamed: bool = False) -> None:
        doubts.append((Doubt(name, last, [spots[i][0] for i in ids], why, renamed), ids))

    for key, ids in groups.items():
        if wanted and key not in wanted:
            continue
        last = known.get(key)
        name = last.name if last else wanted.get(key, spots[ids[0]][0].name)
        pinned = source.match.under.get(name)
        if pinned:
            under = [i for i in ids
                     if normalise_key(spots[i][0].heading) == normalise_key(pinned)]
            if len(under) != 1:
                doubt(name, last, ids, f"{len(under)} of them are under '{pinned}', "
                                       "the heading the YAML names")
                continue
            ids = under

        order, limit = source.match.order_matters(name), source.match.confidence_for(name)
        topic = source.match.topic_for(name), source.match.words_for(name)
        points = {i: score(last, *spots[i], order) for i in ids} if last else {}
        ranked = sorted(ids, key=lambda i: -points[i]) if last else ids
        place, count = _expected(source, name, last)
        changed = bool(count) and not pinned and len(ids) != count
        if changed and order:
            doubt(name, last, ranked, f"found {len(ids)} time(s) on the page, "
                                      f"{count} time(s) before")
            continue

        # Figures with a date each: the right one stands for all of its sentence, also
        # for the place number.
        wish = source.match.period_for(name)
        right = {ids[a]: b if b is None else ids[b] for a, b in
                 by_date([spots[i][0] for i in ids], wish).items()} if not pinned else {}
        unclear = {i for i, j in right.items() if j is None}
        settled = {i: j for i, j in right.items() if j is not None}
        if order and place and place <= len(ids) and (j := settled.get(ids[place - 1])) is not None:
            spots[j] = replace(spots[j][0], position=place), spots[j][1]
            if last:
                points[j] = score(last, *spots[j], order)

        valued = [i for i in ids if spots[i][0].kind != "blank"] or ids
        if len(valued) == 1:
            ids = valued
            spot, around = spots[ids[0]]
            if not pinned and (other := off_topic(last, spot, *topic)):
                doubt(name, last, ids, f"only one place has a value: {_where(spot)}; {other}")
                continue
            # Being the only one proves nothing: ours may be gone, and this one is
            # another. Only a heading that a person forced in the YAML needs no score.
            if last and not pinned and points[ids[0]] < limit:
                doubt(name, last, ids, "only one place has a value, and it does not read "
                      f"like ours: {_where(spot)} = {points[ids[0]]:.0f}, {limit} is needed")
                continue
            if not pinned and (other := swapped(last, spot, source.match)):
                doubt(name, last, ids, f"only one place has a value: {_where(spot)}; {other}")
                continue
            if not pinned and (other := wrong_date(last, spot, wish)):
                doubt(name, last, ids, f"only one place has a value: {_where(spot)}; {other}")
                continue
            if order and place and not changed and spot.count > 1 and not pinned and (
                    spot.position != place):
                doubt(name, last, ids, f"the only value is at place {spot.position}, ours "
                                       f"was at place {place}")
                continue
            if not _same_kind(last, spot):
                doubt(name, last, ids,
                      f"its value was a {last.kind}, now it is a {spot.kind}")
                continue
            # The value stands behind a comma or an 'and', or before the name. In
            # the sentence we know that is fine; in a new one it may be another's.
            known_here = (alike(last.sentence, spot.sentence, SKIP_WORDS, meaning=False)
                          >= MIN_SAME_SENTENCE if last
                          else bool(count))
            if rows[ids[0]].place.loose and not known_here:
                doubt(name, last, ids, "the sentence is new and the value may belong to "
                                       f"something else: '{spot.sentence}'")
                continue
            keep[ids[0]] = name
            if last and points[ids[0]] < limit:
                out.notes.append(f"'{name}' found once, but in a new place: {_where(spot)}")
            continue

        # New here, but the YAML says which one.
        if place and last is None and not changed and ids[place - 1] in valued and not (
                wrong_date(None, spots[settled.get(ids[place - 1], ids[place - 1])][0], wish,
                           ids[place - 1] in unclear)):
            keep[settled.get(ids[place - 1], ids[place - 1])] = name
            out.notes.append(f"'{name}' found in {len(ids)} places. Took number {place}, "
                             "as match.seen in the YAML says")
            continue
        if last is None or not place:
            doubt(name, last, ids, f"found in {len(ids)} places and there is no "
                                   "earlier place to compare with")
            continue
        ranked = every = [i for i in ranked if i in valued]
        why: list[str] = []
        if order:
            # Ours was the 2nd, so today's 2nd is the only one that is looked at.
            ours = ids[place - 1] if place <= len(ids) else None
            ours = settled.get(ours, ours)
            if ours not in valued:
                doubt(name, last, ranked, f"there is no value at place {place} any more")
                continue
            table = f"{_where(spots[ours][0])} = {points[ours]:.0f}"
        else:
            # What is remembered of ours, against every place of today. Of several
            # figures in one sentence only the one with the right date, or else the one in
            # our turn, is looked at.
            ranked = [i for i in ranked if (settled[i] == i if i in settled else
                                            same_turn(last, spots[i][0]))] or ranked
            ours = ranked[0]
            table = ", ".join(f"{_where(spots[i][0])} = {points[i]:.0f}" for i in ranked)
            rival = next((i for i in ranked
                          if spots[i][0].value != spots[ours][0].value), None)
            if rival is not None and points[ours] - points[rival] < MIN_LEAD:
                why.append("two places read almost alike")
        winner = spots[ours][0]
        if other := off_topic(last, winner, *topic):
            why.append(other)
        if other := swapped(last, winner, source.match, ours in settled):
            why.append(other)
        if other := wrong_date(last, winner, wish, ours in unclear):
            why.append(other)
        if points[ours] < limit:
            why.insert(0, f"place {winner.position} no longer reads like last time, "
                          f"{limit} is needed")
        if not _same_kind(last, winner):
            why.append(f"its value was a {last.kind}, now it is a {winner.kind}")
        if last.kind in STEADY and near(last.value, winner.value) is False:
            why.append(f"it was {last.value} last time, a big jump")
        if why:
            # Claude sees every place, also those the order or the date left out.
            doubt(name, last, every, f"found in {len(ids)} places, scores: {table}; "
                  + "; ".join(why))
        else:
            keep[ours] = name
            out.notes.append(f"'{name}' found in {len(ids)} places, scores: {table}. "
                             f"Took {winner.value}, "
                             + (f"the {wish} one by its date, {winner.period}" if ours in settled else
                                f"still number {place}" if order else
                                f"number {winner.position}; the order does not matter here")
                             + f". {limit} is needed")

    # A known name that is gone: renamed, or really gone? Never settled by a
    # score. 'Fixed Reverse Repo' replaced by 'Variable Reverse Repo' in the
    # same row would score like a rename, and it is another rate.
    fresh = [ids[0] for key, ids in groups.items() if len(ids) == 1
             and key not in known and key not in wanted]
    for name, last in memory.items():
        if normalise_key(name) in groups:
            continue
        ids = _look_alikes(last, fresh, spots)
        if ids:
            doubt(name, last, ids, "this name is gone; these new names look like it",
                  renamed=True)
        elif wanted:
            out.unsure.append(f"'{name}' is no longer on the page")
            out.missing.append(name)
        else:
            out.warnings.append(f"'{name}' is no longer on the page")
    never = [name for key, name in wanted.items() if key not in groups and key not in known]
    out.unsure += [f"'{name}' (match.only) is not on the page" for name in never]
    out.missing += never

    if doubts:
        _settle(source, doubts, ask, keep, out)
    if known:
        out.warnings += [f"new name on the page: '{spots[i][0].name}' = {spots[i][0].value}"
                         for i in fresh if keep.get(i) == spots[i][0].name]

    asked = {i for _, ids in doubts for i in ids}
    for i in sorted(keep):
        name, row, (spot, around) = keep[i], rows[i], spots[i]
        if str(row.get(source.match.name) or "").strip() != name:
            row = row.with_value(source.match.name, name)
        out.rows.append(row)
        old = known.get(normalise_key(name))
        new = replace(spot, name=name)
        if old and spot.kind == "blank":
            new.kind, new.value = old.kind, old.value
        order = source.match.order_matters(name)
        if old and i not in asked and (
                score(old, spot, around, order) < source.match.confidence_for(name)):
            # Taken because a person forced its heading. Do not LEARN the new
            # place: without that line, the old one is what finds it.
            new.heading, new.neighbours, new.before, new.position = (
                old.heading, old.neighbours, old.before, old.position)
        out.memory[name] = new
        # Only what is not the plain "1 of 1" has to be written down.
        place = f"{spot.position} of {spot.count}"
        at, _, count = source.match.seen.get(name, "1 of 1").partition(" of ")
        # What may differ every day is no news, and must not rewrite the YAML.
        if (order and at != str(spot.position)
                or source.match.count_matters(name) and count != str(spot.count)):
            out.seen[name] = place
    return out


def _look_alikes(last: Spot, fresh: list[int], spots: list[Seen]) -> list[int]:
    """The few new names that could be this one: close in meaning, or standing
    exactly where it stood."""
    def digits(text: str) -> list[str]:
        return re.findall(r"\d+(?:\.\d+)?", text)

    # '6.20% GS 2029' and '6.33% GS 2035' read alike and are two securities.
    ids = [i for i in fresh if digits(spots[i][0].name) == digits(last.name)
           and _same_kind(last, spots[i][0])]
    if not ids:
        return []
    meanings = semantic.closest(last.name, [spots[i][0].name for i in ids])
    ranked = []
    for i, meaning in zip(ids, meanings):
        parts = _parts(last, *spots[i])
        close = max(meaning, parts["name"])
        where = [parts[k] for k in ("heading", "neighbours") if k in parts]
        place = sum(where) / len(where) if where else 0.0
        if close >= MIN_SIMILAR or place >= MIN_SAME_PLACE:
            ranked.append((close + place, i))
    return [i for _, i in sorted(ranked, reverse=True)[:RENAME_CHOICES]]


def _settle(source: Source, doubts: list[tuple[Doubt, list[int]]], ask: Any,
            keep: dict[int, str], out: Picked) -> None:
    answers = (ask(source, [d for d, _ in doubts]) if ask
               else ["nobody to ask"] * len(doubts))
    given: set[int] = set()             # one row can answer only one question
    for (question, ids), answer in zip(doubts, answers):
        name = question.name
        shown = "; ".join(f"{o.name} = {_where(o)}" for o in question.options)
        if isinstance(answer, str):
            fix = (f'match.aliases: {{ "<new name>": "{name}" }}' if question.renamed
                   else f'match.under: {{ "{name}": "<heading>" }}')
            out.unsure.append(f"'{name}': {question.why}. Options: {shown}. Not decided: "
                              f"{answer}. To decide yourself, put in the YAML {fix}")
        elif answer.option is None and question.renamed and not source.match.only:
            out.warnings.append(f"'{name}' is no longer on the page "
                                f"(Claude: not a rename, {answer.reason})")
        elif answer.option is None:
            out.unsure.append(f"'{name}': Claude says none of these is right "
                              f"({answer.reason}). Options: {shown}")
        elif ids[answer.option] in given:
            out.unsure.append(f"'{name}': the row Claude chose already answers "
                              f"another name. Options: {shown}")
        else:
            chosen = question.options[answer.option]
            given.add(ids[answer.option])
            keep[ids[answer.option]] = name
            if question.renamed:
                out.aliases[chosen.name] = name
            out.warnings.append(
                f"'{name}': Claude chose {_where(chosen)}"
                + (f", now called '{chosen.name}'" if question.renamed else "")
                + f" -- {answer.reason}")

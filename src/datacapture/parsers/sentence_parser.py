"""Find a named figure in running text: 'The policy rate for Nov is 20%.'

For `shape: single` sources whose YAML has `parse.sentences`. There is no header
and no row here, so the NAME is the anchor and the value is looked for close to it:

    1. the page becomes sentences; hidden text is left out
    2. a name, or one of its other names, is found in a sentence
    3. its value is of the declared type and in the SAME sentence. `find` says for
       each name on which side it stands and how many words away at most; the other
       side is not looked at. Without an entry, while a YAML is being built: up to
       `after` characters behind the name, else up to `before` characters in front
    4. another name in between ends the search: that number belongs to it

Two values in reach are two places, never a guess: mapping/places.py then decides
as it does for a name that is on the page twice. docs/ARCHITECTURE.md, 6, has examples.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Iterable

from lxml import etree
from lxml import html as LH

from ..models import ParseSpec, SentenceSpec
from . import periods
from .base import DictRow, Place, normalise_key

ROOM = 5                        # `len` is so many times the distance at build time, unless
                                # the form gives another number
MAX_LEN = 100                   # words
CONTEXT = 2                     # sentences remembered on each side
MAX_SENTENCE = 300              # characters remembered of each
_INLINE = {"a", "abbr", "b", "bdi", "cite", "code", "em", "font", "i", "ins", "label", "mark",
           "q", "small", "span", "strong", "sub", "sup", "time", "u"}
_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6", "caption"}
_HIDDEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)
_END = re.compile(r"(?<=[.!?])\s+(?=[\"'(\u201c\u20b9]?[A-Z0-9])")
_SHORT = re.compile(r"\b(rs|no|mr|mrs|dr|vs|approx|viz|govt|ltd|w\.e\.f)\.$", re.I)
# Behind one of these a sentence may have moved on to something else.
_CLAUSE = re.compile(r",\s|;|\b(?:and|but|while|whereas)\b", re.I)

_MONTH = (r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec|january|february|march|"
          r"april|june|july|august|september|october|november|december)\b")
_NUM = r"\d[\d,]*(?:\.\d+)?"
_PERCENT = r"\s*(?:%|per\s?cent\b)"
KINDS = {
    "percent": rf"(?<![\w.,])(?:{_NUM}\s*[-\u2013]\s*)?-?{_NUM}{_PERCENT}",
    "ratio": rf"(?<![\w.,:]){_NUM}\s*:\s*{_NUM}(?![\w:])",
    "date": (rf"(?<!\w)(?:\d{{4}}-\d\d-\d\d|\d{{1,2}}[-/.]\d{{1,2}}[-/.]\d{{4}}|"
             rf"\d{{1,2}}(?:st|nd|rd|th)?[- ]{_MONTH}[-, ]+\d{{4}}|"
             rf"{_MONTH}\s\d{{1,2}}(?:st|nd|rd|th)?,?\s\d{{4}})(?!\d)"),
    # Not a percentage, a day of a month, or a part of a longer number.
    "number": (rf"(?<![\w.,:/])(?<!\d-)-?{_NUM}(?!{_PERCENT})(?!\w|[.,:]\d|[-/]\d)"
               rf"(?!\s+{_MONTH})"),
}
_PATTERNS = {kind: re.compile(pattern, re.I) for kind, pattern in KINDS.items()}
_YEAR = re.compile(r"(19|20)\d\d")
_MONEY = {"rs", "inr", "rupees", "usd", "us"}
_AFTER_MONTH = re.compile(_MONTH + r"\s*$", re.I)


@dataclass
class Sentence:
    text: str
    heading: str
    order: int                  # where on the page, to sort with table rows


def _hidden(node) -> bool:
    return node.get("hidden") is not None or bool(_HIDDEN.search(node.get("style") or ""))


def _join(left: str, right: str) -> str:
    """Inline tags carry no space of their own: 'rate<b>20%</b>' is two words,
    '6.<b>50</b>%' is one number."""
    if left and right and left[-1].isalpha() and right[0].isdigit():
        return f"{left} {right}"
    return left + right


def split(text: str) -> list[str]:
    out: list[str] = []
    for part in _END.split(re.sub(r"\s+", " ", text).strip()):
        if out and _SHORT.search(out[-1]):
            out[-1] += " " + part       # 'Rs. 500' is not the end of a sentence
        elif part:
            out.append(part)
    return out


def _named_row(node, names: set[str]) -> bool:
    """A table row `name | value` of ours: row_pattern has read it already."""
    cells = [normalise_key(c.text_content()) for c in node
             if isinstance(c.tag, str) and c.tag in ("td", "th")]
    return len([c for c in cells if c]) == 2 and cells[0] in names


def _row_text(node) -> str:
    """A table row as one line, or '' when it only holds another table (page layout)."""
    if node.xpath(".//table"):
        return ""
    cells = [re.sub(r"\s+", " ", c.text_content()).strip() for c in node
             if isinstance(c.tag, str) and c.tag in ("td", "th") and not _hidden(c)]
    return "| " + " | ".join(cells) + " |" if any(cells) else ""


def sentences(content: bytes, names: set[str] = frozenset(),
              rows_as_lines: bool = False) -> list[Sentence]:
    """The visible text in page order. `names`: leave out table rows of these names.
    `rows_as_lines`: give every table row as one line instead."""
    doc = LH.fromstring(content)
    for junk in doc.cssselect("script, style, noscript"):
        junk.getparent().remove(junk)
    order = {node: n for n, node in enumerate(doc.iter())}
    out: list[Sentence] = []
    heading, text, at, skipping = "", "", 0, None

    def flush() -> str:
        nonlocal text
        done, text = text, ""
        out.extend(Sentence(s, heading, at) for s in split(done))
        return re.sub(r"\s+", " ", done).strip()

    for event, node in etree.iterwalk(doc, events=("start", "end", "comment", "pi")):
        if event in ("comment", "pi"):
            if skipping is None:
                text = _join(text, node.tail or "")
            continue
        block = node.tag not in _INLINE
        if event == "start":
            if skipping is not None:
                continue
            if rows_as_lines and node.tag == "tr" and not _hidden(node) and (
                    row := _row_text(node)):
                flush()
                out.append(Sentence(row, heading, order[node]))
                skipping = node
                continue
            if _hidden(node) or (node.tag == "tr" and names and _named_row(node, names)):
                skipping = node
                continue
            if block:
                flush()
                at = order[node]
            text = _join(text, node.text or "")
            continue
        if skipping is not None:
            if skipping is not node:
                continue
            skipping = None
        elif block:
            title = flush()
            if node.tag in _HEADINGS and title:
                heading = title
        if node is not doc:
            if block:
                at = order[node]
            text = _join(text, node.tail or "")
    flush()
    return out


def mentions(names: Iterable[str]) -> re.Pattern:
    """Longest first, so 'Reverse Repo Rate' is not read as 'Repo Rate'."""
    parts = [r"\s+".join(map(re.escape, n.split()))
             for n in sorted(names, key=len, reverse=True)]
    return re.compile(r"(?<!\w)(?:" + "|".join(parts) + r")(?!\w)", re.I)


def _values(text: str, kind: str, start: int, stop: int) -> list[re.Match]:
    found = [m for m in _PATTERNS[kind].finditer(text, start) if m.start() < stop]
    if kind == "number":            # '24' in 'Dec 24', '2026'
        found = [m for m in found if not _YEAR.fullmatch(m.group().rstrip(","))
                 and not _AFTER_MONTH.search(text[:m.start()])]
    return found


def _figure(match: re.Match) -> str:
    return re.sub(r"\s*per\s?cent", "%", match.group(), flags=re.I).strip()


def _words(text: str) -> int:
    return len(re.findall(r"\w+(?:[.,:/'\u2019-]\w+)*", text))


def distance(words: int, room: int = ROOM) -> int:
    """`len` for a value found so many words away: room for a longer sentence."""
    return min(MAX_LEN, max(1, words) * room)


def _lead(text: str, start: int) -> str:
    """The word before a figure, without a currency: 'to' for 'to Rs 3,075'."""
    before = [w for w in re.findall(r"[^\W\d_]+", text[:start].lower()) if w not in _MONEY]
    return before[-1] if before else ""


Found = tuple[str, str, int, int]       # the figure, its side, the words between, where it is


def _read(text: str, found: list[re.Match], n: int, target: str,
          spec: SentenceSpec) -> tuple[list[Found], bool]:
    """(values that belong to mention n, whether that is less than certain)."""
    name, kind, find = found[n], spec.kind_of(target), spec.find.get(target)
    stop = found[n + 1].start() if n + 1 < len(found) else len(text)
    if find is None or find.occurrence == "after":
        limit = stop if find else min(stop, name.end() + spec.after)
        after = [(_figure(v), "after", _words(text[name.end():v.start()]), v.start())
                 for v in _values(text, kind, name.end(), limit)]
        after = [v for v in after if not find or v[2] <= find.len]
        if after or find:
            first = next(iter(_values(text, kind, name.end(), limit)), None)
            return after, bool(first and _CLAUSE.search(text[name.end():first.start()]))
    start = found[n - 1].end() if n else 0
    if not find:
        start = max(start, name.start() - spec.before)
    ahead = [v for v in _values(text, kind, start, name.start())
             if v.end() <= name.start() and not _CLAUSE.search(text[v.end():name.start()])]
    # '20% is the policy rate', but also 'with inflation at 7% policy rate stayed'.
    near = [(_figure(v), "before", _words(text[v.end():name.start()]), v.start())
            for v in ahead[-1:]]
    return [v for v in near if not find or v[2] <= find.len], True


def parse(content: bytes, spec: ParseSpec, name_group: str, value_group: str) -> list[DictRow]:
    wanted = spec.sentences
    ours = {normalise_key(n): target for n, target in wanted.names.items()}
    lines = sentences(content, set(ours))
    headings = {line.heading for line in lines}
    pattern = mentions([*wanted.names, *wanted.others])
    rows: list[DictRow] = []
    for at, line in enumerate(lines):
        found = list(pattern.finditer(line.text))
        for n, match in enumerate(found):
            target = ours.get(normalise_key(match.group()))
            if target is None:
                continue
            above, below = ([s.text[:MAX_SENTENCE] for s in part       # not the next story's
                             if s.heading == line.heading and s.text not in headings]
                            for part in (lines[max(0, at - CONTEXT):at],
                                         lines[at + 1:at + 1 + CONTEXT]))
            values, loose = _read(line.text, found, n, target, wanted)
            place = Place(line.heading, table=-1 - at, order=line.order,
                          sentence=line.text[:MAX_SENTENCE], around=(*above, *below),
                          before=len(above), loose=loose)
            if wanted.mentions:
                values = values or [("", "", 0, -1)]
            spans = [v.span() for v in _values(line.text, wanted.kind_of(target), 0,
                                               len(line.text))] if values else []
            figures = [start for start, _ in spans]
            dated = {start: str(p) for start, p in zip(figures, periods.of_figures(
                line.text, spans)) if p} if wanted.kind_of(target) != "date" else {}
            rows += [DictRow({name_group: target, value_group: v},
                             replace(place, side=side, words=words,
                                     lead=_lead(line.text, start) if v else "",
                                     period=dated.get(start, ""),
                                     leads=tuple(_lead(line.text, f) for f in figures if f != start)))
                     for v, side, words, start in values]
    return rows


def report(content: bytes, spec: ParseSpec) -> list[str]:
    """Every sentence with one of the names, for data/capture/<source>.md."""
    wanted = spec.sentences
    pattern = mentions([*wanted.names, *wanted.others])
    return [s.text for s in sentences(content) if pattern.search(s.text)]

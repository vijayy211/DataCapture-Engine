"""Read ONE table off a web page: catch its header, take rows until the data ends.

For text sources whose YAML says `parse.shape: table`. The other shape,
`single`, is a page of separate name/value figures and stays with text_parser.

    1. find the header: the row whose cells are the `source` names of `fields`
    2. more than one such table -> parse.heading says which, never a guess
    3. take the rows below it while they hold the declared types
    4. stop where they stop: a new header, a footnote, the end of the table

The page's own column names become the locators, so a renamed column is handled
by the same synonyms, repair and validation as in a JSON feed or a workbook.
docs/ARCHITECTURE.md, 5, has every rule with an example.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from ..mapping.coercion import clean, coerce, is_null, to_date
from ..models import FieldSpec, FieldType, ParseSpec
from .base import DictRow, ParseError, Place, normalise_key

_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6", "caption"}
_HIDDEN = re.compile(r"display\s*:\s*none", re.I)
_TOTAL = re.compile(r"(grand |sub ?)?totals?|average")
# Words that may stand next to a number without making the cell a sentence.
_UNITS = {"rs", "inr", "usd", "cr", "crs", "crore", "crores", "lakh", "lakhs", "lac",
          "mn", "bn", "million", "billion", "bps", "p", "a", "pa", "x", "times"}
MAX_HEADER_ROWS = 3
MAX_SPAN = 200
_TEXT = {"p", "li", "dt", "dd", "div", *_HEADINGS}
CONTEXT = 2                 # lines of text kept on each side of a table


class TableError(ParseError):
    """No table, or no telling which one."""


@dataclass
class Line:
    """One table row with merged cells filled in. `ids` tells a value repeated
    by a merge from the same value written twice."""
    cells: list[str]
    ids: list[int]
    depth: int = 1              # rows a header starting here is tall
    all_th: bool = False
    mark: str = ""              # what became of it, for the capture report

    @property
    def filled(self) -> set[int]:
        return {i for i, c in zip(self.ids, self.cells) if c}

    @property
    def is_title(self) -> bool:
        return len(self.cells) > 1 and len(self.filled) == 1

    @property
    def text(self) -> str:
        return "| " + " | ".join(self.cells) + " |"


@dataclass
class Table:
    heading: str
    lines: list[Line] = field(default_factory=list)
    before: list[str] = field(default_factory=list)     # text just above it
    after: list[str] = field(default_factory=list)      # ...and just below


@dataclass
class Block:
    """A header and the lines that could belong to it."""
    table: Table
    start: int                  # first header line
    names: list[str]
    matched: int
    heading: str
    stop: int = 0

    @property
    def body(self) -> int:
        return self.start + self.table.lines[self.start].depth


@dataclass
class Reading:
    rows: list[DictRow]
    note: str = ""
    warnings: list[str] = field(default_factory=list)
    header: list[str] = field(default_factory=list)     # every column name, ours or not
    heading: str = ""
    around: list[str] = field(default_factory=list)     # text before and after


# --- the page -> tables -----------------------------------------------------

def _clean(node) -> str:
    return re.sub(r"\s+", " ", node.text_content()).strip()


def _span(cell, name: str) -> int:
    raw = (cell.get(name) or "1").strip()
    return min(max(int(raw), 1), MAX_SPAN) if raw.isdigit() else 1


def _hidden(node) -> bool:
    return node.get("hidden") is not None or bool(_HIDDEN.search(node.get("style") or ""))


def _grid(rows: list[list]) -> list[Line]:
    """Cells -> lines, with every merged cell repeated in each place it covers."""
    lines: list[Line] = []
    carried: dict[int, tuple[int, str, int]] = {}       # column -> rows left, text, id
    serial = 0
    for row in rows:
        cells: list[str] = []
        ids: list[int] = []
        depth, grouped = 1, False

        def carry() -> None:
            while len(cells) in carried:
                at = len(cells)
                left, text, ident = carried.pop(at)
                if left > 1:
                    carried[at] = (left - 1, text, ident)
                cells.append(text)
                ids.append(ident)

        for cell in row:
            carry()
            serial += 1
            # A cell that holds a whole table is page layout, not a value.
            text = "" if cell.xpath(".//table") else _clean(cell)
            down, across = _span(cell, "rowspan"), _span(cell, "colspan")
            depth, grouped = max(depth, down), grouped or across > 1
            for _ in range(across):
                if down > 1:
                    carried[len(cells)] = (down - 1, text, serial)
                cells.append(text)
                ids.append(serial)
        carry()
        lines.append(Line(cells, ids, max(depth, 2 if grouped else 1),
                          bool(row) and all(c.tag == "th" for c in row)))
    return lines


def _own_text(node) -> str:
    """The visible text of a block that holds no other block, outside any table row."""
    if (node.tag not in _TEXT or any(c.tag in _TEXT or c.tag == "table" for c in node.iter()
                                     if c is not node and isinstance(c.tag, str))
            or next(node.iterancestors("tr"), None) is not None
            or any(_hidden(n) for n in (node, *node.iterancestors()))):
        return ""
    return _clean(node)[:200]


def tables(content: bytes, row_container: str = "") -> list[Table]:
    from lxml import html as LH

    doc = LH.fromstring(content)
    for junk in doc.cssselect("script, style, noscript"):
        junk.drop_tree()
    boxes = set(doc.cssselect(row_container)) if row_container else set()

    heading, order, found = "", [], {}
    texts: list[str] = []               # block text so far, in page order
    at: dict = {}                       # table -> how much text stood before it
    for node in doc.iter():
        if not isinstance(node.tag, str):
            continue
        if text := _own_text(node):
            texts.append(text)
        if node.tag in _HEADINGS:
            heading = _clean(node) or heading
        elif node in boxes or (node.tag == "tr" and not boxes):
            if _hidden(node):
                continue
            home = (node.getparent() if boxes
                    else next(node.iterancestors("table"), node.getparent()))
            if home not in found:
                found[home] = (heading, [])
                at[home] = len(texts)
                order.append(home)
            cells = [c for c in node if isinstance(c.tag, str) and not _hidden(c)
                     and (boxes or c.tag in ("td", "th"))]
            if cells:
                found[home][1].append(cells)
    return [Table(found[h][0], _grid(found[h][1]), texts[max(0, at[h] - CONTEXT):at[h]],
                  texts[at[h]:at[h] + CONTEXT]) for h in order]


# --- 1. the header ----------------------------------------------------------

def _names(table: Table, start: int) -> list[str]:
    """Column names of a header starting here. A two-storey header gives
    'Expense Ratio Regular': the group, then the column under it."""
    depth = min(table.lines[start].depth, MAX_HEADER_ROWS)
    storeys = table.lines[start:start + depth]
    names = []
    for column in range(max(len(s.cells) for s in storeys)):
        parts: list[str] = []
        for storey in storeys:
            text = storey.cells[column] if column < len(storey.cells) else ""
            if text and text not in parts:
                parts.append(text)
        names.append(" ".join(parts) or f"column_{column + 1}")
    # Two columns with one name: neither may answer to it, or the first would
    # silently stand in for the second.
    count, seen = Counter(normalise_key(n) for n in names), Counter()
    for i, name in enumerate(names):
        key = normalise_key(name)
        if count[key] > 1:
            seen[key] += 1
            names[i] = f"{name} ({seen[key]})"
    return names


def _column_of(spec: FieldSpec, names: list[str]) -> int | None:
    keys = [normalise_key(n) for n in names]
    return next((keys.index(k) for k in map(normalise_key, spec.locators())
                 if k in keys), None)


def _continues(block: Block, at: int, columns: tuple[FieldSpec, ...]) -> bool:
    """A title and the same header again, inside one table. New records ('Debt
    Schemes') mean the table goes on; the same records again mean another
    version of it ('Previous Day'), and then somebody has to choose."""
    text = [i for c in columns if c.type is FieldType.STRING
            and (i := _column_of(c, block.names)) is not None]

    def records(lines: list[Line]) -> set[tuple]:
        return {tuple(line.cells[i] for i in text) for line in lines
                if line.filled and not line.is_title and len(line.cells) > max(text)}
    if not text:
        return False
    lines, depth = block.table.lines, block.body - block.start
    return not records(lines[block.body:at]) & records(lines[at + depth:])


def _blocks(table: Table, columns: tuple[FieldSpec, ...], need: int) -> list[Block]:
    out: list[Block] = []
    lines, title, since_title, i = table.lines, "", False, 0
    while i < len(lines):
        line = lines[i]
        if line.is_title:
            title, since_title = next(c for c in line.cells if c), True
            i += 1
            continue
        names = _names(table, i)
        matched = sum(_column_of(c, names) is not None for c in columns)
        # The second storey alone can match better than the whole header does.
        if matched >= need and i + 1 < len(lines) and line.depth > 1:
            lower = _names(table, i + 1)
            if sum(_column_of(c, lower) is not None for c in columns) > matched:
                i += 1
                continue
        if matched < need:
            if line.filled:
                since_title = False             # that title was not the header's
            i += 1
            continue
        same = out and [*map(normalise_key, names)] == [*map(normalise_key, out[-1].names)]
        if not (same and (not since_title or _continues(out[-1], i, columns))):
            if out:
                out[-1].stop = i
            heading = " / ".join(t for t in (table.heading, title if since_title else "") if t)
            out.append(Block(table, i, names, matched, heading))
        since_title = False
        i += line.depth
    if out:
        out[-1].stop = len(lines)
    return out


# --- 2. which table ---------------------------------------------------------

def _choose(blocks: list[Block], spec: ParseSpec) -> Block:
    if not blocks:
        wanted = ", ".join(c.source for c in spec.columns)
        raise TableError(f"no table on the page has the columns of this source ({wanted})")
    shown = "; ".join(f"'{b.heading or 'no heading'}' ({b.matched} of "
                      f"{len(spec.columns)} columns)" for b in blocks)
    if spec.heading:
        wanted = normalise_key(spec.heading)
        under = [b for b in blocks
                 if set(wanted.split()) <= set(normalise_key(b.heading).split())]
        exact = [b for b in under if normalise_key(b.heading) == wanted]
        if not under:
            raise TableError(f"no matching table under the heading '{spec.heading}'. "
                             f"Tables with these columns are under: {shown}")
        blocks = exact or under
    if len(blocks) > 1:
        full = [b for b in blocks if b.matched == len(spec.columns)]
        if len(full) != 1:
            raise TableError(f"{len(blocks)} tables have these columns: {shown}. Put "
                             "the heading of the right one in parse.heading")
        blocks = full
    return blocks[0]


# --- 3 and 4. the rows, and where they end -----------------------------------

def _holds(text: str, spec: FieldSpec) -> bool | None:
    """Is this cell a value of the declared type? None: the cell is empty."""
    if spec.null_values or spec.extract:
        was, text = text, clean(text, spec)
        if text is None:                # "0" for none is empty; no match is odd
            return None if is_null(was) or was.strip() in spec.null_values else False
    if is_null(text):
        return None
    if spec.type is FieldType.DATE:
        return to_date(text, spec.date_formats) is not None
    words = re.findall(r"[a-z]+", text.lower())
    return (set(words) <= _UNITS and coerce(text, spec.type) is not None
            and to_date(text) is None)


def _judge(lines: list[Line], names: list[str], depth: int,
           typed: list[tuple[int, FieldSpec]]) -> list[str]:
    """data | odd | blank | title | total | header | new header, per line."""
    keys = [normalise_key(n) for n in names]
    out: list[str] = []
    repeat = 0
    for n, line in enumerate(lines):
        checks = [_holds(line.cells[i], spec) for i, spec in typed if i < len(line.cells)]
        checks = [c for c in checks if c is not None]
        first = next((c for c in line.cells if c), "")
        if repeat:
            repeat -= 1
            verdict = "header"
        elif not line.filled:
            verdict = "blank"
        elif line.is_title:
            verdict = "title"
        elif [normalise_key(x) for x in _names(Table("", lines[n:n + depth]), 0)] == keys:
            verdict, repeat = "header", depth - 1
        elif _TOTAL.fullmatch(normalise_key(first)):
            verdict = "total"
        elif not checks or all(checks):
            verdict = "data"
        elif not any(checks) and (len(checks) > 1 or line.all_th):
            verdict = "new header"
        elif not any(checks) and out and out[-1] in ("blank", "title"):
            verdict = "new header?"         # or a value that is just missing
        else:
            verdict = "odd"
        out.append(verdict)
    return out


def _take(block: Block, lines: list[Line], spec: ParseSpec, number: int) -> Reading:
    depth = block.body - block.start
    typed = [(i, c) for c in spec.columns if c.type is not FieldType.STRING
             and (i := _column_of(c, block.names)) is not None]
    verdicts = _judge(lines, block.names, depth, typed)
    limit = next((n for n, v in enumerate(verdicts) if v.startswith("new header")),
                 len(lines))
    end = max((n + 1 for n in range(limit) if verdicts[n] == "data"), default=0)

    title, out = "", Reading([])
    skipped = []
    for n, (line, verdict) in enumerate(zip(lines, verdicts)):
        if n >= end:
            line.mark = "after the end of the data"
        elif verdict in ("data", "odd"):
            line.mark = "taken"
            cells = line.cells + [""] * (len(block.names) - len(line.cells))
            row = dict(zip(block.names, cells))
            if verdict == "odd":
                # Kept, with the unreadable cell EMPTY. Dropping it would lose
                # a record; reading '1' out of 'See note 1' would invent one.
                bad = [block.names[i] for i, c in typed
                       if i < len(cells) and _holds(cells[i], c) is False]
                out.warnings.append("; ".join(f"'{row[b]}' is not a valid {b}" for b in bad)
                                    + f", left empty in: {line.text}")
                row.update(dict.fromkeys(bad, ""))
            out.rows.append(DictRow(row, Place(block.heading, number, title=title)))
        else:
            line.mark = f"skipped ({verdict})"
            if verdict == "title":
                title = next(c for c in line.cells if c)
            if verdict in ("title", "total"):
                skipped.append(next(c for c in line.cells if c)[:60])
    later = verdicts[end:].count("data")
    if later and verdicts[limit].endswith("?"):
        out.warnings.append(f"the data was taken to end here, and {later} row(s) below "
                            f"were left out: {lines[limit].text}")
    out.header, out.heading = list(block.names), block.heading
    out.around = [*block.table.before, *block.table.after]
    out.note = (f"table under '{block.heading or 'no heading'}': {len(out.rows)} rows"
                + (f", skipped {skipped}" if skipped else ""))
    return out


def _read(content: bytes, spec: ParseSpec) -> tuple[Reading, list[Table]]:
    found = tables(content, spec.row_container)
    total = len(spec.columns)
    need = max(min(2, total), (total + 1) // 2)
    block = _choose([b for t in found for b in _blocks(t, spec.columns, need)], spec)
    number = found.index(block.table)
    for line in block.table.lines[block.start:block.body]:
        line.mark = "header"
    lines = block.table.lines[block.body:block.stop]
    # Scrolling grids print the header as one <table> and the rows as the next.
    if not lines and number + 1 < len(found):
        after = found[number + 1].lines
        if after and len(after[0].cells) == len(block.names):
            lines = after
    return _take(block, lines, spec, number), found


def read(content: bytes, spec: ParseSpec) -> Reading:
    return _read(content, spec)[0]


def parse(content: bytes, spec: ParseSpec) -> list[DictRow]:
    return read(content, spec).rows


# --- for people, and for the model --------------------------------------------

def report(content: bytes, spec: ParseSpec) -> list[str]:
    """Every table line and what became of it."""
    try:
        found = _read(content, spec)[1]
    except TableError as exc:
        return [str(exc), "", *outline(content, spec).splitlines()]
    out = []
    for table in found:
        out += ["", f"## {table.heading or '(no heading)'}"]
        for line in table.lines:
            sign = {"taken": ">>", "header": "HH"}.get(line.mark, "  ")
            why = "" if line.mark in ("", "taken", "header") else f"      <- {line.mark}"
            out.append(f"{sign} {line.text}{why}")
    return out


def outline(content: bytes, spec: ParseSpec, sample: int = 3) -> str:
    """Each table with its heading and the column names a field may use."""
    out = []
    for table in tables(content, spec.row_container):
        title = ""
        for i, line in enumerate(table.lines):
            if line.is_title:
                title = next(c for c in line.cells if c)
            elif line.filled:
                heading = " / ".join(t for t in (table.heading, title) if t)
                body = i + line.depth
                out += [f"table under heading: {heading or '(none)'}",
                        f"  column names: {_names(table, i)}",
                        *(f"  {row.text}" for row in table.lines[body:body + sample])]
                break
    return "\n".join(out) or "(no tables on this page)"

"""Write, for each run, exactly what the page was reduced to and what was
taken out of it.

The engine flattens a page to Markdown in memory and throws it away. That
makes a wrong row_pattern very hard to argue about: you see "6 rows" or
"0 rows" and nothing else. This writes both halves to disk --

    data/capture/<key>.md

-- the full flattened text with every line marked, and the fields pulled from
the lines that matched. A line the regex missed is visible as a line, not as
an absence.
"""
from __future__ import annotations

import re
from pathlib import Path

from .. import settings
from ..models import Source, SourceKind
from ..parsers import sentence_parser, table_parser
from ..parsers.base import RawRow
from ..parsers.text_parser import to_markdown

CAPTURE_DIR = settings.DATA_DIR / "capture"
MAX_LINES = 400          # a whole page is rarely worth more than this to a human


def _text_report(source: Source, content: bytes, rows: list[RawRow]) -> list[str]:
    md = to_markdown(content, source.parse.row_container)
    pattern = re.compile(source.parse.row_pattern, re.I)
    lines = [l.strip() for l in md.splitlines() if l.strip()]

    out = [f"## The page, flattened to text ({len(lines)} non-blank lines)", "",
           "`>>` is a line the row_pattern matched; the fields taken from it",
           "follow. Everything else was read and deliberately skipped.", "",
           "```"]
    shown = lines[:MAX_LINES]
    taken = [r.as_dict() for r in rows]
    for line in shown:
        m = pattern.search(line)
        got = {k: v for k, v in m.groupdict().items() if v is not None} if m else {}
        if got in taken:
            out.append(f">> {line}")
            out.append(f"      -> {got}")
        else:
            out.append(f"   {line}")
    if len(lines) > MAX_LINES:
        out.append(f"   ... {len(lines) - MAX_LINES} more line(s) not shown")
    out += ["```", ""]
    out += [f"**{len(rows)} of {len(lines)} lines matched.**", ""]
    return out


def _sentence_report(source: Source, content: bytes, rows: list[RawRow]) -> list[str]:
    taken: dict[str, list[str]] = {}
    for row in rows:
        if row.place.sentence:
            taken.setdefault(row.place.sentence, []).append(
                f"{row.get('label')} = {row.get('value') or '(no value)'}")
    out = ["## Sentences with one of the names", "",
           "`>>` gave a value. The others hold the name, but no value close to it.", "", "```"]
    for text in sentence_parser.report(content, source.parse):
        found = taken.get(text[:sentence_parser.MAX_SENTENCE])
        out += [f">> {text}", *(f"      -> {f}" for f in found)] if found else [f"   {text}"]
    return out + ["```", ""]


def _generic_report(source: Source, rows: list[RawRow]) -> list[str]:
    out = [f"## Locators this payload offers", ""]
    if rows:
        locs = list(rows[0].available_locators())
        out += ["```"] + [f"   {l}" for l in locs[:60]] + ["```", ""]
        if len(locs) > 60:
            out += [f"... and {len(locs) - 60} more", ""]
    else:
        out += ["_No rows parsed, so no locators to show._", ""]
    return out


def write(source: Source, content: bytes, rows: list[RawRow],
          url: str = "") -> Path | None:
    """Write the capture report. Never raises: a diagnostic must not break a run."""
    try:
        CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
        head = [f"# {source.key} — what was captured", "",
                f"- **Source:** {source.name}",
                f"- **URL:** {url or source.fetch.url}",
                f"- **Kind:** {source.kind.value}   "
                f"**Fetcher:** {source.fetch.fetcher or 'default'}",
                f"- **Rows extracted:** {len(rows)}", ""]
        if source.parse.shape == "table":
            body = ["## Every table on the page", "",
                    "`HH` is the header that was caught, `>>` a row that was taken.",
                    "", "```", *table_parser.report(content, source.parse), "```", ""]
        elif source.kind == SourceKind.TEXT and source.parse.row_pattern:
            head += [f"- **row_pattern:** `{source.parse.row_pattern}`", ""]
            body = _text_report(source, content, rows)
            if source.parse.sentences:
                body = _sentence_report(source, content, rows) + body
        else:
            body = _generic_report(source, rows)

        sample = ["## First rows, as extracted", ""]
        if rows:
            keys = list(rows[0].available_locators())[:8]
            sample += ["| " + " | ".join(keys) + " |",
                       "|" + "|".join([" --- "] * len(keys)) + "|"]
            for r in rows[:10]:
                sample.append("| " + " | ".join(str(r.get(k) or "") for k in keys) + " |")
        else:
            sample.append("_Nothing extracted._")
        sample.append("")

        path = CAPTURE_DIR / f"{source.key}.md"
        path.write_text("\n".join(head + sample + body), encoding="utf-8")
        return path
    except Exception:
        return None

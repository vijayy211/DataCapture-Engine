"""Registering a new website: read a sample, propose the settings file, test it.

The engine has its own version of this (`run.bat new-source` and `register`, where
Claude builds the settings). Here the structure is found by rules, offline. The
settings file, the checks and the two proof runs are the engine's own.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from lxml import html as LH

from data import demo_data as d

from . import engine                                    # first: puts ../src on the path
from .assistant import MEANINGS, choose, meaning_of
from .engine import Box, Report, Site

from datacapture.models import FieldSpec                # noqa: E402
from datacapture.parsers import excel_parser            # noqa: E402

MAX_BYTES = 5_000_000
CATEGORIES = {
    "NAV": ["Scheme_Code", "Scheme_Name", "NAV_Date", "NAV", "AUM_Cr"],
    "Portfolio disclosure": ["ISIN", "Instrument", "Quantity", "Market_Value", "Weight"],
    "AUM / AAUM": ["Scheme_Name", "AUM_Cr"],
    "TER / BER": ["Scheme_Name", "TER"],
    "Index / benchmark": ["Index_Name", "Date", "Closing_Value"],
    "Other": [],
}
SAMPLES = {
    "Excel file with title rows": ("NAV", "Sahyadri MF new NAV file",
                                   f"{d.AMC}/reports/nav-statement.xlsx",
                                   lambda: d.xlsx(["Code", "Fund Name", "As on", "NAV per Unit",
                                                   "Net Assets (Rs. Cr)"], d.NAV_ROWS,
                                                  ["Sahyadri Mutual Fund", "NAV statement"])),
    "Web page with two tables": ("Portfolio disclosure", "Sahyadri MF portfolio page",
                                 f"{d.AMC}/portfolio",
                                 lambda: d.page("Portfolio", "<h2>Our fund managers</h2>"
                                                + d.html_table(["Name", "Experience"],
                                                               [["Manager A", "12 years"],
                                                                ["Manager B", "9 years"]])
                                                + "<h2>Equity portfolio as on 30 November 2026"
                                                "</h2>" + d.html_table(d.PORTFOLIO_HEADER,
                                                                       d.EQUITY))),
    "CSV file": ("NAV", "Sahyadri MF NAV feed", f"{d.AMC}/feeds/nav.csv",
                 lambda: d.csv(d.NAV_HEADER, d.NAV_ROWS)),
}


@dataclass(frozen=True)
class Layout:
    """What was found in the sample."""
    kind: str                   # excel | delimited | text
    label: str                  # for people
    headers: list[str]
    rows: list[list[str]]
    header_row: int = 0
    sheet: str = ""
    delimiter: str = ","
    heading: str = ""
    skipped: str = ""           # what else was in the file


class CannotRead(ValueError):
    """The sample cannot be used. The message is for the user."""


def check_details(name: str, url: str, taken: list[str]) -> list[str]:
    """Problems with the first step, empty when fine."""
    out = []
    parts = urlparse(url.strip())
    if not name.strip():
        out.append("Give the source a name.")
    elif key_of(name) in taken:
        out.append("A source with this name is registered already.")
    if parts.scheme != "https" or "." not in parts.netloc or re.search(r"\s", url.strip()):
        out.append("The address must be complete and start with https://")
    return out


def key_of(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:40] or "source"


def analyse(content: bytes) -> Layout:
    """Find the format and the table. Looks at the content, not at the file name."""
    if len(content) > MAX_BYTES:
        raise CannotRead("The sample is larger than 5 MB.")
    if content.startswith(b"%PDF"):
        raise CannotRead("This is a PDF. The engine does not read PDF today.")
    try:
        if content.startswith((excel_parser.XLSX_MAGIC, excel_parser.XLS_MAGIC)):
            return _workbook(content)
        if excel_parser.looks_like_html(content) or b"<table" in content.lower():
            return _web_page(content)
        return _text_file(content)
    except CannotRead:
        raise
    except Exception as exc:        # any library error on a file the user gave
        raise CannotRead(f"The file could not be read ({type(exc).__name__}).") from exc


def _workbook(content: bytes) -> Layout:
    cells = [[_show(c) for c in row] for row in excel_parser.matrix(content, 0)]
    # the engine counts from the first row of the sheet
    at = _header_row(cells)
    new = content.startswith(excel_parser.XLSX_MAGIC)
    return Layout("excel", "Excel workbook (XLSX)" if new else "Excel workbook (old XLS)",
                  *_table(cells, at), header_row=at,
                  skipped=f"{at} title row{'s' * (at != 1)} above the column names" if at else "")


def _text_file(content: bytes) -> Layout:
    text = content.decode("utf-8-sig", errors="replace")
    if "\0" in text or not text.strip():
        raise CannotRead("The format is not known. Use Excel, CSV or a saved web page.")
    first = text.splitlines()[0]
    delimiter = max(",;|\t", key=first.count)
    if not first.count(delimiter):
        raise CannotRead("No columns were found. Use Excel, CSV or a saved web page.")
    cells = [row for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
    name = {",": "comma", ";": "semicolon", "|": "pipe", "\t": "tab"}[delimiter]
    return Layout("delimited", f"Text file with columns ({name})", *_table(cells, 0),
                  delimiter=delimiter)


def _web_page(content: bytes) -> Layout:
    doc = LH.fromstring(content)
    found = []
    for table in doc.cssselect("table"):
        cells = [[" ".join(c.text_content().split()) for c in row.cssselect("td, th")]
                 for row in table.cssselect("tr")]
        cells = [row for row in cells if row]
        if len(cells) > 1:
            above = table.xpath("preceding::*[self::h1 or self::h2 or self::h3 or self::h4][1]")
            title = " ".join(above[0].text_content().split()) if above else ""
            found.append((len(cells) * len(cells[0]), title, cells))
    if not found:
        raise CannotRead("The page has no table. Single figures are registered with the engine's "
                         "own builder, not in this demo.")
    _, title, cells = max(found, key=lambda t: t[0])
    if not title:
        raise CannotRead("The table has no heading above it, and the engine needs one to "
                         "recognise the table later.")
    # dates in a heading change every month: keep the words in front of them
    heading = re.split(r"\s+(?:as on|as of|for|dated)\b|\s*\d", title, flags=re.I)[0].strip()
    return Layout("text", "Web page with a table", *_table(cells, 0), heading=heading or title,
                  skipped=f"{len(found) - 1} other table{'s' * (len(found) != 2)} on the page"
                  if len(found) > 1 else "")


def _header_row(cells: list[list[str]]) -> int:
    """The first row that is as wide as the table and has no numbers in it."""
    wide = max((sum(bool(c) for c in row) for row in cells[:40]), default=0)
    for i, row in enumerate(cells[:40]):
        filled = [c for c in row if c]
        if len(filled) >= max(2, wide * 0.7) and not any(_is_number(c) for c in filled):
            return i
    raise CannotRead("No row with column names was found.")


def _table(cells: list[list[str]], at: int) -> tuple[list[str], list[list[str]]]:
    headers = [c.strip() for c in cells[at]]
    rows = [row for row in cells[at + 1:] if any(row)]
    if not rows:
        raise CannotRead("There are column names, but no records.")
    return [h for h in headers if h], rows


def _show(cell: Any) -> str:
    if cell is None:
        return ""
    if hasattr(cell, "strftime"):
        return cell.strftime("%d-%b-%Y")
    return str(cell).strip()


def _is_number(text: str) -> bool:
    return bool(re.fullmatch(r"-?[\d,]*\.?\d+%?", text))


def type_of(layout: Layout, header: str) -> str:
    """string | decimal | date, from the values."""
    at = layout.headers.index(header)
    values = [row[at] for row in layout.rows[:50] if at < len(row) and row[at]]
    if values and all(_is_number(v) for v in values):
        return "decimal"
    if values and all(re.fullmatch(r"\d{1,4}[-/. ][A-Za-z\d]{1,9}[-/. ]\d{2,4}", v)
                      for v in values):
        return "date"
    return "string"


def suggest(layout: Layout, wanted: list[str]) -> list[dict[str, Any]]:
    """Our column -> theirs, with how sure."""
    out, free = [], list(layout.headers)
    for target in wanted:
        answer = choose(FieldSpec(target=target, source=target.replace("_", " ")), free)
        if answer:
            free.remove(answer[0])
        out.append({"Our column": target, "Column on the site": answer[0] if answer else None,
                    "Sure": round(answer[1] * 100) if answer else 0,
                    "Type": type_of(layout, answer[0]) if answer else "string",
                    "Mandatory": True})
    return out


def build(name: str, url: str, layout: Layout, mapping: list[dict[str, Any]],
          min_rows: int, unique: str = "") -> str:
    """The settings file, in the format of ../configs/sources."""
    q = json.dumps                      # a JSON string is a valid YAML string
    parse = {"excel": f"  sheet: 0\n  header_row: {layout.header_row}\n",
             "delimited": f"  delimiter: {q(layout.delimiter)}\n",
             "text": f"  shape: table\n  heading: {q(layout.heading)}\n"}[layout.kind]
    fields = ""
    for row in mapping:
        extra = "" if row["Type"] == "string" else f", type: {row['Type']}"
        known = [w for w in MEANINGS.get(meaning_of(row["Our column"].replace("_", " ")), ())
                 if w != row["Column on the site"].lower()][:3]
        if known and layout.kind != "text":
            extra += f", synonyms: {q(known)}"
        fields += (f"  - {{ target: {q(row['Our column'])}, source: "
                   f"{q(row['Column on the site'], ensure_ascii=False)}, "
                   f"required: {str(bool(row['Mandatory'])).lower()}{extra} }}\n")
    rules = f"  min_rows: {int(min_rows)}\n" + (f"  unique_key: [{q(unique)}]\n" if unique else "")
    return (f"key: {key_of(name)}\nname: {q(name, ensure_ascii=False)}\nkind: {layout.kind}\n"
            f"fetch:\n  url: {q(url)}\nparse:\n{parse}fields:\n{fields}validation:\n{rules}")


def prove(name: str, url: str, text: str, content: bytes, session: str) -> list[Report]:
    """The engine reads its own settings and runs twice: the second run also compares
    with the first. Raises ConfigError when the settings are not valid."""
    box, key = Box("register", session), key_of(name)
    box.reset()
    box.site = Site({url: content})
    box.register(key, text)
    try:
        return [box.run(key), box.run(key)]
    finally:
        box.reset()

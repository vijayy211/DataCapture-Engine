"""Registering a new website: read a sample, propose the settings file, test it.

The engine has its own version of this (`run.bat new-source` and `register`, where
Claude builds the settings). Here the structure is found by rules, offline. The
settings file, the checks and the two proof runs are the engine's own.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from lxml import html as LH

from data import demo_data as d

from . import engine, live                              # first: puts ../src on the path
from .assistant import MEANINGS, choose, meaning_of
from .engine import Box, Report, Site

from datacapture.fetchers.base import FetchError        # noqa: E402
from datacapture.models import FieldSpec                # noqa: E402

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
    "API with nested records": (
        "NAV", "Sahyadri MF new NAV API", f"{d.AMC}/api/v2/nav-statement",
        lambda: d.api(["code", "fundName", "asOnDate", "navPerUnit", "netAssetsCr"], d.NAV_ROWS,
                      "result.schemes", notices=[{"id": 1, "text": "Holiday on 26 January"}])),
    "Web page with two tables": (
        "Portfolio disclosure", "Sahyadri MF portfolio page", f"{d.AMC}/portfolio",
        lambda: d.page("Portfolio", "<h2>Our fund managers</h2>"
                       + d.html_table(["Name", "Experience"],
                                      [["Manager A", "12 years"], ["Manager B", "9 years"]])
                       + "<h2>Equity portfolio as on 30 November 2026</h2>"
                       + d.html_table(d.PORTFOLIO_HEADER, d.EQUITY))),
    "Web page with one table": (
        "Index / benchmark", "National Rates Bulletin index values", f"{d.RATES}/indices",
        lambda: d.page("Indices", "<h2>Closing index values</h2>"
                       + d.html_table(["Index", "Date", "Close"], d.INDEX_ROWS),
                       "National Rates Bulletin (made up)")),
}


@dataclass(frozen=True)
class Layout:
    """What was found in the sample."""
    kind: str                   # json_api | text
    label: str                  # for people
    headers: list[str]
    rows: list[list[str]]
    root: str = ""              # API: where the records stand in the answer
    heading: str = ""           # web page: the heading above the table
    skipped: str = ""           # what else was there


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


def open_real(url: str) -> bytes:
    """A public website, opened now."""
    if not live.public(url):
        raise CannotRead("This address is not a website on the internet, or it cannot be found.")
    try:
        status, content = live.LiveSite().get(url)
    except FetchError as exc:
        raise CannotRead(f"The website did not answer: {exc}.") from exc
    if status != 200:
        raise CannotRead(f"The website answered with HTTP {status}. " + (
            "It does not allow automatic reading." if status in (401, 403) else
            "Check the address."))
    return content


def analyse(content: bytes) -> Layout:
    """Find out whether this is a web page or an API answer, and where the records are."""
    if len(content) > MAX_BYTES:
        raise CannotRead("The sample is larger than 5 MB.")
    try:
        text = content.decode("utf-8-sig").strip()
    except UnicodeDecodeError:
        raise CannotRead(ONLY) from None
    try:
        if text.startswith("<"):
            return _web_page(content)
        if text.startswith(("{", "[")):
            return _api(text)
    except CannotRead:
        raise
    except Exception as exc:        # any library error on a sample the user gave
        raise CannotRead(f"The sample could not be read ({type(exc).__name__}).") from exc
    raise CannotRead(ONLY)


ONLY = "This is neither a web page nor an API answer. Use a saved page (HTML) or a JSON answer."


def _api(text: str) -> Layout:
    found = []

    def look(value: Any, path: str) -> None:
        if isinstance(value, dict):
            for key, inner in value.items():
                look(inner, f"{path}.{key}".lstrip("."))
        elif isinstance(value, list) and value and all(isinstance(r, dict) for r in value):
            found.append((len(value) * len(value[0]), path, value))
    look(json.loads(text), "")
    if not found:
        raise CannotRead("The answer has no list of records.")
    _, root, records = max(found, key=lambda f: f[0])
    # a field that is itself a list or a group is not a column
    headers = [k for k, v in records[0].items() if not isinstance(v, (dict, list))]
    if not headers:
        raise CannotRead("The records of the answer have no simple fields.")
    others = len(found) - 1
    return Layout("json_api", "API answer (JSON)", headers,
                  [[_show(r.get(h)) for h in headers] for r in records], root=root,
                  skipped=f"{others} other list{'s' * (others != 1)} in the answer" if others else "")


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
    return Layout("text", "Web page with a table", *_table(cells), heading=heading or title,
                  skipped=f"{len(found) - 1} other table{'s' * (len(found) != 2)} on the page"
                  if len(found) > 1 else "")


def _table(cells: list[list[str]]) -> tuple[list[str], list[list[str]]]:
    rows = [row for row in cells[1:] if any(row)]
    if not rows:
        raise CannotRead("There are column names, but no records.")
    return [h for h in cells[0] if h], rows


def _show(value: Any) -> str:
    return "" if value is None else str(value).strip()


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
    parse = {"json_api": f"  root: {q(layout.root)}\n",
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

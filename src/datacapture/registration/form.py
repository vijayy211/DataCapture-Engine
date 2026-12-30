"""The Excel form for a new website: what it asks, writing it, reading it back.

`QUESTIONS`, `COLUMNS` and `STEPS` are the only description of the form. The
template is made from them and a filled form is read with them, so the two can
never disagree. To ask something new, add a line here.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from ..config.loader import OUTPUT_FORMATS
from ..models import FieldType
from ..parsers.sentence_parser import ROOM

YES_NO = ("yes", "no")


class FormError(ValueError):
    """Everything that is wrong with the form, one line each."""


@dataclass(frozen=True)
class Question:
    name: str
    label: str
    help: str
    example: str = ""
    must: bool = False
    choices: tuple[str, ...] = ()
    default: str = ""


MAX_ROOM = 20
SITE_SHEET, COLUMN_SHEET, STEP_SHEET, HELP_SHEET = (
    "1 Website", "2 Columns", "3 Steps", "Help")

QUESTIONS = (
    Question("name", "Name", "Publisher and what the data is",
             "RBI - Policy rates", must=True),
    Question("url", "Link", "Full address of the page or API. A date in it: write it as you "
             "see it and say so in 'Notes'", "https://www.rbi.org.in/", must=True),
    Question("wanted", "What data do you want", "In your own words. The more exact, the better",
             "The current policy rates table, one row per rate", must=True),
    Question("key", "Short name", "Used in the run command: small letters, numbers, _. "
             "Empty = made from the name", "rbi_policy_rates"),
    Question("type", "Type", "What the link gives", "web page",
             choices=("auto", "api", "web page", "file download"), default="auto"),
    Question("shape", "How the data looks", "table = you want what is under a header. "
             "single figures = you name each value, in a row or in a sentence", "table",
             choices=("auto", "table", "single figures"), default="auto"),
    Question("heading", "Heading above the data", "The title on the page just above it",
             "Policy Rates"),
    Question("only", "Only these items", "Single figures: the names you want, with ; between. Needed when they are in sentences. "
             "Empty = all", "Policy Repo Rate; Bank Rate"),
    Question("order", "Does the order matter", "Single figures: a name is there several times. "
             "yes = ours is always, say, the 2nd of 3. no = places move about, their number does "
             "not matter either. auto = Claude decides",
             "auto", choices=("auto", *YES_NO), default="auto"),
    Question("count", "Does the count matter", "Single figures: always the same answer as for the "
             "order. yes = the name must be there equally often. auto = follows the order", "auto", choices=("auto", *YES_NO), default="auto"),
    Question("room", "How many times the distance", "Only for a figure in a sentence. Count the "
             "words between the name and its value on the page. The engine will search that many "
             f"words x this number. 'Repo rate for Nov 2026 is 20%' has 4 words between: "
             f"{ROOM} means 4 x {ROOM} = {4 * ROOM} words. Smaller = stricter, bigger = for text "
             f"that gets longer. A whole number, 1 to {MAX_ROOM}. Empty = {ROOM}", str(ROOM),
             default=str(ROOM)),
    Question("llm", "Dependency on Claude", "low = fixed rules read the page, Claude only helps "
             "when they fail. high = single figures only: the text is new every time, so Claude "
             "reads it on every run. That costs money per run", "low",
             choices=("low", "high"), default="low"),
    Question("browser", "Needs clicks", "yes when you must click, choose or type before the "
             "data shows. Then fill sheet '3 Steps'", "no",
             choices=("auto", *YES_NO), default="auto"),
    Question("paid", "Paid fetcher allowed", "yes = Zyte may be used when the site blocks us. "
             "It costs money per page", "yes", choices=YES_NO, default="yes"),
    Question("headers", "Headers", "API only, one per line, Name: value. A key or token goes "
             "in .env as SRC_..., and here as {env:SRC_...}", "X-Api-Key: {env:SRC_MYSITE_KEY}"),
    Question("request", "Parameters or body", "API only. Method, parameters, body, as the API "
             "description says", "POST, body: {\"month\": \"12-2026\"}"),
    Question("hosts", "Other addresses", "Another site the data may come from, with ; between",
             "api.partner.com"),
    Question("min_rows", "At least how many rows", "Fewer rows than this = something is wrong",
             "20"),
    Question("new_daily", "New entries every day", "yes for a list of notices or circulars, "
             "where yesterday's entries are gone", "no", choices=YES_NO, default="no"),
    Question("format", "Output file type", "", "csv", choices=OUTPUT_FORMATS, default="csv"),
    Question("file", "Output file name", "Without folder. Empty = the short name",
             "policy_rates"),
    Question("owner", "Owner", "Team or person", "Research Data Entry"),
    Question("notes", "Notes", "Anything else worth knowing", "New data every day at 6 pm"),
)

COLUMNS = (
    Question("target", "Column name in the output", "", "Rate_Value", must=True),
    Question("meaning", "What it means", "", "The rate itself, in percent", must=True),
    Question("type", "Type", "", "decimal", choices=tuple(t.value for t in FieldType),
             default="string"),
    Question("required", "Must always have a value", "", "yes", choices=YES_NO, default="no"),
    Question("site_name", "Name on the website", "", "Rate"),
    Question("example", "A value you see there today", "", "6.00%"),
)

STEPS = (
    Question("action", "What to do", "", "choose", must=True,
             choices=("click", "choose", "type", "press key", "wait", "close popup")),
    Question("on", "On what", "", "list 'Month'", must=True),
    Question("value", "What to choose or type", "", "December"),
)
MAX_ROWS = 200
_SECRET = re.compile(r"auth|key|token|secret|cookie|password", re.I)


@dataclass(frozen=True)
class Request:
    """A filled form. Every attribute named in QUESTIONS is a string."""
    site: dict[str, str]
    columns: tuple[dict[str, str], ...]
    steps: tuple[dict[str, str], ...] = ()
    path: str = ""
    headers: dict[str, str] = field(default_factory=dict)

    def __getattr__(self, name: str) -> str:
        try:
            return self.__dict__["site"][name]
        except KeyError:
            raise AttributeError(name) from None

    def listed(self, name: str) -> list[str]:
        return [p.strip() for p in re.split(r"[;\n]", self.site[name]) if p.strip()]

    def as_text(self) -> str:
        """What the agents read. Only what was filled in."""
        out = [f"{q.label}: {self.site[q.name]}" for q in QUESTIONS if self.site[q.name]]
        out.append("Output columns, in this order:")
        for column in self.columns:
            out.append("- " + "; ".join(f"{q.label}: {column[q.name]}" for q in COLUMNS
                                        if column[q.name]))
        if self.steps:
            out.append("Steps before the data shows:")
            out += [f"{n}. {s['action']}: {s['on']}" + (f" -> {s['value']}" if s["value"] else "")
                    for n, s in enumerate(self.steps, 1)]
        return "\n".join(out)


# --- the empty form -----------------------------------------------------------

def write_template(path: Path, site: dict[str, str] | None = None,
                   columns: list[dict[str, str]] | None = None,
                   steps: list[dict[str, str]] | None = None) -> Path:
    """The empty form, or a filled one when values are given."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    head, must, mine = (PatternFill("solid", fgColor=c) for c in ("1F3864", "FCE4D6", "FFFFE0"))
    wrap = Alignment(wrap_text=True, vertical="top")
    book = Workbook()

    def sheet(title: str, titles: list[str], widths: list[int]) -> Any:
        page = book.create_sheet(title)
        page.append(titles)
        for i, width in enumerate(widths, 1):
            cell = page.cell(1, i)
            cell.font, cell.fill, cell.alignment = Font(bold=True, color="FFFFFF"), head, wrap
            page.column_dimensions[get_column_letter(i)].width = width
        page.freeze_panes = "A2"
        return page

    def choices(page: Any, question: Question, cells: str) -> None:
        if question.choices:
            rule = DataValidation(type="list", allow_blank=True,
                                  formula1='"' + ",".join(question.choices) + '"')
            page.add_data_validation(rule)
            rule.add(cells)

    def put(cell: Any, value: str) -> None:
        cell.value, cell.number_format, cell.alignment = value or None, "@", wrap
        if cell.data_type == "f":
            cell.data_type = "s"

    page = sheet(SITE_SHEET, ["Question", "Your answer", "Must fill?", "What to write",
                              "Example"], [26, 52, 11, 62, 40])
    for n, q in enumerate(QUESTIONS, 2):
        for i, text in enumerate((q.label, (site or {}).get(q.name, q.default if not site else ""),
                                  "YES" if q.must else "", q.help, q.example), 1):
            put(page.cell(n, i), text)
        page.cell(n, 2).fill = must if q.must else mine
        choices(page, q, f"B{n}")

    def grid(title: str, questions: tuple[Question, ...], widths: list[int],
             rows: list[dict[str, str]] | None) -> None:
        page = sheet(title, [q.label + (" *" if q.must else "") for q in questions], widths)
        for i, q in enumerate(questions, 1):
            letter = get_column_letter(i)
            choices(page, q, f"{letter}2:{letter}{MAX_ROWS}")
            for n in range(2, 32):
                put(page.cell(n, i), (rows[n - 2].get(q.name, "")
                                      if rows and n - 2 < len(rows) else ""))
                page.cell(n, i).fill = must if q.must else mine
    grid(COLUMN_SHEET, COLUMNS, [30, 48, 12, 16, 30, 28], columns)
    grid(STEP_SHEET, STEPS, [16, 44, 36], steps)

    page = sheet(HELP_SHEET, ["How to fill this form"], [110])
    for line in _HELP:
        page.append([line])
        page.cell(page.max_row, 1).alignment = wrap
    book.remove(book["Sheet"])
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)
    return path


_HELP = (
    "1. Copy this file and give the copy a name, for example my_site.xlsx. Keep it in the "
    "same folder.",
    "2. Sheet '1 Website': the three orange answers must be filled. Leave the others as they "
    "are when you do not know.",
    "3. Sheet '2 Columns': one line per column of your output file. 'What it means' is what "
    "the agent goes by, so write it for somebody who does not know the page. A value you see "
    "today helps a lot: the result is checked against it.",
    "4. Sheet '3 Steps': only when you must click or choose something first. Write it as you "
    "would tell a colleague.",
    "5. Check the form, free:   .\\run.bat register my_site.xlsx --check",
    "6. Register it:   .\\run.bat register my_site.xlsx",
    "7. From then on, without Claude:   .\\run.bat run <short name>",
    "",
    "EXAMPLE API      Type: api.  Link: the API address.  Columns: one per JSON field.",
    "EXAMPLE TABLE    Type: web page.  How the data looks: table.  Heading: the title above it.",
    "EXAMPLE FIGURES  How the data looks: single figures.  Only these items: Policy Repo Rate; "
    "Bank Rate.  Columns: one for the name, one for the value.",
    "EXAMPLE FILE     Type: file download.  Link: the PAGE that has the link to the Excel file.",
    "",
    "Never write a password or key in this file. Put it in .env under a name that starts with "
    "SRC_ and write {env:SRC_...} here.",
    "Not possible: pages behind a login or CAPTCHA, and PDF files.",
)


# --- a filled form --------------------------------------------------------------

def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value.strftime("%d-%b-%Y")
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def _answer(question: Question, text: str, where: str, wrong: list[str]) -> str:
    text = text or question.default
    if question.must and not text:
        wrong.append(f"{where}: '{question.label}' is empty")
    if question.choices and text:
        text = text.lower()
        if text not in question.choices:
            wrong.append(f"{where}: '{question.label}' is '{text}', it must be one of: "
                         + ", ".join(question.choices))
    return text


def _grid(book: Any, title: str, questions: tuple[Question, ...],
          wrong: list[str]) -> tuple[dict[str, str], ...]:
    if title not in book.sheetnames:
        return ()
    out = []
    for n, row in enumerate(book[title].iter_rows(min_row=2, values_only=True), 2):
        texts = [_text(v) for v in (*row, *[None] * len(questions))][:len(questions)]
        if any(texts):
            out.append({q.name: _answer(q, t, f"sheet '{title}', row {n}", wrong)
                        for q, t in zip(questions, texts)})
    return tuple(out)


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:40].strip("_")


def _headers(text: str, wrong: list[str]) -> dict[str, str]:
    out = {}
    for line in filter(None, map(str.strip, text.splitlines())):
        name, colon, value = (p.strip() for p in line.partition(":"))
        if not colon or not value:
            wrong.append(f"Headers: '{name}' is not 'Name: value'")
        elif _SECRET.search(name) and not re.search(r"\{env:SRC_[A-Z0-9_]+\}", value):
            wrong.append(f"Headers: '{name}' looks like a secret. Put it in .env as "
                         "SRC_SOMETHING=... and write {env:SRC_SOMETHING} here")
        else:
            out[name] = value
    return out


def read(path: Path) -> Request:
    from openpyxl import load_workbook
    try:
        book = load_workbook(path, data_only=True)
    except Exception as exc:
        raise FormError(f"{path} could not be read as an Excel file: {exc}") from exc
    if SITE_SHEET not in book.sheetnames:
        raise FormError(f"{path.name} has no sheet '{SITE_SHEET}'; start from the template")

    wrong: list[str] = []
    given = {_text(row[0]): _text(row[1])
             for row in book[SITE_SHEET].iter_rows(min_row=2, max_col=2, values_only=True)}
    site = {q.name: _answer(q, given.get(q.label, ""), f"sheet '{SITE_SHEET}'", wrong)
            for q in QUESTIONS}
    site["key"] = site["key"] or slug(site["name"])
    columns = _grid(book, COLUMN_SHEET, COLUMNS, wrong)
    steps = _grid(book, STEP_SHEET, STEPS, wrong)

    if site["key"] and not re.fullmatch(r"[a-z][a-z0-9_]{1,39}", site["key"]):
        wrong.append(f"Short name '{site['key']}': only small letters, numbers and _, "
                     "starting with a letter")
    if site["url"] and (urlparse(site["url"]).scheme not in ("http", "https")
                        or not urlparse(site["url"]).hostname):
        wrong.append(f"Link '{site['url']}' must start with https://")
    if not (site["room"].isdigit() and 1 <= int(site["room"]) <= MAX_ROOM):
        wrong.append(f"How many times the distance: '{site['room']}' is not a whole number "
                     f"from 1 to {MAX_ROOM}")
    if {site["order"], site["count"]} == {"yes", "no"}:
        wrong.append("Does the order matter / Does the count matter: give both the same "
                     "answer. If the place counts, so does the number of places")
    if site["min_rows"] and not site["min_rows"].isdigit():
        wrong.append(f"At least how many rows: '{site['min_rows']}' is not a whole number")
    if not columns:
        wrong.append(f"sheet '{COLUMN_SHEET}': at least one column is needed")
    names = [c["target"].lower() for c in columns]
    wrong += [f"column '{n}' is there twice" for n in dict.fromkeys(names) if names.count(n) > 1]
    if site["browser"] == "yes" and not steps:
        wrong.append(f"Needs clicks is 'yes', but sheet '{STEP_SHEET}' is empty")
    headers = _headers(site["headers"], wrong)
    if wrong:
        raise FormError("\n".join(wrong))
    return Request(site, columns, steps, str(path), headers)

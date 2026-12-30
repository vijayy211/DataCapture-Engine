"""Small building blocks. Everything that is not our own text is escaped here."""
from __future__ import annotations

import re
from html import escape as e
from pathlib import Path
from typing import Any, Iterable

import streamlit as st

HOME = Path(__file__).resolve().parents[1]


class Html(str):
    """Our own HTML. Any other text is escaped."""


def styles() -> None:
    st.html(f"<style>{(HOME / 'assets/styles.css').read_text(encoding='utf-8')}</style>")


def tag(text: str, tone: str = "sim") -> Html:
    return Html(f"<span class='tag {tone}'>{e(text)}</span>")


def head(eyebrow: str, title: str, text: str) -> None:
    st.html(f"<div class='head'><div class='eye'>{e(eyebrow)}</div><h1>{e(title)}</h1>"
            f"<p>{e(text)}</p></div>")


def section(title: str, note: str = "") -> None:
    st.html(f"<div class='sec'>{e(title)}{f'<small>{e(note)}</small>' if note else ''}</div>")


def kpis(items: Iterable[tuple[Any, str, str]], columns: int = 4) -> None:
    st.html(f"<div class='grid g{columns}'>" + "".join(
        f"<div class='kpi'><b>{e(str(v))}</b><span>{e(n)}</span><small>{e(s)}</small></div>"
        for v, n, s in items) + "</div>")


def banner(tone: str, title: str, text: str = "") -> None:
    st.html(f"<div class='ban {tone}'><b>{e(title)}</b>{f'<p>{e(text)}</p>' if text else ''}</div>")


def table(headers: list[str], rows: Iterable[Iterable[Any]],
          mark: dict[tuple[int, int], str] | None = None, limit: int = 0,
          compact: bool = False) -> None:
    """`mark`: (row, column) -> new | hit | err; row -1 is the header."""
    mark, rows = mark or {}, [list(r) for r in rows]
    shown = rows[:limit] if limit else rows

    numeric = {c for c in range(len(headers)) if rows and all(
        len(r) > c and re.fullmatch(r"[+-]?[\d,]*\.?\d+%?", str(r[c])) for r in shown)}

    def cell(r: int, c: int, value: Any, name: str) -> str:
        text = "" if value is None else str(value)
        kind = mark.get((r, c), "")
        if c in numeric:
            kind += " num"
        if re.fullmatch(r"[\w-]{6,12}", text):         # dates and codes stay on one line
            kind += " one"
        if text.startswith("http"):
            kind += " url"
        body = value if isinstance(value, Html) else e(text)
        return f"<{name} class='{kind.strip()}'>{body}</{name}>"
    head_row = "".join(cell(-1, c, h, "th") for c, h in enumerate(headers))
    body = "".join("<tr>" + "".join(cell(r, c, v, "td") for c, v in enumerate(row)) + "</tr>"
                   for r, row in enumerate(shown))
    more = len(rows) - len(shown)
    st.html(f"<div class='tw{' small' if compact else ''}'><table><tr>{head_row}</tr>{body}</table></div>"
            + (f"<div class='cap'><small>and {more} more record{'s' * (more != 1)}</small></div>"
               if more else ""))


def caption(text: str, note: str = "") -> None:
    st.html(f"<div class='cap'>{e(text)}{f' <small>{e(note)}</small>' if note else ''}</div>")


def diff(lines: list[str]) -> None:
    st.html("<div class='diff'>" + "".join(
        f"<div class='{'p' if line[0] == '+' else 'm'}'>{e(line)}</div>" for line in lines)
        + "</div>")

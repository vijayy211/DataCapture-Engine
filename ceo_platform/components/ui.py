"""Small building blocks. Everything that is not our own text is escaped here."""
from __future__ import annotations

import re
from html import escape as e
from pathlib import Path
from typing import Any, Iterable

import streamlit as st

HOME = Path(__file__).resolve().parents[1]
MARK = {"ok": "✓", "bad": "!", "warn": "!", "now": "", "": ""}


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


def cards(items: Iterable[tuple], columns: int = 3) -> None:
    """(title, text or list, tag text, tag tone); the tag is optional."""
    out = ""
    for title, body, *label in items:
        text = (f"<p>{e(body)}</p>" if isinstance(body, str) else
                "<ul>" + "".join(f"<li>{e(b)}</li>" for b in body) + "</ul>")
        out += (f"<div class='card'>{tag(*label) if label else ''}<h4>{e(title)}</h4>{text}</div>")
    st.html(f"<div class='grid g{columns}'>{out}</div>")


def kpis(items: Iterable[tuple[Any, str, str]], columns: int = 4) -> None:
    st.html(f"<div class='grid g{columns}'>" + "".join(
        f"<div class='kpi'><b>{e(str(v))}</b><span>{e(n)}</span><small>{e(s)}</small></div>"
        for v, n, s in items) + "</div>")


def banner(tone: str, title: str, text: str = "") -> None:
    st.html(f"<div class='ban {tone}'><b>{e(title)}</b>{f'<p>{e(text)}</p>' if text else ''}</div>")


def steps(items: Iterable[tuple[str, str]]) -> None:
    """(name, state): ok | now | warn | bad | ''"""
    st.html("<div class='steps'>" + "".join(
        f"<div class='step {s}'><i>{MARK.get(s) or n}</i>{e(name)}</div>"
        for n, (name, s) in enumerate(items, 1)) + "</div>")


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


def website(url: str, content: bytes, height: int = 300) -> None:
    """Only for our own made-up pages: st.iframe does not clean the HTML."""
    bar = ("<style>a{pointer-events:none}.adr{background:#E3EAEF;color:#44566A;font-size:12.5px;"
           "padding:7px 13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}</style>"
           f"<div class='adr'>{e(url)}</div>")
    with st.container(border=True, gap=None, key=f"site_{len(url)}_{height}_{hash(content)}"):
        st.iframe(content.decode().replace("<body>", "<body>" + bar, 1), height=height,
                  alt=f"Made-up website {url}")


def link(url: str, bad: bool = False, opens: str = "") -> None:
    """A real address that the audience can open."""
    st.html(f"<div class='bar {'err' if bad else ''}' style='border-radius:10px;border-bottom:"
            f"1px solid var(--line);margin-bottom:.5rem;white-space:normal;word-break:break-all'>"
            f"<a href='{e(opens or url, quote=True)}' target='_blank' rel='noopener noreferrer'>{e(url)}</a>"
            "</div>")


def address(url: str, bad: bool = False) -> None:
    st.html(f"<div class='bar {'err' if bad else ''}' style='border-radius:10px;border-bottom:"
            f"1px solid var(--line);margin-bottom:.5rem'>{e(url)}</div>")

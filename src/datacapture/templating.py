"""Date placeholders for URLs and query parameters.

Feeds are addressed by date far more often than by id, and every site spells
the date differently. Declaring the placeholder in the config keeps that
difference out of the code.

    {year} 2026   {yy} 26   {mm} 12   {dd} 17
    {month_abbr} Dec   {month_name} December   {month_upper} DECEMBER
    {dd_mm_yyyy} 17-12-2026      {dd/mm/yyyy} 17/12/2026
    {mm_yyyy} 12-2026           {yyyy_mm_dd} 2026-12-17
"""
from __future__ import annotations

import os
import re
from datetime import date, timedelta
from typing import Any


def last_business_day(today: date | None = None) -> date:
    """Most recent Mon-Fri. Exchange feeds have no data for a weekend date, and
    asking for one returns an empty body rather than an error."""
    day = today or date.today()
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def _spell(day: date, prefix: str = "") -> dict[str, str]:
    return {
        "year": f"{day.year}",
        "yy": f"{day.year % 100:02d}",
        "mm": f"{day.month:02d}",
        "m": f"{day.month}",
        "dd": f"{day.day:02d}",
        "month_abbr": day.strftime("%b"),
        "month_name": day.strftime("%B"),
        "month_upper": day.strftime("%B").upper(),
        "dd_mm_yyyy": day.strftime("%d-%m-%Y"),
        "dd/mm/yyyy": day.strftime("%d/%m/%Y"),
        "mm_yyyy": day.strftime("%m-%Y"),
        "yyyy_mm_dd": day.strftime("%Y-%m-%d"),
    }


def variables(when: date | None = None, window_days: int = 0) -> dict[str, str]:
    """Placeholders for the reference date, plus `from_*` for the start of a
    catch-up window when one is configured."""
    day = when or last_business_day()
    out = dict(_spell(day))
    start = last_business_day(day - timedelta(days=window_days)) if window_days else day
    out.update({f"from_{k}": v for k, v in _spell(start).items()})
    return out


def reference_date(offset_days: int = 0, today: date | None = None) -> date:
    """The date a run is *about*. A negative offset steps back whole business
    days, so a Monday run with offset -1 asks for Friday, not Sunday."""
    day = last_business_day(today)
    for _ in range(abs(offset_days)):
        step = timedelta(days=-1 if offset_days < 0 else 1)
        day = last_business_day(day + step) if offset_days < 0 else day + step
    return day


def render(text: str, when: date | None = None, window_days: int = 0) -> str:
    out = str(text)
    for name, value in variables(when, window_days).items():
        out = out.replace("{" + name + "}", value)
    return out


def render_params(params: dict[str, Any], when: date | None = None,
                  window_days: int = 0) -> dict[str, Any]:
    return render_deep(params, when, window_days)


def render_deep(value: Any, when: date | None = None, window_days: int = 0) -> Any:
    """Every string inside a params mapping or a POST body, however nested."""
    if isinstance(value, dict):
        return {k: render_deep(v, when, window_days) for k, v in value.items()}
    if isinstance(value, list):
        return [render_deep(v, when, window_days) for v in value]
    return render(value, when, window_days) if isinstance(value, str) else value


def with_secrets(headers: dict[str, str]) -> dict[str, str]:
    """{env:SRC_NAME} in a header -> the value from .env, so a feed's own key is
    never written in a YAML. Only names starting with SRC_: a config must not be
    able to send the engine's own keys to a website."""
    def value(match: re.Match) -> str:
        found = os.environ.get(match[1], "").strip()
        if not found:
            raise ValueError(f"header needs {match[1]}, which is not set in .env")
        return found
    return {k: re.sub(r"\{env:(SRC_[A-Z0-9_]+)\}", value, str(v))
            for k, v in headers.items()}

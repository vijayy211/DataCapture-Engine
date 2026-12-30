"""URL auto-fix: which addresses does the site offer, and what do the tests say?"""
from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from . import engine                                    # first: puts ../src on the path
from .assistant import ranked_links

from datacapture.config.loader import parse_source   # noqa: E402
from datacapture.fetchers.base import FetchError        # noqa: E402
from datacapture.mapping.mapper import map_rows         # noqa: E402
from datacapture.parsers import registry as parsers     # noqa: E402
from datacapture.parsers.base import ParseError, normalise_key      # noqa: E402
from datacapture.repair import evidence                 # noqa: E402
from datacapture.repair.config_heal import ConfigHealer  # noqa: E402


def examine(play: Any) -> list[dict[str, Any]]:
    """Every page or API that the pages around the dead address name."""
    if play.scenario.live:
        return _live(play)
    box = play.box
    with box.open():
        source = box.source(play.scenario.source)
        old = urlparse(play.scenario.before and _old_url(play)).netloc
        starts = [source.fetch.warm_up_url] if source.fetch.warm_up_url else []
        text = ConfigHealer()._surroundings(source)
        for page in starts:             # links that leave the site, to show why they are refused
            status, content = box.site.get(page)
            if status == 200:
                text += "\n" + evidence.links(content, page)
    out = []
    known = {r.get("ISIN") for r in play.normal.rows}
    for found in ranked_links(_old_url(play), text):
        url = found["url"]
        row = {**found, "allowed": urlparse(url).netloc == old and url.startswith("https://"),
               "opens": False, "columns": 0, "needed": len(source.fields), "records": 0,
               "known": 0.0}
        if row["allowed"]:
            status, content = box.site.get(url)
            row["opens"] = status == 200
            if row["opens"]:
                try:
                    rows = parsers.parse(source.kind, content, source.parse)
                except ParseError:              # a page without our table
                    rows = []
                have = {normalise_key(h) for h in rows[0].available_locators()} if rows else set()
                row["columns"] = sum(any(normalise_key(n) in have for n in f.locators())
                                     for f in source.fields)
                row["records"] = len(rows)
                ids = {r.get("ISIN") for r in map_rows(source, rows).rows}
                row["known"] = len(ids & known) / len(known) if known else 0.0
        row["fits"] = (row["opens"] and row["columns"] == row["needed"] and row["known"] >= 0.5)
        out.append(row)
    return out


def _live(play: Any) -> list[dict[str, Any]]:
    """What a real website names. The engine opened the best one; the others are not
    opened again for this list, it is somebody's public website."""
    box = play.box
    with box.open():
        outdated = parse_source(play.scenario.yaml_after, Path("live.yaml"))
        text = ConfigHealer()._surroundings(outdated)
    return [{**found, "used": found["url"] == play.broken.url}
            for found in ranked_links(outdated.fetch.url, text)[:5]]


def _old_url(play: Any) -> str:
    return play.normal.url

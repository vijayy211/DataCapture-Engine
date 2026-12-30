"""Find a file link on a page with a selector, then fetch the file itself.

This is the third shape a source can take. The other two end at the page:
`html`/`text` read the page, an API returns the data. Here the page is only an
INDEX -- the numbers live in a .xls or .pdf behind a link that changes every
month, so the link must be located rather than hard-coded.

A selector is the right tool for that job and text extraction is not: a link
is an href, and an href is an attribute, which a text dump has already thrown
away. So this is the one place selectors earn their keep -- and note it still
uses exactly ONE selector, to find a link, not one per field.
"""
from __future__ import annotations

import re
import time
from urllib.parse import urljoin

import lxml.html as LH
import requests

from .. import settings
from ..models import FetchResult, Source
from .base import FetchError, Fetcher, StaleConfigError, http_error


class DownloadFetcher:
    """fetcher: download -- locate a link on an index page, then fetch it."""

    name = "download"

    def available(self) -> tuple[bool, str]:
        return True, "always available (uses another fetcher for the index page)"

    def fetch(self, source: Source, url: str = "", params: dict | None = None,
              **_: object) -> FetchResult:
        from .registry import get_fetcher

        cfg = source.fetch.download or {}
        selector = str(cfg.get("link_selector") or "")
        if not selector:
            raise FetchError("fetch.download needs link_selector: a CSS selector "
                             "for the anchor(s) holding the file link")

        started = time.monotonic()
        index_url = url or source.fetch.url

        # 1. the index page, through whatever fetcher it needs. A JS-built
        #    index needs a browser; a static one does not.
        via = str(cfg.get("via") or "direct")
        via_fallback = [str(f) for f in (cfg.get("via_fallback") or [])]
        if via_fallback:
            from .chain import ChainFetcher
            page = ChainFetcher([via, *via_fallback]).fetch(source, index_url, params)
        else:
            page = get_fetcher(via).fetch(source, index_url, params)
        if not page.ok:
            raise http_error(f"index page {index_url} returned HTTP {page.status_code}",
                             page.status_code, page.content)

        # 2. the link. Keep only hrefs that look like the file we want, so a
        #    stray "Back to top" anchor cannot be picked as this month's file.
        doc = LH.fromstring(page.content)
        hrefs = [a.get("href") for a in doc.cssselect(selector) if a.get("href")]
        want = str(cfg.get("match") or "")
        if want:
            hrefs = [h for h in hrefs if re.search(want, h, re.I)]
        if not hrefs:
            raise StaleConfigError(
                f"no link matched '{selector}'"
                + (f" with href matching /{want}/" if want else "")
                + f" on {index_url}. The page holds "
                  f"{len(doc.cssselect('a'))} anchor(s) in total.", page.content)

        href = hrefs[-1] if str(cfg.get("pick", "first")) == "last" else hrefs[0]
        file_url = urljoin(str(cfg.get("base_url") or index_url), href)

        # 3. the file. Static files need no browser, so this is a plain GET
        #    whatever the index needed -- and it never costs a Zyte credit.
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                   "Referer": index_url}
        headers.update(source.fetch.headers or {})
        try:
            got = requests.get(file_url, headers=headers,
                               timeout=source.fetch.timeout or 60)
        except requests.RequestException as exc:
            raise FetchError(f"downloading {file_url} failed: {exc}") from exc
        if got.status_code >= 400:
            raise http_error(f"{file_url} returned HTTP {got.status_code}",
                             got.status_code, page.content)

        # A download that silently returns a login or error PAGE is the classic
        # failure here: HTTP 200, HTML body, and a parser that blames itself.
        head = got.content[:512].lstrip().lower()
        if head.startswith(b"<!doctype html") or head.startswith(b"<html"):
            raise StaleConfigError(
                f"{file_url} returned HTML, not a file ({len(got.content)} bytes). "
                "The link was found but the server served a page -- usually a "
                "login wall, an expired link, or a soft 404.", page.content)

        settings.ensure_dirs()
        keep = settings.RAW_DIR / f"{source.key}__{file_url.rsplit('/', 1)[-1]}"
        try:
            keep.write_bytes(got.content)
        except OSError:
            pass          # keeping a copy is a convenience, never a gate

        return FetchResult(
            source_key=source.key,
            url=file_url,
            status_code=got.status_code,
            content=got.content,
            fetcher=self.name,
            elapsed_s=round(time.monotonic() - started, 3),
            cost_note=f"index via {via}, file direct -> {keep.name}",
        )

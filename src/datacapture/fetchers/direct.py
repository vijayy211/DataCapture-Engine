"""Plain HTTPS via requests.

The zero-cost path: development, unit tests, and any source that is not
behind bot protection. Running a source here first and only promoting it to a
paid fetcher when it actually gets blocked is what keeps the credit bill
proportional to the problem.
"""
from __future__ import annotations

import random
import time
from typing import Any

import requests

from .. import settings
from ..models import FetchResult, Source
from .base import FetchError


class DirectFetcher:
    name = "direct"

    def __init__(self, session: requests.Session | None = None) -> None:
        self._session = session or requests.Session()

    def available(self) -> tuple[bool, str]:
        return True, "always available (no credentials needed)"

    def _warm_up(self, source: Source) -> None:
        """Some sites hand out a cookie on the HTML page and reject the API
        without it. One GET, cookies kept on the session."""
        if not source.fetch.warm_up_url:
            return
        try:
            self._session.get(source.fetch.warm_up_url,
                              headers=self._headers(source),
                              timeout=source.fetch.timeout)
        except requests.RequestException:
            pass    # warm-up is best-effort; the real request reports the truth

    def _headers(self, source: Source) -> dict[str, str]:
        headers = {"User-Agent": settings.BROWSER_UA,
                   "Accept": "*/*",
                   "Accept-Language": "en-US,en;q=0.9"}
        headers.update(source.fetch.headers)
        return headers

    @staticmethod
    def _body(source: Source) -> dict[str, Any]:
        if source.fetch.method == "GET" or source.fetch.body is None:
            return {}
        return {"data" if source.fetch.body_format == "form" else "json": source.fetch.body}

    def fetch(self, source: Source, url: str,
              params: dict[str, Any] | None = None) -> FetchResult:
        if not self._session.cookies and source.fetch.warm_up_url:
            self._warm_up(source)
        started = time.perf_counter()
        attempts = max(1, source.fetch.retries)
        last: Exception | None = None

        for attempt in range(1, attempts + 1):
            try:
                response = self._session.request(
                    source.fetch.method, url,
                    params=params or None,
                    **self._body(source),
                    headers=self._headers(source),
                    timeout=source.fetch.timeout,
                )
                break
            except requests.RequestException as exc:
                # A corporate proxy drops long-running sessions mid-walk, which
                # on a paginated feed means losing every page fetched so far.
                # Retrying the page is far cheaper than restarting the source.
                last = exc
                if attempt == attempts:
                    raise FetchError(
                        f"{source.key}: {type(exc).__name__} after {attempts} "
                        f"attempt(s): {exc}") from exc
                backoff = min(2 ** (attempt - 1), 8) + random.uniform(0, 0.4)
                time.sleep(backoff)
                # A dropped keep-alive poisons the pool; start a clean one.
                self._session.close()
                self._session = requests.Session()
        else:                                        # pragma: no cover
            raise FetchError(f"{source.key}: exhausted retries: {last}")
        return FetchResult(
            source_key=source.key,
            url=response.url,
            status_code=response.status_code,
            content=response.content,
            fetcher=self.name,
            elapsed_s=round(time.perf_counter() - started, 3),
            cost_note="free",
        )

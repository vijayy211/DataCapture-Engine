"""Real public websites, for the live demos. Reads only, a few pages, no login."""
from __future__ import annotations

import ipaddress
import socket
import threading
import time
from urllib.parse import urlparse

import requests

from . import engine                                    # first: puts ../src on the path

from datacapture import settings                        # noqa: E402
from datacapture.fetchers.base import FetchError        # noqa: E402

KEEP_SECONDS = 600          # menus and scripts are not loaded again and again
BUSY_WAITS = (2, 5)         # the website says 429: too many requests
MAX_BYTES = 15_000_000


class LiveSite:
    """Same use as engine.Site, but the pages come from the internet."""

    def __init__(self) -> None:
        self._kept: dict[str, tuple[float, int, bytes]] = {}
        self._lock = threading.Lock()
        self.opened: dict[str, str] = {}        # address -> with its parameters, for people

    def get(self, url: str, params: dict | None = None, fresh: bool = True) -> tuple[int, bytes]:
        """`fresh`: always load it now. Used for the data itself."""
        if not fresh:
            with self._lock:
                kept = self._kept.get(url)
            if kept and time.time() - kept[0] < KEEP_SECONDS:
                return kept[1], kept[2]
        for wait in (*BUSY_WAITS, None):
            try:
                answer = requests.get(url, params=params or None, timeout=40,
                                      headers={"User-Agent": settings.BROWSER_UA,
                                               "Accept-Language": "en-US,en;q=0.9"})
            except requests.RequestException as exc:
                raise FetchError(f"{urlparse(url).netloc} could not be reached "
                                 f"({type(exc).__name__})") from exc
            if answer.status_code != 429 or wait is None:
                break
            time.sleep(wait)
        if params:
            self.opened[url] = getattr(answer, "url", url)
        if len(answer.content) > MAX_BYTES:
            raise FetchError(f"{url} is larger than {MAX_BYTES // 1_000_000} MB")
        if not fresh and answer.ok:
            with self._lock:
                self._kept[url] = (time.time(), answer.status_code, answer.content)
        return answer.status_code, answer.content


def public(url: str) -> bool:
    """A website on the internet, not a computer in our own network."""
    host = urlparse(url).hostname or ""
    try:
        found = {a[4][0] for a in socket.getaddrinfo(host, 443)}
    except OSError:
        return False
    return bool(found) and all(ipaddress.ip_address(a.split("%")[0]).is_global for a in found)

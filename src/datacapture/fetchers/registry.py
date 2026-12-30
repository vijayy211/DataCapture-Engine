"""Fetcher selection. One place that knows which implementations exist."""
from __future__ import annotations

from .. import settings
from .base import Fetcher
from .direct import DirectFetcher
from .download_fetcher import DownloadFetcher
from .selenium_fetcher import SeleniumFetcher
from .zyte import ZyteFetcher

_BUILDERS = {"direct": DirectFetcher, "zyte": ZyteFetcher,
             "download": DownloadFetcher,
             "selenium": SeleniumFetcher}


def available_names() -> list[str]:
    return sorted(_BUILDERS)


def get_fetcher(name: str | None = None) -> Fetcher:
    chosen = (name or settings.default_fetcher()).lower()
    if chosen not in _BUILDERS:
        raise ValueError(f"unknown fetcher '{chosen}'. "
                         f"Available: {', '.join(available_names())}")
    return _BUILDERS[chosen]()

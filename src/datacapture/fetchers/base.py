"""Fetcher interface.

Zyte is ONE implementation, not the architecture. The evaluation doc says the
config engine is not limited to Zyte -- this interface is what makes that true.
Swapping provider means adding a class here and changing one env var; no config
file and no parser changes.
"""
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from ..models import FetchResult, Source


class FetchError(RuntimeError):
    """Fetch failed in a way retrying will not fix (auth, config, hard block)."""


class StaleConfigError(FetchError):
    """The site answered, but not where or how the config says: a moved URL, a
    link or control that is gone. Editing the YAML can fix this; it cannot fix
    a timeout, a TLS refusal or a block, which stay plain FetchErrors.

    `content` is the page as it was at that moment -- the healer's evidence.
    """

    def __init__(self, message: str, content: bytes = b"") -> None:
        super().__init__(message)
        self.content = content


# "Wrong address or request", as opposed to 401/403/429/5xx: "not you, not now".
STALE_STATUSES = {400, 404, 405, 410, 422}


def http_error(message: str, status: int, content: bytes = b"") -> FetchError:
    if status in STALE_STATUSES:
        return StaleConfigError(message, content)
    return FetchError(message)


class RecordingFetcher:
    """Remembers the last response, so bytes that failed to PARSE are still
    there to explain why."""

    def __init__(self, inner: "Fetcher") -> None:
        self.inner, self.name = inner, inner.name
        self.last: FetchResult | None = None

    def available(self) -> tuple[bool, str]:
        return self.inner.available()

    def fetch(self, source: Source, url: str,
              params: dict[str, Any] | None = None) -> FetchResult:
        self.last = None
        self.last = self.inner.fetch(source, url, params)
        return self.last


@runtime_checkable
class Fetcher(Protocol):
    name: str

    def available(self) -> tuple[bool, str]:
        """(usable, reason). Checked before a run so misconfiguration is
        reported up front rather than as a failure mid-feed."""
        ...

    def fetch(self, source: Source, url: str,
              params: dict[str, Any] | None = None) -> FetchResult:
        ...

"""Try fetchers in order: the cheap one first, the paid one only if it fails.

    fetch:
      fetcher: direct
      fallback: [zyte]

Direct costs nothing and is 5-10x faster, so it should always be tried first.
Zyte earns its price exactly when direct cannot get through -- a block, a ban,
a TLS refusal -- which is unpredictable and usually temporary.

ONE DELIBERATE CHOICE: a fallback is NOT silent. When the chain has to go past
the first fetcher it says so, loudly, on every run. A silent fallback hides
the two things you most need to know: that a site has started blocking you,
and that you are now paying Zyte for a feed that used to be free. Both would
otherwise be invisible until the bill or an outage.
"""
from __future__ import annotations

from ..models import FetchResult, Source
from .base import STALE_STATUSES, FetchError, Fetcher, StaleConfigError


class ChainFetcher:
    """Wraps several fetchers and uses the first that actually works."""

    def __init__(self, names: list[str], min_bytes: int = 0) -> None:
        if not names:
            raise ValueError("a fetcher chain needs at least one fetcher")
        self.names = names
        # A block page is often served as HTTP 200 with a short body, so a
        # status check alone is not enough to call a fetch successful.
        self.min_bytes = min_bytes
        self.name = " -> ".join(names)

    def available(self) -> tuple[bool, str]:
        return True, f"chain: {self.name}"

    def fetch(self, source: Source, url: str = "", params: dict | None = None,
              **kw: object) -> FetchResult:
        from .registry import get_fetcher

        tried: list[str] = []
        stale: bytes | None = None      # set when a site answered "not here"
        for i, name in enumerate(self.names):
            try:
                result = get_fetcher(name).fetch(source, url, params, **kw)
            except (FetchError, ValueError, OSError) as exc:
                if isinstance(exc, StaleConfigError):
                    stale = exc.content
                tried.append(f"{name} raised {type(exc).__name__}: "
                             f"{str(exc)[:120]}")
                continue

            if not result.ok:
                if result.status_code in STALE_STATUSES:
                    stale = result.content
                tried.append(f"{name} returned HTTP {result.status_code}")
                continue
            if self.min_bytes and len(result.content) < self.min_bytes:
                tried.append(f"{name} returned only {len(result.content)} bytes "
                             f"(under min_bytes={self.min_bytes}), which usually "
                             f"means a block page served as HTTP 200")
                continue

            if i:
                # Carried in cost_note so it reaches the run summary, the
                # alert and the fix log -- not just a log line nobody reads.
                result.cost_note = (
                    f"FELL BACK to '{name}' after: " + "; ".join(tried)
                    + (f" | {result.cost_note}" if result.cost_note else ""))
            return result

        message = (f"every fetcher in the chain failed for {source.key}. "
                   + "; ".join(tried))
        if stale is not None:
            raise StaleConfigError(message, stale)
        raise FetchError(message)


def build(source: Source) -> Fetcher | None:
    """The chain a source asks for, or None when it wants a single fetcher."""
    from .registry import get_fetcher

    fallback = list(source.fetch.fallback or ())
    if not fallback:
        return None
    first = source.fetch.fetcher or "direct"
    return ChainFetcher([first, *fallback],
                        min_bytes=int(source.fetch.fallback_min_bytes or 0))

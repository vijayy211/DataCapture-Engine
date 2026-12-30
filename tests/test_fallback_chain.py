"""direct first, zyte only when direct cannot get through."""
import pytest

from datacapture.fetchers.base import FetchError
from datacapture.fetchers.chain import ChainFetcher, build
from datacapture.models import FetchResult, FetchSpec, ParseSpec, Source, \
    SourceKind, ValidationSpec


def _res(status=200, body=b"x" * 5000, fetcher="direct"):
    return FetchResult(source_key="s", url="u", status_code=status,
                       content=body, fetcher=fetcher, elapsed_s=0.0)


class Fake:
    def __init__(self, behaviour):
        self.behaviour = behaviour
        self.calls = 0
    def fetch(self, *a, **k):
        self.calls += 1
        if isinstance(self.behaviour, Exception):
            raise self.behaviour
        return self.behaviour


@pytest.fixture
def wire(monkeypatch):
    def go(**fetchers):
        monkeypatch.setattr("datacapture.fetchers.registry.get_fetcher",
                            lambda name=None: fetchers[name])
        return fetchers
    return go


def _source(**kw):
    return Source(key="s", name="s", kind=SourceKind.JSON_API,
                  fetch=FetchSpec(url="u", **kw), parse=ParseSpec(),
                  fields=(), validation=ValidationSpec())


def test_direct_wins_and_zyte_is_never_called(wire):
    f = wire(direct=Fake(_res()), zyte=Fake(_res(fetcher="zyte")))
    out = ChainFetcher(["direct", "zyte"]).fetch(_source())
    assert f["zyte"].calls == 0, "zyte must not be paid for when direct works"
    assert "FELL BACK" not in (out.cost_note or "")


def test_falls_back_when_direct_raises(wire):
    wire(direct=Fake(FetchError("TLS refused")), zyte=Fake(_res(fetcher="zyte")))
    out = ChainFetcher(["direct", "zyte"]).fetch(_source())
    assert out.fetcher == "zyte"
    assert "FELL BACK" in out.cost_note and "TLS refused" in out.cost_note


def test_falls_back_on_a_block_status(wire):
    wire(direct=Fake(_res(status=403)), zyte=Fake(_res(fetcher="zyte")))
    out = ChainFetcher(["direct", "zyte"]).fetch(_source())
    assert out.fetcher == "zyte"
    assert "HTTP 403" in out.cost_note


def test_falls_back_on_a_200_that_is_too_small_to_be_real(wire):
    # The nastiest case: a block page served as HTTP 200. A status check alone
    # calls this a success and publishes a block notice as data.
    wire(direct=Fake(_res(body=b"<html>Access denied</html>")),
         zyte=Fake(_res(fetcher="zyte")))
    out = ChainFetcher(["direct", "zyte"], min_bytes=1024).fetch(_source())
    assert out.fetcher == "zyte"
    assert "under min_bytes" in out.cost_note


def test_all_failing_reports_every_reason(wire):
    wire(direct=Fake(_res(status=403)), zyte=Fake(FetchError("no key")))
    with pytest.raises(FetchError) as exc:
        ChainFetcher(["direct", "zyte"]).fetch(_source())
    assert "HTTP 403" in str(exc.value) and "no key" in str(exc.value)


def test_no_fallback_configured_means_no_chain():
    assert build(_source()) is None
    assert build(_source(fetcher="direct", fallback=("zyte",))).name == "direct -> zyte"


def test_pipeline_raises_the_fallback_as_an_issue(monkeypatch, ter_source,
                                                  payload_ok):
    """The whole point: you must be told the day direct stopped working."""
    import json
    from datacapture.pipeline import run_source
    from datacapture.store import capture

    monkeypatch.setattr(capture, "CAPTURE_DIR", capture.CAPTURE_DIR)
    body = json.dumps(payload_ok).encode()
    monkeypatch.setattr(
        "datacapture.fetchers.registry.get_fetcher",
        lambda name=None: Fake(FetchError("blocked")) if name == "direct"
        else Fake(_res(body=body, fetcher="zyte")))

    # FetchSpec is frozen, so rebuild rather than mutate.
    import dataclasses
    src = dataclasses.replace(
        ter_source,
        fetch=dataclasses.replace(ter_source.fetch, fetcher="direct",
                                  fallback=("zyte",)))
    res = run_source(src, write_output=False)
    assert any(i.code == "FETCHER_FELL_BACK" for i in res.issues)

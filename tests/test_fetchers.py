"""Fetcher behaviour, with HTTP mocked."""
import base64
import json

import pytest
import requests
import responses

from datacapture import settings
from datacapture.fetchers.base import FetchError
from datacapture.fetchers.direct import DirectFetcher
from datacapture.fetchers.registry import available_names, get_fetcher
from datacapture.fetchers.zyte import ZyteFetcher


def test_registry_exposes_all_and_rejects_unknown():
    assert available_names() == ["direct", "download", "selenium", "zyte"]
    with pytest.raises(ValueError):
        get_fetcher("nope")


def test_zyte_reports_a_missing_key_instead_of_failing_mid_run():
    usable, reason = ZyteFetcher(api_key="").available()
    assert not usable and "ZYTE_API_KEY" in reason


def test_zyte_asks_for_an_http_body_by_default(ter_source):
    payload = ZyteFetcher(api_key="k")._payload(ter_source, "https://x.test", None)
    assert payload["httpResponseBody"] is True
    assert "browserHtml" not in payload


def test_zyte_asks_for_a_rendered_page_when_configured(ter_source):
    from dataclasses import replace
    source = replace(ter_source, fetch=replace(ter_source.fetch, render=True,
                                               geo="IN"))
    payload = ZyteFetcher(api_key="k")._payload(source, "https://x.test", None)
    assert payload["browserHtml"] is True
    assert payload["geolocation"] == "IN"
    assert "httpResponseBody" not in payload


@responses.activate
def test_zyte_decodes_the_base64_body(ter_source):
    responses.add(responses.POST, settings.ZYTE_ENDPOINT, json={
        "url": "https://x.test", "statusCode": 200,
        "httpResponseBody": base64.b64encode(b'{"data":[]}').decode()})
    result = ZyteFetcher(api_key="k").fetch(ter_source, "https://x.test")
    assert result.content == b'{"data":[]}'
    assert result.fetcher == "zyte"


@responses.activate
def test_zyte_rejects_a_bad_key_clearly(ter_source):
    responses.add(responses.POST, settings.ZYTE_ENDPOINT, status=401, json={})
    with pytest.raises(FetchError) as exc:
        ZyteFetcher(api_key="bad").fetch(ter_source, "https://x.test")
    assert "401" in str(exc.value)


@responses.activate
def test_direct_retries_a_dropped_connection(ter_source, monkeypatch):
    """A corporate proxy drops long sessions; losing the whole paginated walk
    to one dropped page would be expensive."""
    monkeypatch.setattr("time.sleep", lambda *_: None)
    responses.add(responses.GET, "https://example.test/api",
                  body=requests.exceptions.ConnectionError("proxy closed"))
    responses.add(responses.GET, "https://example.test/api", json={"data": []})
    result = DirectFetcher().fetch(ter_source, "https://example.test/api")
    assert result.status_code == 200
    assert len(responses.calls) == 2


@responses.activate
def test_direct_gives_up_with_a_clear_message(ter_source, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda *_: None)
    for _ in range(5):
        responses.add(responses.GET, "https://example.test/api",
                      body=requests.exceptions.ConnectionError("proxy closed"))
    with pytest.raises(FetchError) as exc:
        DirectFetcher().fetch(ter_source, "https://example.test/api")
    assert "attempt(s)" in str(exc.value)


@responses.activate
def test_warm_up_is_best_effort(ter_source):
    """A failed warm-up must not mask the real request's result."""
    from dataclasses import replace
    source = replace(ter_source, fetch=replace(
        ter_source.fetch, warm_up_url="https://example.test/page"))
    responses.add(responses.GET, "https://example.test/page", status=500)
    responses.add(responses.GET, "https://example.test/api", json={"data": []})
    assert DirectFetcher().fetch(source, "https://example.test/api").ok

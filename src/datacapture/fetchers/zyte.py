"""Zyte API fetcher.

Request shape (Zyte API v1 /extract):
    POST https://api.zyte.com/v1/extract
    auth: HTTP Basic, username = API key, password = empty
    body: {"url": ..., "httpResponseBody": true}
      - browserHtml: true        instead of httpResponseBody, for rendered pages
      - geolocation: "IN"        route the request through a country
      - httpRequestMethod/Body   for non-GET

Response carries `httpResponseBody` base64-encoded, or `browserHtml` as text.

Zyte bills only successful responses, so a hard block costs nothing -- which is
why a blocked source can be retried here safely.
"""
from __future__ import annotations

import base64
import json
import time
from typing import Any
from urllib.parse import urlencode

import requests

from .. import settings
from ..models import FetchResult, Source
from .base import FetchError


_ZYTE_ACTION = {"click": "click", "select": "select", "type": "type",
                "wait_for": "waitForSelector", "wait": "waitForTimeout",
                "scroll": "scrollBottom"}


# Zyte refuses any action timeout above this, with HTTP 400 and no partial
# result -- so an over-long wait does not wait longer, it loses the whole run.
MAX_ACTION_TIMEOUT = 15.0


def _action(step: "NavStep") -> dict[str, Any]:
    """Translate one NavStep into Zyte's action vocabulary."""
    name = _ZYTE_ACTION.get(step.action)
    if name is None:
        raise FetchError(f"unknown navigate action '{step.action}'. "
                         f"Known: {sorted(_ZYTE_ACTION)}")
    out: dict[str, Any] = {"action": name}
    if step.selector:
        kind = (step.selector_type or "css").lower()
        if kind not in {"css", "xpath"}:
            raise FetchError(f"selector_type must be css or xpath, not '{kind}'")
        out["selector"] = {"type": kind, "value": step.selector}
    if step.action == "select":
        out["values"] = [step.value]
    elif step.action == "type":
        out["text"] = step.value
    elif step.action == "wait":
        out["timeout"] = min(float(step.value or step.timeout), MAX_ACTION_TIMEOUT)
    if step.timeout and step.action != "wait":
        out["timeout"] = min(step.timeout, MAX_ACTION_TIMEOUT)
    if step.optional:
        out["onError"] = "continue"
    return out


class ZyteFetcher:
    name = "zyte"

    @staticmethod
    def _unused() -> None:  # pragma: no cover
        pass

    def __init__(self, api_key: str | None = None,
                 session: requests.Session | None = None,
                 endpoint: str = settings.ZYTE_ENDPOINT) -> None:
        self._api_key = api_key if api_key is not None else settings.zyte_api_key()
        self._session = session or requests.Session()
        self._endpoint = endpoint

    def available(self) -> tuple[bool, str]:
        if not self._api_key:
            return False, ("ZYTE_API_KEY is not set. Add it to .env, or run with "
                           "FETCHER=direct for sources that are not blocked.")
        return True, "ready"

    def _payload(self, source: Source, url: str,
                 params: dict[str, Any] | None) -> dict[str, Any]:
        full_url = url
        if params:
            joiner = "&" if "?" in full_url else "?"
            full_url = f"{full_url}{joiner}" + "&".join(
                f"{k}={v}" for k, v in params.items())

        payload: dict[str, Any] = {"url": full_url}
        if source.fetch.navigate:
            # Interaction implies a real browser, whatever `render` says.
            payload["browserHtml"] = True
            payload["actions"] = [_action(step) for step in source.fetch.navigate]
        elif source.fetch.render:
            payload["browserHtml"] = True
        else:
            payload["httpResponseBody"] = True
        if source.fetch.geo:
            payload["geolocation"] = source.fetch.geo
        if source.fetch.method != "GET":
            payload["httpRequestMethod"] = source.fetch.method
        headers = dict(source.fetch.headers)
        if source.fetch.method != "GET" and source.fetch.body is not None:
            form = source.fetch.body_format == "form"
            payload["httpRequestText"] = (urlencode(source.fetch.body) if form
                                          else json.dumps(source.fetch.body))
            headers.setdefault("Content-Type", "application/x-www-form-urlencoded"
                               if form else "application/json")
        if headers:
            payload["customHttpRequestHeaders"] = [
                {"name": k, "value": v} for k, v in headers.items()]
        return payload

    def fetch(self, source: Source, url: str,
              params: dict[str, Any] | None = None) -> FetchResult:
        usable, reason = self.available()
        if not usable:
            raise FetchError(reason)

        started = time.perf_counter()
        try:
            response = self._session.post(
                self._endpoint,
                auth=(self._api_key, ""),
                json=self._payload(source, url, params),
                timeout=source.fetch.timeout,
            )
        except requests.RequestException as exc:
            raise FetchError(f"{source.key}: Zyte transport error: {exc}") from exc

        if response.status_code == 401:
            raise FetchError("Zyte rejected the API key (401).")
        if response.status_code >= 400:
            raise FetchError(f"Zyte returned {response.status_code}: "
                             f"{response.text[:300]}")

        data = response.json()
        if "browserHtml" in data:
            content = str(data["browserHtml"]).encode("utf-8")
        elif "httpResponseBody" in data:
            content = base64.b64decode(data["httpResponseBody"])
        else:
            raise FetchError("Zyte response carried neither httpResponseBody "
                             f"nor browserHtml. Keys: {sorted(data)}")

        return FetchResult(
            source_key=source.key,
            url=data.get("url", url),
            status_code=int(data.get("statusCode", 200)),
            content=content,
            fetcher=self.name,
            elapsed_s=round(time.perf_counter() - started, 3),
            cost_note="browser-rendered" if source.fetch.render else "http response",
        )

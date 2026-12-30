"""Ask Claude one question, get JSON back in a fixed shape.

Generic on purpose: it knows nothing about feeds. A caller brings a prompt and
a JSON schema; model, key, effort and limits all come from .env (settings.py).

Every call lands in the fix log with its tokens, which is both the audit trail
and what the daily per-source cap is counted from.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from .. import settings
from ..store import fixlog


REGISTER = "register:"          # log key of a registration, which has its own cap


class LlmError(RuntimeError):
    """No usable answer. Never fatal: the run falls through to hold-and-alert."""


def calls_last_day(source_key: str) -> int:
    since = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
    return sum(1 for e in fixlog.read_all()
               if e["event"] == "llm_call" and e["source"] == source_key
               and e["at"] >= since)


def answer_of(response: Any) -> dict[str, Any]:
    if response.stop_reason != "end_turn":
        raise LlmError(f"no usable answer (stop: {response.stop_reason})")
    text = next((b.text for b in reversed(response.content) if b.type == "text"), "")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise LlmError(f"answer was not valid JSON: {exc}") from exc


class ClaudeClient:
    def __init__(self, sdk: Any = None) -> None:
        self._sdk = sdk          # injected by tests; built on first use otherwise

    @property
    def model(self) -> str:
        return settings.llm_model()

    def _connect(self) -> Any:
        if self._sdk is None:
            try:
                import anthropic
            except ImportError as exc:
                raise LlmError("the 'anthropic' package is not installed "
                               "(pip install -r requirements.txt)") from exc
            self._sdk = anthropic.Anthropic(api_key=settings.llm_api_key(),
                                            timeout=settings.llm_timeout())
        return self._sdk

    def check_budget(self, source_key: str) -> None:
        if not settings.llm_enabled():
            raise LlmError("LLM is off: set LLM_ENABLED=true and "
                           "ANTHROPIC_API_KEY in .env")
        name, cap = (("REGISTER_MAX_CALLS_PER_DAY", settings.register_max_calls_per_day())
                     if source_key.startswith(REGISTER)
                     else ("LLM_MAX_CALLS_PER_DAY", settings.llm_max_calls_per_day()))
        if calls_last_day(source_key) >= cap:
            raise LlmError(f"daily cap reached: {cap} call(s) for {source_key} "
                           f"in 24h ({name})")

    def send(self, system: str, messages: list[dict[str, Any]], schema: dict[str, Any],
             tools: list[dict[str, Any]] | None = None,
             may_use_tools: bool = True) -> Any:
        """One request, whatever it is part of. No budget check, no log."""
        request: dict[str, Any] = {
            "model": self.model,
            "max_tokens": settings.llm_max_tokens(),
            "system": system,
            "messages": messages,
            "output_config": {"effort": settings.llm_effort(),
                              "format": {"type": "json_schema", "schema": schema}},
        }
        if tools:
            request["tools"] = tools
            request["cache_control"] = {"type": "ephemeral"}    # each step resends the rest
            if not may_use_tools:
                request["tool_choice"] = {"type": "none"}
        if settings.llm_refusal_fallback():
            request["betas"] = ["server-side-fallback-2026-07-01"]
            request["fallbacks"] = "default"
        return self._send(request)

    def ask_json(self, source_key: str, system: str, prompt: str,
                 schema: dict[str, Any]) -> dict[str, Any]:
        self.check_budget(source_key)
        note: dict[str, Any] = {"model": self.model}
        try:
            response = self.send(system, [{"role": "user", "content": prompt}], schema)
            note.update(model=response.model, stop=response.stop_reason,
                        input_tokens=response.usage.input_tokens,
                        output_tokens=response.usage.output_tokens)
            return answer_of(response)
        except LlmError as exc:
            note["error"] = str(exc)
            raise
        finally:
            fixlog.record(source_key, "llm_call", note)

    def _send(self, request: dict[str, Any]) -> Any:
        sdk = self._connect()
        import anthropic
        try:
            return sdk.beta.messages.create(**request)
        except anthropic.AuthenticationError as exc:
            raise LlmError("ANTHROPIC_API_KEY was rejected") from exc
        except anthropic.NotFoundError as exc:
            raise LlmError(f"unknown LLM_MODEL '{self.model}'") from exc
        except anthropic.RateLimitError as exc:
            raise LlmError("rate limited by the API after retries") from exc
        except anthropic.APIStatusError as exc:
            raise LlmError(f"API error {exc.status_code}: {exc.message}") from exc
        except anthropic.APIConnectionError as exc:
            raise LlmError(f"could not reach the API: {exc}") from exc

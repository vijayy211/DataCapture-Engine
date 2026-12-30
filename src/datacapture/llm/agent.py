"""An agent: Claude with a goal, a few tools and a step limit.

    goal -> Claude picks a tool -> the engine runs it -> Claude reads the result
              ^                                                    |
              +------------------ until it can answer -------------+

`ask_json` has the same signature as ClaudeClient's, so whatever takes a client
takes an agent: the caller does not know, and need not care, that several steps
happened. An agent can only do what its tools do, and every tool checks its own
input in code.

One run counts as ONE call against the daily cap and is logged once, with the
list of its steps.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from .. import settings
from ..store import fixlog
from .client import ClaudeClient, LlmError, answer_of

MAX_RESULT_CHARS = 25000


class ToolError(ValueError):
    """The tool refuses or fails. Claude reads the reason and tries otherwise."""


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    run: Callable[..., str]
    inputs: dict[str, str] = field(default_factory=dict)    # argument -> meaning
    schema: dict[str, Any] | None = None    # only when plain strings are not enough

    def spec(self) -> dict[str, Any]:
        schema = self.schema or {
            "type": "object", "additionalProperties": False,
            "required": list(self.inputs),
            "properties": {k: {"type": "string", "description": v}
                           for k, v in self.inputs.items()}}
        return {"name": self.name, "description": self.description,
                "input_schema": schema, "strict": True}


def quiet(text: str) -> None:
    pass


class Agent:
    def __init__(self, name: str, tools: list[Tool], client: ClaudeClient | None = None,
                 max_steps: int | None = None, say: Callable[[str], None] = quiet) -> None:
        self.name, self._say = name, say
        self._tools = {t.name: t for t in tools}
        self._client = client or ClaudeClient()
        self._max_steps = max_steps or settings.llm_agent_max_steps()

    @property
    def model(self) -> str:
        return self._client.model

    def ask_json(self, source_key: str, system: str, prompt: str,
                 schema: dict[str, Any]) -> dict[str, Any]:
        self._client.check_budget(source_key)
        messages: list[dict[str, Any]] = [{"role": "user", "content": prompt}]
        specs = [t.spec() for t in self._tools.values()]
        steps: list[str] = []
        note: dict[str, Any] = {"agent": self.name, "model": self.model, "steps": steps,
                                "input_tokens": 0, "cached_tokens": 0,
                                "cache_write_tokens": 0, "output_tokens": 0}
        try:
            for turn in range(self._max_steps + 1):
                response = self._client.send(system, messages, schema, specs,
                                             may_use_tools=turn < self._max_steps)
                usage = response.usage
                note["model"], note["stop"] = response.model, response.stop_reason
                note["input_tokens"] += usage.input_tokens
                note["cached_tokens"] += getattr(usage, "cache_read_input_tokens", 0) or 0
                note["cache_write_tokens"] += (
                    getattr(usage, "cache_creation_input_tokens", 0) or 0)
                note["output_tokens"] += usage.output_tokens
                if response.stop_reason != "tool_use":
                    return answer_of(response)
                # Sent back whole: the API checks that history was not edited.
                messages.append({"role": "assistant", "content": response.content})
                results = [self._run(b, steps) for b in response.content
                           if b.type == "tool_use"]
                if turn + 1 == self._max_steps:
                    results.append({"type": "text", "text":
                                    "No steps are left. Answer now with what you know."})
                messages.append({"role": "user", "content": results})
            raise LlmError(f"no answer after {self._max_steps} steps")
        except LlmError as exc:
            note["error"] = str(exc)
            raise
        finally:
            fixlog.record(source_key, "llm_call", note)

    def _run(self, call: Any, steps: list[str]) -> dict[str, Any]:
        tool, failed = self._tools.get(call.name), False
        try:
            if tool is None:
                raise ToolError(f"there is no tool '{call.name}'")
            missing = [k for k in tool.spec()["input_schema"]["required"]
                       if k not in call.input]
            if missing:
                raise ToolError(f"missing input: {missing}")
            text = tool.run(**call.input)
        except Exception as exc:        # a failing tool is information, not a crash
            text, failed = f"{type(exc).__name__}: {str(exc)[:1500]}", True
        if len(text) > MAX_RESULT_CHARS:
            text = text[:MAX_RESULT_CHARS] + f"\n[TRUNCATED, {len(text):,} characters in all]"
        shown = json.dumps(call.input, ensure_ascii=False)
        first = text.strip().splitlines()[0][:110] if text.strip() else ""
        steps.append(f"{call.name} {shown[:200]} -> {first}")
        self._say(f"  [{self.name}] {call.name} {shown[:90]} -> {first}")
        return {"type": "tool_result", "tool_use_id": call.id, "content": text or "(empty)",
                "is_error": failed}

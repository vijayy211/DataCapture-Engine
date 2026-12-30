"""The agent loop, its tools, and what an agent is not allowed to do."""
from types import SimpleNamespace as NS

import pytest

from datacapture import settings
from datacapture.agents.workbench import Workbench
from datacapture.llm.agent import Agent, Tool, ToolError
from datacapture.llm.client import ClaudeClient, LlmError
from datacapture.models import FetchResult
from datacapture.store import fixlog


class Sdk:
    """Plays back turns: a list of (tool, input) calls, or the final JSON text."""

    def __init__(self, *turns):
        self.turns, self.sent = list(turns), []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **request):
        self.sent.append({**request, "messages": list(request["messages"])})
        turn = self.turns.pop(0)
        if isinstance(turn, str):
            stop, blocks = "end_turn", [NS(type="text", text=turn)]
        else:
            stop = "tool_use"
            blocks = [NS(type="thinking", thinking="", signature="s")] + [
                NS(type="tool_use", id=f"t{n}", name=name, input=given)
                for n, (name, given) in enumerate(turn)]
        return NS(content=blocks, stop_reason=stop, model="stub",
                  usage=NS(input_tokens=10, output_tokens=5, cache_read_input_tokens=3))


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")


def agent(sdk, *tools, **kw):
    return Agent("tester", list(tools), ClaudeClient(sdk), **kw)


ECHO = Tool("echo", "says it back", lambda word: f"you said {word}", {"word": "any"})


def results(request):
    return [b for b in request["messages"][-1]["content"] if b["type"] == "tool_result"]


def test_it_works_in_steps_and_is_logged_as_one_call():
    sdk = Sdk([("echo", {"word": "a"}), ("echo", {"word": "b"})], '{"ok": 1}')
    assert agent(sdk, ECHO).ask_json("demo", "s", "p", {}) == {"ok": 1}
    assert [r["content"] for r in results(sdk.sent[1])] == ["you said a", "you said b"]
    assert sdk.sent[1]["messages"][1]["content"][0].type == "thinking"      # sent back whole
    call, = fixlog.read_all()
    assert call["event"] == "llm_call" and call["agent"] == "tester"
    assert len(call["steps"]) == 2 and call["input_tokens"] == 20


@pytest.mark.parametrize("name, given, says", [
    ("nope", {}, "there is no tool"), ("echo", {}, "missing input"),
    ("boom", {}, "ZeroDivisionError")])
def test_a_failing_tool_is_told_to_the_agent_and_does_not_crash(name, given, says):
    sdk = Sdk([(name, given)], '{"ok": 1}')
    agent(sdk, ECHO, Tool("boom", "", lambda: 1 / 0)).ask_json("demo", "s", "p", {})
    result, = results(sdk.sent[1])
    assert result["is_error"] and says in result["content"]


def test_the_step_limit_forces_an_answer():
    step = [("echo", {"word": "a"})]
    sdk = Sdk(step, step, '{"ok": 1}')
    agent(sdk, ECHO, max_steps=2).ask_json("demo", "s", "p", {})
    assert "tool_choice" not in sdk.sent[1] and sdk.sent[2]["tool_choice"] == {"type": "none"}
    assert "No steps are left" in sdk.sent[2]["messages"][-1]["content"][-1]["text"]


def test_agent_runs_count_against_the_daily_cap(monkeypatch):
    monkeypatch.setenv("LLM_MAX_CALLS_PER_DAY", "1")
    agent(Sdk('{"ok": 1}'), ECHO).ask_json("demo", "s", "p", {})
    with pytest.raises(LlmError, match="daily cap"):
        agent(Sdk('{"ok": 1}'), ECHO).ask_json("demo", "s", "p", {})
    agent(Sdk('{"ok": 1}'), ECHO).ask_json("register:demo", "s", "p", {})   # its own cap


# --- the tools ---------------------------------------------------------------------

PAGE = b"""<html><body><h2>Rates</h2><table><tr><td>Repo</td><td>6%</td></tr>
<tr><td>Bank</td><td>7%</td></tr></table><a href="/files/nav.xls">NAV file</a>
<div class="x">hello</div><script src="/app.js"></script></body></html>"""


def bench(**kw):
    def look(url):
        return FetchResult("k", url, 200, b"fetch('/api/v1/nav')", "f", 0.0)
    return Workbench("https://a.test/p", PAGE, look, **kw)


def test_the_page_tools():
    b = bench()
    assert "1 line(s)" in b.search_page("repo") and "| Bank | 7% |" in b.search_page("repo")
    assert "is not in the text" in b.search_page("nothing")
    assert "hello" in b.show_html("div.x") and "1 element" in b.show_html("//div[@class='x']")
    assert "https://a.test/files/nav.xls" in b.find_links("nav")
    assert "https://a.test/api/v1/nav" in b.find_apis() and b.content == PAGE
    with pytest.raises(ToolError, match="not a usable selector"):
        b.show_html("div[[")


def test_the_page_cannot_send_an_agent_elsewhere():
    b = bench(allowed=lambda url: "" if "a.test" in url else "not allowed")
    with pytest.raises(ToolError, match="not allowed"):
        b.open_page("https://evil.test/?q=secret")
    assert b.content == PAGE


# --- the repairer -------------------------------------------------------------------

def test_the_repairer_tests_before_it_answers(tmp_path, monkeypatch, notifier):
    import json

    from datacapture.config.loader import load_source
    from datacapture.llm import client
    from datacapture.pipeline import run_source

    path = tmp_path / "demo.yaml"
    path.write_text('key: demo\nkind: json_api\nfetch: { url: "https://a.test/api" }\n'
                    'parse:\n  root: "data"\nfields:\n'
                    '  - { target: "N", source: "n", required: true }\n', encoding="utf-8")
    monkeypatch.setattr(settings, "SOURCE_DIR", tmp_path)
    monkeypatch.setenv("DC_AUTO_APPLY", "true")

    def edit(value, confidence=0.97):
        return [{"path": "parse.root", "value": value, "confidence": confidence, "reason": "r"}]
    sdk = Sdk([("test_edits", {"edits": edit("wrong")})],
              [("test_edits", {"edits": edit("result.items", 0.5)})],
              json.dumps({"diagnosis": "moved", "edits": edit("result.items")}))
    monkeypatch.setattr(client.ClaudeClient, "_connect", lambda self: sdk)

    class Site:
        name, asked = "site", 0

        def fetch(self, source, url, params=None):
            Site.asked += 1
            body = json.dumps({"result": {"items": [{"n": "a"}]}}).encode()
            return FetchResult(source.key, url, 200, body, "site", 0.0)
    result = run_source(load_source(path), fetcher=Site(), notifier=notifier)
    assert result.published, result.issues
    assert "FAILED" in results(sdk.sent[1])[0]["content"]
    assert "PASSED: 1 row(s)" in results(sdk.sent[2])[0]["content"]
    assert load_source(path).parse.root == "result.items"
    assert result.repairs[0]["confidence"] == {"parse.root": 0.97}      # the final answer's
    assert Site.asked == 3                      # broken run, two tests, no fourth fetch

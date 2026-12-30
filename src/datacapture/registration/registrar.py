"""A filled form -> a registered source that runs without Claude.

    form -> builder agent -> reviewer agent -> save -> two runs WITHOUT Claude
                 ^                  |                          |
                 +---- refused -----+                 one fails: taken back

Plain code, no model: this file decides the order, and it alone writes. The
agents only answer. Two proof runs, because the first one learns what the page
looks like and only the second one compares with that. With llm_dependency: high
Claude reads the page on every run, so there it is one proof run, with Claude.
"""
from __future__ import annotations

import json
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import Any, Callable

from .. import settings
from ..agents import reader, reviewer
from ..agents.builder import Builder
from ..config.loader import ConfigError, load_all, load_source
from ..llm.agent import quiet
from ..llm.client import REGISTER, LlmError
from ..models import RunResult
from ..pipeline import run_source
from ..store import fixlog, output
from .form import Request

ROUNDS = 2                  # builder and reviewer, at most twice
PROOF_RUNS = 2


@dataclass
class Report:
    ok: bool
    message: str
    yaml_path: Path | None = None       # registered, or the draft that was not
    rows: int = 0
    output_path: str = ""
    notes: list[str] = field(default_factory=list)


class _Silent:
    def notify(self, result: RunResult) -> None:
        pass


def _taken(request: Request, replace: bool) -> str:
    path = settings.SOURCE_DIR / f"{request.key}.yaml"
    if path.exists() and not replace:
        return (f"'{request.key}' is registered already. Use another short name, or add "
                "--replace to build it again")
    mine = (request.file and Path(request.file).stem or request.key) + f".{request.format}"
    try:
        for key, source in load_all().items():
            if key != request.key and output.path_for(source).name.lower() == mine.lower():
                return f"the output file {mine} already belongs to '{key}'"
    except ConfigError as exc:
        return f"fix the existing configs first: {exc}"
    return ""


def register(request: Request, replace: bool = False, say: Callable[[str], None] = quiet,
             builder: Any = None, review: Any = reviewer.right_data) -> Report:
    problem = _taken(request, replace)
    if problem:
        return Report(False, problem)
    if not settings.llm_enabled():
        return Report(False, "Registering needs Claude: set LLM_ENABLED=true and "
                             "ANTHROPIC_API_KEY in .env")
    builder = builder or Builder(request, say=say)
    complaint = ""
    for attempt in range(ROUNDS):
        say("builder: looks at the site and writes the YAML"
            if not attempt else "builder: repairs what the reviewer refused")
        try:
            answer = builder.build(complaint)
        except LlmError as exc:
            return _failed(request, builder.passed, f"the builder stopped: {exc}")
        made = builder.passed
        if not answer["ready"] or made is None:
            return _failed(request, made, "the builder could not finish it. "
                           + answer["summary"], answer["open_points"])
        say(f"builder: ready, {len(made.rows)} row(s). {answer['summary']}")
        say("reviewer: checks the data against the form and the page")
        verdict = review(made.source, REGISTER + request.key, made.content, made.rows,
                         request.as_text(), made.remarks, say=say)
        say(f"reviewer: {'accepted' if verdict.right else 'REFUSED'}. {verdict.reason}")
        if verdict.right:
            return _save(request, made, answer, verdict.reason, say)
        complaint = verdict.reason
        if not verdict.asked:
            break
    return _failed(request, made, f"the reviewer did not accept the data. {complaint}",
                   answer["open_points"])


def _failed(request: Request, made: Any, why: str, notes: list[str] | None = None) -> Report:
    path = None
    if made is not None:                    # it ran, so it is worth looking at
        path = settings.DRAFT_DIR / f"{request.key}.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(made.text, encoding="utf-8")
    fixlog.record(request.key, "register_failed", {"why": why, "form": request.path})
    return Report(False, why, path, notes=list(notes or []))


def _save(request: Request, made: Any, answer: dict[str, Any], reviewed: str,
          say: Callable[[str], None]) -> Report:
    path = settings.SOURCE_DIR / f"{request.key}.yaml"
    memory = [settings.MEMORY_DIR / f"{request.key}{end}" for end in (".json", ".page.json")]
    before = {p: p.read_bytes() for p in (path, *memory) if p.exists()}

    def put_back() -> None:
        for p in (path, *memory):
            p.unlink(missing_ok=True)
            if p in before:
                p.write_bytes(before[p])

    now = datetime.now()
    if path in before:
        settings.CONFIG_HISTORY_DIR.mkdir(parents=True, exist_ok=True)
        (settings.CONFIG_HISTORY_DIR / f"{request.key}__{now:%Y%m%d_%H%M%S_%f}.yaml"
         ).write_bytes(before[path])
    head = (f"# Registered {now:%Y-%m-%d} from {Path(request.path).name or 'a form'}: written by "
            "the builder agent, checked by the\n# reviewer agent, then test-run. "
            "You can edit this file like any other.\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    for p in memory:                        # a new YAML learns the page afresh
        p.unlink(missing_ok=True)
    asked = ("\n# What was asked for in the form. Claude reads it when it has to decide something\n"
             "# later; a normal run does not. Edit it when the wish changes.\n"
             f"data_requirement: {json.dumps(request.wanted, ensure_ascii=False)}\n")
    path.write_bytes((head + made.text.strip() + "\n" + asked).encode("utf-8"))

    high = made.source.llm_dependency == "high"     # it cannot run without Claude
    runs, how = (1, "with Claude") if high else (PROOF_RUNS, "without Claude")
    read = partial(reader.read, key=REGISTER + request.key)
    try:
        with nullcontext() if high else settings.without_llm():
            for n in range(runs):
                say(f"engine: proof run {n + 1} of {runs}, {how}")
                result = run_source(load_source(path), notifier=_Silent(), read=read)
                if not result.published:
                    raise RuntimeError("; ".join(map(str, result.issues))
                                       or result.outcome.value)
    except Exception as exc:                # never leave a half-working source behind
        put_back()
        return _failed(request, made, f"the proof run {how} failed: {exc}",
                       answer["open_points"])
    fixlog.record(request.key, "registered", {
        "form": request.path, "rows": len(result.rows), "summary": answer["summary"],
        "confidence": answer["confidence"], "review": reviewed})
    return Report(True, answer["summary"], path, len(result.rows), result.output_path,
                  [*answer["open_points"], *map(str, result.issues)])

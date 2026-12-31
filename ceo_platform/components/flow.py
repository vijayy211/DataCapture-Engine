"""The animated picture of the engine's decision. Every stage can be clicked and shows its
rule, and after a run its numbers. Only the picture is made here: the numbers come from the
engine (services/figure_test.py), the rules from src/datacapture/mapping/places.py.

Text from a website is in it, so everything goes through `e`."""
from __future__ import annotations

import json
import re
from html import escape as e
from pathlib import Path
from typing import Any

import streamlit as st

from components import labs
from services.figures import LIMITS, WEIGHTS

PAGE = Path(__file__).resolve().parents[1] / "assets/flow.html"


def _bar(label: str, value: float, limit: float | None, right: str, ok: bool = True) -> str:
    line = f"<s style='left:{limit:.0f}%'></s>" if limit is not None else ""
    return (f"<div class='bar'><span>{e(label)}</span><div><i class='{'' if ok else 'bad'}' "
            f"data-w='{max(0, min(100, value)):.1f}'></i>{line}</div><b>{e(right)}</b></div>")


def _p(text: str) -> str:
    return f"<p>{e(text)}</p>"


def _formula(text: str) -> str:
    return f"<div class='formula'>{e(text)}</div>"


def _ours(r: dict[str, Any]) -> list[dict[str, Any]]:
    return [p for p in r["today"] if (p["chosen"] if p["dated"] else p["our_turn"])] or r["today"]


def _winner(r: dict[str, Any], order: bool) -> dict[str, Any] | None:
    """The place the engine looks at: the same number as before, or the best score. Of several
    figures in one sentence only the one with our number."""
    if order:
        there = [p for p in r["today"] if p["position"] == r["last"]["position"]]
        return next((p for p in there if p["chosen"]), there[0] if there else None)
    return max(_ours(r), key=lambda p: p["score"], default=None)


def _last_rules(r: dict, best: dict, order: bool, lead: int) -> list[tuple[bool, str]]:
    """What the engine asks besides the three checks: (passed, text)."""
    out, many = [], len(r["today"]) > 1
    if order:
        same = len(r["today"]) == r["last"]["count"]
        out.append((same, f"The name is on the page as often as before: {r['last']['count']} on day 1, "
                          f"{len(r['today'])} on day 2"))
    elif rival := max((p for p in _ours(r) if p["value"] != best["value"]),
                      key=lambda p: p["score"], default=None):
        ahead = best["score"] - rival["score"]
        out.append((ahead >= lead, f"{ahead:.0f} points ahead of the next different figure "
                                   f"({rival['value']} with {rival['score']:.0f}); {lead} are needed"))
    else:
        out.append((True, "No other figure competes with it"))
    if best["date_wrong"]:
        out.append((False, "The date: " + best["date_wrong"]))
    elif best["dated"]:
        out.append((True, f"Several figures have a date. Wanted: {best['wish']}. This one is of {best['period']}"))
    elif not order and best["among"] > 1 and best["among"] == r["last"]["among"]:
        out.append((True, f"The sentence has {best['among']} figures. Ours was number {r['last']['nth']} in it, "
                          f"so number {best['nth']} is taken"))
    out.append((best["same_kind"], f"Still the same kind of value ({r['last']['kind']})"))
    if many:
        out.append((not best["jump"], f"No big jump: {r['last']['value']} before, {best['value']} now"))
    return out


def stages(r: dict[str, Any] | None = None, order: bool = False, limit: int = 80,
           asked: bool = False, own: dict[str, list[str]] | None = None, topic: int = LIMITS["meaning"],
           read: int = LIMITS["words"]) -> list[dict[str, Any]]:
    """`r`: the result of a run; without it only the rules are explained.
    `own`, `topic`, `read`: match.turn_words, match.topic and match.words of the website."""
    need = {**LIMITS, "score": limit, "meaning": topic, "words": read, **(r["limits"] if r else {})}
    best = _winner(r, order) if r else None
    out: list[dict[str, Any]] = []

    def add(icon: str, title: str, sub: str, state: str, chip: str, html: str,
            lab: dict[str, Any] | None = None) -> None:
        out.append({"icon": icon, "title": title, "sub": sub, "state": state if r else "idle",
                    "chip": chip if r else "", "html": html, "lab": lab})

    def verdict(ok: bool) -> str:
        return "good" if ok else "bad"

    # 1. find
    text = _p("The engine reads the page like a person: heading by heading, sentence by sentence, row by row. "
              "It keeps every place where the name stands with a figure. No AI is used here.")
    if r:
        text += "<div class='list'>" + "".join(
            f"<div class='{'on' if p is best else ''}'><b>{e(p['value'])}</b>"
            f"<span>{e(p['sentence'] or p['name'] + ' (table row)')}</span><em>{p['score']:.0f}</em></div>"
            for p in sorted(r["today"], key=lambda p: -p["score"])[:6]) + "</div>"
        if best:
            text += _p("The highlighted place is checked in the next stages. On the right: its word match.")
    n = len(r["today"]) if r else 0
    add("find", "Find the places", "Name with a figure", verdict(best is not None),
        f"{n} place{'s' * (n != 1)}" if n else "Nothing found", text)

    # 2. meaning
    text = _p("A small AI model on this computer reads both texts and says how close they are in meaning, from 0 to "
              "100. It costs nothing and nothing leaves the computer. It is not Claude.")
    text += _formula(f"meaning ≥ {need['meaning']} → go on        below → the text is about something else")
    state, chip = "skip", "No place to check"
    if best and not best["text"]:
        chip = "Table row"
        text += _p("This is a table row. It has no sentence, so this check is not used.")
    elif best and best["meaning"] is None:
        state, chip = "skip", "Not installed"
        text += _p("The model is not installed, so the engine goes on without this check.")
    elif best:
        state, chip = verdict(best["topic_ok"]), f"{best['meaning']:.0f} of 100"
        text += _bar("Meaning", best["meaning"], need["meaning"], f"{best['meaning']:.0f}", best["topic_ok"])
    add("brain", "Same meaning?", "Small local AI", state, chip, text, labs.reading(r, best, need["words"]))

    # 3. turned words
    text = _p("One small word can turn a sentence round and hardly change a score. Both sentences become sets of "
              "words. The words that differ are looked up in a dictionary, where words of the same meaning share a "
              "number. If a word is gone and another meaning came in its place, or a new one was added, the figure is in doubt. So it is when two figures of a "
              "sentence change places: 'to 6% from 5%', 'from 5% to 6%'.")
    state, chip = "skip", "No place to check"
    if best and not best["text"]:
        chip = "Table row"
        text += _p("This is a table row. It has no sentence, so this check is not used here. See the examples.")
    elif best:
        found = best["turned"]
        state = verdict(best["swap_ok"])
        lost, came = labs.counted(found)
        chip = ("None" if best["swap_ok"] else f"{lost[0]} → {came[0]}" if found["swapped"]
                else f"+ {found['added'][0]}" if found["added"] else f"{r['last']['lead']} → {best['lead']}")
        if best["traded"]:
            text += _p(f"The figures changed places: ours stood behind '{r['last']['lead']}', this one stands "
                       f"behind '{best['lead']}'.")
    add("swap", "Turned words?", "is → was", state, chip, text, labs.words(r, best, own))

    # 4. word match
    text = _p("Now plain mathematics, no AI. The engine compares the place with what it remembers from day 1, part by "
              "part. Every part has a weight, and the result is a confidence from 0 to 100.")
    state, chip = "skip", "No place to check"
    if best:
        state, chip = verdict(best["score"] >= need["score"]), f"{best['score']:.0f} of 100"
    add("math", "Word match", "Our confidence formula", state, chip, text,
        labs.weights(r, best, order, need["score"]))

    # 5. the last rules
    rules = _last_rules(r, best, order, need["lead"]) if best else []
    taken = bool(r and r["second"]["published"])
    calls = r["second"]["claude"] if r else 0
    text = _p("A good score is not enough when another place is almost as good. The winner must be clear.")
    if best:
        checks = [s["state"] for s in out]
        if not taken and "bad" not in checks and all(ok for ok, _ in rules):
            rules.append((False, "The engine has another doubt, see the last stage"))
        text += "<ul class='rules'>" + "".join(
            f"<li class='{verdict(ok)}'>{e(t)}</li>" for ok, t in rules) + "</ul>"
    else:
        text += ("<ul class='rules'>" + "".join(f"<li>{e(t)}</li>" for t in (
            f"{need['lead']} points ahead of the next different figure, or, when the layout is fixed, the same "
            "place and the same number of places as before",
            "several figures with a date each, '6.27% in November, 6.09% in October': the latest one, when "
            "match.period says so",
            "still the same kind of value: a percentage stays a percentage",
            "no big jump when several places have a figure")) + "</ul>")
    fine = all(ok for ok, _ in rules)
    add("clear", "Clear winner?", "Last rules", verdict(fine) if best else "skip",
        ("Clear" if fine else "Not clear") if best else "No place to check", text)

    # 6. Claude
    sure = f"{need['claude']:.0%}" if "claude" in need else "the limit in the settings"
    text = _p("Only when a check stops, the AI agent (Claude) is asked. It can search the page and look at its HTML. It "
              "may only choose one of the places found, or say 'none of them'. It can never type a figure itself.")
    text += _formula(f"Claude must be at least {sure} sure        less → the data is held")
    if calls:
        state, chip = verdict(taken), "Confirmed" if taken else "Not confirmed"
        text += _p("Claude was asked in this run. Its answer is in the last stage.")
    elif taken:
        state, chip = "skip", "Not needed"
        text += _p("All checks passed, so Claude was not asked. This run cost nothing.")
    elif best is None:
        state, chip = "skip", "Not asked"
        text += _p("There is no place to choose from, so there is nothing to ask.")
    else:
        state, chip = "warn", "Not asked" if asked else "Switched off"
        text += _p("No answer came from Claude, see the last stage." if asked else
                   "A check stopped, so Claude would be asked now. It is switched off in this test.")
    add("agent", "AI agent", "Claude, only in doubt", state, chip, text)

    # 7. the decision
    text = _p("Taken: the figure goes to the output file, and the engine remembers the place for tomorrow. Held: "
              "nothing is published and a person is told why.")
    if r:
        if stopped := [s["title"] for s in out[:5] if s["state"] == "bad"]:
            text += "<ul class='rules'>" + "".join(f"<li class='bad'>{e(t)}</li>" for t in stopped) + "</ul>"
        text += "<details><summary>What the engine wrote</summary>" + "".join(
            f"<div class='said'>{e(re.sub(r' To decide yourself.*', '', m))}</div>"
                        for m in [*r["second"]["notes"], *r["second"]["issues"]]) + "</details>"
    add("flag", "Decision", "Taken or held", verdict(taken),
        (f"Taken: {', '.join(r['second']['values'])}" if taken else "Held") if r else "", text)
    return out


def show(run: int = 0, **given: Any) -> None:
    """`run` changes with every run, so that the animation plays again."""
    items = stages(**given)
    data = json.dumps({"run": run, "live": given.get("r") is not None, "stages": items}, ensure_ascii=False)
    st.iframe(PAGE.read_text(encoding="utf-8").replace("/*DATA*/null", data.replace("<", "\\u003c")),
              height="content", alt="How the engine decides, stage by stage")

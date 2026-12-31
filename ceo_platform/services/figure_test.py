"""The engine's side of the single figure test. Started by services/figures.py with the
engine's own Python (it has the meaning model): JSON in on stdin, JSON out.

    open    fetches the real page with the engine's fetcher, gives back its text
    run     day 1 is that text, day 2 the edited one. Both go through
            `pipeline.run_source`, as in the daily run

Files go to data/figure_test/, never to the real sources.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(sys.argv[1])
sys.path.insert(0, str(ROOT / "src"))

import page_text                                                    # noqa: E402
from datacapture import settings                                    # noqa: E402
from datacapture.config.loader import load_source, parse_source     # noqa: E402
from datacapture.fetchers.base import FetchError                    # noqa: E402
from datacapture.fetchers.registry import get_fetcher               # noqa: E402
from datacapture.mapping import places, semantic                    # noqa: E402
from datacapture.mapping.alike import MAX_TURNED                 # noqa: E402
from datacapture.models import FetchResult                          # noqa: E402
from datacapture.pipeline import run_source                         # noqa: E402
from datacapture.store import capture, fixlog                       # noqa: E402

BOX = ROOT / "data" / "figure_test"
KEY = page_text.KEY


class Page:
    name = "direct"

    def __init__(self, lines: list[str]) -> None:
        self.content = page_text.to_html(lines)

    def available(self):
        return True, "the text on the screen"

    def fetch(self, source, url="", params=None, **_):
        return FetchResult(source.key, url or source.fetch.url, 200, self.content, "direct", 0.0)


class Silent:
    def notify(self, result):
        pass


def open_page(form: dict) -> dict:
    text = page_text.yaml({"name": "x", "url": form["url"], "kind": "percent", "others": [],
                           "order": False, "confidence": 80})
    text = text.replace("fetch:\n", "fetch:\n  retries: 2\n  timeout: 40\n", 1)
    source = parse_source(text, Path(f"{KEY}.yaml"))
    try:
        got = get_fetcher("selenium" if form["browser"] else "direct").fetch(source, form["url"], {})
    except FetchError as exc:
        return {"error": str(exc)}
    if not got.ok:
        return {"error": f"The website answered HTTP {got.status_code}."}
    start = got.content.lstrip()[:200].lower()
    if start.startswith((b"%pdf", b"{", b"[", b"pk")) or not got.content.strip():
        return {"error": "This is not a web page with text."}
    lines = page_text.from_html(got.content)
    return {"url": got.url, "lines": lines, "seconds": got.elapsed_s} if lines else {
        "error": "The page has no text. Try 'Open with a browser'."}


def measure(source, last, spot, around, right: dict, at: int) -> dict:
    """The same checks as mapping/places.py, with their numbers. A table row has no
    sentence: there only the score is used."""
    order = source.match.order_matters(spot.name)
    topic = source.match.topic_for(spot.name), source.match.words_for(spot.name)
    wish = source.match.period_for(spot.name)
    out = {**asdict(spot), "wish": wish, "dated": right.get(at) is not None, "chosen": right.get(at) == at,
           "date_wrong": places.wrong_date(last, spot, wish, at in right and right[at] is None),
           "text": bool(last.sentence and spot.sentence), "meaning": None,
           "score": places.score(last, spot, around, order),
           "parts": places._parts(last, spot, around, order),
           "same_kind": places._same_kind(last, spot),
           "jump": last.kind in places.STEADY and places.near(last.value, spot.value) is False,
           "topic_ok": not places.off_topic(last, spot, *topic),
           "our_turn": places.same_turn(last, spot), "traded": places.traded(last, spot) and right.get(at) is None,
           "swap_ok": not places.swapped(last, spot, source.match, right.get(at) is not None)}
    if out["text"]:
        then, now = (places.topic_text(s, topic[1]) for s in (last, spot))
        if semantic.available():
            out["meaning"] = 100.0 if then == now else 100 * semantic.similarity(then, [now])[0]
        out["turned"] = asdict(places.compare_words(last, spot, source.match))
    return out


def run(path: Path, page: Page) -> dict:
    before = len(fixlog.read_all())
    result = run_source(load_source(path), fetcher=page, notifier=Silent())
    return {"published": result.published, "values": [str(r["Value"]) for r in result.rows]
            if result.published else [], "notes": result.notes,
            "issues": [str(i) for i in result.issues],
            "claude": sum(e["event"] == "llm_call" for e in fixlog.read_all()[before:])}


def both_days(form: dict) -> dict:
    os.environ["DC_AUTO_APPLY"] = "true"
    if not form["claude"]:
        os.environ["LLM_ENABLED"] = "false"
    shutil.rmtree(BOX, ignore_errors=True)
    for name in ("SOURCE_DIR", "OUTPUT_DIR", "RAW_DIR", "QUARANTINE_DIR", "LOG_DIR",
                 "CONFIG_HISTORY_DIR", "LAST_GOOD_DIR", "MEMORY_DIR", "DRAFT_DIR"):
        setattr(settings, name, BOX / name.lower())
    settings.FIXLOG_PATH = BOX / "fix_log.jsonl"
    capture.CAPTURE_DIR = BOX / "capture"
    settings.SOURCE_DIR.mkdir(parents=True)

    count = len(page_text.spots(form, form["day1"]))
    path = settings.SOURCE_DIR / f"{KEY}.yaml"
    path.write_text(page_text.yaml(form, f"{form['place']} of {count}"), encoding="utf-8")
    first = run(path, Page(form["day1"]))
    if not first["published"]:
        return {"error": "The engine did not accept day 1: " + "; ".join(first["issues"])}
    source = load_source(path)
    last = next(iter(places.load(KEY).values()))
    found = page_text.spots(form, form["day2"])
    right = places.by_date([s for s, _ in found], source.match.period_for(form["name"]))
    if source.match.order_matters(form["name"]) and form["place"] <= len(found) and (
            j := right.get(form["place"] - 1)) is not None:         # as in places.resolve
        found[j] = places.replace(found[j][0], position=form["place"]), found[j][1]
    today = [measure(source, last, s, around, right, i) for i, (s, around) in enumerate(found)]
    return {"first": first, "last": asdict(last), "today": today,
            "second": run(path, Page(form["day2"])),
            "limits": {"meaning": source.match.topic_for(form["name"]),
                       "words": source.match.words_for(form["name"]), "share": MAX_TURNED,
                       "score": source.match.confidence_for(form["name"]),
                       "lead": places.MIN_LEAD, "claude": settings.llm_pick_min_confidence()}}


if __name__ == "__main__":
    settings.load_env()
    settings.bootstrap_tls()
    given = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    answer = {"open": open_page, "run": both_days}[sys.argv[2]](given)
    sys.stdout.buffer.write(("\n@@" + json.dumps(answer, ensure_ascii=False, default=str)).encode())

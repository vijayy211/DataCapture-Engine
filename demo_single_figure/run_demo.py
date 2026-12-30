"""Shows, page by page, how a single figure is found and what happens when a site changes.

    run.bat demo-sites                 all three sites, every change
    run.bat demo-sites 1               only site 1
    run.bat demo-sites 1 3             only change 3 of site 1
    run.bat demo-sites 1 disable       site 1 changed its YAML 10 times before: switched off
    ... no-llm              without Claude, free: every doubt is stopped
    ... wait                waits for Enter before each change, for an audience

Every change starts anew: first page 1 (yesterday), then the changed page (today).
Nothing of the real engine is touched. Files of the last run: result/.
"""
from __future__ import annotations

import difflib
import json
import os
import shutil
import sys
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from datacapture import settings                                    # noqa: E402
from datacapture.config.loader import load_source                   # noqa: E402
from datacapture.mapping import places                             # noqa: E402
from datacapture.pipeline import run_source                         # noqa: E402
from datacapture.store import capture, fixlog                       # noqa: E402

RESULT = HERE / "result"
WORDS = {a.lower() for a in sys.argv[1:]}
NO_LLM, WAIT = "no-llm" in WORDS, "wait" in WORDS
# Claude Opus 5.6 list price, US dollar per million tokens, December 2026.
PRICE = {"input_tokens": 4.0, "cached_tokens": 0.2, "cache_write_tokens": 5.0,
         "output_tokens": 20.0}
STOP = None                     # expected: nothing is published

# page: (what changed, which rule decides, expected values, is Claude needed)
R1 = {"Repo Rate": "6.00%", "Bank Rate": "6.25%", "Cash Reserve Ratio": "3.00%"}
R2 = {"Repo Rate": "6.00%", "Dollar Rate": "92.83"}
SITES = {
    "1": ("site1_fixed_sheet", "FIXED SHEET   low, order: true, confidence: 80", {
        "1_normal": ("Nothing. This is the normal page",
                     "place 1 of 2 and the text around it fit", R1, False),
        "2_new_values": ("New values, a new date, and two more sentences that only talk "
                         "about the repo rate",
                         "count_by: value. Talk without a value is not counted, still 2",
                         {**R1, "Repo Rate": "5.75%", "Bank Rate": "6.00%"}, False),
        "3_one_more_place": ("A new section: 'In Japan the repo rate is 1.00%'",
                             "order: true, so the count must be the same. 3 instead of 2: Claude is asked", R1, True),
        "4_name_changed": ("'Cash Reserve Ratio' is now called 'CRR'",
                           "The name is gone. Claude finds the new one, aliases in the YAML",
                           R1, True),
        "5_value_on_other_side": ("'6.25% is the bank rate' became 'the bank rate stands at "
                                  "6.25%'",
                                  "occurrence: before finds nothing. Claude repairs the YAML",
                                  R1, True),
        "6_not_found": ("The current repo rate is gone, only last year's 6.50% is left",
                        "Claude says: 6.50% is not ours. Nothing is published", STOP, True)}),
    "2": ("site2_news", "NEWS   low, order: false, confidence: 80", {
        "1_normal": ("Nothing. This is the normal page",
                     "the text around it fits", R2, False),
        "2_words_changed": ("Stories changed places, an old one is new (6.75%), some words and "
                            "both values changed",
                            "SCORE lower, still 80 or more: no Claude",
                            {"Repo Rate": "5.75%", "Dollar Rate": "93.10"}, False),
        "3_story_rewritten": ("The same news in completely new words",
                              "SCORE under 80, so Claude is asked", R2, True),
        "4_forecast_looks_alike": ("A second story, almost the same words, with a forecast of "
                                   "5.75%",
                                   "Two places read almost alike, so Claude is asked", R2, True),
        "5_only_japan_today": ("Yesterday (5_yesterday.html) only our repo rate was there. "
                                "Today ours is gone and only Japan's 1.00% is there",
                                "Found once, as yesterday, but SCORE under 80. Claude says: "
                                "not ours. Nothing is published", STOP, True)}),
    "3": ("site3_new_text_daily", "NEW TEXT EVERY DAY   llm_dependency: high", {
        "1_normal": ("The value stands in the sentence AFTER the name",
                     "Claude reads 5 lines above and below the name",
                     {"Repo Rate": "6.00%", "Inflation": "4.10%"}, True),
        "2_all_new_words": ("All words are new, and it says 'key lending rate'",
                            "found by the other name in aliases, then Claude reads",
                            {"Repo Rate": "5.75%", "Inflation": "3.90%"}, True),
        "3_only_a_forecast": ("The repo rate is only a forecast: 'could fall to 5.50%'",
                              "Claude says: no current figure. Nothing is published", STOP, True)}),
}
HIGH = {"3"}
# These do not follow page 1: (yesterday's page, where ours was on it)
OTHER_YESTERDAY = {"5_only_japan_today": ("5_yesterday", "1 of 1")}

# The reasons of every question to Claude, to print the scores in them.
asked: list[str] = []
_settle = places._settle


def _listen(source, doubts, ask, keep, out):
    asked.extend(f"'{d.name}' {d.why}" for d, _ in doubts)
    return _settle(source, doubts, ask, keep, out)


places._settle = _listen


class Web(BaseHTTPRequestHandler):
    page = b""

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(Web.page)

    def log_message(self, *args):
        pass


class Quiet:
    def notify(self, result):
        pass


def fresh(folder: str, port: int, name: str) -> Path:
    """Empty folders and the original YAML, so that no change depends on another."""
    root = RESULT / folder / name
    shutil.rmtree(root, ignore_errors=True)         # the last run of this change
    for key in ("SOURCE_DIR", "OUTPUT_DIR", "RAW_DIR", "QUARANTINE_DIR", "LOG_DIR",
                "CONFIG_HISTORY_DIR", "LAST_GOOD_DIR", "MEMORY_DIR", "DRAFT_DIR"):
        setattr(settings, key, root / key.lower())
    settings.FIXLOG_PATH = root / "fix_log.jsonl"
    capture.CAPTURE_DIR = root / "capture"
    settings.SOURCE_DIR.mkdir(parents=True)
    text = (HERE / folder / "source.yaml").read_text(encoding="utf-8")
    path = settings.SOURCE_DIR / f"{load_key(text)}.yaml"
    path.write_text(text.replace("{port}", str(port)), encoding="utf-8")
    return path


def load_key(text: str) -> str:
    return next(line.split(":", 1)[1].strip() for line in text.splitlines()
                if line.startswith("key:"))


def visit(path: Path, folder: str, page: str):
    Web.page = (HERE / folder / f"{page}.html").read_bytes()
    return run_source(load_source(path), notifier=Quiet())


def values(result) -> dict | None:
    if not result.published:
        return STOP
    return {row["Name"]: str(row["Value"]) for row in result.rows}


def shown(found: dict | None) -> str:
    return "NOT PUBLISHED" if found is None else ", ".join(f"{n} {v}" for n, v in found.items())


def show(site: str, folder: str, page: str, port: int) -> bool:
    what, rule, expected, claude = SITES[site][2][page]
    if WAIT:
        input("\n[Enter] next ")
    print(f"\n{'-' * 78}\n {page}     {folder}\\{page}.html\n{'-' * 78}")
    print(f" CHANGED   {what}\n RULE      {rule}")
    path = fresh(folder, port, page)
    before = path.read_text(encoding="utf-8")
    if site not in HIGH and page != "1_normal":
        first, seen = OTHER_YESTERDAY.get(page, ("1_normal", ""))
        if seen:
            before = before.replace('"Repo Rate": "1 of 2"', f'"Repo Rate": "{seen}"')
            path.write_text(before, encoding="utf-8")
        print(f" YESTERDAY {shown(values(visit(path, folder, first)))}")
    asked.clear()
    result = visit(path, folder, page)
    calls = [e for e in fixlog.read_all() if e["event"] == "llm_call"]
    cost = sum((e.get(k) or 0) * p for e in calls for k, p in PRICE.items()) / 1_000_000
    found = values(result)
    print(f" TODAY     {shown(found)}")
    print(f" CLAUDE    " + (f"{len(calls)} call(s), about ${cost:.3f}" if calls else
                            "not called" + (" (switched off)" if NO_LLM and claude else "")))
    for note in dict.fromkeys([*result.notes, *asked]) if site not in HIGH else []:
        if "scores:" in note:
            print(f" SCORE     {note[:420]}")
    for issue in result.issues:
        print(f" ALERT     {str(issue)[:420]}")
    if site in HIGH:
        for note in result.notes:
            print(f" ANSWER    {note[:300]}")
    for line in difflib.unified_diff(before.splitlines(),
                                     path.read_text(encoding="utf-8").splitlines(),
                                     lineterm="", n=0):
        if line[:1] in "+-" and line[:3] not in ("+++", "---"):
            print(f" YAML    {line}")
    wanted = STOP if NO_LLM and claude else expected
    good = found == wanted and (NO_LLM or bool(calls) == claude)
    print(f" {'OK' if good else 'DIFFERENT'}        expected: {shown(wanted)}, "
          f"Claude {'needed' if claude and not NO_LLM else 'not called'}")
    totals.append((site, page, good, len(calls), cost))
    return good


def switched_off(port: int) -> bool:
    """More than 10 changes of the YAML in 30 days."""
    folder = SITES["1"][0]
    if WAIT:
        input("\n[Enter] next ")
    print(f"\n{'-' * 78}\n disable     10 changes of the YAML in the last weeks, today the 11th\n"
          f"{'-' * 78}")
    path = fresh(folder, port, "disable")
    visit(path, folder, "1_normal")
    with settings.FIXLOG_PATH.open("a", encoding="utf-8") as log:
        for day in range(10, 0, -1):
            at = (datetime.now(timezone.utc) - timedelta(days=day)).isoformat(timespec="seconds")
            log.write(json.dumps({"at": at, "source": path.stem, "event": "yaml_changed",
                                  "by": "demo"}) + "\n")
    result = visit(path, folder, "3_one_more_place")
    print(f" TODAY     {shown(values(result))}")
    for issue in result.issues:
        print(f" ALERT     {str(issue)[:420]}")
    off = not load_source(path).enabled
    print(f" YAML      enabled: {str(not off).lower()}"
          + ("   -> from tomorrow this site is skipped" if off else ""))
    calls = [e for e in fixlog.read_all() if e["event"] == "llm_call"]
    cost = sum((e.get(k) or 0) * p for e in calls for k, p in PRICE.items()) / 1_000_000
    good = off != NO_LLM
    print(f" {'OK' if good else 'DIFFERENT'}        expected: "
          + ("not switched off, without Claude the YAML does not change" if NO_LLM
             else "today's data published, then switched off"))
    totals.append(("1", "disable", good, len(calls), cost))
    return good


totals: list[tuple] = []


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    picked = [w for w in sys.argv[1:] if w.lower() not in ("no-llm", "wait")]
    site, change = (picked + ["", ""])[:2]
    if site and site not in SITES or len(picked) > 2:
        print(__doc__)
        return 2
    settings.load_env()
    if NO_LLM:
        os.environ["LLM_ENABLED"] = "false"
    elif not settings.llm_enabled():
        print("Claude is not switched on in .env. Free run:  run.bat demo-sites no-llm")
        return 2
    os.environ["DC_AUTO_APPLY"] = "true"            # this demo only
    os.environ["MAX_YAML_CHANGES"] = "10"
    os.environ["NO_PROXY"] = "127.0.0.1," + os.environ.get("NO_PROXY", "")
    settings.bootstrap_tls()
    server = HTTPServer(("127.0.0.1", 0), Web)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    for number, (folder, title, pages) in SITES.items():
        if site and number != site:
            continue
        chosen = [p for p in pages if not change or p.split("_")[0] == change]
        if not chosen and not (number == "1" and change == "disable"):
            print(f"Site {number} has the changes: {', '.join(pages)}")
            return 2
        print(f"\n{'=' * 78}\n SITE {number}   {title}\n{'=' * 78}")
        for page in chosen:
            show(number, folder, page, server.server_port)
        if number == "1" and change in ("", "disable"):
            switched_off(server.server_port)

    print(f"\n{'=' * 78}\n SUMMARY\n{'=' * 78}")
    for number, page, good, calls, cost in totals:
        print(f" site {number}  {page:<26}{'OK' if good else 'DIFFERENT':<12}"
              f"Claude: {f'{calls} call(s), ${cost:.3f}' if calls else 'no'}")
    print(f"\n {sum(t[2] for t in totals)} of {len(totals)} as expected. "
          f"Claude: {sum(t[3] for t in totals)} call(s), about ${sum(t[4] for t in totals):.2f}")
    return 0 if all(t[2] for t in totals) else 1


if __name__ == "__main__":
    sys.exit(main())

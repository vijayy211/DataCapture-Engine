"""The whole story in six steps, for an audience. Press Enter between steps.

    run.bat demo-ceo            real Claude, about 5 calls
    run.bat demo-ceo auto       the same without waiting for Enter
    run.bat demo-ceo no-llm     no key and no internet needed: changes are HELD

Step 1 reads the live RBI site (skipped when it cannot be reached). The others use
pages from samples/ served by this computer, so they look the same every time.
Nothing in configs/ or data/output/ is touched: files go to data/demo/ceo-<time>/.
"""
from __future__ import annotations

import difflib
import os
import shutil
import sys
import threading
import time
from datetime import datetime
from http.server import HTTPServer

import demo_site as pages

from datacapture import settings
from datacapture.config.loader import load_source
from datacapture.pipeline import run_source
from datacapture.store import fixlog

# Claude Opus 5.6 list price, US dollar per million tokens, December 2026.
PRICE = {"input_tokens": 4.0, "cached_tokens": 0.2, "cache_write_tokens": 5.0,
         "output_tokens": 20.0}
AUTO = "auto" in sys.argv[1:]
LINE = "=" * 78


def calls() -> list[dict]:
    return [e for e in fixlog.read_all() if e["event"] == "llm_call"]


def cost(entries: list[dict]) -> float:
    return sum(e.get(k, 0) * p for e in entries for k, p in PRICE.items()) / 1_000_000


def step(number: int, title: str, say: str) -> None:
    if not AUTO and number > 1:
        input("\n        [Enter] next step ")
    print(f"\n{LINE}\n STEP {number}   {title}\n{LINE}\n {say}\n")


def run(key: str, columns: list[str], limit: int = 4):
    """One normal run, printed so that a non-technical reader can follow."""
    path, before = settings.SOURCE_DIR / f"{key}.yaml", len(calls())
    old, start = path.read_text(encoding="utf-8"), time.time()
    result = run_source(load_source(path), notifier=pages.Quiet())
    used = calls()[before:]
    good = result.outcome.value in ("published", "held_for_approval")
    print(f" RESULT   {'PUBLISHED' if good else 'STOPPED, nothing published'}"
          f"   {len(result.rows) if good else 0} rows   {time.time() - start:.0f} s   "
          + (f"AI used: {len(used)} call(s), about ${cost(used):.2f}" if used
             else "AI used: no, cost $0"))
    if good:
        print()
        for row in [dict(zip(columns, columns)), *result.rows[:limit]]:
            first, *rest = (str(row.get(c) or "-") for c in columns)
            print(f"   {first:<34}" + "".join(f"{text:<14}" for text in rest).rstrip())
        if len(result.rows) > limit:
            print(f"   ... and {len(result.rows) - limit} more")
    for call in used:
        if call.get("agent"):
            print(f"\n AI agent '{call['agent']}' "
                  + ("did:" if call["steps"] else "answered from the options it was given"))
            for done in call["steps"][:8]:
                print(f"   - {done[:110]}")
    for issue in result.issues:
        if issue.code not in ("TABLE_CHECK",):
            print(f"\n NOTE     {str(issue)[:520]}")
    changes = [l for l in difflib.unified_diff(
        old.splitlines(), path.read_text(encoding="utf-8").splitlines(), lineterm="", n=0)
        if l[:1] in "+-" and l[:3] not in ("+++", "---")]
    if changes:
        print("\n THE YAML CHANGED ITSELF (- before, + after):")
        for change in changes:
            print(f"   {change}")
    return result


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    settings.load_env()
    settings.bootstrap_tls()
    if "no-llm" in sys.argv[1:]:
        os.environ["LLM_ENABLED"] = "false"
    os.environ["DC_AUTO_APPLY"] = "true"            # this process, demo folder only
    os.environ["NO_PROXY"] = "127.0.0.1," + os.environ.get("NO_PROXY", "")
    base = settings.DATA_DIR / "demo" / datetime.now().strftime("ceo-%Y-%m-%d_%H%M%S")
    rbi = settings.SOURCE_DIR / "rbi_current_rates.yaml"
    pages.folders(base)
    server = HTTPServer(("127.0.0.1", 0), pages.Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for key in ("sample_table", "sample_sentence"):
        text = (pages.SAMPLES / f"{key}.yaml").read_text(encoding="utf-8")
        (settings.SOURCE_DIR / f"{key}.yaml").write_text(
            text.replace("{port}", str(server.server_port)), encoding="utf-8")
    nav, rate = ["Scheme", "Code", "NAV", "NAV_Date"], ["Rate_Name", "Rate_Text"]
    results = []

    step(1, "A normal day, live RBI website",
         "We name the figures we want. The engine finds each one by its name.")
    if rbi.exists():
        shutil.copy(rbi, settings.SOURCE_DIR)
        live = run("rbi_current_rates", rate, 6)
        if live.outcome.value == "fetch_failed":
            print("\n (No connection to the live site now. The next steps do not need it.)")

    step(2, "A normal day, a table",
         "We name the HEADER. The engine takes everything below it, until the data ends.")
    pages.Site.page = pages.PAGE
    results.append(run("sample_table", nav).outcome.value == "published")

    step(3, "A normal day, figures inside sentences",
         "'The policy rate for Nov 2026 is 6.00% ... Last year the policy rate was 6.50%.'\n"
         " The YAML remembers: this name is there 2 times, ours is number 1.")
    pages.Site.page = pages.PROSE
    results.append(run("sample_sentence", rate).outcome.value == "published")

    step(4, "The website renames a column",
         "'NAV (Rs.)' is now called 'Price per Unit'. Until today: a developer has to fix it.")
    pages.Site.page = pages.swap(("NAV (Rs.)", "Price per Unit"))
    run("sample_table", nav)
    print("\n --- the next day, same page ---\n")
    run("sample_table", nav)

    step(5, "The dangerous case: no error, but other data",
         "Same columns, but the table is now a FORECAST. A simple scraper publishes it.")
    pages.Site.page = pages.swap(
        ("NAV (Rs.)", "Price per Unit"),
        ("Daily NAV and Expense Ratio", "Daily NAV Forecast for Next Year"),
        ("88.4100", "120.0000"), ("310.7700", "402.0000"))
    results.append(run("sample_table", nav).outcome.value == "held_for_ops")

    step(6, "The same name once more on the page",
         "New sentence: 'Some analysts expect a policy rate of 20% next year.'\n"
         " It was there 2 times, now 3. The engine does not guess, it asks.")
    pages.Site.page = pages.swap(
        ("<!--EXTRA-->", "<p>Some analysts expect a policy rate of 20% next year.</p>"),
        page=pages.PROSE)
    last = run("sample_sentence", rate)
    results.append(all(r["Rate_Text"] != "20%" for r in last.rows
                       if last.outcome.value == "published"))
    server.shutdown()

    used = calls()
    print(f"\n{LINE}\n SUMMARY\n{LINE}")
    print(" Normal days: no AI, no AI cost. AI is called only when a site has changed.")
    print(f" AI in this demo: {len(used)} call(s), about ${cost(used):.2f} in total.")
    print(f" Every file of this demo: {base}")
    if not all(results):
        print(" CHECK: at least one step did not end as described above.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())

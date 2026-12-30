"""The demo page that all website changes share: choose, break, repair, decide."""
from __future__ import annotations

import time
from typing import Any, Callable

import streamlit as st

from data.scenarios import Scenario
from datacapture.parsers import excel_parser
from services import explain
from services.play import DECIDED, FAILED, RAN, READY, Play, difference

from . import ui

STATUS_TONE = {"Solved automatically": "good", "Solved by a person": "good", "Rejected": "sim",
               "Waiting for approval": "warn", "Waiting for a person": "bad",
               "Choice did not pass": "bad", "Not run": "sim"}
ENDS = {"auto": "solved automatically", "person": "a person chooses", "stop": "engine stops"}


# -- session ---------------------------------------------------------------------
def play_of(scenario: Scenario) -> Play:
    plays = st.session_state.setdefault("plays", {})
    if scenario.key not in plays:
        plays[scenario.key] = Play(scenario, st.session_state.sid).start()
    return plays[scenario.key]


def automatic() -> bool:
    return st.session_state.get("policy", AUTO) == AUTO


AUTO, ASK = "Automatic from 95%", "Always ask a person"


# -- the page ----------------------------------------------------------------------
def demo(scenarios: tuple[Scenario, ...], slug: str,
         extra: Callable[[Play], None] | None = None,
         before: Callable[[Play], None] | None = None) -> Play:
    """`extra` draws what is special for this use case under the result, `before`
    replaces the standard before/after view."""
    names = {s.key: s for s in scenarios}
    chosen = st.segmented_control("Scenario", list(names), format_func=lambda k: names[k].title,
                                  default=scenarios[0].key, required=True, key=f"pick_{slug}")
    scenario = names[chosen]
    play = play_of(scenario)
    ui.banner("plain", "What happens on the website", scenario.change)
    controls(play, slug)
    show_steps(play)
    (before or before_after)(play)
    if play.stage >= RAN:
        result(play)
        if extra:
            extra(play)
        decide(play, slug)
        trail(play)
    return play


def controls(play: Play, slug: str) -> None:
    a, b, c, d = st.columns(4)
    if a.button("Run full demo", type="primary", width="stretch", key=f"run_{slug}",
                icon=":material/play_arrow:"):
        play.start()
        play.fail()
        _animate(play)
        st.rerun()
    if b.button("Simulate failure", width="stretch", key=f"fail_{slug}",
                disabled=play.stage != READY, icon=":material/link_off:"):
        play.fail()
        st.rerun()
    if c.button("Detect and repair", width="stretch", key=f"fix_{slug}",
                disabled=play.stage != FAILED, icon=":material/build:"):
        _animate(play)
        st.rerun()
    if d.button("Reset demo", width="stretch", key=f"reset_{slug}",
                icon=":material/restart_alt:"):
        play.start()
        st.rerun()


def _animate(play: Play) -> None:
    """The engine needs milliseconds. The steps are shown slowly to be followed."""
    with st.status("The engine is working", expanded=True) as box:
        st.write("Open the website and read the data")
        report = play.detect(automatic())
        time.sleep(0.35)
        for name, state, detail in explain.checks(report):
            if state != "skip":
                st.write(f"{name}: {detail}")
                time.sleep(0.2)
        if report.questions:
            st.write("Ask the assistant, then test its answer on the real data")
            time.sleep(0.35)
        box.update(label=f"Done in {report.seconds * 1000:.0f} ms of engine time",
                   state="complete")


def show_steps(play: Play) -> None:
    run, final = play.broken, play.final
    names = ["Normal day", "Website changes", "Change detected", "Repair searched",
             "Tested on real data", "Published"]
    if play.stage == READY:
        states = ["ok", "now", "", "", "", ""]
    elif play.stage == FAILED:
        states = ["ok", "warn", "now", "", "", ""]
    elif run.delivered:
        states = ["ok"] * 6 if run.outcome == "published" else ["ok"] * 5 + ["warn"]
        if not run.repairs:
            names[3] = "No repair needed"
    else:
        states = ["ok", "ok", "ok", "ok" if run.questions else "", "bad", ""]
        if not run.questions:
            names[3] = "No repair tried"
        names[4] = "Not safe enough" if run.questions else "No usable data"
        names[5] = "Person decides"
        states[5] = "now"
        if play.stage == DECIDED:
            solved = bool(final and final.delivered)
            names[5] = "Decided and published" if solved else "Not published"
            states[5] = "ok" if solved else "bad"
    if play.stage == DECIDED and run.outcome == "held_for_approval":
        states[5] = "ok" if final else "bad"
        names[5] = "Approved" if final else "Change rejected"
    ui.steps(zip(names, states))


# -- before and after ---------------------------------------------------------------
def before_after(play: Play) -> None:
    left, right = st.columns(2)
    with left:
        ui.caption("Before", "yesterday")
        website(play, play.scenario.before, [])
    with right:
        if play.stage == READY:
            ui.caption("After", "press 'Simulate failure'")
            ui.banner("plain", "Nothing has changed yet",
                      f"Last run: {len(play.normal.rows)} records published.")
        else:
            ui.caption("After", "today")
            website(play, play.scenario.after, _headers(play, play.scenario.before))


def _first(play: Play, site: Any) -> tuple[str, bytes | int]:
    """The address of the source, or the first page when the source is a page."""
    url = play.box.source(play.scenario.source).fetch.url if play.stage < RAN else play.normal.url
    return (url, site.pages[url]) if url in site.pages else next(iter(site.pages.items()))


def _cells(content: bytes) -> list[list[str]]:
    if content.startswith((excel_parser.XLSX_MAGIC, excel_parser.XLS_MAGIC)):
        rows = excel_parser.matrix(content, 0)
        return [["" if c is None else str(c) for c in r] for r in rows]
    return [line.split(",") for line in content.decode(errors="replace").splitlines()]


def _headers(play: Play, site: Any) -> list[str]:
    content = _first(play, site)[1]
    if isinstance(content, int) or content.lstrip().startswith((b"<", b"%PDF")):
        return []
    return _cells(content)[0]


def website(play: Play, site: Any, old: list[str]) -> None:
    url, content = _first(play, site)
    pages = [(u, c) for u, c in site.pages.items()
             if isinstance(c, bytes) and c.startswith(b"<!doctype")]
    if isinstance(content, int):
        ui.address(f"{url}   (HTTP {content})", bad=True)
        for u, c in pages[-1:]:
            ui.website(u, c, 330)
        if not pages:
            ui.banner("bad", "The website does not answer")
    elif pages:
        ui.website(*pages[0], 400)
    elif content.startswith(b"%PDF"):
        ui.address(url)
        ui.banner("bad", "PDF document", "First bytes of the file: %PDF-1.7")
    elif content.startswith(b"<"):
        ui.address(url)
        ui.banner("warn", "An HTML page inside a file named .xlsx")
        ui.caption("First characters of the file")
        st.code(content[:150].decode(), language="html", wrap_lines=True)
    else:
        rows = _cells(content)
        kind = ("XLSX" if content.startswith(excel_parser.XLSX_MAGIC) else
                "XLS" if content.startswith(excel_parser.XLS_MAGIC) else "CSV")
        ui.address(f"{url}   (content: {kind})")
        marks = {(-1, c): "new" for c, h in enumerate(rows[0]) if old and h not in old}
        ui.table(rows[0] if any(rows[0][1:]) else [rows[0][0]] + [""] * (len(rows[0]) - 1),
                 rows[1:], marks, limit=5, compact=True)


# -- result -------------------------------------------------------------------------
def result(play: Play) -> None:
    run = play.broken
    ui.section("Result")
    tone, text = explain.headline(run)
    sure = explain.confidence(run)
    facts = [] if sure is None else [f"Repair {sure:.0%} sure, 95% needed."]
    if run.delivered:
        facts.append("The assistant was asked and its answer was tested." if run.questions else
                     "The assistant was not needed.")
    else:
        facts = [explain.cause(run)[0], *facts]
    ui.banner(tone, text, " ".join(facts))
    left, right = st.columns(2)
    with left:
        ui.caption("Checks by the engine")
        label = {"ok": ("Passed", "good"), "bad": ("Stopped", "bad"), "skip": ("Not reached", "sim")}
        ui.table(["Check", "Result", "Detail"],
                 [(n, ui.tag(*label[s]), d) for n, s, d in explain.checks(run)])
    with right:
        shown = play.final if play.final and play.final.changes else run
        if shown.changes:
            ui.caption("Correction in the settings file", "one line per change, can be undone")
            ui.diff(shown.changes)
        elif run.outcome == "held_for_approval":
            ui.caption("Proposed correction", "not written yet")
            ui.table(["Setting", "New value"], _proposal(run))
        else:
            ui.caption("Settings file")
            ui.banner("plain", "Not changed", "The existing settings coped with this change."
                      if run.delivered else "The engine changes nothing when it is not sure.")
    if run.delivered:
        records(play, run)
    with st.expander("Messages of the engine"):
        lines = [f"{c}{f' [{f}]' if f else ''}: {m}" for c, f, m in run.issues] + run.notes
        st.code("\n".join(lines) or "No messages", language=None, wrap_lines=True)


def _proposal(run: Any) -> list[tuple[str, str]]:
    return [(k, str(v)) for r in run.repairs
            for k, v in {**r.get("locators", {}), **r.get("edits", {})}.items()]


def records(play: Play, run: Any) -> None:
    columns = [c for c in play.scenario.columns if run.rows and c in run.rows[0]]
    ui.caption("Published records", "always in our own columns")
    ui.table(columns, [[r[c] for c in columns] for r in run.rows], limit=4)


# -- a person decides ------------------------------------------------------------------
def decide(play: Play, slug: str) -> None:
    if not play.needs_person and play.stage != DECIDED:
        return
    ui.section("Decision by a person")
    if play.stage == DECIDED:
        _decided(play, slug)
        return
    what, todo = explain.cause(play.broken)
    ui.cards([("Root cause", what), ("Suggested next step", todo)], 2)
    options = play.options
    if not options:
        ui.banner("info", "No option is prepared for this case", "Reset the demo to start again.")
        return
    left, right = st.columns([2, 3])
    with left:
        n = st.radio("Options", range(len(options)), format_func=lambda i: options[i].label,
                     captions=[o.note for o in options], key=f"opt_{slug}_{play.scenario.key}")
        user = st.text_input("Your name", "Data operations", key=f"user_{slug}", max_chars=40)
        why = st.text_input("Comment", key=f"why_{slug}", max_chars=200)
    with right:
        _try(play, options[n])
    a, b, _ = st.columns([1, 1, 2])
    if a.button("Approve and run again", type="primary", key=f"yes_{slug}", width="stretch"):
        play.approve(options[n], user.strip() or "Unknown")
        st.rerun()
    if b.button("Reject", key=f"no_{slug}", width="stretch"):
        play.reject(user.strip() or "Unknown", why.strip())
        st.rerun()


def _try(play: Play, option: Any) -> None:
    test = play.try_out(option)
    ui.caption("Test of this option", "in a copy, nothing is written")
    diff = difference(play.normal.rows, test.rows, play.scenario.columns[0])
    rows = [("Engine", ui.tag("Would publish", "good") if test.delivered
             else ui.tag("Would stop it", "bad")),
            ("Records", f"{diff['now']} now, {diff['before']} last time"),
            ("Known records", f"{diff['known']} of {diff['before']}")]
    moved = {k: v for k, v in diff["moves"].items() if abs(v) >= 0.05}
    rows += [(f"{k} against last time", f"{v:+.1f}% on average") for k, v in moved.items()]
    if diff["known"] and not moved:
        rows.append(("Values against last time", "The same"))
    ui.table(["Test", "Outcome"], rows,
             {(len(rows) - len(moved) + i, 1): "new" for i in range(len(moved))})
    if moved and test.delivered and play.scenario.key == "header_two":
        ui.banner("warn", "Only a person can judge this",
                  "The engine would accept this column. The jump in the values shows that it is "
                  "another plan.")


def _decided(play: Play, slug: str) -> None:
    final = play.final
    if final is None:
        text = ("The data of today was already tested and published. The new setting was not kept."
                if play.broken.delivered else "Nothing was published and nothing was changed.")
        ui.banner("plain", "Rejected", text)
    elif final.delivered:
        ui.banner("good", f"{play.decision}: approved, tested and published",
                  "The setting is saved. Tomorrow's run needs no help."
                  if play.broken.outcome == "held_for_approval" or final.changes else
                  "The run passed with the existing settings.")
        records(play, final)
    else:
        ui.banner("bad", f"{play.decision}: the engine stopped this choice",
                  f"{explain.cause(final)[0]} The old setting was put back.")
    if not (final and final.delivered) and st.button("Decide again", key=f"again_{slug}"):
        play.reopen()
        st.rerun()


def trail(play: Play) -> None:
    with st.expander("Audit trail"):
        ui.table(["Time", "Who", "What"], play.trail)

"""Shows what the real engine is doing now, and what came out."""
from __future__ import annotations

import time

import streamlit as st

from components import ui
from services import control

OUTCOMES = {
    "published": ("good", "Published", "The checks passed and the output file was written."),
    "held_for_approval": ("warn", "Published with a repair. The new setting waits for you",
                          "The repaired data passed the checks. Approve the setting below, or the "
                          "same repair is needed again at the next run."),
    "held_for_ops": ("bad", "Held: nothing was published", "The data did not pass the checks. "
                     "The last good output file was not touched."),
    "fetch_failed": ("bad", "The website or API could not be read", "Nothing was published. "
                     "The last good output file was not touched."),
}
UNFINISHED = "The engine is running"


@st.fragment(run_every=1.0)
def _live() -> None:
    job = control.JOBS.last
    if job is None or job.done:
        st.rerun()                      # the whole page: buttons, tables, result
    ui.banner("info", f"{UNFINISHED}: {job.title}", f"{time.time() - job.started:.0f} seconds. "
              "You may leave this page, the run goes on.")
    st.code(job.text or "Starting", language=None, height=320)
    if st.button("Stop", icon=":material/stop_circle:"):
        control.JOBS.stop()


def show(titles: tuple[str, ...], key: str = "") -> control.Job | None:
    """The running job, or the last one if it belongs to this page and source."""
    job = control.JOBS.last
    if job is None:
        return None
    if not job.done:
        _live()
        return None
    if job.title.split()[0] not in titles or (key and job.key != key):
        return None
    return job


def result(job: control.Job) -> None:
    outcome = job.said("outcome")
    tone, title, text = OUTCOMES.get(outcome, ("bad", "The engine stopped with an error",
                                               "The text below says why."))
    if job.stopped:
        tone, title, text = "warn", "Stopped by you", "The run did not finish."
    elif not outcome and job.code == 0:
        tone, title, text = "plain", "Nothing was run", "The source is switched off."
    elif outcome in ("published", "held_for_approval") and "--dry-run" in job.command:
        title, text = "Test passed", "The checks passed. The output file was not written."
    ui.banner(tone, title, text)
    if outcome:
        ui.kpis([(job.said("rows"), "Records", "read in this run"),
                 (f"{job.seconds:.0f} s", "Duration", job.said("fetch")),
                 ("Yes" if job.said("repaired") else "No", "Repaired",
                  job.said("repaired").split(" -> ")[0])], 3)
    if job.yaml_changes:
        ui.caption("The engine changed the settings file", f"configs/sources/{job.key}.yaml")
        ui.diff(job.yaml_changes)
    if job.issues:
        ui.caption("Messages of the engine")
        ui.table(["Code", "Message"], job.issues)
        if outcome == "held_for_ops" and "NOT_THE_SAME_DATA" in dict(job.issues):
            st.caption("Did you change on purpose which records you want? Then switch off 'Records must "
                       "be the known ones' under 'Website and rules', run once, and switch it on again.")
    with st.expander("Everything the engine printed", expanded=not outcome and job.code != 0):
        st.code(job.text or "(nothing)", language=None)

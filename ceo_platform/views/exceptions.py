import streamlit as st

from components import impact, ui
from components.player import STATUS_TONE, decide, play_of, show_steps, trail
from data.scenarios import ALL
from services import explain
from services.play import RAN

ui.head("Operations", "Exception Management",
        "Everything that the engine did not want to decide alone. One list, with cause, options "
        "and a test of each option.")
impact.problem("When a job fails today, somebody has to find out what happened, in which source, "
               "and who fixed it last time.",
               "It collects the held cases with the cause in plain words. The person chooses, the "
               "engine tests the choice, runs again and writes the log.")

SAMPLES = ("header_two", "url_two", "url_foreign", "lookalike", "api_pages", "url_down")
a, b, _ = st.columns([1, 1, 2])
if a.button("Load sample exceptions", type="primary", width="stretch",
            icon=":material/download:"):
    with st.spinner("The engine runs six changed websites"):
        for key in SAMPLES:
            if play_of(ALL[key]).stage < RAN:
                play_of(ALL[key]).detect()
    st.rerun()
if b.button("Clear the list", width="stretch", icon=":material/restart_alt:"):
    plays = st.session_state.get("plays", {})
    for key in list(plays):
        if plays[key].scenario.live:
            plays.pop(key)              # read again when its page is opened
        else:
            plays[key].start()
    st.rerun()

cases = [p for p in st.session_state.get("plays", {}).values()
         if p.stage >= RAN and p.broken.outcome != "published"]
if not cases:
    ui.banner("plain", "No exceptions in this session",
              "Load the samples, or run a demonstration that ends with a person.")
else:
    waiting = [p for p in cases if p.status in ("Waiting for a person", "Waiting for approval",
                                                "Choice did not pass")]
    ui.kpis([(len(cases), "Cases in this session", "from real engine runs"),
             (len(waiting), "Open", "waiting for a decision"),
             (sum(p.status == "Solved by a person" for p in cases), "Solved", "tested and published"),
             (sum(p.status == "Rejected" for p in cases), "Rejected", "nothing changed")])
    ui.table(["Case", "Source", "Root cause", "Status"], [
        (p.scenario.title, p.box.source(p.scenario.source).name, explain.cause(p.broken)[0],
         ui.tag(p.status, STATUS_TONE[p.status])) for p in cases])
    by = {p.scenario.key: p for p in cases}
    if st.session_state.get("case") not in by:
        st.session_state.case = (waiting or cases)[0].scenario.key
    key = st.selectbox("Open a case", list(by), key="case",
                       format_func=lambda k: f"{by[k].scenario.title} ({by[k].status.lower()})")
    play = by[key]
    ui.banner("plain", "What happened", play.scenario.change)
    show_steps(play)
    decide(play, "case")
    trail(play)
impact.value("One place for open cases, and a record of who decided what and when.",
             "A rejected case stays unpublished. The last good data and the old settings are kept.")

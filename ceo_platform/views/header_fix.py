from pathlib import Path

import streamlit as st

from components import impact, ui
from components.player import demo, headers, kind_of_website, play_of
from data.live import LIVE_HEADER
from data import demo_data as d
from data.scenarios import HEADER, Option, Scenario, nav_site
from datacapture.config.loader import parse_source
from services.assistant import rank

ui.head("Demonstration", "Header Auto-Fix",
        "Column names on websites and field names in APIs change all the time. The engine maps them by meaning and by their values, "
        "and always delivers our own column names.")
impact.problem(
    "'NAV Value' becomes 'Net Asset Value', and the job finds nothing. Or a new column looks "
    "right and is not.",
    "Known wordings are accepted at once. New wordings are compared by meaning, then the values "
    "must have the right type and match the records we know.")


def scores(play) -> None:
    spec = parse_source(play.scenario.yaml, Path(f"{play.scenario.source}.yaml"))
    url = spec.fetch.url
    old, new = (headers(site.pages[url]) for site in (play.scenario.before, play.scenario.after))
    gone = [f for f in spec.fields if f.source not in new]
    if not gone:
        return
    ui.section("How alike the names are", "our columns that lost their name, against the new names")
    free = [h for h in new if h not in old]
    table, mark = [], {}
    for r, field in enumerate(gone):
        points = {h: s for s, h in rank(field, free)}
        best = max(points.values(), default=0)
        table.append([field.source, *(f"{points[h]:.0%}" for h in free)])
        mark |= {(r, c + 1): "hit" for c, h in enumerate(free) if points[h] == best and best >= .3}
    ui.table(["Old name", *free], table, mark)
    st.caption("By the words of the name and a list of finance terms. The best match still has to "
               "pass the test on the values.")


real = kind_of_website("header")
mode = "Real" if real else st.segmented_control("Mode", ["Prepared scenarios", "Try your own column names"],
                            default="Prepared scenarios", required=True, key="header_mode")
if real:
    demo(LIVE_HEADER, "header_live")
elif mode == "Prepared scenarios":
    demo(HEADER, "header", scores)
else:
    st.write("Rename the columns of the web page in any way. Then let the engine read it.")
    cells = st.columns(5)
    typed = [c.text_input(f"Was: {h}", value=v, key=f"own_{i}", max_chars=60).strip()
             for i, (c, h, v) in enumerate(zip(cells, d.NAV_HEADER, [
                 "AMFI Code", "Name of the Scheme", "As on", "NAV per Unit", "Average AUM"]))]
    if not all(typed) or len({t.lower() for t in typed}) < 5:
        ui.banner("warn", "Five different names are needed", "Fill in every field.")
    else:
        key = "header_own"
        play = st.session_state.get("plays", {}).get(key)
        if play is None or headers(play.scenario.after.pages[d.NAV_PAGE_URL]) != typed:
            st.session_state.get("plays", {}).pop(key, None)
            targets = ["Scheme_Code", "Scheme_Name", "NAV_Date", "NAV", "AUM_Cr"]
            own = Scenario(
                key, "Header Auto-Fix", "Your own column names",
                "The columns now have the names that you typed.", "nav_page", d.NAV_PAGE_YAML,
                HEADER[0].before, nav_site(typed), "person",
                (Option("Map the columns by position",
                        "You confirm that the columns still stand in the old order.",
                        {f"fields[{t}].source": h for t, h in zip(targets, typed)}),),
                HEADER[0].columns)
            play_of(own)
        else:
            own = play.scenario
        demo((own,), "own", scores)
impact.value("No code change and no release for a new column name. The database always gets the "
             "same columns.",
             "When two columns fit, a person sees both with their values next to the last "
             "published ones, and chooses.")

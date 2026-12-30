import altair as alt
import pandas as pd
import streamlit as st

from components import ui
from components.player import STATUS_TONE
from data.demo_data import simulated_month

ui.head("Operations", "Operations Monitor",
        "What management would see every morning: did the data arrive, what was repaired, and what "
        "waits for a person.")

ui.section("This session", "real runs of the engine on made-up websites")
ran = [p for p in st.session_state.get("plays", {}).values() if p.broken]
new = st.session_state.get("registered", [])
if not ran and not new:
    ui.banner("plain", "No runs yet", "Run a demonstration, and it appears here.")
else:
    count = lambda *names: sum(p.status in names for p in ran)
    ui.kpis([(len(ran), "Website changes", "run in this session"),
             (count("Solved automatically"), "Solved automatically", ""),
             (count("Waiting for a person", "Waiting for approval", "Choice did not pass"),
              "Waiting for a person", ""),
             (len(new), "New sources registered", "")])
    if ran:
        ui.table(["Use case", "Scenario", "Records", "Status"], [
            (p.scenario.use_case, p.scenario.title,
             str(len(p.result.rows)) if p.result.delivered else "none published",
             ui.tag(p.status, STATUS_TONE[p.status])) for p in ran])

ui.section("One month with 40 sources", "simulated, to show the layout. Not a forecast")
data = pd.DataFrame(simulated_month())
runs = int(data[["Published", "Recovered", "Held for a person"]].to_numpy().sum())
held = int(data["Held for a person"].sum())
ui.kpis([(40, "Active sources", "simulated"),
         (f"{(runs - held) / runs:.1%}", "Published without a person", "simulated"),
         (int(data.Recovered.sum()), "Repaired automatically", "simulated"),
         (held, "Held for a person", "simulated")])

INK, GRID = "#44566A", "#E8EDF1"
COLOR = alt.Scale(domain=["Recovered", "Held for a person"], range=["#00876A", "#B87A00"])
day = alt.X("day:T", title=None, axis=alt.Axis(format="%d %b", tickCount=8, grid=False,
                                               labelColor=INK, domainColor="#C6D1DA"))
axis = alt.Axis(gridColor=GRID, domain=False, ticks=False, labelColor=INK, tickCount=4,
                tickMinStep=1, titleColor=INK, titleFontWeight="normal")
left, right = st.columns(2)
with left:
    ui.caption("Website changes per day", "simulated")
    long = data.melt("day", ["Recovered", "Held for a person"], "Result", "Sources")
    st.altair_chart(alt.Chart(long).mark_bar(size=9, stroke="#fff", strokeWidth=1.5).encode(
        day, alt.Y("Sources:Q", axis=axis, title="Sources"),
        alt.Color("Result:N", scale=COLOR, legend=alt.Legend(orient="top", title=None,
                                                             labelColor=INK)),
        tooltip=[alt.Tooltip("day:T", format="%d %b %Y", title="Day"), "Result", "Sources"])
        .properties(height=260, background="#fff", padding={"left": 14, "right": 14, "top": 14, "bottom": 14}), width="stretch", theme=None)
with right:
    ui.caption("Data quality warnings per day", "simulated")
    base = alt.Chart(data).encode(day, alt.Y("alerts:Q", axis=axis, title="Warnings"),
                                  tooltip=[alt.Tooltip("day:T", format="%d %b %Y", title="Day"),
                                           alt.Tooltip("alerts:Q", title="Warnings")])
    st.altair_chart((base.mark_bar(size=9, color="#2A5C8F"))
                    .properties(height=260, background="#fff", padding={"left": 14, "right": 14, "top": 14, "bottom": 14}), width="stretch",
                    theme=None)
with st.expander("The simulated numbers as a table"):
    st.dataframe(data.rename(columns={"day": "Day", "alerts": "Warnings"}), hide_index=True,
                 width="stretch")

import streamlit as st

from components import ui

ui.head("Way forward", "Business Value and Roadmap",
        "What the engine is worth depends on our own numbers. Enter them here.")

ui.section("Estimate the effort", "your assumptions, not measured values")
a, b, c, d = st.columns(4)
sources = a.number_input("Number of sources", 1, 5000, 40)
changes = b.number_input("Changes per source and year", 0.0, 100.0, 4.0, 0.5)
hours = c.number_input("Hours to repair one by hand", 0.0, 200.0, 4.0, 0.5)
share = d.slider("Solved without a person", 0, 100, 60, 5, format="%d%%")
review = st.slider("Minutes to decide one open case", 5, 120, 20, 5)
total = sources * changes
today = total * hours
then = total * (1 - share / 100) * review / 60
ui.kpis([(f"{total:,.0f}", "Changes per year", "sources x changes"),
         (f"{today:,.0f} h", "Repair work today", "changes x hours"),
         (f"{then:,.0f} h", "With the engine", "open cases x minutes"),
         (f"{today - then:,.0f} h", "Difference per year", "before running and support")])
st.caption("All inputs are examples until the pilot has measured them. The estimate assumes "
           "that a person can solve every open case by a choice. Not included: setting up the "
           "sources, the server, and the AI. Measured so far for the AI: nothing on a normal "
           "day, about $0.01 to $0.10 for a repair, about $0.20 for a new source (one case).")

ui.section("Value beyond hours")
ui.cards([
    ("Fewer wrong values", "Look-alike tables, forecasts and old figures are stopped before they "
     "are saved."),
    ("Data on time", "Many changes are repaired in the same run."),
    ("Faster new sources", "A settings file, two test runs and an approval, in place of a program."),
    ("Less dependence on single people", "The knowledge about a source is in its settings file."),
    ("Audit", "Each change has a reason, a date and a name."),
    ("One way of working", "The same checks for every source."),
])

ui.section("Roadmap")
ui.cards([
    ("1. Proof of concept", ["4 live sources, one per type", "Repair, checks and log",
                             "This demonstration"], "Done, for approval", "good"),
    ("2. Pilot", ["10 to 15 sources chosen by the business", "SQL Server, scheduler, alerts",
                  "Runs next to the present process"], "Needs approval", "warn"),
    ("3. Controlled rollout", ["Source by source, old job kept as backup",
                               "Approval screen with roles", "Monthly review of repairs"],
     "After the pilot", "sim"),
    ("4. Expansion", ["More categories and publishers", "PDF, if the pilot shows the need",
                      "Azure and Databricks for volume"], "Later", "sim"),
], 4)

ui.section("Checkpoints")
ui.table(["Before", "Decision", "Based on"], [
    ("Pilot", "Sources, owner, server, AI budget", "This demonstration"),
    ("Rollout", "Which sources may be repaired without a person", "Measured in the pilot: share "
     "solved alone, wrong repairs, hours saved"),
    ("Expansion", "New categories, PDF, cloud", "Rollout results and cost"),
])
ui.section("Risks")
ui.table(["Risk", "Control"], [
    ("A wrong column is accepted", "Test on real data, 95% rule, comparison with the last run. "
     "For critical sources: always ask a person"),
    ("A website does not allow automatic reading", "Legal check per source before it is "
     "registered. No bypassing of logins or captchas"),
    ("The AI is wrong or not available", "Its answer is only a proposal. Without the AI, sources "
     "that did not change keep running"),
    ("Too many open cases", "Weekly review. Sources that change too often are switched off and "
     "looked at"),
])

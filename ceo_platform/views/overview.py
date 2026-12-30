import streamlit as st

from components import ui

st.html("<div class='hero'><h1>Market data that keeps arriving when websites change</h1>"
        "<p>The Data Capture Engine reads data from financial websites and their APIs. When one changes, it "
        "finds the cause, tests a repair on the real data, and stops for a person when it is not "
        "sure.</p></div>")

ui.section("What exists today", "real, from the proof of concept")
ui.kpis([
    (3, "Live sources working", "one API, two websites"),
    (7, "More sources built earlier", "parked to keep the proof of concept small"),
    ("95%", "Certainty needed to repair alone", "below that, a person decides"),
    (478, "Automatic tests of the engine", "all passing"),
])

ui.section("Why this matters")
left, right = st.columns(2)
with left:
    ui.cards([("Without the engine", [
        "An address or a column name changes, and the job fails",
        "Or worse: the job runs and saves the wrong column",
        "A developer looks for the change, edits code, tests, releases",
        "The data is late, and the reason is written down nowhere"], "Today", "bad")], 1)
with right:
    ui.cards([("With the engine", [
        "Every run is compared with the last good one",
        "A repair is proposed, then tested on the real data",
        "From 95% certainty it is applied, otherwise a person chooses",
        "Every change is one line in a settings file, logged and reversible"],
        "Demonstrated", "good")], 1)

ui.section("How one run works")
ui.steps([(n, "ok") for n in ("Read the website", "Find our columns", "Compare with last time",
                              "Repair if needed", "Test on real data", "Publish or ask")])

ui.section("Start here")
a, b, c = st.columns(3)
for column, title, text, file, label in (
        (a, "An address has changed", "The engine finds the new address and proves that it is the right "
            "data.", "url_fix", "Open URL Auto-Fix"),
        (b, "The engine is not sure", "Two columns fit. See what the person gets to see, and "
            "decide.", "exceptions", "Open Exception Management"),
        (c, "A new website", "Register a source in six steps, with your own sample if you like.",
            "register", "Open Registration")):
    with column:
        ui.cards([(title, text)], 1)
        st.page_link(f"views/{file}.py", label=label, icon=":material/arrow_forward:")

ui.section("What is real in this demonstration")
ui.table(["Part", "Status", "Meaning"], [
    ("Capture engine", ui.tag("Real", "good"), "Reading, checking, repairing, logging: the same "
     "code as the daily run"),
    ("Websites and APIs", ui.tag("Real or made up", "warn"), "SBI and AMFI are read live. The "
     "made-up ones work offline and can show every kind of change"),
    ("AI assistant", ui.tag("Stand-in", "warn"), "Fixed rules answer here. In production the "
     "engine asks Claude. The tests on the answer are the same"),
    ("Monthly figures on the monitor", ui.tag("Simulated", "sim"), "Marked on the page"),
])

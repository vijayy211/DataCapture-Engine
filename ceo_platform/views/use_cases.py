import streamlit as st

from components import ui
from data.live import LIVE
from data.scenarios import ALL
from components.player import ENDS, STATUS_TONE

ui.head("Overview", "Use Case Demonstrations",
        "Each demonstration breaks a website on purpose and lets the engine work on it. Some end "
        "well without help, some must end with a person.")

CASES = [
    ("URL Auto-Fix", "url_fix", "A page or API moves and the old address is dead.",
     "Finds the new address, checks the data behind it, and corrects the setting."),
    ("Header Auto-Fix", "header_fix", "Columns or API fields are renamed or split.",
     "Matches the new names by meaning and by their values."),
    ("New Website Registration", "register", "A new source needs a developer.",
     "Six guided steps from address to approved source."),
    ("Website Change Detection", "change", "A redesign breaks the job, or silently changes the "
     "data.", "Notices the change and repairs it, or refuses the look-alike."),
    ("API Change", "api_change", "The API answers, but in another way.",
     "Finds the records again, or stops an incomplete answer."),
    ("Right Figure Check", "figure", "One name, several figures on the page.",
     "Reads the text around each figure and scores it."),
    ("Data Quality Monitoring", "quality", "The data arrives, but it is wrong.",
     "Stops the data or warns, by rule."),
    ("Exception Management", "exceptions", "Some cases need judgement.",
     "Shows cause, options and a test of each option."),
]
for start in range(0, len(CASES), 4):
    for column, (title, file, problem, answer) in zip(st.columns(4), CASES[start:start + 4]):
        with column:
            with st.container(border=True, height="stretch"):
                st.markdown(f"**{title}**")
                st.markdown(f"{problem}")
                st.caption(answer)
                st.page_link(f"views/{file}.py", label="Open", icon=":material/arrow_forward:")

ui.section("All scenarios", "state of this session")
plays = st.session_state.get("plays", {})
rows = []
for key, s in {**LIVE, **ALL}.items():
    status = plays[key].status if key in plays else "Not run"
    rows.append((s.use_case, s.title, "Real, live" if s.live else "Made up", ENDS[s.ends].capitalize(),
                 ui.tag(status, STATUS_TONE[status])))
ui.table(["Use case", "Scenario", "Website", "What it shows", "Now"], rows)

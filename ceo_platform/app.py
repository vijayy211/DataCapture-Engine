"""Start: streamlit run app.py"""
from __future__ import annotations

import shutil
import time
import uuid

import streamlit as st

from components import ui
from components.player import ASK, AUTO
from services.engine import HOME, RUNTIME

st.set_page_config("Data Capture Engine", str(HOME / "assets/logo.png"), layout="wide")
ui.styles()

if "sid" not in st.session_state:
    st.session_state.sid = uuid.uuid4().hex[:12]
    for old in RUNTIME.glob("*") if RUNTIME.exists() else ():     # demo files of earlier days
        try:
            if old.is_dir() and time.time() - old.stat().st_mtime > 86400:
                shutil.rmtree(old, ignore_errors=True)
        except OSError:                 # another session was faster
            pass


def page(file: str, title: str, icon: str, default: bool = False) -> st.Page:
    return st.Page(f"views/{file}.py", title=title, icon=f":material/{icon}:", default=default)


pages = st.navigation({
    "Overview": [page("overview", "Executive Overview", "dashboard", True),
                 page("landscape", "Automation Landscape", "public"),
                 page("use_cases", "Use Case Demonstrations", "play_circle")],
    "Demonstrations": [page("url_fix", "URL Auto-Fix", "link"),
                       page("header_fix", "Header Auto-Fix", "table_chart"),
                       page("register", "New Website Registration", "add_circle"),
                       page("change", "Website Change Detection", "difference"),
                       page("api_change", "API Change", "api"),
                       page("figure", "Right Figure Check", "percent")],
    "Operations": [page("quality", "Data Quality Monitoring", "fact_check"),
                   page("exceptions", "Exception Management", "assignment_late"),
                   page("operations", "Operations Monitor", "monitoring")],
    "Way forward": [page("architecture", "Proposed Architecture", "account_tree"),
                    page("value", "Business Value and Roadmap", "trending_up")],
}, expanded=True)
st.logo(str(HOME / "assets/logo.png"), size="large")

with st.sidebar:
    # A widget is forgotten on a page change unless its value is written back.
    st.session_state.policy = st.session_state.get("policy", AUTO)
    st.radio("Who applies a tested repair?", [AUTO, ASK], key="policy")
    if st.button("Reset all demos", icon=":material/restart_alt:", width="stretch"):
        shutil.rmtree(RUNTIME / st.session_state.sid, ignore_errors=True)
        for name in [k for k in st.session_state if k != "sid"]:
            del st.session_state[name]
        st.rerun()
    st.caption("SBI and AMFI are real and read live. Sahyadri and the Rates Bulletin are made up. The "
               "capture engine is the real one.")

pages.run()

"""Start: streamlit run app.py"""
from pathlib import Path

import streamlit as st

from components import ui

LOGO = str(Path(__file__).parent / "assets/logo.png")
st.set_page_config("Data Capture Engine", LOGO, layout="wide")
ui.styles()
pages = st.navigation([
    st.Page("views/control.py", title="Control Panel", icon=":material/tune:", default=True),
    st.Page("views/new_website.py", title="New Website", icon=":material/add_link:")])
st.logo(LOGO, size="large")
pages.run()

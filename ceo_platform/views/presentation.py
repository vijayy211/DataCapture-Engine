from pathlib import Path

import streamlit as st

FILE = Path(__file__).resolve().parents[1] / "presentation/executive_presentation.html"

a, b = st.columns([4, 1], vertical_alignment="center")
a.caption("The presentation for management. Scroll inside it, or use its own menu.")
b.download_button("Download", FILE.read_bytes(), FILE.name, "text/html", icon=":material/download:",
                  width="stretch", help="One file. Open it in any browser for full screen or to print it.")
st.iframe(FILE, height=820, alt="Executive presentation")

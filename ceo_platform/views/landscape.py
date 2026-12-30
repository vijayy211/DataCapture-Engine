import streamlit as st

from components import ui

ui.head("Overview", "Automation Landscape",
        "Which Indian financial sources the engine reads today, which were built before, and "
        "which come next.")

SOURCES = [
    ("AMFI", "TER of specialised funds", "Web service (API)", "Working"),
    ("RBI", "Policy and reserve rates", "Web page", "Working"),
    ("CAMS", "IDCW history", "Browser with clicks", "Working"),
    ("AMFI", "NAV of specialised funds", "Web text feed", "Parked"),
    ("NSE", "Index values", "Web service (API)", "Parked"),
    ("NSE", "Corporate bonds", "Web service (API)", "Parked"),
    ("BSE", "Index archive", "Web service (API)", "Parked"),
    ("Sundaram Mutual Fund", "Scheme mergers", "Web page", "Parked"),
    ("Taurus Mutual Fund", "AAUM index page", "Web page", "Parked"),
    ("Zerodha Fund House", "Addendums", "Web page", "Parked"),
    ("SEBI", "Circulars and reports", "Not analysed yet", "Candidate"),
    ("Other AMCs", "NAV and TER pages", "Not analysed yet", "Candidate"),
    ("Index providers", "Benchmark data", "Not analysed yet", "Candidate"),
]
TONE = {"Working": "good", "Parked": "info", "Candidate": "warn"}
count = {s: sum(r[3] == s for r in SOURCES) for s in TONE}
ui.kpis([(count["Working"], "Working", "one per way of reading"),
         (count["Parked"], "Parked", "settings were built, not switched on"),
         (count["Candidate"], "Candidates", "to be chosen for the pilot")], 3)

chosen = st.segmented_control("Show", ["All", *TONE], default="All", required=True)
ui.table(["Source", "Data", "Type", "Status"],
         [(a, b, c, ui.tag(s, TONE[s])) for a, b, c, s in SOURCES if chosen in ("All", s)])

ui.section("How difficult is a website?")
ui.cards([
    ("Web service (API)", "Stable. The address or a field name may change.", "Low effort", "good"),
    ("Web page", "Redesigns move things around, and the same words appear more than once.",
     "Medium effort", "warn"),
    ("Browser with clicks", "The page must be operated like a person would.", "Higher effort",
     "bad"),
    ("Login or captcha", "Not supported. Needs the consent of the publisher.", "Not supported", "sim"),
], 4)

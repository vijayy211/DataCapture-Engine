import streamlit as st

from components import ui

ui.head("Overview", "Automation Landscape",
        "Which Indian financial sources the engine reads today, which were built before, and "
        "which come next.")

SOURCES = [
    ("AMFI", "TER of specialised funds", "Web service (API)", "Working"),
    ("RBI", "Policy and reserve rates", "Web page", "Working"),
    ("Taurus Mutual Fund", "Monthly AAUM", "Excel download", "Working"),
    ("CAMS", "IDCW history", "Browser with clicks", "Working"),
    ("AMFI", "NAV of specialised funds", "Built earlier", "Parked"),
    ("NSE", "Index values", "Built earlier", "Parked"),
    ("NSE", "Corporate bonds", "Built earlier", "Parked"),
    ("BSE", "Index archive", "Built earlier", "Parked"),
    ("Asia Index", "Index values", "Built earlier", "Parked"),
    ("Sundaram Mutual Fund", "Scheme mergers", "Built earlier", "Parked"),
    ("Taurus Mutual Fund", "AAUM index page", "Built earlier", "Parked"),
    ("Zerodha Fund House", "Addendums", "Built earlier", "Parked"),
    ("SEBI", "Circulars and reports", "Not analysed yet", "Candidate"),
    ("Other AMCs", "Portfolio disclosures", "Mostly Excel", "Candidate"),
    ("Index providers", "Benchmark data", "Not analysed yet", "Candidate"),
    ("Any source", "PDF documents", "Needs PDF reading", "Later"),
]
TONE = {"Working": "good", "Parked": "info", "Candidate": "warn", "Later": "sim"}
count = {s: sum(r[3] == s for r in SOURCES) for s in TONE}
ui.kpis([(count["Working"], "Working", "one per type of website"),
         (count["Parked"], "Parked", "settings were built, not switched on"),
         (count["Candidate"], "Candidates", "to be chosen for the pilot"),
         (count["Later"], "Later", "needs a new capability")])

chosen = st.segmented_control("Show", ["All", *TONE], default="All", required=True)
ui.table(["Source", "Data", "Type", "Status"],
         [(a, b, c, ui.tag(s, TONE[s])) for a, b, c, s in SOURCES if chosen in ("All", s)])

ui.section("How difficult is a website?")
ui.cards([
    ("Web service (API)", "Stable. The address or a field name may change.", "Low effort", "good"),
    ("File download", "File names, folders, title rows and column names change.", "Medium effort",
     "warn"),
    ("Web page", "Redesigns move things around, and the same words appear more than once.",
     "Medium effort", "warn"),
    ("Browser with clicks", "The page must be operated like a person would.", "Higher effort",
     "bad"),
    ("PDF, login or captcha", "Not supported today. Login and captcha also need the consent of "
     "the publisher.", "Not supported", "sim"),
], 5)

import streamlit as st

from components import ui

ui.head("Way forward", "Proposed Architecture",
        "The engine in the middle exists. The connections to our systems are the next step.")
st.html(ui.tag("Demonstrated", "demo") + " works in the engine today &nbsp; "
        + ui.tag("Proposed", "next") + " needed for production &nbsp; "
        + ui.tag("Future", "later") + " later, if useful")

st.html("""<div class='arch' style='margin-top:1rem'>
<div class='col'><b>Sources</b>
<div class='box'>Web services<small>AMFI</small></div><div class='box'>Web pages<small>RBI</small></div>
<div class='box'>File downloads<small>Fund houses</small></div>
<div class='box'>Browser with clicks<small>CAMS</small></div>
<div class='box next'>More AMCs, NSE, BSE, SEBI<small>Proposed</small></div></div>
<div class='go'>&rarr;</div>
<div class='col core'><b>Data Capture Engine (Python)</b><div class='two'>
<div class='box'>Fetch<small>Direct, download, browser</small></div>
<div class='box'>Read<small>JSON, HTML, Excel, CSV, text</small></div>
<div class='box'>Map<small>Site columns to our columns</small></div>
<div class='box'>Check<small>Rules, and the last good run</small></div>
<div class='box'>Repair<small>Rules first, then AI, always tested</small></div>
<div class='box'>Decide<small>95% rule, or a person</small></div></div>
<div class='box'>Settings file per source<small>One YAML file, with its history</small></div>
<div class='box'>Log of every change<small>What, why, how sure, who approved</small></div>
<div class='box next'>Approval screen and alerts<small>Proposed. This demo shows how it could look</small></div></div>
<div class='go'>&rarr;</div>
<div class='col'><b>Our systems</b>
<div class='box'>CSV files<small>Demonstrated</small></div>
<div class='box next'>SQL Server<small>Proposed</small></div>
<div class='box next'>Azure Blob Storage<small>Proposed</small></div>
<div class='box next'>Databricks<small>Proposed</small></div>
<div class='box next'>Scheduler<small>Proposed</small></div></div></div>""")

ui.section("Connections")
D, P, F = ui.tag("Demonstrated", "demo"), ui.tag("Proposed", "next"), ui.tag("Future", "later")
ui.table(["System", "Status", "Role", "What is needed"], [
    ("Python engine", D, "Reads, checks, repairs, logs", "A server"),
    ("AI (Claude)", D, "Proposes a repair or a new source. Never publishes on its own", "A company "
     "key and a budget limit. This demo uses a stand-in"),
    ("Approval screen", P, "Cases, options, signature", "Sign-in and roles, based on this demo"),
    ("Scheduler", P, "Starts each source at its time. The engine reports success or failure",
     "Windows Task Scheduler, SQL Server Agent or Databricks Jobs"),
    ("SQL Server", P, "Checked records go to staging tables, then to the final tables",
     "Table design, a login with few rights"),
    ("Azure Blob Storage", P, "Original files and old settings, as proof", "A container and a "
     "retention rule"),
    ("Databricks", P, "Large volumes and analysis", "Only if the volume needs it"),
    ("Alerts", P, "E-mail or Teams message when a case is held", "A mail account"),
    ("SIF scheme codes", P, "The engine delivers AMC, fund, sub-category, plan and option, from "
     "which the proposed 13-character code is built", "Approval of the scheme code proposal"),
    ("PDF reading", F, "Factsheets and notices", "Its own reader and stricter checks"),
    ("Learning across sources", F, "A rename solved once helps other sources", "Enough history"),
])

ui.section("Safeguards already in the engine")
ui.cards([
    ("No repair without a test", "Every proposal is run on today's data and compared with the last "
     "good run."),
    ("The page cannot give orders", "Text on a website is treated as data. A repair may not lead to "
     "a website that we do not know."),
    ("Limits", "A source that changes too often switches itself off. The AI budget per source is "
     "limited."),
    ("Reversible", "Old settings are kept. A change can be taken back."),
    ("Old data stays", "When a run is held, the last good data is not overwritten."),
    ("Traceable", "Each change records the reason, how sure it was, and who approved it."),
])

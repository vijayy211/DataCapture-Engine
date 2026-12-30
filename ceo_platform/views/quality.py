import streamlit as st

from components import impact, ui
from data import demo_data as d
from services import explain, quality

ui.head("Operations", "Data Quality Monitoring",
        "An API can answer without an error and still send wrong data. Put faults into the answer and "
        "see what the engine does with it.")
impact.problem("Empty values, broken dates, half the records: such data often goes to the database and "
               "is found weeks later by a client.",
               "Every run is checked by rules in the settings file. Serious faults stop the data. "
               "Smaller ones publish with a warning.")

names = list(quality.FAULTS)
st.session_state.setdefault("faults", ["Empty mandatory values"])
st.pills("Faults to put into the API answer", names, selection_mode="multi", key="faults",
         help="Choose one or more")
chosen = st.session_state.faults


def _clear() -> None:
    st.session_state.faults = ["Empty mandatory values"]
    st.session_state.pop("quality", None)


a, b, _ = st.columns([1, 1, 2])
if a.button("Validate the data", type="primary", width="stretch", icon=":material/fact_check:"):
    st.session_state.quality = (list(chosen), *quality.run(chosen, st.session_state.sid))
b.button("Reset demo", width="stretch", on_click=_clear, icon=":material/restart_alt:")

done = st.session_state.get("quality")
if done and done[0] == list(chosen):
    _, report, header, rows = done
    codes = report.codes
    warned = codes & {"DUPLICATE_KEY", "OUT_OF_RANGE", "PAGE_CHANGED"}
    if not report.delivered:
        ui.banner("bad", "Stopped: nothing was published", explain.cause(report)[0])
    elif warned:
        ui.banner("warn", f"Published with a warning: {len(report.rows)} records",
                  "The data is delivered, and the finding is in the log.")
    else:
        ui.banner("good", f"Published: {len(report.rows)} records", "No findings.")

    say = {code: text for code, _, text in report.issues}
    skip = "FIELD_MISSING_REQUIRED" in codes
    # check, codes, stops the data?
    RULES = [("Mandatory fields are there", {"FIELD_MISSING_REQUIRED", "FIELD_MISSING"}, True),
             ("Mandatory values are filled and readable", {"REQUIRED_NULL"}, True),
             ("Not too many gaps", {"NULL_RATIO_HIGH"}, True),
             ("At least 10 records", {"ROW_COUNT_LOW"}, True),
             ("Each scheme only once", {"DUPLICATE_KEY"}, False),
             ("NAV between 1 and 10,000", {"OUT_OF_RANGE"}, False),
             ("Same fields as last time", {"PAGE_CHANGED"}, False)]
    out = []
    for name, own, stops in RULES:
        hit = codes & own
        out.append((name, ui.tag("Stops the data", "bad") if hit and stops else
                    ui.tag("Warning", "warn") if hit else ui.tag("Passed", "good"),
                    " / ".join(say[c] for c in sorted(hit)) if hit else ""))
    ui.section("Checks")
    ui.table(["Rule", "Result", "Finding"], out)

    clean = {r[0]: r for r in d.NAV_ROWS}
    mark, seen = {}, set()
    for r, row in enumerate(rows):
        if row[0] in seen:
            mark |= {(r, c): "err" for c in range(len(row))}
        seen.add(row[0])
        good = dict(zip(d.NAV_KEYS, clean[row[0]]))
        for c, name in enumerate(header):
            if name not in good:
                mark[(r, c)] = "new"
            elif row[c] != good[name]:
                mark[(r, c)] = "err"
    mark |= {(-1, c): "new" for c, h in enumerate(header) if h not in d.NAV_KEYS}
    ui.section("The API answer", "faults are marked")
    ui.table(header, [["(empty)" if v is None else v for v in row] for row in rows], mark)
else:
    ui.banner("plain", "Choose the faults, then validate",
              "Without a fault the data is published as it is.")
impact.value("Clients and reports do not see incomplete data. The reason is known on the same day.",
             "The data is held. A person asks the publisher for corrected data, or changes a rule "
             "that is too strict.")

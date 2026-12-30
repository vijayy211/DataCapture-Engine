import streamlit as st

from components import impact, ui
from datacapture.config.loader import ConfigError
from data.live import SBI_URL
from services import explain, onboarding as ob

ui.head("Demonstration", "New Website Registration",
        "From an address to an approved source in six steps. No code is written.")

STEPS = ["Details", "Structure", "Column mapping", "Rules", "Test", "Approval"]
W = st.session_state.setdefault("wizard", {"step": 0})
REGISTERED = st.session_state.setdefault("registered", [])


def go(step: int, **values) -> None:
    W.update(values, step=step)
    st.rerun()


def back(row, step: int) -> None:
    if row.button("Back", key=f"back_{step}"):
        go(step - 1)
    if row.button("Start over", icon=":material/restart_alt:"):
        st.session_state.wizard = {"step": 0}
        st.rerun()


REAL = "A real website"

step = W["step"]
ui.steps([(n, "ok" if i < step else "now" if i == step else "") for i, n in enumerate(STEPS)])

if step == 0:
    sample = st.segmented_control("Example", [*ob.SAMPLES, REAL, "My own sample"],
                                  default=next(iter(ob.SAMPLES)), required=True, key="reg_sample")
    category, name, url, _ = ob.SAMPLES.get(sample, ("Other", "", "https://", None))
    if sample == REAL:
        name, url = "SBI term deposit rates", SBI_URL
        st.caption("The page is opened now, on the internet. Try any public page with a table, or a "
                   "public API that answers with JSON.")
    kinds = list(ob.CATEGORIES)
    with st.form("details"):
        a, b = st.columns(2)
        name = a.text_input("Name of the source", name, key=f"n_{sample}", max_chars=80)
        url = b.text_input("Address", url, key=f"u_{sample}", max_chars=500)
        category = a.selectbox("Category", kinds, kinds.index(category), key=f"c_{sample}")
        frequency = b.selectbox("How often", ["Daily", "Weekly", "Fortnightly", "Monthly",
                                              "Quarterly"], key=f"f_{sample}")
        wanted = st.text_input("Columns you need, separated by commas",
                               "", key=f"w_{sample}", max_chars=500,
                               placeholder="Leave empty to use the usual columns of the category")
        file = None
        if sample == "My own sample":
            st.caption("Upload the saved web page, or the "
                       "saved answer of the API.")
            file = st.file_uploader("Sample (HTML or JSON, up to 5 MB)",
                                    type=["html", "htm", "json"])
        if st.form_submit_button("Analyse", type="primary"):
            bad = ob.check_details(name, url, [r["key"] for r in REGISTERED])
            if sample == "My own sample" and file is None:
                bad.append("Upload a sample.")
            columns = [c.strip().replace(" ", "_") for c in wanted.split(",") if c.strip()]
            columns = list(dict.fromkeys(columns)) or ob.CATEGORIES[category]
            if bad:
                ui.banner("bad", "Please check", " ".join(bad))
            else:
                try:
                    with st.spinner("Opening the website" if sample == REAL else "Reading"):
                        content = (ob.open_real(url.strip()) if sample == REAL else
                                   file.getvalue() if file else ob.SAMPLES[sample][3]())
                    layout = ob.analyse(content)
                except ob.CannotRead as exc:
                    ui.banner("bad", "This sample cannot be used", str(exc))
                else:
                    go(1, name=name.strip(), url=url.strip(), category=category,
                       frequency=frequency, content=content, layout=layout,
                       wanted=columns or [h.replace(" ", "_") for h in layout.headers])

elif step == 1:
    layout = W["layout"]
    ui.banner("good", f"Found: {layout.label}", "Recognised from the content.")
    ui.kpis([(len(layout.headers), "Columns", ""), (len(layout.rows), "Records", ""),
             (layout.skipped or "Nothing", "Left out", "")], 3)
    if layout.heading:
        st.write(f"The table is recognised later by its heading: **{layout.heading}**")
    if layout.root:
        st.write(f"The records stand in the answer under **{layout.root}**")
    ui.caption("What the engine sees")
    ui.table(layout.headers, [r[:len(layout.headers)] for r in layout.rows], limit=5)
    row = st.container(horizontal=True)
    if row.button("Looks right, map the columns", type="primary"):
        go(2, mapping=ob.suggest(layout, W["wanted"]))
    back(row, 1)

elif step == 2:
    layout = W["layout"]
    st.write("Proposed by name and values. Change anything that is wrong.")
    edited = st.data_editor(
        W["mapping"], hide_index=True, width="stretch", key="map_editor",
        disabled=["Sure"], num_rows="fixed",
        column_config={
            "Our column": st.column_config.TextColumn(required=True, max_chars=60),
            "Column on the site": st.column_config.SelectboxColumn(options=layout.headers),
            "Sure": st.column_config.ProgressColumn("How sure", min_value=0, max_value=100,
                                                    format="%d%%"),
            "Type": st.column_config.SelectboxColumn(options=["string", "decimal", "date",
                                                              "integer"], required=True)})
    used = [m for m in edited if m["Column on the site"]]
    names = [m["Our column"] for m in used]
    places = [m["Column on the site"] for m in used]
    missing = [m["Our column"] for m in edited if not m["Column on the site"]]
    if missing:
        ui.banner("warn", "Not on the website: " + ", ".join(missing),
                  "Choose a column for them, or go on without them.")
    twice = len(set(names)) < len(names) or len(set(places)) < len(places)
    if twice:
        ui.banner("bad", "Used twice", "Every column can be used once.")
    row = st.container(horizontal=True)
    if row.button("Set the rules", type="primary", disabled=twice or not used):
        go(3, mapping=used)
    back(row, 2)

elif step == 3:
    with st.form("rules"):
        a, b = st.columns(2)
        count = len(W["layout"].rows)
        least = a.number_input("At least so many records", 1, max(count, 1),
                               max(1, int(count * .8)),
                               help=f"The sample has {count}. Fewer than this stops the data.")
        columns = [m["Our column"] for m in W["mapping"]]
        unique = b.selectbox("Unique column", ["None", *columns], 1 if columns else 0,
                             help="A value that appears twice gives a warning.")
        if st.form_submit_button("Create the settings and test", type="primary"):
            text = ob.build(W["name"], W["url"], W["layout"], W["mapping"], least,
                            "" if unique == "None" else unique)
            try:
                runs = ob.prove(W["name"], W["url"], text, W["content"], st.session_state.sid)
            except ConfigError as exc:
                ui.banner("bad", "The settings are not valid", str(exc))
            else:
                go(4, yaml=text, runs=runs)
    back(st.container(horizontal=True), 3)

elif step == 4:
    first, second = W["runs"]
    passed = first.outcome == second.outcome == "published"
    if passed:
        ui.banner("good", "Both test runs passed", f"{len(second.rows)} records each. The second "
                  "run was also compared with the first.")
    else:
        bad = first if first.outcome != "published" else second
        ui.banner("bad", "The test did not pass", explain.cause(bad)[0])
        ui.table(["Finding", "Column", "Message"], bad.issues)
    left, right = st.columns([3, 2])
    with left:
        ui.caption("Test extraction")
        if second.rows:
            ui.table(list(second.rows[0]), [list(r.values()) for r in second.rows], limit=6)
    with right:
        ui.caption("Settings file", "all there is to maintain")
        st.code(W["yaml"], language="yaml", wrap_lines=True)
    row = st.container(horizontal=True)
    if row.button("Send for approval", type="primary", disabled=not passed):
        go(5)
    back(row, 4)

elif step == 5:
    ui.table(["", ""], [("Source", W["name"]), ("Address", W["url"]), ("Category", W["category"]),
                        ("Frequency", W["frequency"]), ("Columns", ", ".join(
                            m["Our column"] for m in W["mapping"])),
                        ("Test", f"2 runs passed, {len(W['runs'][1].rows)} records")])
    who = st.text_input("Approved by", "Data operations", max_chars=40)
    row = st.container(horizontal=True)
    if row.button("Approve and register", type="primary"):
        REGISTERED.append({"key": ob.key_of(W["name"]), "name": W["name"], "url": W["url"],
                           "category": W["category"], "frequency": W["frequency"],
                           "by": who.strip() or "Unknown", "yaml": W["yaml"]})
        go(6)
    if row.button("Reject"):
        st.session_state.wizard = {"step": 0, "rejected": True}
        st.rerun()
    back(row, 5)

else:
    done = REGISTERED[-1]
    ui.banner("good", f"Registered: {done['name']}", "The source is active in this demo. In the "
              "engine the same settings file would now take part in every run.")
    a, b, _ = st.columns([1, 1, 2])
    a.download_button("Download the settings file", done["yaml"], f"{done['key']}.yaml",
                      width="stretch")
    if b.button("Register another", type="primary", width="stretch"):
        go(0)

if step == 0 and W.pop("rejected", False):
    ui.banner("plain", "Rejected", "Nothing was registered.")
if REGISTERED:
    ui.section("Registered in this session")
    ui.table(["Source", "Category", "Frequency", "Approved by", "Status", "Schedule"], [
        (r["name"], r["category"], r["frequency"], r["by"], ui.tag("Active", "good"),
         ui.tag("Noted, no scheduler yet", "next")) for r in REGISTERED])
impact.value("A new source is a settings file with a test and an approval, so it can be repeated "
             "for many websites.",
             "Pages behind a login and pages without a clear table are refused at the start, "
             "with the reason.")

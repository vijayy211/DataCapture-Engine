import streamlit as st

from components import runner, ui
from datacapture.models import SourceKind
from services import control

ui.head("Capture engine", "Control Panel",
        "Change the settings here, then run. Every change goes into the real settings file, and the "
        "button starts the real engine.")

found = control.sources()
if not found:
    ui.banner("bad", "No sources", f"There is no source in {control.SOURCES}.")
    st.stop()

KINDS = {SourceKind.JSON_API: "API", SourceKind.HTML: "Website", SourceKind.TEXT: "Website",
         SourceKind.EXCEL: "Excel file from a website", SourceKind.DELIMITED: "CSV file from a website"}
busy = control.JOBS.running
# kept under its own name: a widget is forgotten when the page is left
keys = list(found)
chosen = st.session_state.get("source_key")

def short(k: str) -> str:
    return found[k].name.split(" (")[0] if not isinstance(found[k], str) else f"{k} (does not load)"


key = st.radio("Source", keys, keys.index(chosen) if chosen in keys else 0, format_func=short,
               captions=[KINDS.get(getattr(found[k], "kind", None), "") for k in keys],
               horizontal=True)
st.session_state.source_key = key
source = found[key]
file = f"configs/sources/{key}.yaml"
text = control.text_of(key)

if note := st.session_state.pop("control_note", None):
    ui.banner(*note[:3])
    if note[3]:
        ui.diff(note[3])

broken = isinstance(source, str)
if broken:
    ui.banner("bad", "This settings file does not load", source)
    rows, when = [], None
else:
    path, rows, when = control.last_output(source)
    ui.kpis([("On" if source.enabled else "Off", "Status",
              KINDS[source.kind]),
             (len(source.fields), "Fields", file),
             (len(rows) if when else "None", "Records in the last output",
              f"{when:%d %b %Y, %H:%M}" if when else "not run yet"),
             (len(control.versions(key)), "Earlier versions", "of the settings file")])


def options() -> dict:
    return {"claude": st.session_state.get("run_claude", False),
            "write_yaml": st.session_state.get("run_write", False),
            "test": st.session_state.get("run_test", False)}


def start() -> None:
    try:
        control.run(key, **options())
    except (control.SaveError, OSError) as exc:
        st.session_state.control_note = ("bad", "Not started", str(exc), [])
    st.rerun()


def save(change, what: str, then_run: bool) -> None:
    try:
        lines = control.save(key, change, what)
    except (control.SaveError, ValueError) as exc:
        ui.banner("bad", "Not saved. The file is unchanged", str(exc))
        return
    st.session_state.control_note = (
        ("good", f"Saved in {file}", "The version before is kept, see Earlier versions.", lines)
        if lines else ("plain", "Nothing to save", "The file already says this.", []))
    if then_run:
        start()
    st.rerun()


def buttons() -> tuple[bool, bool]:
    a, b, _ = st.columns([1.3, 1, 2])
    both = a.form_submit_button("Save and run the engine", type="primary", width="stretch",
                                icon=":material/play_arrow:", disabled=busy)
    only = b.form_submit_button("Save only", width="stretch", icon=":material/save:", disabled=busy)
    return both or only, both


def words(value: str) -> list[str]:
    return [w.strip() for w in value.split(";") if w.strip()]


# ---------------------------------------------------------------- 1. settings
ui.section("1. Settings", file)
FIELDS, ADD, CHANGE, REMOVE, SITE, YAML, OLD = (
    "Fields", "Add a field", "Change a field", "Remove a field", "Website and rules",
    "Settings file", "Earlier versions")
tabs = [YAML, OLD] if broken else [FIELDS, ADD, CHANGE, REMOVE, SITE, YAML, OLD]
tab = st.segmented_control("Settings", tabs, default=tabs[0], required=True,
                           key=f"tab_{broken}", label_visibility="collapsed")

if tab == FIELDS:
    ui.table(["Output column", "Name on the website", "Type", "Must have a value", "Other names"], [
        (f.target, f.source.removeprefix("@") if not (f.page_pattern or f.value) else "(fixed or from the page)",
         f.type.value, "yes" if f.required else "", "; ".join(f.synonyms)) for f in source.fields])

elif tab == ADD:
    known = control.site_names(source)
    used = {n.lower() for f in source.fields for n in (f.source, *f.synonyms)}
    free = [n for n in known if n.lower() not in used]
    if source.match:
        st.caption("This source reads single figures. To take one more figure, use 'Website and rules', "
                   "'Only these items'. A field here is one more output column.")
    k = f"{key}_{hash(text)}"               # empty again after a change was saved
    with st.form("add", border=True):
        a, b = st.columns(2)
        target = a.text_input("Output column *", key=f"add_target_{k}", max_chars=80,
                              placeholder="Your own name, for example Regular - GST")
        name = b.selectbox("Name on the website", free + [n for n in known if n not in free],
                           index=None, accept_new_options=True, key=f"add_source_{k}",
                           placeholder="Choose or type it",
                           help="The list has the names seen at the last good run, unused ones first.")
        kind = a.selectbox("Type", control.TYPES, key=f"add_type_{k}")
        other = b.text_input("Other names, with ; between", key=f"add_synonyms_{k}", max_chars=300,
                             help="Tried when the name above is not there.")
        meaning = st.text_input("What it means", key=f"add_description_{k}", max_chars=300,
                                help="Claude reads this when the name is not found.")
        must = st.checkbox("Must always have a value", key=f"add_required_{k}",
                           help="Then a run without this field is repaired or held.")
        sent, then = buttons()
    if sent:
        new = {"target": target.strip(), "source": (name or "").strip(), "type": kind,
               "synonyms": words(other), "description": meaning.strip(), "required": must}
        save(lambda t: control.add_field(t, new), f"field added: {target.strip()}", then)

elif tab == CHANGE:
    names = [f.target for f in source.fields]
    which = st.selectbox("Field", names, key=f"change_{key}")
    f = next(f for f in source.fields if f.target == which)
    fixed = bool(f.page_pattern or f.value)
    # the values are in the key: after a repair by the engine the form shows the new ones
    k = f"{key}_{f}"
    with st.form("change", border=True):
        a, b = st.columns(2)
        target = a.text_input("Output column *", f.target, key=f"ct_{k}", max_chars=80)
        name = b.text_input("Name on the website", "" if fixed else f.source, key=f"cs_{k}",
                            max_chars=300, disabled=fixed)
        kind = a.selectbox("Type", control.TYPES, control.TYPES.index(f.type.value), key=f"cy_{k}")
        other = b.text_input("Other names, with ; between", "; ".join(f.synonyms), key=f"co_{k}",
                             max_chars=300)
        meaning = st.text_input("What it means", f.description, key=f"cd_{k}", max_chars=300)
        must = st.checkbox("Must always have a value", f.required, key=f"cr_{k}")
        sent, then = buttons()
    st.caption("To see a repair: type a wrong name in 'Name on the website', then save and run. If the "
               "right name is under 'Other names', the engine uses it without Claude.")
    if sent:
        new = {"target": target.strip(), "type": kind, "synonyms": words(other),
               "description": meaning.strip(), "required": must}
        if not fixed and name.strip() not in ("", f.source):
            new["source"] = name.strip()
        save(lambda t: control.change_field(t, which, new), f"field changed: {which}", then)

elif tab == REMOVE:
    with st.form("remove", border=True):
        which = st.selectbox("Field to remove", [f.target for f in source.fields], key=f"remove_{key}")
        sent, then = buttons()
    if sent:
        save(lambda t: control.remove_field(t, which), f"field removed: {which}", then)

elif tab == SITE:
    k = f"{key}_{hash(text)}"
    with st.form("site", border=True):
        name = st.text_input("Name", source.name, key=f"sn_{k}", max_chars=120)
        url = st.text_input("Address", source.fetch.url, key=f"su_{k}", max_chars=1000)
        params = st.text_area("Parameters, one per line: name = value", "\n".join(
            f"{a} = {b}" for a, b in source.fetch.params.items()), key=f"sp_{k}", height=80,
            help="{mm_yyyy} is replaced by the month of the run.")
        only = None
        if source.match:
            seen = list(dict.fromkeys([*source.match.only, *control.item_names(source)]))
            only = st.multiselect("Only these items", seen, list(source.match.only), key=f"so_{k}",
                                  accept_new_options=True, placeholder="Empty: every item on the page")
        wanted = st.text_area("What we want from this site", source.data_requirement, key=f"sw_{k}",
                              height=100, help="Claude reads this when it has to decide something.")
        a, b = st.columns(2)
        least = a.number_input("At least so many records", 0, 1_000_000, source.validation.min_rows,
                               key=f"sm_{k}")
        on = b.toggle("Switched on", source.enabled, key=f"se_{k}")
        same = b.toggle("Records must be the known ones", source.compare.same_records, key=f"sr_{k}",
                        help="Protects against a different table in the same place. Switch it off for one "
                        "run when you changed on purpose which records you want, then on again.")
        sent, then = buttons()
    if sent:
        pairs = [line.partition("=") for line in params.splitlines() if line.strip()]
        if bad := [p[0] for p in pairs if not p[1] or not p[0].strip()]:
            ui.banner("bad", "Not saved. The file is unchanged", f"Parameter '{bad[0]}' is not name = value.")
        elif not name.strip() or not url.strip().startswith(("http://", "https://")):
            ui.banner("bad", "Not saved. The file is unchanged",
                      "The name must be filled, and the address must start with https://")
        else:
            new = {"name": name.strip(), "url": url.strip(), "min_rows": int(least), "enabled": on,
                   "data_requirement": wanted.strip(), "only": only, "same_records": same,
                   "params": {a.strip(): b.strip() for a, _, b in pairs}}
            save(lambda t: control.change_website(t, new), "website and rules", then)

elif tab == YAML:
    with st.form("yaml", border=True):
        new = st.text_area("The whole file", text.replace("\r\n", "\n"), height=460, key=f"yaml_{key}_{hash(text)}",
                           label_visibility="collapsed")
        sent, then = buttons()
    st.caption("The engine checks the file before it is saved. A file with a mistake is refused.")
    if sent:
        save(control.replace_text(text, new), "settings file edited", then)

elif tab == OLD:
    old = control.versions(key)
    if not old:
        ui.banner("plain", "No earlier versions", "One is kept at every change, yours or the engine's.")
    else:
        pick = st.selectbox("Version replaced on", old, format_func=control.version_time, key=f"old_{key}")
        before = control.config_writer.read_text(pick)
        lines = control.changes(text, before)
        if lines:
            ui.caption("What going back would change")
            ui.diff(lines)
        else:
            ui.banner("plain", "Same as now", "")
        if st.button("Go back to this version", icon=":material/undo:", disabled=busy or not lines):
            save(control.replace_text(text, before), f"back to {pick.name}", False)

# --------------------------------------------------------------------- 2. run
ui.section("2. Run", f"the same as: run.bat run {key}")
ready = control.claude_ready()
st.session_state.setdefault("run_claude", ready)
st.session_state.setdefault("run_write", control.auto_write())
st.session_state.setdefault("run_test", False)
for name in ("run_claude", "run_write", "run_test"):        # keep them on a page change
    st.session_state[name] = st.session_state[name]
a, b, c = st.columns(3)
a.toggle("Claude may help", key="run_claude", disabled=busy or not ready,
         help="Only asked when fixed rules cannot repair it. Each question costs money on your API key."
         if ready else "Needs LLM_ENABLED=true and ANTHROPIC_API_KEY in the .env of the engine.")
b.toggle("Write a tested repair into the settings", key="run_write", disabled=busy,
         help="Off: the repair waits for your approval below.")
c.toggle("Test only, keep the output file", key="run_test", disabled=busy)
off = not broken and not source.enabled
if st.button("Run the engine", type="primary", icon=":material/play_arrow:", disabled=busy or broken or off):
    start()
if off:
    st.caption("This source is switched off. Switch it on under 'Website and rules'.")

# ------------------------------------------------------------------ 3. result
ui.section("3. Result")
job = runner.show(("run", "approve", "reject"), key)
if job and job.title.startswith("run"):
    runner.result(job)
elif job:
    ui.banner("good" if job.code == 0 else "bad", "Done" if job.code == 0 else "Not done", job.text)
    if job.yaml_changes:
        ui.diff(job.yaml_changes)

if not busy and (entry := control.pending(key)):
    proposal = entry["proposal"]
    ui.banner("warn", "A change of the settings waits for you",
              proposal.get("needs_review") or f"Proposed by {proposal['by']}, tested by the engine.")
    proof = proposal.get("evidence") or {}
    ui.table(["Setting", "New value", "Reason"], [
        (name, value, (proof.get(name) or {}).get("reason", ""))
        for name, value in {**(proposal.get("locators") or {}), **(proposal.get("edits") or {})}.items()])
    a, b, _ = st.columns([1, 1, 2])
    for col, label, yes in ((a, "Approve", True), (b, "Reject", False)):
        if col.button(label, type="primary" if yes else "secondary", width="stretch"):
            try:
                control.decide(key, yes)
            except (control.SaveError, OSError) as exc:
                st.session_state.control_note = ("bad", "Not started", str(exc), [])
            st.rerun()

if not broken and rows:
    ui.caption("The output file", f"data/output/{path.name}, written {when:%d %b %Y, %H:%M}")
    st.dataframe(rows, height=330, hide_index=True)
    st.download_button("Download", path.read_bytes(), path.name, icon=":material/download:")
elif not busy and not job:
    ui.banner("plain", "No output yet", "Run the engine, and the records appear here.")

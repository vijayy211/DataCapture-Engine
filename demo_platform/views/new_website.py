import streamlit as st

from components import runner, ui
from datacapture.registration import form
from services import control

ui.head("Capture engine", "New Website",
        "Say what you need. Claude looks at the site and writes the settings file, and the engine "
        "tests it with two runs before it is registered.")

busy, ready = control.JOBS.running, control.claude_ready()
if not ready:
    ui.banner("warn", "Claude is switched off", "You can fill and check the form. Registering needs "
              "LLM_ENABLED=true and ANTHROPIC_API_KEY in the .env of the engine.")

Q = {q.name: q for q in form.QUESTIONS}
MAIN = ("name", "key", "url", "wanted")


def ask(name: str, where=st) -> str:
    q = Q[name]
    label, k = q.label + (" *" if q.must else ""), f"new_{name}"
    if q.choices:
        return where.selectbox(label, q.choices, q.choices.index(q.default) if q.default else 0,
                               help=q.help or None, key=k)
    if name in ("wanted", "headers", "request", "notes"):
        return where.text_area(label, q.default, help=q.help, placeholder=q.example, key=k, height=80)
    return where.text_input(label, q.default, help=q.help, placeholder=q.example, key=k)


def grid(questions, k: str, height: int) -> list[dict[str, str]]:
    rows = st.data_editor(
        [{q.name: "" for q in questions} for _ in range(3)], num_rows="dynamic", key=k,
        width="stretch", height=height, column_config={
            q.name: (st.column_config.SelectboxColumn(q.label, options=list(q.choices))
                     if q.choices else st.column_config.TextColumn(q.label + (" *" if q.must else "")))
            for q in questions})
    clean = [{n: str(v or "").strip() for n, v in row.items()} for row in rows]
    return [row for row in clean if any(row.values())]


with st.form("new", border=True):
    a, b = st.columns(2)
    site = {"name": ask("name", a), "key": ask("key", b), "url": ask("url"), "wanted": ask("wanted")}
    a, b = st.columns(2)
    site |= {"type": ask("type", a), "shape": ask("shape", b)}
    ui.caption("Output columns", "one line per column. A value you see there today helps a lot")
    columns = grid(form.COLUMNS, "new_columns", 178)
    with st.expander("More questions, all optional"):
        sides = st.columns(2)
        for i, name in enumerate(n for n in Q if n not in site):
            site[name] = ask(name, sides[i % 2])
        ui.caption("Clicks before the data shows", "only when 'Needs clicks' is yes")
        steps = grid(form.STEPS, "new_steps", 178)
    replace = st.checkbox("Build it again if this short name exists", key="new_replace")
    a, b, _ = st.columns([1, 1.2, 1.6])
    check = a.form_submit_button("Check the form", width="stretch", icon=":material/checklist:",
                                 disabled=busy)
    go = b.form_submit_button("Register with Claude", type="primary", width="stretch",
                              icon=":material/smart_toy:", disabled=busy or not ready)
st.caption("Checking is free. Registering takes some minutes and costs money on your API key.")

if check or go:
    try:
        control.register({k: v.strip() for k, v in site.items()}, columns, steps, check, replace)
    except (control.SaveError, OSError) as exc:
        ui.banner("bad", "Not started", str(exc))
    else:
        st.rerun()

job = runner.show(("check", "register"))
if job:
    checked = job.title.startswith("check")
    if job.stopped:
        ui.banner("warn", "Stopped by you", "")
    elif job.code == 0:
        ui.banner("good", "The form is complete" if checked else "Registered",
                  "Now register it." if checked else f"configs/sources/{job.key}.yaml is written and tested.")
    else:
        ui.banner("bad", "The form is not ready" if checked else "Not registered", "The engine says why:")
    st.code(job.text, language=None)
    if job.code == 0 and not checked and st.button("Open it in the Control Panel", type="primary"):
        st.session_state.source_key = job.key
        st.switch_page("views/control.py")

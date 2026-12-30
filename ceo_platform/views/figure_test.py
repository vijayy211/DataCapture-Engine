import re

import streamlit as st

from components import ui
from services import control, figures

ui.head("Capture engine", "Single Figure Test",
        "Open a real page and see every place where the name stands with a figure. Change the text as the "
        "website could change it tomorrow, and the real engine decides whether the figure is still ours.")

S = st.session_state
FIRST = next(iter(figures.PAGES))
for k, v in zip(("fig_url", "fig_name", "fig_others"), figures.PAGES[FIRST]):
    S.setdefault(k, v)
    S[k] = S[k]                             # keep it on a page change


def example() -> None:
    if S.fig_example:
        S.fig_url, S.fig_name, S.fig_others = figures.PAGES[S.fig_example]


def fresh() -> None:
    """New keys for the text boxes: they show the page as it was read."""
    S.fig_edition = S.get("fig_edition", 0) + 1
    S.pop("fig_result", None)


# ------------------------------------------------------------------ 1. the page
ui.section("1. The website")
st.pills("Examples, or type any address", list(figures.PAGES), key="fig_example", on_change=example)
with st.form("open", border=True):
    url = st.text_input("Address", key="fig_url", max_chars=1000)
    a, b, c = st.columns([1.2, 1.6, 0.8])
    name = a.text_input("Name to look for", key="fig_name", max_chars=80)
    others = b.text_input("Similar names that are not ours, with ; between", key="fig_others", max_chars=300,
                          help="'repo rate' is also inside 'reverse repo rate'.")
    kind = c.selectbox("Kind of figure", ["percent", "number", "ratio", "date"])
    browser = st.toggle("Open with a browser", help="Slower. For pages that show their text only in a browser.")
    sent = st.form_submit_button("Open the website", type="primary", icon=":material/language:")
if sent:
    S.pop("fig_page", None)
    fresh()
    if not url.strip().startswith(("http://", "https://")) or not name.strip():
        ui.banner("bad", "Please check", "The address must start with https://, and the name must be filled.")
        st.stop()
    with st.spinner("The engine opens the website"):
        page = figures.open_page(url.strip(), browser)
    if "error" in page:
        ui.banner("bad", "The page could not be read", page["error"])
        st.stop()
    S.fig_page = {**page, "name": name.strip(), "kind": kind,
                  "others": [o.strip() for o in others.split(";") if o.strip()]}

page = S.get("fig_page")
if page is None:
    st.stop()

# ---------------------------------------------------------------- 2. the places
lines, edition = page["lines"], S.fig_edition
form = {k: page[k] for k in ("url", "name", "kind", "others")} | {"order": False, "confidence": 80}
places = figures.find(form, lines)
total = figures.mentioned(form, lines)
ui.section(f"2. Where '{page['name']}' stands", page["url"])
if not places:
    ui.banner("bad", f"No figure found: the name is in {total} of {len(lines)} lines",
              "None of them has a figure of this kind behind the name. Check the name and the kind.")
    with st.expander("The text of the page"):
        st.code("\n".join(lines), language=None, height=400, wrap_lines=True)
    st.stop()
sections = list(dict.fromkeys(p.section for p in places))
ui.kpis([(total, "Lines with the name", f"of {len(lines)} lines on the page"),
         (len(places), "Places with a figure", "only these can be taken"),
         (len(sections), "Sections", "of the page with such a place")], 3)
ui.table(["Place", "Section", "Text", "Figure"],
         [(str(n), p.section or "(no heading)", p.text, p.value) for n, p in enumerate(places, 1)])
ours = st.selectbox("Which place is the figure we want?", range(1, len(places) + 1), key=f"ours_{edition}",
                    format_func=lambda n: f"Place {n}: {places[n - 1].value}, {places[n - 1].text[:110]}")

# ------------------------------------------------------------------- 3. the text
ui.section("3. Change the text", "this is the page of day 2; the website itself is not changed")
st.caption("One line is one sentence. '#' marks a heading, '| name | figure |' a table row. Change, add or "
           "delete lines.")
parts = figures.windows(places, lines)
parts.sort(key=lambda w: ours not in w.places)      # ours first
texts = []
for w in parts:
    label = f"{w.section or '(no heading)'}: place {', '.join(map(str, w.places))}"
    with st.expander(label + (" (ours)" if ours in w.places else ""), expanded=ours in w.places):
        old = "\n".join(lines[w.start:w.stop])
        texts.append(st.text_area("Text", old, key=f"text_{edition}_{w.start}", max_chars=20000,
                                  height=min(420, 90 + 30 * (w.stop - w.start)), label_visibility="collapsed"))
day2 = figures.edited(lines, parts, texts)
with st.expander("The whole text of the page, with your changes"):
    st.code("\n".join(day2), language=None, height=400, wrap_lines=True)
if changed := control.changes("\n".join(lines), "\n".join(day2)):
    ui.caption("Your changes", "- day 1, as on the website   + day 2")
    ui.diff(changed)

ready = control.claude_ready()
a, b, c = st.columns(3)
limit = a.number_input("Word match needed", 50, 100, 80, help="match.confidence in the YAML")
order = b.toggle("The place on the page stays the same", help="match.order in the YAML. Then the number of "
                 "places must stay the same too.")
claude = c.toggle("Ask Claude when the rules stop", disabled=not ready,
                  help="Costs money on the API key. Off: a doubt is held.")
a, b, _ = st.columns([1.4, 1, 1.6])
go = a.button("Run the engine on the changed text", type="primary", width="stretch", icon=":material/play_arrow:")
b.button("Undo my changes", width="stretch", icon=":material/undo:", on_click=fresh, disabled=not changed)
if go:
    with st.spinner("The engine reads day 1, then day 2"):
        S.fig_result = figures.test({**form, "day1": lines, "day2": day2, "place": ours, "order": order,
                                     "confidence": int(limit), "claude": claude})
        S.fig_result["asked"] = (day2, ours)

# ----------------------------------------------------------------- 4. the result
r = S.get("fig_result")
if r is None:
    st.stop()
ui.section("4. What the engine decided")
if "error" in r:
    ui.banner("bad", "The test did not run", r["error"])
    st.stop()
if r["asked"] != (day2, ours):
    st.caption("You changed something after this result. Run again.")

second, need = r["second"], r["limits"]
today = sorted(r["today"], key=lambda p: -p["score"])
if second["published"]:
    ui.banner("good", f"Taken: {', '.join(second['values'])}",
              "Claude confirmed it." if second["claude"] else "All checks passed. Claude was not needed.")
elif not today:
    ui.banner("bad", "Held, nothing was taken", "The name with a figure is no longer on the page.")
else:
    ui.banner("bad", f"Held, nothing was taken. The best place says {today[0]['value']}",
              "Claude was asked and did not confirm a figure." if second["claude"] else
              "The name and a figure are there, but it is not certain that it is ours. Claude would be asked now.")
ui.caption("Day 1, the figure we want", f"{r['last']['value']}: {r['last']['sentence'] or r['last']['name']}")


def verdict(ok: bool, text: str) -> ui.Html:
    return ui.tag(("Passed: " if ok else "Stopped: ") + text, "good" if ok else "bad")


def meaning(p: dict) -> str:
    return ("table row" if not p["text"] else "not installed" if p["meaning"] is None
            else verdict(p["topic_ok"], f"{p['meaning']:.0f}"))


def turned(p: dict) -> str:
    return ("table row" if not p["text"] else verdict(p["swap_ok"], "none") if p["swap_ok"]
            else verdict(False, f"{', '.join(p['lost'])} → {', '.join(p['came'])}"))


if today:
    ui.table(["Place", "Figure", "Text on day 2", f"1. Meaning, {need['meaning']} needed", "2. Turned words",
              f"3. Word match, {need['score']} needed"], [
        (str(p["position"]), p["value"], p["sentence"] or f"{p['name']} (table, {p['heading']})", meaning(p),
         turned(p), verdict(p["score"] >= need["score"], f"{p['score']:.0f}")) for p in today])
st.caption("A figure is taken only when all three pass. "
           + ("The place and the number of places must also be the same as on day 1. " if order else
              f"It must also be {need['lead']} points ahead of the next different figure. ")
           + "Otherwise Claude is asked; without Claude the data is held. For table rows only the word match counts.")
if messages := [*second["notes"], *(re.sub(r" To decide yourself.*", "", i) for i in second["issues"])]:
    with st.expander("What the engine wrote"):
        for m in messages:
            st.text(m)
st.caption("Only for testing. Your sources and their output are not touched; the files are in data/figure_test.")

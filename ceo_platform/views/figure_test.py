import streamlit as st

from components import flow, ui
from services import control, figures

ui.head("Capture engine", "Single Figure Test",
        "Open a real page and see every place where the name stands with a figure. Change the text as the "
        "website could change it tomorrow, and the real engine decides whether the figure is still ours.")

S = st.session_state
FIRST = next(iter(figures.PAGES))
for k, v in zip(("fig_url", "fig_name", "fig_others", "fig_own"), (*figures.PAGES[FIRST], "")):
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
    ui.section("How the engine decides", "the same seven stages every day")
    flow.show()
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
         [(str(n), p.section or "(no heading)", ui.marked(p.text, page["name"], p.value), p.value) for n, p in enumerate(places, 1)])
ours = st.selectbox("Which place is the figure we want?", range(1, len(places) + 1), key=f"ours_{edition}",
                    format_func=lambda n: f"Place {n}: {places[n - 1].value}, {places[n - 1].text[:110]}")

# ------------------------------------------------------------------- 3. the text
ui.section("3. Change the text", "this is the page of day 2; the website itself is not changed")
st.caption("One line is one sentence. '#' marks a heading, '| name | figure |' a table row. Change, add or "
           "delete lines.")
parts = figures.windows(places, lines)
parts.sort(key=lambda w: ours not in w.places)      # ours first


def box(w: figures.Window) -> str:
    return f"text_{edition}_{w.start}"


for w in parts:
    S.setdefault(box(w), "\n".join(lines[w.start:w.stop]))
    S[box(w)] = S[box(w)]


def change(w: figures.Window, at: int, new: str) -> None:
    """Our line in other words; the rest of its section as on the website."""
    text = [new if n == at else lines[n] for n in range(w.start, w.stop)]
    S[box(w)] = "\n".join(x for x in text if x)


place = places[ours - 1]
st.caption("Try what a website could do overnight with one click, or type below.")
for col, what in zip(st.columns(len(figures.TRIES)), figures.TRIES):
    new = figures.tried(place, lines[place.line], what)
    col.button(what, key=f"try_{what}", width="stretch", disabled=new is None,
               on_click=change, args=(parts[0], place.line, new))
texts = []
for w in parts:
    label = f"{w.section or '(no heading)'}: place {', '.join(map(str, w.places))}"
    with st.expander(label + (" (ours)" if ours in w.places else ""), expanded=ours in w.places):
        texts.append(st.text_area("Text", key=box(w), max_chars=20000,
                                  height=min(340, 60 + 27 * (w.stop - w.start)), label_visibility="collapsed"))
day2 = figures.edited(lines, parts, texts)
with st.expander("The whole text of the page, with your changes"):
    st.code("\n".join(day2), language=None, height=400, wrap_lines=True)
if changed := day2 != lines:
    ui.compare(lines, day2)

ready = control.claude_ready()
with st.expander("Rules of this website", icon=":material/tune:"):
    st.caption("Every website has its own rules in its YAML, under match. They are decided when the YAML is built.")
    a, b, c = st.columns(3)
    limit = a.number_input("Word match needed", 50, 100, 80, help="match.confidence")
    topic = b.number_input("Meaning needed", 30, 90, figures.LIMITS["meaning"], help="match.topic")
    read = c.number_input("Words around the figure", 20, 180, figures.LIMITS["words"],
                          help="match.words: so many are read for the meaning, the same number on both sides.")
    date = st.selectbox("Several figures with a date each: which one is ours?", list(figures.DATES),
                        help="match.period in the YAML, for text such as '6.27% in November, 6.09% in October'.")
    typed = st.text_area("Words of this website for the dictionary, for example  was: stood", key="fig_own",
                         max_chars=2000, height=90, help="match.turn_words. One line per meaning: a name from the "
                         "dictionary, or a new one, then the words with commas.")
    own, wrong = figures.own_words(typed, page["name"])
    if wrong:
        ui.banner("bad", "These words cannot be used", "; ".join(wrong))
a, b = st.columns(2)
order = a.toggle("The place on the page stays the same", help="match.order in the YAML. Then the number of "
                 "places must stay the same too.")
claude = b.toggle("Ask Claude when the rules stop", disabled=not ready,
                  help="Costs money on the API key. Off: a doubt is held.")
rules = {"own": own if not wrong else {}, "topic": int(topic), "read": int(read)}
a, b, _ = st.columns([1.4, 1, 1.6])
go = a.button("Run the engine on the changed text", type="primary", width="stretch", icon=":material/play_arrow:",
              disabled=bool(wrong))
b.button("Undo my changes", width="stretch", icon=":material/undo:", on_click=fresh, disabled=not changed)
if go:
    with st.spinner("The engine reads day 1, then day 2"):
        S.fig_result = figures.test({**form, "day1": lines, "day2": day2, "place": ours, "order": order,
                                     "confidence": int(limit), "claude": claude, "topic": int(topic),
                                     "words": int(read), "turn_words": own,
                                     "period": figures.DATES[date]})
        S.fig_runs = S.get("fig_runs", 0) + 1
        S.fig_result |= {"asked": (day2, ours, rules, limit, order, date), "rules": rules, "order": order, "with_claude": claude}

# ----------------------------------------------------------------- 4. the result
r = S.get("fig_result")
ui.section("4. How the engine decides", "" if r else "run it to see the numbers")
if r is None:
    flow.show(order=order, limit=int(limit), **rules)
    st.stop()
if "error" in r:
    ui.banner("bad", "The test did not run", r["error"])
    st.stop()
if r["asked"] != (day2, ours, rules, limit, order, date):
    st.caption("You changed something after this result. Run again.")

second = r["second"]
if second["published"]:
    ui.banner("good", f"Taken: {', '.join(second['values'])}",
              "Claude confirmed it." if second["claude"] else "All checks passed. Claude was not needed.")
elif not r["today"]:
    ui.banner("bad", "Held, nothing was taken", "The name with a figure is no longer on the page.")
else:
    best = max(r["today"], key=lambda p: p["score"])
    ui.banner("bad", f"Held, nothing was taken. The best place says {best['value']}",
              "Claude was asked and did not confirm a figure." if second["claude"] else
              "The name and a figure are there, but it is not certain that it is ours. "
              + ("" if r["with_claude"] else "Claude would be asked now."))
flow.show(S.fig_runs, r=r, order=r["order"], asked=r["with_claude"], **r["rules"])
st.caption("Only for testing. Your sources and their output are not touched; the files are in data/figure_test.")

import streamlit as st

from components import impact, ui
from components.player import demo
from data.scenarios import URL
from services import candidates

ui.head("Demonstration", "URL Auto-Fix",
        "A page or an API has a new address. The engine finds it, and proves that it holds "
        "the right data before it uses it.")
impact.problem(
    "Fund houses reorganise their websites. The old address then answers 'page not found', and "
    "the job fails until somebody finds the new one.",
    "It reads the links and scripts on the pages around the old address, opens the best one, and compares the "
    "content with the last good data. A guessed address is never used without this test.")


def found(play) -> None:
    ui.section("Addresses that the website offers", "each one was opened and tested")
    rows = candidates.examine(play)
    if not rows:
        ui.banner("plain", "No candidates", "The website did not answer, so there was nothing to "
                  "look at. The engine does not guess an address.")
        return
    ui.table(["Address", "Found as", "Name alike", "Columns", "Known records", "Verdict"], [
        (r["url"], r["text"], f"{r['likeness']:.0%}",
         f"{r['columns']} of {r['needed']}" if r["opens"] else "not opened",
         f"{r['known']:.0%}" if r["opens"] else "not opened",
         ui.tag("Other website, refused", "bad") if not r["allowed"] else
         ui.tag("Right data", "good") if r["fits"] else ui.tag("Other data", "warn"))
        for r in rows])
    st.caption("Name alike: words of the old address found in the new one. Known records: how many "
               "of yesterday's ISINs are there.")


demo(URL, "url", found)
impact.value("The data arrives on the same day, and nobody has to search a website for a link.",
             "Two pages that both fit, or a link to an unknown website, go to a person. When the "
             "website is only down, the settings stay as they are.")

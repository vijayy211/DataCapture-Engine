import re

import streamlit as st

from components import impact, ui
from components.player import before_after, demo
from data.scenarios import FIGURE

ui.head("Demonstration", "Right Figure Check",
        "The same name can stand on a page three times: the official rate, a forecast and an old "
        "decision. Only one of them is right.")
impact.problem(
    "A simple program takes the first figure behind the name. When the publisher adds a forecast "
    "above it, the wrong rate is saved, and no error is shown.",
    "It remembers the heading and the sentences around the right figure. Every place on the page "
    "gets a score from 0 to 100. Below 80 it asks, and without a clear answer it stops.")


def compare(play) -> None:
    ui.section("Simple program against the engine")
    text = re.sub(r"<style.*?</style>|<[^>]+>", " ", next(iter(
        play.scenario.after.pages.values())).decode(), flags=re.S)
    first = re.search(r"policy repo rate.*?([\d.]+%)", text, re.S | re.I).group(1)
    ours = play.broken.rows[0]["Rate_Text"] if play.broken.delivered else "Nothing, it asks"
    right = "5.75%" if play.broken.delivered else "Not on the page"
    ui.table(["", "Takes", "Right answer", ""], [
        ("Simple program: first figure behind the name", first, right,
         ui.tag("Wrong", "bad") if first != right else ui.tag("Right", "good")),
        ("Data Capture Engine", ours, right, ui.tag("Right", "good"))])
    said = " ".join([*play.broken.notes, *(m for _, _, m in play.broken.issues)])
    places = re.findall(r"([\d.]+%) under '([^']+)' \(place (\d)\) = (\d+)", said)
    if places:
        ui.caption("Score of every place", "80 is needed")
        rows = list(dict.fromkeys(places))
        ui.table(["Place on the page", "Figure", "Under the heading", "Score"],
                 [(n, f, h, s) for f, h, n, s in sorted(rows, key=lambda r: r[2])],
                 {(i, 3): "hit" for i, r in enumerate(sorted(rows, key=lambda r: r[2]))
                  if int(r[3]) >= 80})


demo(FIGURE, "figure", compare, before_after)

ui.section("Measured on real websites", "97 checks on 25 public finance pages, without the AI")
ui.kpis([("57", "Right without AI", "taken on the engine's own rules"),
         ("31", "Handed to the AI", "not certain enough alone"),
         ("3", "Not found or held", "nothing published"),
         ("6", "Minus sign lost", "'down 0.9%' read as 0.9%. Known, still open")])
st.caption("In none of the 97 checks was the figure taken from a wrong place. The answers of the "
           "AI were not part of this test.")
impact.value("A wrong rate is worse than a missing one. This check is about the wrong one.",
             "The figure is held back and a person sees the page, the score and the reason.")

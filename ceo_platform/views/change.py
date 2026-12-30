from components import impact, ui
from components.player import demo
from data.scenarios import STRUCTURE

ui.head("Demonstration", "Website Change Detection",
        "A redesign should not stop the data. A page that only looks the same should.")
impact.problem(
    "Programs that depend on the position of a button or table break with every redesign. The "
    "dangerous case is the page that still works but now shows something else.",
    "It looks for the table by its heading and columns, not by its position. After every run it "
    "compares the result with the last good one.")
demo(STRUCTURE, "change")
impact.value("A redesign that only moves things does not stop the data. Wrong data is stopped before it is "
             "saved.",
             "When the right table is not on the page, nothing is published, and a person gets the "
             "reason in plain words.")

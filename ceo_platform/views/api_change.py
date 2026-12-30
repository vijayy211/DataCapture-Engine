from components import impact, ui
from components.player import demo
from data.scenarios import API

ui.head("Demonstration", "API Change",
        "An API can answer without an error and still send something else than yesterday.")
impact.problem(
    "Publishers change their APIs without notice. The records move to another place, arrive in "
    "pages, or a maintenance page comes back with the status 'success'.",
    "It looks for the records by our field names, tests the new place on the real answer, and "
    "runs the same checks as every day.")
demo(API, "api")
ui.section("What happens when an API changes")
ui.table(["Change", "Today", "How"], [
    ("Records in another place", ui.tag("Automatic", "good"), "New place found and tested"),
    ("Fields renamed", ui.tag("Automatic", "good"), "See Header Auto-Fix"),
    ("New address or version", ui.tag("Automatic", "good"), "See URL Auto-Fix"),
    ("Numbers or dates written differently", ui.tag("Automatic", "good"), "No repair needed"),
    ("Records in pages", ui.tag("With a person", "warn"), "Too few records stop the data. The "
     "page by page reading is switched on by a person"),
    ("Login or key needed", ui.tag("Not automatic", "sim"), "Needs an agreement with the "
     "publisher"),
])
impact.value("A changed API does not mean a new program.",
             "An answer that is incomplete or not data at all is held back with a clear reason.")

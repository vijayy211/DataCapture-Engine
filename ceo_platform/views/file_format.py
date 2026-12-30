from components import impact, ui
from components.player import demo
from data.scenarios import FORMAT

ui.head("Demonstration", "File Format Adaptation",
        "The engine looks at the content of a file, not at its name.")
impact.problem(
    "Publishers switch between XLS, XLSX and CSV, add title rows, rename sheets, or send a web "
    "page that is only called Excel.",
    "It recognises the format from the first bytes, finds the row with the column names, and runs "
    "the same checks as every day.")
demo(FORMAT, "format")
ui.section("Which formats work")
ui.table(["Change", "Today", "How"], [
    ("XLS to XLSX", ui.tag("Automatic", "good"), "Recognised from the content"),
    ("HTML table named as Excel", ui.tag("Automatic", "good"), "Recognised from the content"),
    ("Title rows added, sheet renamed", ui.tag("Automatic", "good"),
     "New header row found and tested. The first sheet is used"),
    ("CSV to Excel", ui.tag("With approval", "warn"), "The type of a source is never changed "
     "without a person"),
    ("PDF", ui.tag("Not supported", "sim"), "Planned, needs its own reader and checks"),
])
impact.value("A new file format is a small event, not a project.",
             "A format that the engine cannot read is held back with a clear message.")

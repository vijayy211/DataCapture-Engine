# Control panel

The page to control the Data Capture Engine. It edits and shows; fetching, reading, checking, repairing
and publishing is done by the engine in `../src`. Every source in `../configs/sources` is in the panel.

## Start

Double-click `start.bat`. The first start installs the packages and takes a few minutes. The page opens at
http://localhost:8501. The folder must stay inside the project.

By hand, in this folder (Python 3.12):

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    streamlit run app.py

If `pip` reports a certificate error in the office network, add `--cert ..\corp-ca-bundle.pem`.
The engine itself needs its own `..\.venv`.

## Use

1. Choose the source.
2. Change the settings: add, change or remove a field, the address, the rules, or the whole file.
3. *Save and run the engine*.
4. See what the engine printed, what it changed in the YAML, and the output file.

| In the page | What happens |
|---|---|
| Save | The engine's own writer checks the YAML, keeps the old one in `../data/config_history`, writes the new one |
| Run the engine | `run.bat run <source>`, with the engine's Python and its `.env` |
| Approve, Reject | `run.bat approve <source>`, `run.bat reject <source>` |
| New Website, Check the form | writes `../register/<name>_ui.xlsx`, then `run.bat register <form> --check` |
| New Website, Register with Claude | the same without `--check` |
| Earlier versions | puts a file of `../data/config_history` back |

- The three switches at *Run* count for the runs started here. `.env` is not changed.
- *Claude may help* costs money on the API key, but only when fixed rules cannot settle it.
  Registering always uses Claude.
- One run at a time. It goes on when the page is closed.
- There is no sign-in. The page answers on this computer only; keep it so, because it changes real settings.

## Single Figure Test

For the case where the name and a figure are still on the page, but the text means something else: today
"the current repo rate is 5.50%", tomorrow "the repo rate was 4.90% one year ago".

1. *Open the website*: the engine reads the real page. You see every place with the name and a figure, by
   section. Choose the place that is ours.
2. Change the text of the page as the website could change it tomorrow: with one click, or by typing.
3. *Run the engine on the changed text*. Day 1 is the page as it was read, day 2 is your text. Checks:
   **meaning** 40 or more, no **turned words** (`is` became `was`), **word match** 80 or more
   (`match.confidence`). For table rows only the word match counts.

4. Follow the seven stages of the decision. Click a stage to see its rule and its numbers in this run.
   *Turned words* opens the two sets of words, the Venn diagram, the dictionary with its numbers, the count
   and the formula, with examples. *Word match* opens every weight.

*Rules of this website* holds what each YAML has of its own under `match`: `confidence`, `topic`, `words` and
`turn_words`, the words a site adds to the dictionary. For a new website Claude proposes them while the YAML
is built, from what is measured on the page.

If a check stops, Claude is asked. Without Claude the data is held. Rules: `../docs/ARCHITECTURE.md`, 6.
The engine gets both days as text rebuilt from the page, without its design. The files are in
`../data/figure_test`, the real sources are not touched.

## Folders

    app.py            menu and start
    views/            the four pages
    components/       layout, the display of a run, flow.py: the seven stages (with labs.py and assets/flow.html)
    services/         control.py: edits the settings files, starts the engine;
                      figures.py, page_text.py, figure_test.py: the single figure test
    assets/           logo and styles
    presentation/     presentation for management, one file, also a page of the app
    parked/           an early demo, not used
    tests/            python -m pytest tests   (on a copy, no key, no internet)

The demo pages with sample websites were removed. They are in git, commit `5310c0a`.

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

## Folders

    app.py            menu and start
    views/            the two pages
    components/       layout, and the display of a run
    services/         control.py: edits the settings files, starts the engine
    assets/           logo and styles
    presentation/     presentation for management, one file
    parked/           an early demo, not used
    tests/            python -m pytest tests   (on a copy, no key, no internet)

The demo pages with sample websites were removed. They are in git, commit `5310c0a`.

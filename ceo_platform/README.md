# Demo platform for management

Shows what the Data Capture Engine does when a financial website or its API changes. Two ways:

- **Real websites (live)**: SBI and AMFI, read at that moment. Needs the internet.
- **Made-up websites (offline)**: every kind of change, the same result every time.

No key is needed. The engine behind it is the real one in `../src`.

| | |
|---|---|
| Interactive demo | `app.py` |
| Presentation (one file, can be printed) | `presentation/executive_presentation.html` |

## Start

Double-click `start.bat`. The first start installs the packages and takes a few minutes.

Or by hand, in this folder (Python 3.12):

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    streamlit run app.py

The page opens at http://localhost:8501. If `pip` reports a certificate error in the office network,
add `--cert ..\corp-ca-bundle.pem`.

The folder must stay inside the project, because it uses `../src`.

## Ten minutes for the CEO

1. **Executive Overview**: what exists, and what is real here.
2. **URL Auto-Fix**, *Real websites (live)*, "SBI: outdated page address", *Run full demo*: found on
   the real SBI website, about 20 seconds. Without internet: *Made-up websites (offline)*, "The page
   moved to a new address".
3. **Header Auto-Fix**, *Made-up websites (offline)*, "One column became two", *Run full demo*: the engine stops. Choose *NAV Direct
   Plan* and show the +6.1%, then approve *NAV Regular Plan*.
4. **API Change**, "The records moved deeper into the answer", *Run full demo*: the same for an API.
5. **Right Figure Check**: a simple program takes the forecast, the engine takes the official rate.
6. **Business Value and Roadmap**: enter your own numbers, then the decision on the pilot.

Run the live demos once shortly before the meeting: menus and scripts are then kept for ten minutes
and the search is faster. AMFI refuses many requests in a short time, so do not repeat it endlessly.

Before the next meeting: *Reset all demos* in the menu on the left.

## Real and simulated

| Part | |
|---|---|
| Reading, mapping, checks, repair, 95% rule, settings files, log | **Real**: `pipeline.run_source` of the engine |
| SBI and AMFI demos | **Real** websites and figures. Only the outdated setting is ours (`data/live.py`) |
| Other websites, companies, figures | Made up (`data/demo_data.py`) |
| AI | Stand-in with fixed rules (`services/assistant.py`). It says nothing about how good Claude is |
| Registration | Structure found by rules of the demo. Settings, checks and test runs are the engine's |
| Approval screen, exception list | Demo only. The engine holds such a case, but has no screen |
| Schedule, SQL Server, Azure, Databricks, alerts | Not built. Shown as proposed |
| "One month with 40 sources" | Simulated, marked on the page |

## Folders

    app.py            menu and start
    views/            one file per page
    components/       layout, and the player that all website demos share
    data/             made-up websites and the scenarios
    services/         bridge to the engine, stand-in for the AI, registration, quality
    assets/           logo and styles
    presentation/     the presentation
    parked/           the earlier version of the demo, with Excel, CSV and PDF. Not used now
    tests/            every scenario, every page, every button
    runtime/          created by the demo, can be deleted

A demo writes to `runtime/` only, never to `../configs` or `../data`.

A new scenario is one entry in `data/scenarios.py`. Tests: `python -m pytest tests`

## Towards production

1. Choose 10 to 15 pilot sources and check their terms of use.
2. Write the checked records to SQL Server (staging tables first).
3. Start the sources by a scheduler; the engine already returns exit code 1 on a failure.
4. Send an alert when a case is held.
5. Build the approval screen with sign-in and roles. `services/play.py` shows the steps.
6. Run next to the present process, and measure: solved alone, wrong repairs, hours per case.

@echo off
REM Config-driven web data capture.
REM   run.bat list                    configured sources
REM   run.bat check                   load + validate every config (use in CI)
REM   run.bat doctor                  environment self-check
REM   run.bat run                     run every enabled source
REM   run.bat run <source>            run one source
REM   run.bat run <source> direct     force a fetcher (direct | zyte)
REM
REM   ---- COPY-PASTE: run each site -----------------------------------------
REM
REM   .\run.bat run amfi_sif_ter
REM   .\run.bat run rbi_current_rates
REM   .\run.bat run taurus_aaum_download
REM   .\run.bat run cams_idcw
REM
REM   All of them at once:
REM   .\run.bat run
REM
REM   ---- THE FOUR POC SOURCES, one per shape -------------------------------
REM
REM   run.bat run amfi_sif_ter          an API (JSON). direct, ~0.1s, 870 rows
REM   run.bat run rbi_current_rates     text only: page -> Markdown -> regex,
REM                                     no selectors at all. ~2s, 29 rows
REM   run.bat run cams_idcw             selectors NAVIGATE, text+regex EXTRACTS.
REM                                     Opens a real Chrome, ~30s, 6 rows
REM   run.bat run taurus_aaum_download  one selector finds this month's .xls,
REM                                     engine downloads it. ~2s, 75 rows
REM
REM   Every run also writes data\capture\<source>.md -- the whole page as
REM   text, each line marked taken or skipped. Read that before blaming a
REM   row_pattern. The run prints the path.
REM   ------------------------------------------------------------------------
REM   ---- ADD A NEW WEBSITE, no code -----------------------------------------
REM   Copy register\TEMPLATE.xlsx, fill the copy, then:
REM   run.bat register my_site.xlsx --check     is the form complete? free
REM   run.bat register my_site.xlsx             Claude builds, tests, registers
REM   run.bat register my_site.xlsx --replace   build it again after a change
REM   ------------------------------------------------------------------------
REM   run.bat approvals               config changes awaiting sign-off
REM   run.bat approve <source>        accept a proposed change AND write the YAML
REM   run.bat reject <source>         discard it
REM   run.bat prompt <source>         show the brief the LLM would get
REM   ---- THE THREE DEMOS, see docs\DEMO.md ----------------------------------
REM   run.bat demo-ceo                the whole story in 6 steps, for an audience
REM   run.bat demo-register sentence  Claude agents register a new website, live
REM   run.bat demo-sites              3 small websites that change, page by page
REM   Add no-llm to demo-ceo or demo-sites: free, shows where it would stop
REM   ------------------------------------------------------------------------
REM   run.bat install-semantic        optional, once: meaning search for renamed rows
REM   run.bat ca-bundle               rebuild the corporate CA bundle
REM   run.bat test                    unit tests
setlocal
set "PY=%~dp0.venv\Scripts\python.exe"
set "PYTHONPATH=%~dp0src"
cd /d "%~dp0"
if /i "%~1"=="ca-bundle" goto :cabundle
if /i "%~1"=="test" goto :test
if /i "%~1"=="run"  goto :run
if /i "%~1"=="demo-sites" goto :demosites
if /i "%~1"=="demo-ceo" goto :democeo
if /i "%~1"=="install-semantic" goto :semantic
if /i "%~1"=="demo-register" goto :demoregister
"%PY%" -m datacapture.cli %*
goto :eof
:run
if "%~3"=="" ("%PY%" -m datacapture.cli run %2) else ("%PY%" -m datacapture.cli run %2 --fetcher %3)
goto :eof
:cabundle
"%PY%" scripts\build_ca_bundle.py
goto :eof

:demosites
"%PY%" demo_single_figure\run_demo.py %2 %3 %4 %5
goto :eof

:demoregister
"%PY%" scripts\demo_register.py %2
goto :eof

:democeo
"%PY%" scripts\demo_ceo.py %2 %3
goto :eof

:semantic
"%PY%" scripts\install_semantic.py
goto :eof

:test
REM Test files go inside the project, not to %TEMP%. pytest empties this folder
REM at the start of every run.
if not exist data mkdir data
"%PY%" -m pytest -q --basetemp=data\test_tmp
goto :eof

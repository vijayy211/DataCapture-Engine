# Web Data Capture Engine

It reads rates, NAVs and other figures from public websites, APIs and Excel files, and writes them to a
file. Each website has one small settings file (YAML). When a website changes, AI agents (Claude) help.
When nobody is sure, nothing is published.

## Index: what is where

| I want to | Open |
|---|---|
| **understand it**: architecture, workflow, every rule | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| **know how the AI agents work** and where they are built | [docs/ARCHITECTURE.md, section 9](docs/ARCHITECTURE.md#9-ai-agents) |
| **run it** every day, read alerts, solve problems | [docs/RUNBOOK.md](docs/RUNBOOK.md) |
| **register a new website**, step by step | [docs/RUNBOOK.md, section 4](docs/RUNBOOK.md#4-register-a-new-website) |
| **give a demo**: what to show, what to say, questions | [docs/DEMO.md](docs/DEMO.md) |
| **show it to somebody**: decision trees on 3 pages, to print | [docs/POC_OVERVIEW.html](docs/POC_OVERVIEW.html) |
| look up one YAML key | [configs/YAML_GUIDE.md](configs/YAML_GUIDE.md) |

## Quick start

```powershell
cd C:\S2\Git\Production\DataCapture-Engine
.\run.bat doctor                      is this computer ready?
.\run.bat run rbi_current_rates       run one website
.\run.bat run                         run all of them
```

A new website: copy `register\TEMPLATE.xlsx`, fill it, then `.\run.bat register my_site.xlsx`. No code.

## Folders

| Folder | What is in it |
|---|---|
| `configs/sources/` | one YAML per website: AMFI, RBI, Taurus, CAMS |
| `register/` | the form for a new website, and four filled examples |
| `data/output/` | the published files |
| `data/` (rest) | memory of the last run, held rows, log, old YAMLs. See the runbook before you delete |
| `src/datacapture/` | the engine; the agents are in `agents/`, `repair/` and `llm/` |
| `samples/` | two test pages and three YAMLs to copy from |
| `demo_platform/` | the control panel in the browser, open it with `demo_platform\start.bat` |
| `scripts/` | the demos, and helper scripts |
| `tests/` | the tests, `.\run.bat test` |
| `archive/` | backups and removed files |

## Status

Proof of concept, working on four live sources (27 December 2026). Not built yet: email alerts, database,
daily schedule. The full list: [docs/RUNBOOK.md, section 12](docs/RUNBOOK.md#12-before-production).

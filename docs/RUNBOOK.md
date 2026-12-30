# Runbook: use it every day, add a website, solve problems

How it works inside is in [ARCHITECTURE.md](ARCHITECTURE.md), demos are in [DEMO.md](DEMO.md).

## Contents

| | Section | Use it when |
|---|---|---|
| 1 | [First time on a computer](#1-first-time-on-a-computer) | nothing has run yet |
| 2 | [Commands](#2-commands) | you need a command |
| 3 | [Read the result](#3-read-the-result) | a run is finished |
| 4 | [**Register a new website**](#4-register-a-new-website) | a new site is wanted |
| 5 | [Alerts](#5-alerts) | a run printed a code |
| 6 | [Approve a change](#6-approve-a-change) | `held_for_approval` |
| 7 | [You must decide: MATCH_UNSURE](#7-you-must-decide-match_unsure) | nobody knows which figure is ours |
| 8 | [Change a YAML by hand](#8-change-a-yaml-by-hand) | you want to edit or undo |
| 9 | [Settings in .env](#9-settings-in-env) | keys, limits, AI on or off |
| 10 | [Which fetcher](#10-which-fetcher) | a site blocks us or needs a browser |
| 11 | [Troubleshooting](#11-troubleshooting) | errors, certificates |
| 12 | [Before production](#12-before-production) | the open list |

All commands are typed in the project folder:

```powershell
cd C:\S2\Git\Production\DataCapture-Engine
```

## 1. First time on a computer

1. Copy `.env.example` to `.env` and fill in the keys (section 9). Never share `.env`.
2. `.\run.bat doctor` checks Python, YAMLs, fetchers and certificates.
3. `.\run.bat check` loads every YAML.
4. `.\run.bat run rbi_current_rates` reads the live RBI site.

## 2. Commands

| Command | What it does |
|---|---|
| `.\run.bat run` | runs every enabled source |
| `.\run.bat run <source>` | runs one |
| `.\run.bat run <source> zyte` | the same, with this fetcher |
| `.\run.bat list` | the sources |
| `.\run.bat check` | loads every YAML and shows mistakes |
| `.\run.bat doctor` | checks the computer |
| `.\run.bat register <form.xlsx>` | adds a website (section 4) |
| `.\run.bat approvals` | changes that wait for a person |
| `.\run.bat approve <source>` | accepts the change and writes the YAML |
| `.\run.bat reject <source>` | throws it away |
| `.\run.bat prompt <source>` | shows the question the AI would get about a renamed column |
| `.\run.bat ca-bundle` | builds the certificate file again |
| `.\run.bat install-semantic` | optional: the meaning model. Stops text about another topic, suggests renamed rows |
| `.\run.bat test` | the tests, no network |
| `.\run.bat demo-ceo`, `demo-register`, `demo-sites` | see [DEMO.md](DEMO.md) |

The exit code is `1` when a source failed or was held. A scheduler can use that.

**The sources today**

| Source | Kind | Result |
|---|---|---|
| `amfi_sif_ter` | API | 1,013 rows, 27 December 2026 |
| `rbi_current_rates` | web page, single figures | 29 rows, 27 December 2026 |
| `taurus_aaum_download` | Excel file behind a link that changes every month | 75 rows, 27 December 2026 |
| `cams_idcw` | page with clicks; opens Chrome, about 30 seconds | 6 rows, 23 December 2026 |

## 3. Read the result

```
outcome : published
rows    : 29
output  : ...\data\output\rbi_current_rates.csv
capture : ...\data\capture\rbi_current_rates.md
```

| Outcome | Meaning | What to do |
|---|---|---|
| `published` | fine | nothing |
| `held_for_approval` | published after a repair, the YAML change waits | section 6 |
| `held_for_ops` | **not** published, rows are in `data\quarantine\` | read the alert, section 5 |
| `fetch_failed` | the page did not come | section 11 |

**What did it see?** Open `data\capture\<source>.md`. It holds the whole page as text. `>>` marks a line
that was taken, `HH` the header of a table, and it says why others were not.

**Do not delete** `data\memory\`, `data\last_good\` and `data\fix_log.jsonl`. Without the memory the next run
is a first run, with nothing to compare. `data\demo\`, `data\capture\` and `data\test_tmp\` may be deleted.

## 4. Register a new website

No code. Claude must be on (section 9). Costs about $0.20.

**Step 1. Copy the form.** `register\TEMPLATE.xlsx` to, say, `register\my_site.xlsx`. Filled examples are in
`register\examples\`:

| Your data | Look at |
|---|---|
| an API | `example_api.xlsx` |
| a table with a header | `example_table.xlsx` |
| single figures in rows | `example_single_figures.xlsx` |
| single figures in sentences | `example_sentence.xlsx` |

**Step 2. Fill it.** Three answers are a must: name, link, and **what data you want**. Write that last one
as you would explain it to a colleague: *"The current policy repo rate of India. Not a forecast, not
last year's."* The agents work by it, now and later. It is kept in the YAML as `data_requirement`.

| Sheet | Fill |
|---|---|
| 1 Website | the three must answers; leave the rest when you do not know |
| 2 Columns | one line per output column. A value you see today helps, the result is checked against it |
| 3 Steps | only when you must click or choose something first |

Never write a password or key in the form. Put it in `.env` as `SRC_...` and write `{env:SRC_...}`.

**Step 3. Check the form.** Free, no AI:

```powershell
.\run.bat register my_site.xlsx --check
```

**Step 4. Register.** One to three minutes in our tests:

```powershell
.\run.bat register my_site.xlsx
```

You see the agents work: the **builder** opens the site, writes a YAML and tests it; the **reviewer** compares
the data with your form; then two runs without AI. Only if all pass is the YAML saved in
`configs\sources\`.

**Step 5. Compare the first output with the website yourself.** The engine follows this first answer
from now on.

**Step 6. Every day after that:**

```powershell
.\run.bat run my_site
```

| It says | Do this |
|---|---|
| `NOT REGISTERED` | read the reason. Usually one more sentence under "What data do you want" solves it. The last YAML is in `data\drafts\` |
| `is registered already` | another short name, or `--replace` |
| the site has changed completely | `.\run.bat register my_site.xlsx --replace`. The old YAML stays until the new one has passed |

Not possible: pages behind a login or captcha, and PDF files.

## 5. Alerts

**Nothing was published:**

| Code | Means | What to do |
|---|---|---|
| `MATCH_UNSURE` | a name is in several places, or gone, and nobody is sure | section 7 |
| `NOT_THE_SAME_DATA` | it ran, but looks like other data (forecast, previous day) | compare with the site, see below |
| `REPAIR_NEEDS_REVIEW` | Claude was below 95%, or its repair disagrees with the last file | section 6 |
| `TABLE_NOT_FOUND` | no table has our columns, or several do | often `parse.heading` |
| `FIELD_MISSING`, `FIELD_MISSING_REQUIRED` | a column was not found | the site renamed it |
| `REQUIRED_NULL`, `NULL_RATIO_HIGH` | too many empty cells | the site published half, or renamed a field |
| `ROW_COUNT_LOW` | fewer rows than `min_rows` | often not published yet |
| `NAVIGATION_PRODUCED_NOTHING` | the clicks ran, but no data came | first check the clicks under `fetch.navigate` |
| `REPAIR_FAILED` | no known name or pattern fits the missing column | see the other alert next to it |
| `HEAL_FAILED` | the repairer found nothing that works, the reason follows | correct the YAML, or wait if the site is down |
| `FETCH_FAILED` | no usable answer from the site | section 11 |

**Published, please read:**

| Code | Means | What to do |
|---|---|---|
| `CONFIG_AUTO_UPDATED` | the YAML healed itself | nothing; the old one is in `data\config_history\` |
| `CONFIG_CHANGE_PENDING` | a repair was used, the YAML waits | section 6 |
| `SOURCE_DISABLED` | more than 10 YAML changes in 30 days: switched off | look at the site, then set `enabled: true`; for single figures think about `llm_dependency: high` |
| `SOURCE_UNSTABLE` | the same, but the YAML could not be written | set `enabled: false` yourself |
| `MATCH_CHANGED` | a row was renamed, new, gone, or chosen by Claude | compare once |
| `PAGE_CHANGED` | the site changed a little | read it once |
| `TABLE_CHECK` | a value was unreadable, or rows were left out | open `data\capture\<source>.md` |
| `DUPLICATE_KEY`, `OUT_OF_RANGE`, `ROW_COUNT_HIGH` | odd values from the site | check once |
| `CONFIG_WRITE_FAILED` | the repair works, but the YAML could not be written | is the file open somewhere? |
| `CAPTURE_NOT_WRITTEN` | the report in `data\capture\` is missing | is it open in another program? |
| `FETCHER_FELL_BACK` | the free way failed, the paid one was used | is the site blocking us? |

**`NOT_THE_SAME_DATA`, but the data is right:** delete `data\memory\<source>.page.json` and run again. The engine
learns the page anew, so check that output. For a list with new entries every day, set
`compare: { same_records: false }` in the YAML.

## 6. Approve a change

```powershell
.\run.bat approvals
```

It shows the change, the reason and sample values. Do the samples look like that column? Then:

```powershell
.\run.bat approve <source>
```

The YAML is written, the old name stays as a synonym, and the old file goes to `data\config_history\`.
`.\run.bat reject <source>` leaves everything as it is.

## 7. You must decide: MATCH_UNSURE

Open the website, look at the options in the alert, add **one** line to `match:` in the YAML and run again:

```yaml
match:
  under:   { "Policy Repo Rate": "Policy Rates" }          # same name twice: use this heading
  aliases: { "RBI Key Lending Rate": "Policy Repo Rate" }  # new name: our old name
```

If the old row is really gone and the new one is something else, delete `data\memory\<source>.json` and
check the next output.

## 8. Change a YAML by hand

Every key is explained in [../configs/YAML_GUIDE.md](../configs/YAML_GUIDE.md).

1. Edit `configs\sources\<source>.yaml`. For a new one, copy the one most like it, or a file from `samples\`.
2. `.\run.bat check`
3. `.\run.bat run <source>`, then read `data\capture\<source>.md`.

| You want | Change |
|---|---|
| Claude is asked too often | lower `match.confidence` a little |
| a wrong place was taken | raise `match.confidence` |
| the places on the page move | `match.order: false` |
| the text is new every day | `llm_dependency: high` |
| a known new column name | add it to that field's `synonyms` |
| stop a source for now | `enabled: false` |
| Claude must never see this source | `heal: { enabled: false }` |
| warn at strange values | `validation.numeric_ranges`, with limits the business has named |

**Undo:** copy the file back from `data\config_history\`.

Tips: look at the real page first, never at the column names of another program. Is the table filled from
an API? The browser's Network tab shows it, and an API changes less often than a page.

## 9. Settings in .env

| Setting | Meaning |
|---|---|
| `LLM_ENABLED`, `ANTHROPIC_API_KEY` | AI on, and the key. Without them normal runs work; repairs, registering and `high` do not |
| `LLM_MODEL` | `claude-opus-5-6` |
| `DC_AUTO_APPLY` | `true`: a tested repair is written to the YAML. `false`: it waits for `approve` |
| `DC_AUTO_APPLY_MIN_CONFIDENCE` | how sure Claude must be for that |
| `LLM_PICK_MIN_CONFIDENCE=0.95` | how sure Claude must be about data. Lower means fewer stops and more risk |
| `LLM_MAX_CALLS_PER_DAY=6` | AI calls per source and day |
| `LLM_AGENT_MAX_STEPS=12`, `REGISTER_MAX_STEPS=40` | steps of an agent |
| `REGISTER_MAX_CALLS_PER_DAY=12` | AI calls per new source and day |
| `MAX_YAML_CHANGES=10` | more changes in 30 days switch a source off; 0 = no limit |
| `ZYTE_API_KEY` | the paid fetcher |
| `SEMANTIC_SEARCH` | `off`: no topic check in running text, and names are compared by their letters only |

`doctor` shows whether the AI is on. **What leaves this computer:** the YAML, a trimmed copy of the page and a few
rows go to the Claude API. Never put a password in a YAML.

`install-semantic` needs `huggingface.co`, which the office firewall blocked on 25 December 2026. Then put
`model.onnx`, `tokenizer.json`, `tokenizer_config.json`, `special_tokens_map.json` and `config.json` into
`models/all-MiniLM-L6-v2/` by hand and run it again. The engine also works without the model.

## 10. Which fetcher

| Fetcher | Use | Cost |
|---|---|---|
| `direct` | always try it first | free |
| `zyte` | the site blocks us | per page |
| `zyte` with `render: true` | the page is built by JavaScript | per page, more |
| `selenium` | you must click or choose first | free, slow |
| `download` | the data is a file behind a link | free |

```yaml
fetch:
  fetcher: direct
  fallback: [zyte]              # only when direct fails; reported as FETCHER_FELL_BACK
  fallback_min_bytes: 1024      # a block page often comes as "200 OK" with little text
```

## 11. Troubleshooting

| You see | Reason | What to do |
|---|---|---|
| `403`, "Access Denied" | the site blocks us | `fetcher: zyte` |
| Zyte says 200, but it is the site's home page | a header is missing | add `Referer` or `Accept` under `fetch.headers` |
| `ROW_COUNT_LOW` with an empty answer | not published yet | `date_offset_days` or `window_days` |
| `ProxyError`, `RemoteDisconnected` | the office proxy cut the line | it retries; if it stays, lower `pagination.default_size` |
| `path 'x' not found. Available: [...]` | the list moved inside the API answer | set `parse.root` to one of those |
| `not a recognised spreadsheet` | neither Excel nor HTML | open the file by hand |
| `CERTIFICATE_VERIFY_FAILED` | see below | `.\run.bat doctor` |

**Certificates.** The office firewall signs every HTTPS connection again. `doctor` names the reason for each site:

| `doctor` says | Do this |
|---|---|
| `certificate verifies` | nothing |
| `signed by a root this bundle does not carry` | `.\run.bat ca-bundle`, then run again |
| `signed by the firewall's UnTrust CA` | the firewall does not trust that site: ask the network team, or use `zyte` |

Never solve it with `verify=False`: then any false certificate would be accepted. On 22 December 2026 all
feeds stopped because the office changed its firewall; `ca-bundle` brought most back, and AMFI needed Zyte.

## 12. Before production

- [ ] Email alerts (`EmailNotifier.notify`); today alerts are on the screen only
- [ ] Server and daily schedule; alert on exit code 1
- [ ] Some weeks next to the current process, comparing both outputs
- [ ] Legal: terms of each website. IT: sending page text to the AI
- [ ] Writing to the database; today the output is CSV, Excel or JSON
- [ ] Network team: allow `amfiindia.com`, then Zyte is not needed there
- [ ] Business: real limits for `numeric_ranges`; the AMFI ones are placeholders
- [ ] Business: which AMC and scheme for CAMS; today it is one of each
- [ ] A backup of `data\fix_log.jsonl` and `data\memory\`
- [ ] Decide whether repaired data is published at once (`--hold-repaired` holds it)

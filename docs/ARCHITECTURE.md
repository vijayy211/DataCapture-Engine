# Architecture and workflow

How the engine turns a website into a data file, which rule decides what, and where the AI
agents are. Commands are in [RUNBOOK.md](RUNBOOK.md), demos in [DEMO.md](DEMO.md).

## Contents

| | Section | Read it to learn |
|---|---|---|
| 1 | [In short](#1-in-short) | the idea in one minute |
| 2 | [The whole picture](#2-the-whole-picture) | registration and the daily run |
| 3 | [A daily run](#3-a-daily-run) | every step, as a tree |
| 4 | [Table or single figure](#4-table-or-single-figure) | the first question for every web page |
| 5 | [Table](#5-table) | header, end of the data, "is it still ours?" |
| 6 | [Single figure](#6-single-figure) | same name twice, `order`, `confidence`, the score |
| 7 | [New text every day](#7-new-text-every-day-llm_dependency-high) | `llm_dependency: high` |
| 8 | [Repairs](#8-repairs) | how a YAML heals, and when a source is switched off |
| 9 | [**AI agents**](#9-ai-agents) | which there are, where they are built, how they work |
| 10 | [Code map](#10-code-map) | folders, files, how to extend |
| 11 | [Design decisions](#11-design-decisions) | why it is built like this |
| 12 | [Limits and next steps](#12-limits-and-next-steps) | what it cannot do |

## 1. In short

- Each website has **one YAML file** in `configs/sources/`. The code is the same for all.
- On a normal day the engine reads the site by the rules in that file. **No AI is used.**
- When a site is new, or has changed, **AI agents** (Claude) look at it and answer. Plain code
  checks the answer and does the writing.
- When nobody is at least 95% sure, **nothing is published**. The old file stays, with an alert.

## 2. The whole picture

```
 ONCE PER WEBSITE                          EVERY DAY

 Excel form                                YAML ──▶ open the site
     │                                                  │
 BUILDER agent   writes and tests a YAML       find the data
     │                                                  │
 REVIEWER agent  compares data and form        check types, rows, empty cells
     │                                                  │
 2 runs without AI, both must pass             compare with the last good run
     │                                                  │
 YAML saved ───────────────────────────▶       ┌── all fine ──▶ PUBLISH   (no AI)
                                               │
                                               └── a doubt ──▶ AI agent
                                                                 │
                                                   95% sure ◀────┴────▶ less
                                                       │                  │
                                                   PUBLISH,          NOT published,
                                                   YAML updated      alert with reason
```

With `llm_dependency: high` Claude reads the page on every run, so there it is one proof run,
with Claude (section 7).

## 3. A daily run

Code: `src/datacapture/pipeline.py`.

```
Is enabled true?
├─ no ──▶ SKIPPED, also when the source is named in the command
└─ yes
   Did the page come?
   ├─ no ──▶ the site says "not here", or the address was edited?
   │         ├─ yes ─▶ repairer agent (section 8)
   │         └─ no ──▶ ALERT, the old file stays
   └─ yes
      Find the data: table (5) · single figure (6) · new text every day (7)
      │
      Are types, number of rows and empty cells right?
      ├─ no ──▶ high: HELD
      │         otherwise: free repair by synonyms, then AI (section 8)
      └─ yes
         Does it look like the last good run?          (not asked for high)
         ├─ no ──▶ reviewer agent, 95% sure it is ours? ─ no ─▶ repairer agent, else HELD
         └─ yes ─▶ PUBLISHED
```

**HELD** means: nothing is published, yesterday's file stays, an alert gives the reason.

| Outcome printed | Meaning |
|---|---|
| `published` | fine |
| `held_for_approval` | data published after a repair; the YAML change waits for a person |
| `held_for_ops` | not published, rows are in `data/quarantine/` |
| `fetch_failed` | the page did not come |

What is compared with the last good run (`validation/continuity.py`):

| Compared | The reviewer is asked when |
|---|---|
| Column names on the site | fewer than 60% are left |
| Heading | less than half alike; dates and numbers do not count |
| 2 lines above and 2 below | heading partly changed, and these are less than 30% alike |
| Kind of value in a column | it held numbers, now it holds dates |
| Records | fewer than 20% of the known ones are there |

## 4. Table or single figure

Decided once, when the YAML is written (`parse.shape`). APIs and Excel files do not need it:
they are always read by their column names.

| | `shape: table` | `shape: single` |
|---|---|---|
| The YAML names | the **header** | each **figure** |
| We want | everything below that header | only the values we named |
| Example | `Scheme, Code, NAV, Date` | `Policy Repo Rate`, `Bank Rate` |
| Found in | a table with a header | a row `name, value`, or a sentence |
| YAML to copy | `samples/sample_table.yaml` | `samples/sample_single.yaml`, `samples/sample_sentence.yaml` |

RBI looks like a table, but it has no header to search for. We name the figures, so it is
single figures.

## 5. Table

Code: `parsers/table_parser.py`.

```yaml
parse:
  shape: table
  heading: "Daily NAV"        # words of the heading above the right table, no date in it
fields:                       # source = the column name exactly as on the page
  - { target: "Scheme", source: "Scheme Name", required: true }
  - { target: "NAV", source: "NAV (Rs.)", type: decimal }
```

**Finding the header**

| Rule | Example |
|---|---|
| The header is the row with at least half of our column names, and at least two | `Scheme Name, NAV (Rs.), NAV Date` |
| Titles above it are passed over | `Daily NAV report` across the full width |
| A header of two rows becomes one name | `Expense Ratio (%)` over `Regular` is `Expense Ratio (%) Regular` |
| A merged cell counts for every row it covers | `Alpha AMC` once, for three schemes |
| Two columns with the same name get a number, so neither is taken by mistake | `NAV (1)`, `NAV (2)` |

**Choosing the table.** One table has the columns: take it. Several have them: `heading` decides.
Still several: if exactly one has every column, take it. Otherwise Claude is asked.

**Taking rows, and stopping**

| Rule | Example |
|---|---|
| Take rows while the values fit their `type` | `88.41`, `24-Dec-2026` |
| Skip titles, blank and hidden rows, totals, the header printed again | `Sub Total` |
| A value that does not fit: keep the row, leave the cell empty, alert `TABLE_CHECK` | `Suspended (note 1)` |
| Stop when no later row fits, or at another header | a footnote |
| A title and the header again with **new** records: the same table goes on | `Debt Schemes` |
| A title and the header again with the **same** records: another table | `Previous day` |

Always set `type`, it shows where the data ends. Always set `heading`, because a second table
may appear one day.

## 6. Single figure

Code: `mapping/places.py`, sentences in `parsers/sentence_parser.py`.

**The problem.** One day the page shows `Policy Repo Rate` twice: 20% in a highlights box and 5% in
the real table. Nothing is broken, but the wrong number could be published. So no figure is
taken by its name alone.

### Which value belongs to the name

In a row, the cell next to it. In a sentence, by `parse.sentences`:

```yaml
sentences:
  type: percent
  find:
    "Policy Rate": { occurrence: after, len: 20 }     # it was 4 words away: 4 x 5 = 20
```

Only in the same sentence, only on that side of the name, at most `len` words away, not past
another name of the YAML, and of the right type.

| Text | Result |
|---|---|
| **Policy rate** for Nov 2026 is **20%** | 20% |
| **20%** is the **policy rate** | 20% with `before`, nothing with `after` |
| **Policy rate** was discussed. Inflation is 7% | nothing, 7% is in another sentence |
| **Policy rate** raised from 5% to 20% | two places, AI decides |

### Which place is ours

Run once for each name.

```
A. Find every place with the name, or one of its aliases, that gives a value
   ├─ none ────▶ AI: does it have a new name?  ─ no ─▶ HELD
   └─ one or more
      │
      │   In running text, the place that is about to be taken must also be about the
      │   same topic: meaning 40 or more. Below that ──▶ row picker agent
      │   And no word that carries the meaning may be swapped for another, such as
      │   is ─▶ was. Otherwise ──▶ row picker agent, also with a high score
      │
B.    order: must the place be the same?
      │
      ├─ true ──▶ is the number of places the same as last time?
      │           ├─ no ──▶ row picker agent
      │           └─ yes ─▶ take today's 2nd, and let it pass every check: topic, swapped
      │                     words, and the score against last time's 2nd
      │                     Is the score at or above confidence?
      │                     ├─ yes ─▶ TAKE IT
      │                     └─ no ──▶ row picker agent
      │
      └─ false ─▶ the number on the page does not matter, the one in the sentence does
                  compare last time's right answer with EVERY place of today; where a
                  sentence has as many figures as ours had, only with the one in our turn
                  Is the highest score at or above confidence, and 20 ahead of
                  the next different value?
                  ├─ yes ─▶ TAKE IT
                  └─ no ──▶ row picker agent

Row picker: 95% sure? ─ yes ─▶ TAKE IT, new count and place go into the YAML
                      └ no ──▶ HELD
```

The score is always checked, also when there is only one place. Exceptions: the first run,
when there is nothing to compare with, and a heading that a person forced with `match.under`.

The value must also be of the same kind as before (percent, number, date). With several places a
rate must not have jumped by more than a quarter (at least 1). Otherwise the AI is asked.

### Two figures in one sentence

"Inflation increased **to** 6.27% in November **from** 6.09% in October": both read alike, for they have the same words
around them. So the engine remembers that ours was the 1st of 2 in its sentence. With `order: false` it looks for the
sentence first, wherever it stands, takes the 1st of 2 in it, and then does every check. When the sentence has
another number of figures than before, all of them compete, and that normally ends with Claude.

The order alone can be wrong: "increased **from** 6.09% **to** 6.27%" has the same words, and the 1st is now the old figure.
So the word directly before each figure is remembered too (currencies are left out). If ours now stands behind the word
that stood before another figure last time, Claude is asked, also with `order: true`.
Figures that change places without such a word ("6.27% in November, 6.09% in October") are not noticed by this.
For them there is `match.period`:

```
match.period: { enabled: true, keyword: latest }        latest | oldest | next | "November 2026"

1. every date in the sentence becomes a stretch of days          November -> 1 to 30 Nov 2026
2. each figure gets its date: behind it or before it; commas, `from`, `and` show whose it is
3. figures in one sentence, or in sentences that differ only in number and date: the wanted date is ours
4. a figure has no date, two dates overlap, ours is older than last time, or in the future ──▶ row picker agent
```

It is off without the key. The place (`order`) still finds the sentence, and every other check comes after it. The code is
`parsers/periods.py`, plain rules without AI. A month without a year takes the one that brings it within 3 months of
another date in the sentence; without any year it is the last such month that has begun.

Measured with `latest` on the same 22 pages: right and wrong sentences were taken exactly as often as without it. On the two
pages with two months in one sentence (inflation, unemployment), "to Y in October, X in November" gave the old figure 2 of 2 times
without it and the right one 2 of 2 times with it. The script is `data/_india/dated.py`.

| Measured on 31 December 2026, 22 live Indian pages, without Claude | `order: true` | `order: false` before | `order: false` now |
|---|---|---|---|
| Right sentence, changed in harmless ways: taken (198) | 162 | 87 | 141 |
| Another report added above or below: taken (44) | 4 | 24 | 38 |
| Wrong sentence taken (196, without `in Nepal`) | 2 | 2 | 2 |
| `to X from Y` became `from Y to X`: old figure taken (3) | 3, now 0 | 0 | 0 |

Real older versions, `order: false`: on 25 websites (97 days) Claude was asked 25 times instead of 31, on the Indian
pages (14 days) 3 times instead of 9. No wrong figure in both. The script is `data/_india/order.py`.

### The topic, first of all

`repo rate` may stand in a film review. So in running text the meaning model compares the heading and the
text around the place with last time's right text. Below `match.topic`, normally 40, it is about
something else: the words are not asked any more, the row picker agent decides.

The model drops what is behind 256 tokens (about 200 words) without a message. So it gets at most `match.words`, normally
140, the heading included: the name, the figure and what is between them in the middle, and the same number
of words before and after; when one side is shorter, the other may have more. Shorter texts are not cut.

| Text of today, measured on 29 December 2026 | Meaning |
|---|---|
| the same news in new words (4 examples) | 54 to 63 |
| the name in another topic: film, cricket, quiz, job (4) | 23 to 37 |
| the name in a company report, in a glossary | 46, 49 |
| a forecast in almost the same words | 81 |

The last lines show why it can only **stop** a place and never recommend one. 40 or more proves nothing:
the score below must still reach `confidence`. Without the model (`run.bat install-semantic`, `SEMANTIC_SEARCH`) this step is left out. Rows of a table have no sentence, so it is not used there.

### Swapped words

With the same heading, name and a close value, a score of 80 still lets about 3 words in 10 be replaced. This rule looks at which words changed.
A is the set of words of last time's sentence, B of today's, both without the 12 small words, numbers, dates and the name:

```
X     = the words both have
A - X = gone             B - X = new
U, V  = the dictionary numbers found in A - X and in B - X
        a number in both U and V is a synonym: it counts on neither side
m, n  = how many numbers are left in U and in V
gap   = |m - n| / max(|A - X|, |B - X|)      above 0.2, and more than one apart ──▶ goes on, no swap
share = min(m, n) / |A - X|                  above 0.2 ──▶ row picker agent
extra = numbers only V has, without the harmless lines `is`, `now`, `since`
                                             more than m ──▶ row picker agent
```

The dictionary (`TURN_GROUPS` in `mapping/alike.py`) holds the words that change what a sentence says. Words that
mean about the same share a number: 1 `is are`, 2 `was were`, 3 `now today latest`, 4 `yesterday ago previous`,
5 `will tomorrow next`, 6 `could expected forecast`, 8 `not never` and so on. To add a word
for every site, put it into its line; for one site, write it into its YAML as `match.turn_words`. The loader
refuses a word that is there already, so one word never has two numbers.
The limits are `MAX_TURNED` and `MAX_GAP` in the same file, the harmless lines are `HARMLESS`. A difference of one always counts as "about the same
number": otherwise `is` against `was ... ago` (1 and 2) would pass.

| Last time: The repo rate is 6% for all banks | A - X | B - X | m, n | share | |
|---|---|---|---|---|---|
| The repo rate **was** 6% for all banks | is | was | 1, 1 | 1/1 = 1.0 | AI |
| The repo rate **was** 6% for all banks one year **ago** | is | was, one, year, ago | 1, 2 | 1/1 = 1.0 | AI |
| The repo rate **stays** at 6% for all banks | is | stays | 1, 0 | 0 | goes on |
| The repo rate **was** 6% for **some lenders** | is, all, banks | was, some, lenders | 1, 1 | 1/3 = 0.33 | AI |
| The repo rate is **not** 6% for all banks | - | not | 0, 1 | 0 | AI: 1 word was added, extra 1 is more than m 0 |
| The repo rate **was not expected** at 6% for all banks | is | was, not, expected | 1, 3 | - | AI: extra 3 is more than m 1 |
| The repo rate is **now** 6% for all banks | - | now | 0, 1 | 0 | goes on: harmless |
| The repo rate is 6% for all banks **in Nepal** | - | nepal | 0, 0 | 0 | goes on: not in the dictionary |

- **Known limits:** a word that the dictionary does not have (`in Nepal`), a second one of a line that the sentence
  has already, and words that were only removed are not noticed here.
- The words of the name, and of its names in `match.aliases`, do not count.
- After Claude's answer today's sentence is remembered, so the same wording is free tomorrow.

Measured on 31 December 2026 on 22 live pages about Indian finance (GST, PPF, EPF, FD, toll, gold, silver, petrol,
inflation, GDP, SENSEX, rupee, CRR), our sentence changed in up to 20 ways, without Claude. Of 196 wrong sentences 55
were taken before the rule for added words and 2 after it; of 198 right ones 87 before and after. `in Nepal`
is not in these numbers. On 10 pages Claude was always asked then, mostly for two figures in one sentence; see above. The scripts are in `data/_india`.

Before the dictionary had numbers: measured on 62 sentences written for the test, 28 right and 34 wrong, with two wordings of last time's sentence. The
word score alone took 29 of the wrong ones, with this rule 11 to 21. Of the right ones 20 to 21 were taken without Claude.

### The score, 0 to 100

| Question | Points |
|---|---|
| Same heading? | 35 |
| Same surroundings? In a row: 2 names above and 2 below. In text: the sentence, and 2 before and 2 after | 35 |
| Same name? | 15 |
| Same place number? Only with `order: true` | 10 |
| Value close to last time? Only for percent and ratio | 5 |

The points are scaled to 100. Numbers, dates and weekdays in the text are ignored.
So are 12 small words that hardly ever change the meaning: `a an the in on at of for with into onto and`
(`SKIP_WORDS` in `mapping/alike.py`). They are stored, but not compared. A new word such as `today`, `last` or
`forecast` lowers the text part, because it can change the meaning.

**Example** (demo site 2, `order: false`, `confidence: 80`). Yesterday's right answer was 6.00%
under "Reserve Bank Decision":

| Today on the page | Score | |
|---|---|---|
| Reserve Bank Decision, 5.75% | **87** | taken, no AI |
| From Our Archive, 6.75% | 26 | |
| World News: Japan, 1.00% | 22 | |

### The parameters

| Parameter | Values | Default | Who decides |
|---|---|---|---|
| `match.order` | true, false, or one per name | true | the form or the builder agent |
| `match.confidence` | 50 to 100, or one per name; 60 to 95 in a new YAML | 80 | the builder agent estimates it for each site |
| `match.topic` | 30 to 90, or one per name; sentences only | 40 | the builder agent, for each site |
| `match.words` | 20 to 180, or one per name; sentences only | 140 | the builder agent, for each site |
| `match.turn_words` | words this site adds to the dictionary, `{ "was": ["stood"] }` | none | the builder agent, or a person |
| `match.period` | `{ enabled: true, keyword: latest }`, or one per name; keyword latest, oldest, next or a period; sentences only | off | the builder agent, or a person |
| `match.seen` | `"2 of 3"`: found 3 times, ours is the 2nd | `"1 of 1"` | the engine keeps it up to date |
| `match.count_by` | `value` (only places with a figure count) or `keyword` | value | the builder agent |
| `match.aliases` | new name on the site: our name | | the engine or a person |
| `match.under` | name: heading | | a person, when nobody is sure |
| `data_requirement` | your wish in plain words | | the form; only Claude reads it, no rule does |

`match.count` may still be written, but must say the same as `order`.

| Page | `order` | `confidence` |
|---|---|---|
| Fixed layout, only numbers change, such as RBI | true | 90 to 95 |
| Fixed sections, a few words change | true | 80 to 90 |
| Blocks that move, news | false | 70 to 90 |
| New text every time, no rule holds | `llm_dependency: high` | |

A new YAML must state `order` and `confidence` for every name, and for figures in sentences also `topic`, `words` and
`turn_words`. While it is built, `test_yaml` measures this page: the scores after typical changes, the meaning of the
other places, and the words that are not in the dictionary yet.

### What it remembers

After every publish, `data/memory/<source>.json` keeps for each figure: heading, surroundings,
place, value and its kind. Deleting it makes the next run a first run.

### Renames

`Policy Repo Rate` became `RBI Key Lending Rate`: similar names and the position on the page give up
to 3 candidates, and Claude decides. The output keeps the old name; the new one goes
into `match.aliases`. A score never decides a rename: "Fixed Reverse Repo Rate" and "Variable Reverse
Repo Rate" look alike and are different rates. `6.20% GS 2029` and `6.33% GS 2035` are two different bonds, so
the new one is published under its own name with a warning.

## 7. New text every day: `llm_dependency: high`

Code: `agents/reader.py`.

```
Find each name and its aliases
├─ a name is not there ─▶ HELD, no AI call. Add its new wording to match.aliases
└─ all there
   Take 5 lines above and 5 below each place
   One AI call: "what is the current figure for each name?"
   Does the figure stand in that text, and is the AI at least 95% sure?
   ├─ no ──▶ HELD
   └─ yes ─▶ types and rows right? ─ yes ─▶ PUBLISHED
```

| | low | high |
|---|---|---|
| Reads the page | rules | AI, on every run |
| Cost of a normal run | none | about $0.01 |
| Compares with yesterday | yes | no |
| May change the YAML | yes | never |
| Without a key | runs, only repairs stop | HELD |

Nothing is compared with yesterday, so `high` is weaker against a wrong but plausible figure. Use it
only where rules do not hold.

## 8. Repairs

| What changed | Who repairs it |
|---|---|
| Column renamed to a known or similar name | synonyms and patterns, free: `repair/synonym_repair.py` |
| Column renamed to something unknown | column matcher, one AI question: `repair/slm_repair.py` |
| Address, record list, row pattern, heading, link, click, side of a sentence | repairer agent: `repair/config_heal.py` |
| Site is down, times out or blocks us | nobody: the YAML is not wrong, so no AI is called |

```
A change is found
├─ it does not work on the live page, or less than 95% sure ─▶ HELD
└─ it works
   Is DC_AUTO_APPLY on?
   ├─ yes ─▶ PUBLISHED, YAML changed, the old one is in data/config_history
   └─ no ──▶ PUBLISHED, the YAML waits for run.bat approve
```

Also compared with the last published file: under half the rows, unknown keys or other values for the
same date hold the data.

**Too many changes.** More than 10 changes of one YAML in 30 days (`MAX_YAML_CHANGES`): today's file is
still published, then the engine writes `enabled: false` and sends the alert `SOURCE_DISABLED`. Your
own edits are not counted. After you set `enabled: true` again, counting starts from zero.

## 9. AI agents

### Agent or direct call: the difference

- **Direct call:** one question, one answer. The AI sees only what we send.
- **Agent:** the AI gets a **goal and tools**. It looks at the page, searches, tests, reads the
  result, tries again, and then answers. It decides itself which tool comes next.

Both use the same model (`claude-opus-5-6`). What makes an agent is the loop and the tools around it.

```
        goal
         │
         ▼
   ┌─▶ Claude picks a tool ─▶ our code runs it ─▶ Claude reads the result ─┐
   │                                                                      │
   └───────────────── not finished yet ◀──────────────────────────────────┤
                                                                          │ finished, or
                                                                          ▼ no steps left
                                          answer ─▶ our code checks it ─▶ our code saves
```

### The four agents

| Agent | Its job | When | Built in | Tools | Most steps |
|---|---|---|---|---|---|
| **Builder** | writes the YAML for a new site | `run.bat register` | `agents/builder.py`, class `Builder` | `open_page`, `search_page`, `show_html`, `find_links`, `find_apis`, `read_example`, **`test_yaml`** | 40 |
| **Reviewer** | checks the data of somebody else | new site (`right_data`); a run that looks different (`same_data`) | `agents/reviewer.py` | `search_page`, `show_html` | 12 |
| **Repairer** | finds the change that makes a YAML work again | a run fails, or the reviewer says "not ours" | `repair/config_heal.py`, class `ConfigHealer` | `open_page`, `search_page`, `show_html`, `find_links`, **`test_edits`** | 12 |
| **Row picker** | says which of several places is ours | the score is not enough, or a name is gone | `repair/pick_row.py` | `search_page`, `show_html` | 12 |

All paths are under `src/datacapture/`. They share two files:

| File | What it holds |
|---|---|
| `llm/agent.py` | class `Agent`: the loop, the step limit, the log. Class `Tool`: name, description, function |
| `agents/workbench.py` | class `Workbench`: the page on the table, and the tools that look at it |

### Two that are not agents

| Name | Job | Built in | Why a direct call |
|---|---|---|---|
| Column matcher | one column got a new name: which is it now? | `repair/slm_repair.py` | all columns are known and sent along, there is nothing to look for |
| Reader | reads the figures with `llm_dependency: high` | `agents/reader.py` | it gets the lines around each name; it runs every day, so it must be cheap |

They use `ClaudeClient.ask_json` in `llm/client.py`. An `Agent` has the same `ask_json`, so one can be
exchanged for the other without a change in the caller.

The row picker gets the places together with the question, so it often answers without a tool. When
ours seems to be gone, it searches the page first. In the demo of 28 December it was asked 7 times:
5 times it answered at once, twice it used a tool 3 times (site 1 page 6, site 2 page 5).

### An example

The builder registering the Bank of England, 27 December 2026:

```
open_page     the link from the form
read_example  how RBI was done
search_page   "Current Bank Rate"
show_html     the part of the page around it
test_yaml     FAILED   -> it reads why
test_yaml     PASSED   -> 1 row, Bank Rate = 4
```

Nobody told it these steps. Then the **reviewer** gets the data, the form and the page, but not the
builder's reasoning. If it refuses, the builder gets one more round with the reason. Then two runs follow
without AI. The order of all this is in `registration/registrar.py`, plain code.

### What an agent cannot do

This is in code, not only in the prompt:

- **It cannot save or publish.** Code does that, after its own checks.
- **It cannot open other sites**, only those in the form or the YAML. A web page could contain text
  that tries to give the AI orders.
- **Row picker and repairer cannot type a figure.** The row picker chooses a numbered place, and the
  value must match it.
- **The repairer can only change where the data is** (list `ALLOWED` in `config_heal.py`), never the
  checks or our columns.
- **Limits:** steps per run, and 6 calls per source and day (12 for registering). One agent run
  counts as one call. All in `.env`.

### Seeing what an agent did

On screen, `run.bat register` prints each step, for example `[builder] test_yaml ...`. Afterwards every
AI call is one line in `data/fix_log.jsonl` with `"event": "llm_call"`: agent, `steps`, tokens. Prompts
are not saved.

### What it costs

Measured in our tests, at the list price of December 2026:

| | AI cost |
|---|---|
| A normal run | none |
| A normal run with `llm_dependency: high` | about $0.01 |
| One repair or check | about $0.01 to $0.10 |
| A new website | about $0.20 (Bank of England) |

## 10. Code map

```
configs/sources/<source>.yaml   one file per website
configs/YAML_GUIDE.md           every YAML key; the builder agent reads this file too
register/                       TEMPLATE.xlsx and filled examples
data/output/                    published files          data/quarantine/      held rows
data/memory/                    the last good run       data/last_good/       last YAML that worked
data/config_history/            YAMLs before a change   data/drafts/          failed registrations
data/capture/                   what each run saw       data/fix_log.jsonl    changes and AI calls
```

| Folder in `src/datacapture/` | Job |
|---|---|
| `pipeline.py`, `cli.py` | the run, the commands |
| `config/` | YAML to `Source`, refuses a wrong one; hosts and patterns that are safe |
| `fetchers/` | `direct`, `zyte`, `selenium`, `download`; `chain.py` is the fallback |
| `parsers/` | JSON, HTML, Excel, delimited, text, table, sentence. All return the same kind of row |
| `mapping/` | our columns (`mapper`), numbers and dates (`coercion`), which place is ours (`places`) |
| `validation/` | types and rows (`validator`), same as last time (`continuity`) |
| `llm/`, `agents/`, `repair/` | section 9 and 8 |
| `registration/` | reads the form, tests a YAML, registers it |
| `store/` | output files, YAML writer, log, `change_guard` (switching off) |
| `alerting/` | screen; email is not built yet |

The parsers' common row (`parsers/base.py`) has `get(locator)` and `available_locators()`. The second
one is what makes repair possible: a row can say what it offers.

| To add | Do this |
|---|---|
| a website | fill the form, `run.bat register`. No code |
| an output format | a writer and a reader in `_FORMATS`, `store/output.py` |
| an agent tool | a method and a `Tool` in `agents/workbench.py` |
| a YAML path the repairer may change | `ALLOWED` in `repair/config_heal.py` |
| a fetcher | a class with `available()` and `fetch()`, then `fetchers/registry.py` |
| a kind of source | a parser returning rows, then `parsers/registry.py` |
| a check | a function in `validation/validator.py` |
| email alerts | `EmailNotifier.notify` in `alerting/notifier.py` |

Tests: `run.bat test`, no network needed. The names say what they guard, for example
`test_same_name.py` (section 6), `test_page_shapes.py` (5), `test_agents.py` (9),
`test_registration.py`, `test_config_heal.py` (8).

## 11. Design decisions

| Decision | Why |
|---|---|
| No AI on a normal run | It would cost on every page and could answer differently each time. The AI is asked how to read a page, once |
| Agents decide, code acts | An answer can be wrong. Code tests it on the live page before anything is saved |
| "No error" is not "right" | A table can be swapped for a forecast with the same columns, so each run is compared with the last good one |
| A new source must prove itself | It is registered only after its test runs |
| Known names are listed (`synonyms`) | A rename to one of them is not an incident: no alert, no AI |
| A missing column stops, a duplicate key warns | The first is our mistake in reading, the second is the publisher's data |
| Unclear values stay empty | `10 20` could be 1020 or two numbers. A gap is seen, a guess is not |
| Getting the page and understanding it are separate | The paid fetcher (Zyte) can be replaced without touching the rules |
| `direct` first, `zyte` only when blocked | A page that comes for free should not cost money |

## 12. Limits and next steps

**What it cannot do**

- **The first run has nothing to compare with.** A person checks it once. If it is wrong, the engine
  follows it.
- **A wrong number on the website itself**, in the right place, is published.
- **Ours is gone and a look-alike stays.** With `order: false` a story in almost the same words can
  reach `confidence`. A higher value is safer.
- **Two swapped places that read alike.** With `order: true` only our place is compared. In one sentence it is
  noticed by the word before the figure, `to` and `from`.
- **Logins, captchas, PDF files and figures in pictures** are not supported.
- **Data drawn as `<div>` boxes** is not a table to the engine; name the box in `parse.row_container`.
  In sentence mode, rows of 3 cells and values in separate `<div>`s are not found.
- **A table with only text columns** has no type to end on, it is read to the end of the HTML table.
- **A second table glued on with no gap**, when only one column is a number or date: its rows are taken
  too, with a `TABLE_CHECK` alert.

**Not built yet:** email alerts, writing to a database, a schedule, a screen for approvals. The list
before production is in [RUNBOOK.md](RUNBOOK.md#12-before-production).

# Every key a source YAML may have

One file per website: `configs/sources/<key>.yaml`. The builder agent reads this
page before it writes a YAML, so a rule added here is a rule it follows.
Leave out what you do not need. Only `kind`, `fetch.url` and `fields` must be there.

## 1. Choose the kind

| The data is | Use |
|---|---|
| JSON from an API | `kind: json_api`, and `parse.root` |
| A table on a web page | `kind: text`, `parse.shape: table` |
| Single figures on a web page, each found by its NAME, in a row `name, value` or in the middle of a sentence | `kind: text`, `parse.shape: single`, and a `match:` block; for sentences also `parse.sentences` |
| A line of text that is neither | `kind: text`, `parse.row_pattern` with named groups |
| An Excel file behind a link | `kind: excel`, `fetch.fetcher: download` |
| A CSV or text file | `kind: delimited`; behind a link also `fetch.fetcher: download` |
| Repeating blocks where a value is only in an attribute (a link) | `kind: html`, `parse.row_selector` |

Prefer an API over the page that shows it: it is faster and breaks less often.
PDF files and pages behind a login are not supported.

## 2. Top level

```yaml
key: my_source              # same as the file name, a-z 0-9 _
name: "Publisher - what it is"
kind: text
enabled: true
owner: "Team"
notes: >                    # why this file looks the way it does
# data_requirement: "..."             the wish from the form. Registering adds it: leave it out
```

## 3. fetch: getting the page

```yaml
fetch:
  url: "https://www.example.com/rates?m={mm_yyyy}"
  fetcher: direct           # direct (free, first choice) | zyte (paid) | selenium (browser) | download
  fallback: [zyte]          # tried when the first one is blocked
  method: GET               # or POST
  params: { month: "{mm_yyyy}" }
  body: { page: 1 }         # POST only
  body_format: json         # json | form
  headers: { Accept: "application/json", X-Key: "{env:SRC_EXAMPLE_KEY}" }
  warm_up_url: "https://www.example.com/"   # opened first when the API wants a cookie
  timeout: 60
  retries: 3
  render: false             # zyte only: run the page's JavaScript
  date_offset_days: 0       # -1 = the business day before
  window_days: 0            # with 7, {from_dd_mm_yyyy} is 7 days earlier
```

Never write a date by hand, use a placeholder: `{year}` `{yy}` `{mm}` `{m}` `{dd}`
`{month_abbr}` `{month_name}` `{month_upper}` `{dd_mm_yyyy}` `{dd/mm/yyyy}`
`{mm_yyyy}` `{yyyy_mm_dd}`, and each with `from_` in front. They work in `url`,
`params` and `body`. A secret stays in `.env` under a name starting with `SRC_`.

**Several pages** (API or web page):

```yaml
  pagination:
    enabled: true
    param: "page"                 # in params, or in the body when it is there
    size_param: "pageSize"        # "" when there is none
    default_size: 100
    start: 1                      # 0 for some sites
    step: 1                       # 100 for an API that counts records (offset)
    page_count_path: "meta.pageCount"   # "" = go on until a page is empty
    max_pages: 60
```

**A page that must be clicked first** (`fetcher: selenium`). Selectors are only for
the controls you click, never for the data:

```yaml
  fetcher: selenium
  visible_browser: false          # true when the site does not react to a hidden one
  navigate:
    - { action: click, selector_type: xpath, selector: "//button[normalize-space()='Accept all']", optional: true }
    - { action: select, selector: "#month", value: "December" }
    - { action: type, selector: "#search", value: "Tata" }
    - { action: wait_for, selector: "table.result tr", timeout: 20 }
```

Actions: `click` `select` (a real `<select>`, by visible text) `type` `press` (a key)
`wait_for` `wait` (seconds in `value`) `scroll` `hide`. Match controls by their
text, id or name, not by their position. End with a `wait_for` on the data.

**A file behind a link** (`fetcher: download`). `url` is the page with the link:

```yaml
  fetcher: download
  download:
    via: direct                   # how the page itself is opened
    link_selector: "div.reports a"
    match: "\\.xlsx?$"            # regex on the href
    pick: first                   # first | last
    base_url: "https://www.example.com/"
```

## 4. parse: finding the rows

```yaml
parse:
  root: "data.items"              # json_api: path to the list; "" = top level
  entries: true                   # json_api: root is {"USD": 92.8, ...}; the fields are
                                  # then `key` and `value`. Records without names have
                                  # `column_1`, `column_2`...
  shape: table                    # text: table | single
  heading: "Daily NAV"            # table: words above the right table, WITHOUT a date.
                                  # Only needed when several tables have the same columns
  row_pattern: '^\|\s*(?P<label>[^|]+?)\s*\|\s*(?P<value>[^|]+?)\s*\|$'
  row_container: "div.row"        # text: the repeating element when there is no <table>
  row_selector: "div.item"        # html
  sheet: 0                        # excel: number or name
  header_row: 4                   # excel, delimited: 0 = first row
  skip_rows: 0
  delimiter: ";"
  encoding: "utf-8"
```

For `kind: text` every table row is read as one line: `| cell | cell |`.

**Figures inside sentences** ("The policy rate for Nov is 20%."), `shape: single` only:

```yaml
parse:
  shape: single
  sentences:
    type: percent                 # percent | number | ratio | date, or one per name:
                                  # { "Policy Rate": percent, "Dollar Rate": number }
    find:                         # where the value stands, name by name
      "Policy Rate": { occurrence: after, len: 20 }     # after | before; at most 20 words away
    others: ["reverse repo rate", "inflation"]   # names that are NOT ours; the search stops there
match:
  name: label                     # always label and value here
  value: value
  only: ["Policy Rate"]           # required: the names to look for
  aliases: { "key rate": "Policy Rate" }      # other wordings on the site: our name
  seen: { "Policy Rate": "1 of 2" }
```

`find`: do not work it out yourself. Leave it out in the first test_yaml; the test measures the
page and tells you the exact block to put in (`len` is the distance in words times the number in the form, normally 5). From then
on only that side is looked at, never outside the sentence. If another place no longer counts
because of it, correct `seen`.

`others`: list every other figure the page names near ours, and every longer name that
contains ours. Only places that give a value are counted in `seen`. "From 5% to 20%" is two
places. Rows `name | value` of a table are read as well, for the same names.

## 5. match: single figures

Needed for `shape: single`. It tells rows apart when a name is on the page twice.

```yaml
match:
  name: label                     # named group with the name
  value: value                    # named group with the figure
  only: ["Policy Repo Rate"]      # just these; leave out to take every row
  seen: { "Policy Repo Rate": "2 of 3" }   # on the page 3 times, ours is the 2nd
  order: true                     # must ours stay the 2nd? true | false, or one per name:
                                  # { "Policy Repo Rate": true, "Bank Rate": false }
  confidence: 85                  # how much ours must read like last time, 60 to 95, or per name
  topic: 40                       # sentences only: how close in meaning the text must stay, 30 to 90
  words: 140                      # sentences only: words around the figure that are read for it, 20 to 180
  turn_words: { "was": ["stood"] }    # sentences only: words of this site for the dictionary
  # period: { enabled: true, keyword: latest }   sentences with a date per figure, see below
  count_by: value                 # value: count only places with a figure (default)
                                  # keyword: count every place where the name stands
  # under: { "Policy Repo Rate": "Policy Rates" }   forces a heading; for people only
```

With `shape: single` the standard `row_pattern` (exactly two cells, groups `label`
and `value`) is there already. `seen` holds how often a name is on the page and which
one is ours. With `only`, list every name, also the `"1 of 1"` ones: when the count
changes, Claude is asked instead of taking the wrong row.

**`order`: decide it for every name, also when it is on the page only once today.**

| | `true` | `false` |
|---|---|---|
| Choose it when | the layout is fixed: always the same tables or sections in the same order | places move about, or the page mentions the name freely: news, press releases, cards sorted by date |
| How often the name is there | must stay the same, or Claude is asked | does not matter |
| What is compared | today's 2nd place with last time's 2nd, nothing else | last time's right answer with every place of today; the highest score is ours |
| Claude is asked when | the count differs, or the score is below `confidence` | the score is below `confidence`, or two places fit almost equally well |

With `false` the surroundings are the only guide, so use it only when ours has a heading or
a sentence of its own. Several figures in that one sentence are fine, "to 6.27% from 6.09%": the engine remembers that ours
was the 1st of 2 in it. But when ANOTHER sentence of the page says almost the same, choose `true`. Without the key it is `true`. Leave out `count`: it follows `order`.

**`confidence`: estimate it for this page, for the same names.** The score, 0 to 100, says how
much a place reads like last time: heading, the text or rows around it, the name. Numbers, dates
and weekdays do not count, so new values alone keep it at 100. Below `confidence` Claude is asked,
which costs a little; too low, and a wrong place may be taken. Judge from the page how much its
wording will change from one issue to the next:

| The page | `confidence` |
|---|---|
| Only the numbers change: rate sheet, fixed table, form letter | 90 to 95 |
| Fixed sections, a few words change | 80 to 90 |
| Text written anew each time around a steady heading | 70 to 80 |
| Hardly anything stays | 60 to 70, or better `llm_dependency: high` |

`test_yaml` tells you what typical changes would do to the score on this page, and what a wrong
place scores. Stay at least 10 above every wrong place where you can. Write the reason
behind the line, for example `confidence: 75   # daily news, heading stays, sentences are new`.

**`topic`, `words`, `turn_words`: only for figures in sentences, decide them for this page.**

`topic`: a small model compares the meaning of the text around the figure with last time's. The same news in
new words gives 54 to 63, another topic 23 to 37, so 40 is normal. `test_yaml` tells you what the other places of
this page score. Go up to 50 when the page has other topics near 40 and its own text hardly changes. A high
number is no protection against a forecast or an old figure: these are close in meaning too.

`words`: the figure stays in the middle, with the same number of words on both sides. 140 is normal. Take
fewer, 40 to 80, when other news stands directly around our sentence. More than 180 the model cannot read.

`turn_words`: the engine knows a dictionary of words that turn a sentence round. If a word is gone and one with
another number came, `is` and then `was`, or one was only added, `one year ago`, Claude is asked. Words in one line mean the same, one for the
other changes nothing. Think of how THIS site, and financial writing in general, says that a figure is old,
planned, denied or not exact, and add the words that are missing:

```yaml
  turn_words:
    "was": ["stood"]                      # one more word for a line that is there
    "not certain": ["mulls", "eyes"]
    "provisional": ["provisional", "unaudited"]   # a new line, with a number of its own
```

- Single words in small letters, exactly as they are written on the page: every form is its own word.
- Only a word that means the same in nearly every sentence. `stood` is fine; `rate`, `high`, `point`, `cut`,
  `raised` are not: they are in the right sentence too. When in doubt leave it out.
- A wrong line does harm: words in one line are taken for the same. Never put opposites together.
- Nothing to add: `turn_words: {}`. Up to 10 words are normal.

| Line | Words that are there |
|---|---|
| `is` | is are am do does |
| `was` | was were had did |
| `now` | now today tonight current latest new recent recently already still |
| `earlier` | yesterday ago earlier before previous previously former formerly last past old historical history archive archived |
| `later` | will shall tomorrow next upcoming future soon later yet |
| `not certain` | would should can could might must be being likely possible possibly probably perhaps maybe expect expects expected forecast forecasts predicted projected projection estimate estimated planned proposed proposes seen hoped rumoured |
| `example` | example sample |
| `no` | no not never none nor neither cannot without unlikely |
| `condition` | if unless |
| `since` | after since |
| `until` | until |
| `roughly` | about around nearly almost roughly approximately |
| `more than` | over above least minimum |
| `less than` | under below most maximum |
| `average` | average |
| `fixed` | fixed |
| `variable` | variable |
| `reverse` | reverse |
| `direct` | direct |
| `regular` | regular |
| `opening` | opening |
| `closing` | closing |

**`period`: only when a sentence gives several figures with a date each.** "6.27% in November, 6.09% in
October": without it ours is the 1st of 2, and nobody notices when the two change places. With it the date decides.

```yaml
  period: { enabled: true, keyword: latest }
  period: { "Inflation": { enabled: true, keyword: latest } }     # or one per name
  # period: { enabled: true, keyword: latest }                    # not needed now: leave it as a comment
```

| `keyword` | Ours is |
|---|---|
| `latest` | the newest date that is not in the future; also never older than last time |
| `oldest` | the first one, such as the start of a series |
| `next` | the first date in the future: "7.1% from 1 April 2027" |
| `"November 2026"`, `"FY 2025-26"`, `"Q3 2026"`, `"2026"` | the figure of that period, and no other. It never moves on by itself |

- Dates it reads: November, Nov-26, November 2026, 5 December 2026, December 5, 05/12/2026 (day first), 2026-12-05, 2026,
  Q3 2026, Q3 FY27, FY 2025-26, FY26 (April to March), last month, a year ago.
- A month without a year gets it from the other dates of the sentence, else it is the last such month.
- When the dates do not say it (one figure without a date, "2026" beside "November 2026") Claude is asked.
- `order` still finds the sentence. Every other check stays. Not for tables.
- Not needed? Leave the line in the file as a comment, so that the next person knows it is there.

**`count_by`: leave it at `value`.** "The repo rate is important" gives no figure and is not
counted. `keyword` counts it too; use it only when the form asks for it.

**`llm_dependency: high`**, at the top level, only when the form says so. Claude then reads the
5 lines above and below each name on every run. It needs `shape: single` and `match.only`; put
other wordings into `match.aliases` as `{ "CRR": "Cash Reserve Ratio" }`. Leave out `sentences`,
`row_pattern`, `order`, `confidence`, `topic`, `words`, `turn_words`, `period` and `seen`: none of them is used. The default is `low`.

## 6. fields: our columns

```yaml
fields:
  - { target: "NAV", source: "NAV (Rs.)", type: decimal, required: true,
      synonyms: ["Net Asset Value"], description: "Net asset value per unit, rupees" }
```

| Key | Meaning |
|---|---|
| `target` | our column name in the output |
| `source` | the name on the site: JSON key (`price.close` for a nested one), column header copied whole, named group, or for `kind: html` a selector such as `a::attr(href)` or `td:nth-child(2)::text` |
| `type` | `string` `decimal` `integer` `date` |
| `required` | `true`: an empty value stops the publish |
| `synonyms` | other names the site has used |
| `date_formats` | only for an unusual date, such as `["%d.%m.%y"]` |
| `max_null_ratio` | for a column that is often empty, such as `0.9` |
| `null_values` | what THIS site writes for "no value", such as `["0", "N.A."]`. Empty, `-`, `NA`, `nil` are known already |
| `extract` | regex on the cell, group 1 is the value: `'- (Direct|Regular) Plan'` |
| `page_pattern` | instead of `source`: regex on the page text, group 1 is the value, the same for every row: `'as on (\d{1,2}[- ]\w+[- ]\d{4})'` |
| `value` | instead of `source`: fixed text, date placeholders allowed: `"{yyyy_mm_dd}"` |
| `description` | what it means; Claude uses it when the column is renamed |

Two more names `source` may have on a web page: `"@heading"`, the heading above the
row, and `"@title"`, the title row inside a table (`Equity Schemes`).

A two-storey header is one name: `Expense Ratio (%) Regular`. A column without a
name in an Excel sheet is `column_1`, `column_2`...

## 7. validation, compare, output, heal

```yaml
validation:
  min_rows: 20                    # about 70% of what is normal
  unique_key: ["Scheme Code"]     # the columns that make a row unique
  max_null_ratio: 0.20
  numeric_ranges: { "NAV": [0, 100000] }
compare:
  same_records: true              # false for a list with new entries every day
output:
  format: csv                     # csv | xlsx | json
  file: "my_file"                 # optional; the default is the key
heal:
  allowed_hosts: ["api.example.com"]
```

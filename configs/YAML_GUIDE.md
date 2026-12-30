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
a sentence of its own. Without the key it is `true`. Leave out `count`: it follows `order`.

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

**`count_by`: leave it at `value`.** "The repo rate is important" gives no figure and is not
counted. `keyword` counts it too; use it only when the form asks for it.

**`llm_dependency: high`**, at the top level, only when the form says so. Claude then reads the
5 lines above and below each name on every run. It needs `shape: single` and `match.only`; put
other wordings into `match.aliases` as `{ "CRR": "Cash Reserve Ratio" }`. Leave out `sentences`,
`row_pattern`, `order`, `confidence` and `seen`: none of them is used. The default is `low`.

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

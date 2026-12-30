# demo_site2 — what was captured

- **Source:** Money news
- **URL:** http://127.0.0.1:59164/
- **Kind:** text   **Fetcher:** default
- **Rows extracted:** 3

- **row_pattern:** `^\|\s*(?P<label>[^|]*[A-Za-z][^|]*?)\s*\|\s*:?\s*(?P<value>[^|]*?)\s*\|$`

## First rows, as extracted

| label | value |
| --- | --- |
| Repo Rate | 6.00% |
| Repo Rate | 1.00% |
| Dollar Rate | 92.83 |

## Sentences with one of the names

`>>` gave a value. The others hold the name, but no value close to it.

```
>> As announced this morning, the current repo rate stays at 6.00% with immediate effect.
      -> Repo Rate = 6.00%
>> In Japan the repo rate is 1.00% after a long debate.
      -> Repo Rate = 1.00%
>> The dollar rate is 92.83 rupees at the close.
      -> Dollar Rate = 92.83
```

## The page, flattened to text (12 non-blank lines)

`>>` is a line the row_pattern matched; the fields taken from it
follow. Everything else was read and deliberately skipped.

```
   Money News Today
   RBI Holds Steady
   No surprise from the monetary policy committee today.
   Lenders can plan with certainty. As announced this morning, the current repo rate stays at 6.00% with immediate effect. The vote was unanimous.
   World News: Japan
   Tokyo surprised the markets this week.
   Exports from Japan fell again. In Japan the repo rate is 1.00% after a long debate. The yen gained a little.
   Analysts had expected no move.
   Rupee Update
   Trading was calm on Friday.
   Importers bought early in the day. The dollar rate is 92.83 rupees at the close. Oil prices were steady.
   Markets are closed on Monday.
```

**3 of 12 lines matched.**

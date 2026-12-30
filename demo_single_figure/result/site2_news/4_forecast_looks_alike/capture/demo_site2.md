# demo_site2 — what was captured

- **Source:** Money news
- **URL:** http://127.0.0.1:59164/
- **Kind:** text   **Fetcher:** default
- **Rows extracted:** 4

- **row_pattern:** `^\|\s*(?P<label>[^|]*[A-Za-z][^|]*?)\s*\|\s*:?\s*(?P<value>[^|]*?)\s*\|$`

## First rows, as extracted

| label | value |
| --- | --- |
| Repo Rate | 5.75% |
| Repo Rate | 6.00% |
| Repo Rate | 1.00% |
| Dollar Rate | 92.83 |

## Sentences with one of the names

`>>` gave a value. The others hold the name, but no value close to it.

```
>> The repo rate is 5.75% for all banks by April, experts say.
      -> Repo Rate = 5.75%
>> The repo rate is now 6.00% for all banks.
      -> Repo Rate = 6.00%
>> In Japan the repo rate is 1.00% after a long debate.
      -> Repo Rate = 1.00%
>> The dollar rate is 92.83 rupees at the close.
      -> Dollar Rate = 92.83
```

## The page, flattened to text (14 non-blank lines)

`>>` is a line the row_pattern matched; the fields taken from it
follow. Everything else was read and deliberately skipped.

```
   Money News Today
   Reserve Bank Decision
   The central bank ended its three day meeting on Friday.
   The governor spoke to reporters in Mumbai. The repo rate is 5.75% for all banks by April, experts say. Home loan customers will see no change this month.
   The next meeting is planned for February.
   The governor spoke to reporters in Mumbai. The repo rate is now 6.00% for all banks. Home loan customers will see no change this month.
   World News: Japan
   Tokyo surprised the markets this week.
   Exports from Japan fell again. In Japan the repo rate is 1.00% after a long debate. The yen gained a little.
   Analysts had expected no move.
   Rupee Update
   Trading was calm on Friday.
   Importers bought early in the day. The dollar rate is 92.83 rupees at the close. Oil prices were steady.
   Markets are closed on Monday.
```

**4 of 14 lines matched.**

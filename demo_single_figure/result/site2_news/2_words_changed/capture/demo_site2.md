# demo_site2 — what was captured

- **Source:** Money news
- **URL:** http://127.0.0.1:59164/
- **Kind:** text   **Fetcher:** default
- **Rows extracted:** 4

- **row_pattern:** `^\|\s*(?P<label>[^|]*[A-Za-z][^|]*?)\s*\|\s*:?\s*(?P<value>[^|]*?)\s*\|$`

## First rows, as extracted

| label | value |
| --- | --- |
| Repo Rate | 6.75% |
| Dollar Rate | 93.10 |
| Repo Rate | 1.00% |
| Repo Rate | 5.75% |

## Sentences with one of the names

`>>` gave a value. The others hold the name, but no value close to it.

```
   Inflation was high in those days.
>> Two years ago the repo rate was 6.75% and rising.
      -> Repo Rate = 6.75%
>> The dollar rate is 93.10 rupees at the close.
      -> Dollar Rate = 93.10
>> In Japan the repo rate is 1.00% after a long debate.
      -> Repo Rate = 1.00%
>> The repo rate is now cut to 5.75% for all banks.
      -> Repo Rate = 5.75%
```

## The page, flattened to text (17 non-blank lines)

`>>` is a line the row_pattern matched; the fields taken from it
follow. Everything else was read and deliberately skipped.

```
   Money News Today
   From Our Archive
   This story first appeared two years ago.
   Inflation was high in those days. Two years ago the repo rate was 6.75% and rising. Many borrowers were worried.
   Read more old stories in our library.
   Rupee Update
   Trading was calm on Friday.
   Importers bought early in the day. The dollar rate is 93.10 rupees at the close. Oil prices were steady.
   Markets are closed on Monday.
   World News: Japan
   Tokyo surprised the markets this week.
   Exports from Japan fell again. In Japan the repo rate is 1.00% after a long debate. The yen gained a little.
   Analysts had expected no move.
   Reserve Bank Decision
   The central bank ended its three day meeting on Wednesday.
   The governor met the press in Mumbai. The repo rate is now cut to 5.75% for all banks. Home loan customers will soon pay less every month.
   The next meeting is planned for February.
```

**4 of 17 lines matched.**

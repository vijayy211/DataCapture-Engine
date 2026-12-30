# policy_rates — what was captured

- **Source:** National Rates Bulletin - policy rates
- **URL:** https://www.ratesbulletin.example/
- **Kind:** text   **Fetcher:** default
- **Rows extracted:** 1

- **row_pattern:** `^\|\s*(?P<label>[^|]*[A-Za-z][^|]*?)\s*\|\s*:?\s*(?P<value>[^|]*?)\s*\|$`

## First rows, as extracted

| label | value |
| --- | --- |
| Policy Repo Rate | 6.00% |

## Sentences with one of the names

`>>` gave a value. The others hold the name, but no value close to it.

```
>> The policy repo rate is 6.00% for all scheduled banks with immediate effect.
      -> Policy Repo Rate = 6.00%
```

## The page, flattened to text (4 non-blank lines)

`>>` is a line the row_pattern matched; the fields taken from it
follow. Everything else was read and deliberately skipped.

```
   Monetary Policy Decision
   The committee met in Mumbai this week. The policy repo rate is 6.00% for all scheduled banks with immediate effect. All members voted for this decision.
   Market notes
   Bond trading was calm and volumes were normal.
```

**1 of 4 lines matched.**

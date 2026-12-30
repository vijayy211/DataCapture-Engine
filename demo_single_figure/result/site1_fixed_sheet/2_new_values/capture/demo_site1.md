# demo_site1 — what was captured

- **Source:** City Bank rate sheet
- **URL:** http://127.0.0.1:59164/
- **Kind:** text   **Fetcher:** default
- **Rows extracted:** 5

- **row_pattern:** `^\|\s*(?P<label>[^|]*[A-Za-z][^|]*?)\s*\|\s*:?\s*(?P<value>[^|]*?)\s*\|$`

## First rows, as extracted

| label | value |
| --- | --- |
| Repo Rate | 5.75% |
| Bank Rate | 6.00% |
| Cash Reserve Ratio | 3.00% |
| Statutory Liquidity Ratio | 18.00% |
| Repo Rate | 6.50% |

## Sentences with one of the names

`>>` gave a value. The others hold the name, but no value close to it.

```
>> The repo rate for February 2026 is 5.75% with immediate effect.
      -> Repo Rate = 5.75%
>> After the review 6.00% is the bank rate.
      -> Bank Rate = 6.00%
   Cash Reserve Ratio
>> One year ago the repo rate was 6.50%.
      -> Repo Rate = 6.50%
   Growth was 7.20% at that time.
   The repo rate is important for every home loan.
   Why does the repo rate change?
   The repo rate changes when prices rise too fast.
```

## The page, flattened to text (14 non-blank lines)

`>>` is a line the row_pattern matched; the fields taken from it
follow. Everything else was read and deliberately skipped.

```
>> | Cash Reserve Ratio | 3.00% |
      -> {'label': 'Cash Reserve Ratio', 'value': '3.00%'}
>> | Statutory Liquidity Ratio | 18.00% |
      -> {'label': 'Statutory Liquidity Ratio', 'value': '18.00%'}
   City Bank - Rate Sheet
   Current Policy Rates
   The Committee met on 5 February 2027. The repo rate for February 2026 is 5.75% with immediate effect. All members voted for this decision.
   Bank Lending
   After the review 6.00% is the bank rate. It applies to all banks.
   Reserve Ratios
   Looking Back
   One year ago the repo rate was 6.50%. Growth was 7.20% at that time.
   Did You Know
   The repo rate is important for every home loan.
   Reader Questions
   Why does the repo rate change? The repo rate changes when prices rise too fast.
```

**5 of 14 lines matched.**

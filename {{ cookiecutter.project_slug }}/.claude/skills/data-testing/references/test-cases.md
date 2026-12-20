# Cases per behaviour

For each behaviour the ticket or a contract defines: the cases to write and the plausible bug each one catches. A case that catches none of these bugs, and no other bug you can name, isn't worth a test.

## Values and rules

| Behaviour | Cases to write | Bug caught |
|---|---|---|
| Typed column (cast, parse) | One valid value per format the source produces; one malformed value | `strict=False` turns a malformed value into a silent null: assert it lands in `_rejected`, not as a null among the valid rows |
| Range or threshold (`amount_eur >= 0`) | Just below, at and just above the boundary; null when the column is nullable | `>` instead of `>=` |
| Allowed values | A value of the list; a value outside it, with the case and spaces the source produces | A value missing from the list; a case-sensitive comparison |
| Rejection rule | For each reason, the rejected row with its key and its `_reject_reason`; a row breaking two rules, when the contract says how the reasons combine | Rows dropped instead of rejected; the wrong reason |
| Empty input, single row | What the design or the contract says happens | A crash; a run that empties a table |

## Keys and write modes

| Behaviour | Cases to write | Bug caught |
|---|---|---|
| Deduplication on `KEY` | Exact duplicates: one row kept, counted as dropped; two versions of one key, the latest **not** last in input order; two different rows with the same key and version order value: both to `_rejected` (`conflicting versions`) | `keep="first"` or `"any"`, no sort before `unique`, a conflicting version silently picked |
| Late or out-of-order row (when the contract's `Version order` is a source timestamp) | An older version arriving after a newer one | The latest arrival wins instead of the latest version |
| Append per `_batch_id` (bronze, `_rejected`) | The same batch run twice: same row count; a new batch: added | Append without replacing the batch |
| Merge (`incremental_load`) | A target already holding a key whose value changed, plus a new key: one row each, with the new value | Insert instead of update; a predicate on the wrong column |
| Overwrite (`full_load`) | A run on a target holding rows from an earlier run | Rows of the earlier run left behind |

Every write mode also gets the first run on an empty target, and the re-run of the same input with a later `run_ts` (idempotency, `SKILL.md`).

## Gold

| Behaviour | Cases to write | Bug caught |
|---|---|---|
| Join | A fact with no match in the dimension; the exact row count at the grain | Inner instead of left; fan-out |
| Aggregation | Groups of at least two rows with different values; a null in the metric | The wrong function (`mean` for `sum`), the wrong group key, nulls counted |
| Hashed `[PII]` column | Two spellings of one value (case, spaces) giving the same hand-computed hash ([fixtures.md](fixtures.md)) | No normalization before hashing; the raw value kept |

## Structure, dates and runs

| Behaviour | Cases to write | Bug caught |
|---|---|---|
| Structure | A missing contract column, or a wrong type in a typed source: fails before any write. An extra source column: kept in bronze, dropped by silver, no failure | Structural drift written; a new column breaking the run |
| Dates and time zones | A timestamp near midnight in the source's time zone | Naive instead of UTC; the wrong day |
| `run fails` rule | A breach: the exception, and nothing written (`SKILL.md`) | The rule checked after the write, or not at all |
| `run logs` reconciliation | Counts and totals read from each table: bronze, silver, `_rejected`, gold | A row lost without a count |
| API source | A paginated response; an error then a retry ([fixtures.md](fixtures.md)) | The last page missed; a retry on an error that can't succeed |

## Traps in the source

Cover the ones the samples in `data/landing/<source>/` show: the encoding and accents, the separator and the decimal comma, leading or trailing spaces, the case, a duplicated key whose rows differ, the time zone and the date formats.

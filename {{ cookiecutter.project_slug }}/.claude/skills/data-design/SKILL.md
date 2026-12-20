---
name: data-design
description: Decision rules for the data architect's documents in docs/architecture/ (technical design, data contracts for bronze and for silver/gold, ADRs). Says who decides what (architect or PO), the default for each modeling choice and when to leave it (table boundaries, grain, key, column names and types, technical columns, personal data, versions, duplicates and deletes, reject or filter, rejection threshold, source drift, gold shape, history, partitioning, incremental processing), how to write testable quality rules and when an ADR is needed. Templates in references/. Use when designing or changing tables, writing or changing a data contract, or recording an architecture decision.
---

# Data design

This skill says **what to decide** and **where to write it**. Each rule gives its reason, so that whoever reads it, agent or PO, can tell when it no longer fits. Everything else lives in one other place:

| Topic | Where |
|---|---|
| The architect's role, workflow, pre-handoff checklist and `DESIGN` comment | `data-architect` agent |
| How each layer is coded (readers, rejected table, deduplication, merge, watermark) | `medallion-architecture` skill |
| Layer conventions, stop cases | `CLAUDE.md` 1.4 and 2.5 |
| How a `QR-n` becomes a test | `data-testing` skill |
| Templates | `references/design.md`, `references/contracts.md`, `references/adr.md`: read the one you need when you write the document |

## Who decides

**The architect** applies the defaults below on its own and writes each choice in the contract or the design. The PO sees them in the `DESIGN` comment.

**The PO** decides, through a `QUESTION`, whatever the ticket doesn't settle among:
- **the meaning of the need**: the grain a gold consumer needs, the formula of a metric, what counts as one business entity;
- **duplicates the data can't explain**: rows with the same key and nothing in the samples to tell versions of one entity from distinct records ("Key");
- **deletes**, when the source can delete records ("Versions, duplicates and deletes");
- **the stop cases** of `CLAUDE.md` 2.5: a breaking change to a contract on `main`, a backfill that overwrites or deletes data, a new dependency.

Why: these change what the figures mean for the business. A wrong guess gives tables that look right and aren't.

## Defaults

Start from the default. Leave it only on a fact measured on the samples or written in the ticket, never on a hypothesis ("it might grow", "someone may need history"): bronze keeps every batch, so a table can be rebuilt with another model the day the need is real.

| Decision | Default | Why | Leave it only when |
|---|---|---|---|
| Table boundaries | Bronze: one table per source entity. Silver: one per business entity. Gold: one per need in a ticket. | One grain and one reason to change per table | Never: see "Tables and grain" |
| Key | Natural business key, unique and non-null on the samples | Readable; joins stay obvious | No stable natural key: deterministic hash ("Key") |
| Column types | "Columns: types and names"; money in `Decimal(18, 2)` | Exact sums, so totals reconcile to the cent | The samples need another precision or scale |
| Day of an instant | The UTC day | One rule everywhere; instants are stored in UTC | The ticket names a time zone |
| Technical columns | "Technical columns per layer" | Every silver row traces back to its file | Gold: a consumer needs the lineage |
| Personal data | Kept in bronze and silver, absent from gold | Gold is what dashboards and APIs expose | The ticket needs it in gold ("Personal data") |
| History | Current state: a new value replaces the old one | Simplest to build and test; the past stays in bronze | The ticket asks for past values ("Beyond the defaults") |
| Version order | `_ingested_at`: the latest ingestion wins | A corrected file replaces the old one | The source can deliver an older version after a newer one, and has a reliable update timestamp |
| Same key, same version order | Exact duplicates dropped and counted; differing rows rejected as `conflicting versions` | Nobody can tell which row is right | The source has a reliable tie-break column (a sequence number) |
| Deletes | Not propagated, when the source never deletes | A merge never deletes | The source can delete: the PO decides |
| Out-of-scope rows | No filter | What is out of scope is a business choice | The ticket names the filter |
| Rejection threshold | The run fails above 5 % of the rows read | Badly degraded data doesn't flow silently | The rate measured on the samples justifies another value, or none |
| Unexpected source column | Kept in bronze; ignored by silver with a warning | Bronze stays faithful; silver changes only through a ticket | Never: a ticket adds it to the contract ("Source drift") |
| Gold shape | One flat table per need: aggregate or wide | A dashboard or an API reads it with no join | Two or more gold needs share the same dimensions: facts/dimensions |
| Write mode | The layer convention (`CLAUDE.md` 1.4) | Re-runnable by construction | Any exception: ADR |
| Silver reading | Full bronze read, then merge | Idempotent and simple | A full read is measurably slow: watermark |
| Partitioning | Bronze by `_ingestion_date` only | On a small table, partitions only multiply small files | More than a few million rows, read filtered on that column |

**Where a choice is written**: in its contract field (`Primary / unique key`, `History`, `Version order`, `Deletes`, `Scope filter`, `Partitioning`, `Write mode`, `Threshold`), or, when it has none, in the design's `Technical choices`. A choice that leaves the default also gives the fact behind it (e.g. "Threshold: 15 %, 11 % of the sample rows have no delivery date, a known source defect"). An ADR only in the cases of "When to write an ADR".

## Tables and grain

- **Split** into two tables when the grain, the source (in bronze) or the consumer need (in gold) differs. Otherwise add columns rather than a sibling table.
- **Litmus test**: the grain fits in one sentence, "one row per X", with no "or", and the table can be rebuilt from its upstream tables alone.
- **Gold grain** starts from the consumer's question, not from the source schema: the finest level at which the consumer groups or filters. Detail and totals are two grains: never total rows mixed with detail rows.
- **Time grains** are written in full: the unit and the time zone ("one row per store and calendar day, UTC").
- **Never a silver table per file or extract** (`silver.orders_2024`): the file is lineage (`_source`), not a table.
- **One metric name, one formula** across gold: a different formula gets a different name (`revenue_eur`, `revenue_excl_tax_eur`). Why: two dashboards showing two "revenues" ruin trust in both.

## Key

1. A natural key that is unique, non-null and stable over time in the samples: use it.
2. Unique only in combination: a composite key, every column non-null.
3. Rows sharing a key are either versions of one entity (keep the latest by version order) or distinct records (the key is incomplete). If the data doesn't settle which, ask the PO.
4. No natural key: a deterministic hash of the identifying columns, normalized first (trimmed, case fixed), named `<entity>_key`. Never a row number, a UUID or anything that depends on read order. Why: a replay must give the same keys.

Emails, names and labels change: they aren't keys. In gold, the key is the grain columns.

## Columns: types and names

- **Names**: bronze keeps the source names. Silver and gold use English snake_case business names; each silver column names its bronze column in the contract's `Source` field, which is the rename mapping.
- **Suffixes and prefixes**: the unit in the name (`amount_eur`, `weight_kg`, `margin_pct`), `nb_` for counts, `is_` / `has_` for booleans, `_date` for days, `_at` for instants.
- **Types**:

| Values | Polars type | Why |
|---|---|---|
| Money | `pl.Decimal(18, 2)` | Exact sums, so a reconciliation `QR-n` can test equality |
| Ratios, rates, physical measures | `pl.Float64` | A `QR-n` on them gives a tolerance |
| Counts, numeric identifiers | `pl.Int64` | |
| Codes, labels, identifiers with leading zeros | `pl.String` | `"00123"` cast to an integer loses its zeros |
| Days | `pl.Date` | Derived from an instant: the UTC day, unless the ticket names a time zone |
| Instants | `pl.Datetime("us", "UTC")` | The contract writes the source's time zone |
| Flags | `pl.Boolean` | |

- A cast to `Decimal(18, 2)` rounds extra decimals silently: check the decimals on the samples, and use another scale (unit prices, exchange rates) when they need it.
- Gold columns are flat: no List or Struct, so every BI tool and API can read them.

## Technical columns per layer

| Layer | Technical columns | Why |
|---|---|---|
| Bronze | `_ingested_at`, `_ingestion_date`, `_source`, `_batch_id` | Idempotent append and partitioning |
| Silver | `_batch_id`, `_source`, `_ingested_at` of the kept version | A row traces back to its file; the watermark is already there if silver turns incremental |
| Silver `_rejected` | Every bronze column as read, technical columns included, plus `_reject_reason` | The raw row is what someone fixes at the source |
| Gold | None | Rebuilt every run: the lineage goes through silver |

List them in the contract's `Columns`, like any other column.

## Personal data

- Mark each personal data column `[PII]` in the contract and say in which layers it is kept.
- In gold, publish only the columns the ticket needs. When the consumer only joins or counts on one, publish the SHA-256 of its normalized value (trimmed, lowercased) instead. A hashed column stays `[PII]`: anyone can hash a list of known emails and compare, so the hash lowers the exposure without anonymizing.
- Never in logs, `_source` or `_reject_reason` (`CLAUDE.md` 4).

## Versions, duplicates and deletes

- **Ties**: rows with the same key and the same version order value (by default, the same batch).
  - Identical on every non-technical column: exact duplicates. Keep one; count the others as duplicates dropped.
  - Different: all go to `_rejected` with `_reject_reason = "conflicting versions"`, and the key keeps its previous value in silver.
- **Deletes**: a source can delete when it sends a deletion signal, or when it sends full extracts from which rows disappear. Then, unless the ticket says how, post a `QUESTION` with the options: not propagated, a soft-delete flag (`is_deleted`), or a periodic overwrite from a full extract. Write the answer in the contract's `Deletes`. Why: a deleted customer still counted, or a vanished one no longer counted, changes the figures.
- **Late rows in gold**: an overwrite recomputes everything, so the next run absorbs them. With a merge in gold, the contract's `Write mode` says which period each run recomputes (e.g. the last 7 days).

## Reject or filter?

- **Reject** a row that is **wrong**: it doesn't parse, its key is null, a value is outside the allowed values, or it conflicts with another version. It goes to `_rejected` with a reason, and someone should fix the source.
- **Filter** a row that is **valid but out of scope** (test orders, another country), only when the ticket asks for it. Write the filter in the contract's `Scope filter` and count the rows in the reconciliation. Rows that only look out of scope in the samples are reported in `Data observations` and in the `DESIGN` comment, not filtered.
- Never reject rows to filter them, never filter rows to hide bad data. Why: `_rejected` is the list of what to fix at the source; out-of-scope rows would bury it.
- **Threshold**: write the rejection rate measured on the samples in `Data observations`. A threshold other than 5 % is stated in the `DESIGN` comment.

## Source drift

What the pipeline does when the source structure changes after delivery:

| Change in the source | Bronze | Silver |
|---|---|---|
| A new column | Keeps it: the batch write merges the schema | Selects only the contract columns and logs a warning naming the new column |
| A missing column, or a renamed one (missing + new) | Writes what it received | Fails the run before any write |
| A retyped column (typed formats only) | Fails the run | n/a |

Why: a bad value is set aside, a broken structure stops the run. A new column enters silver only through a ticket, as an additive contract change. The design's `Risks` says how each drift is detected.

## Beyond the defaults

Each of these needs the trigger in "Defaults". `medallion-architecture` says how to code them.

- **Snapshot** (values at regular dates, "stock at the end of each day"): key = entity key + `snapshot_date`; each run replaces the rows of its date. Prefer it to SCD2: it is idempotent per date and simple to test. ADR (history model).
- **SCD2** (exact validity period of each version): `valid_from`, `valid_to`, `is_current`; key = entity key + `valid_from`. Only when the ticket needs exact change dates. ADR (history model).
- **Facts/dimensions** in gold: `dim_*` has one row per member with a stable key, `fact_*` the measures at the event grain with the dimension keys. `Technical choices` names the needs that share the dimensions.
- **Partitioning** outside bronze: the contract's `Partitioning` gives the row count and the filter that justify it.
- **Watermark** in silver: `Technical choices` gives the measured run time, and `Replay and recovery` how to rebuild from scratch.
- **Merge in gold**: for a large history or a partial recompute; `Write mode` gives the recomputed period.

## Writing quality rules

Each `QR-n` names the table, the columns, a comparison and its threshold, so the test has one obvious expected value. Cover the kinds that apply: uniqueness, completeness, validity, reconciliation, referential integrity, volume.

| Not testable | Testable |
|---|---|
| "No duplicates" | QR-1 [run fails]: `order_id` is unique and non-null. |
| "Amounts are correct" | QR-2 [test only]: `amount_eur >= 0` for every row. |
| "Consistent with silver" | QR-3 [test only]: `sum(revenue_eur)` = `sum(silver.shop_orders.amount_eur)` where `status = 'paid'`. |
| "Customers are known" | QR-4 [test only]: every `customer_id` is in `silver.shop_customers.customer_id` (0 orphans). |
| "Enough data" | QR-5 [test only]: between 1,000 and 50,000 rows per run. |
| "Nothing lost" | QR-6 [run logs]: rows read = rows written + rows rejected + duplicates dropped + rows filtered. |

Each rule says where it is enforced:

| Level | What the code does | Default for |
|---|---|---|
| `run fails` | `run()` checks it and raises before writing | Gold key uniqueness, the rejection threshold |
| `run logs` | `run()` computes it and logs it at `info` | Count reconciliation between layers |
| `test only` | Nothing more than the transform: a test checks it | Value rules (the bad row is already rejected), metric formulas, referential integrity, volume bounds |

Leave the default level only when a breach must stop the pipeline (e.g. orphans that would make a gold metric wrong: `run fails`).

## When to write an ADR

Only for a choice that is hard to undo:
- a breaking change to a table whose contract is on `main` (after the PO's answer);
- an exception to a layer convention (`CLAUDE.md` 1.4);
- a new dependency (after the PO's approval);
- a history model: snapshot or SCD2.

Why: these are the choices someone will question in six months, and undoing them costs a migration. Every other choice is one line in the design's `Technical choices`. Template: `references/adr.md`.

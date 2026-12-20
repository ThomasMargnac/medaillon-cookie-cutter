---
name: data-design
description: Decision rules, anti-patterns and templates for the data architect's documents in docs/architecture/ (technical design, per-table data contracts for bronze and for silver/gold, ADRs). Covers where to split tables, choosing the grain, the key, the gold shape, the history model, version order and ties, deletes, reject vs filter and the rejection threshold, column types and names, technical columns per layer, personal data, source drift, partitioning and incremental processing, where each quality rule is enforced, and the evidence a non-default choice needs. Use when designing or changing tables, writing or changing a data contract, or recording an architecture decision.
---

# Data design

This skill says **how to decide** and **what to write**. The principles every design follows, the workflow and the pre-handoff checklist are in the data-architect agent file. How each layer is implemented is in the `medallion-architecture` skill, which points back here for every modeling choice. Apply them; don't copy them into the documents.

| Question | Where |
|---|---|
| Which tables, grain, key, shape, history, types, write mode? | This skill: Decisions |
| What goes in a design, a contract, an ADR? | This skill: Templates |
| How a layer is coded (readers, rejected table, deduplication, merge) | `medallion-architecture` |
| How the qa-analyst turns `QR-n` into tests | `data-testing` |
| How the code is checked against the design | `conformity-review` |

## Decisions at a glance

Start from the default. Leave it only on measured evidence (see "Evidence for a non-default choice"), and record the choice where the last column says.

| Decision | Default | Switch only when | Recorded in |
|---|---|---|---|
| Table boundaries | Bronze: one table per source entity. Silver: one per business entity. Gold: one per documented need. | Never: split further only on the criteria in "One table or two?" | Design |
| Key | Natural business key | No stable natural key: deterministic hash | Contract |
| Gold shape | Aggregate or wide table for one need | Two or more gold needs share the same dimensions: facts/dimensions | ADR |
| History | Current state (the merge or overwrite replaces values) | The ticket asks for past values: snapshot, then SCD2 | Contract + ADR |
| Version order | `_ingested_at`: the latest ingestion wins | The source delivers out of order and has a reliable update timestamp | Contract |
| Same key, same version order | Exact duplicates dropped and counted; different values rejected (`conflicting versions`) | The source has a reliable tie-break column (e.g. a sequence number) | Contract |
| Deletes in the source | Not propagated | The ticket needs them: soft-delete flag or periodic overwrite | Contract |
| Out-of-scope rows | Filtered, with the filter in the contract | Never rejected (see "Reject or filter?") | Contract |
| Rejection threshold | The run fails above 5 % of the rows read | The rate measured on the samples says otherwise: another threshold, or none | Contract |
| Column types | See "Columns: types and names"; money in `Decimal(18, 2)` | The samples need another precision or scale | Contract |
| Technical columns | Silver: `_batch_id`, `_source`, `_ingested_at` of the kept version. Gold: none. | Gold: a consumer needs the lineage | Contract |
| Personal data | Kept in bronze and silver, absent from gold | The ticket needs it in gold: only those columns, hashed when only joined or counted | Contract |
| Unexpected source column | Bronze keeps it; silver ignores it and logs a warning | Never: it enters silver through a ticket, as an additive change | Design (`Risks`) |
| Silver processing | Full bronze read, then merge | A full read is measurably slow: watermark | ADR |
| Gold write | Overwrite (`full_load`) | Large history or partial recompute: merge | Contract |
| Partitioning | Bronze by `_ingestion_date` only | More than a few million rows, read filtered by that column | ADR |
| Write mode | The layer convention (`CLAUDE.md` 1.4) | Any exception | ADR |

## Decisions

### One table or two?

Split into separate tables when any of these differs:
- **the grain**: "one row per order" and "one row per order line" are two tables;
- **the source**, in bronze: one table per source entity, even when two sources describe the same business entity;
- **the consumer need**, in gold: two dashboards with different questions get two tables, even if they share columns.

Keep one table when the grain, the key and the consumer are the same: add columns rather than a sibling table.

Litmus test: the grain fits in one sentence, "one row per X", with no "or". The table can also be rebuilt from its upstream tables alone.

### Grain

- In gold, start from **the consumer's question**, not the source schema. The grain is the finest level at which the consumer groups or filters.
- A need for detail and for totals means two grains: two tables, or the detail table only if the consumer can aggregate it. Never total rows mixed with detail rows.
- Write time grains fully: the unit and, for dates derived from timestamps, the time zone ("one row per store and calendar day, in Europe/Paris").

### Key

1. A natural key that is unique, non-null and **stable over time** in the samples: use it.
2. Unique only in combination: a composite key, every column non-null.
3. Duplicates in the samples are either versions of one entity (keep the latest by version order) or distinct rows (the key is incomplete). If the data doesn't settle which, it is a business question.
4. No natural key: a deterministic hash of the identifying columns, normalized first (trimmed, case fixed), named `<entity>_key`. Never a row number, a UUID, or anything that depends on read order: a replay must produce the same keys.

Emails, names and labels change: they aren't keys. If a source offers nothing better, write the risk in the design. In gold, `KEY` is the grain columns.

### Columns: types and names

Silver and gold columns get business names, set in the contract; bronze keeps the source names.

- **Names**: English snake_case. Each silver column names its bronze column in the contract's `Source` field: that is the rename mapping.
- **Suffixes and prefixes**: the unit in the name (`amount_eur`, `weight_kg`, `margin_pct`), `nb_` for counts, `is_` / `has_` for booleans, `_date` for days, `_at` for instants.
- **Types**:

| Values | Polars type | Why |
|---|---|---|
| Money | `pl.Decimal(18, 2)` | Sums are exact, so a reconciliation `QR-n` can test equality |
| Ratios, rates, physical measures | `pl.Float64` | A `QR-n` on them gives a tolerance |
| Counts, numeric identifiers | `pl.Int64` | |
| Codes, labels, identifiers with leading zeros | `pl.String` | `"00123"` cast to an integer loses its zeros |
| Days | `pl.Date` | |
| Instants | `pl.Datetime("us", "UTC")` | The source time zone is written in the contract |
| Flags | `pl.Boolean` | |

- A cast to `Decimal(18, 2)` rounds extra decimals silently: check the decimals on the samples, and use another scale (unit prices, exchange rates) when they need it.
- Gold columns are flat: no List or Struct.

### Technical columns per layer

| Layer | Technical columns | Why |
|---|---|---|
| Bronze | `_ingested_at`, `_ingestion_date`, `_source`, `_batch_id` | Idempotent append and partitioning |
| Silver | `_batch_id`, `_source`, `_ingested_at` of the kept version | A row traces back to its file; the watermark is there if silver turns incremental, with no schema change |
| Silver `_rejected` | Every bronze column as read, technical columns included, plus `_reject_reason` | The raw row is what someone fixes at the source |
| Gold | None | Aggregated and rebuilt every run: the lineage goes through silver |

List the technical columns in the contract's `Columns`, like any other column.

### Personal data

- Mark each personal data column `[PII]` in the contract and say in which layers it is kept.
- **Bronze and silver keep it**: bronze is faithful to the source, and silver is the trusted entity that later needs may read.
- **Gold leaves it out**, unless the ticket needs it. Then publish only the columns the need uses, and hash a column (SHA-256 of the normalized value) when the consumer only joins or counts on it.
- Never in logs, `_source` or `_reject_reason` (`CLAUDE.md` 4).

### History

| Need in the ticket | Model | Key | Write |
|---|---|---|---|
| Current values only | Current state | Entity key | Merge (silver), overwrite (gold) |
| Values at regular dates ("stock at the end of each day") | Periodic snapshot, `snapshot_date` column | Entity key + `snapshot_date` | Replace the rows of that `snapshot_date` |
| Exact validity period of each version | SCD2: `valid_from`, `valid_to`, `is_current` | Entity key + `valid_from` | Merge that closes the previous version |

- Prefer a snapshot to SCD2: it is idempotent per date and simple to test. Use SCD2 only when the ticket needs exact change dates.
- Bronze keeps every batch, so history can be rebuilt later from bronze. "We may need history some day" is not a reason to model it now.

### Late, corrected and deleted rows

- **Version order**: the contract names the column that decides the latest version of a key. By default it is `_ingested_at`, so a corrected file wins. Use a source update timestamp when the source can deliver an older version after a newer one.
- **Ties**: rows with the same key and the same version order value (by default, the same batch).
  - Identical on every column except the technical ones: exact duplicates. Keep one; count the others as duplicates dropped.
  - Different: nobody can tell which one is right. All of them go to `_rejected` with `_reject_reason = "conflicting versions"`, and the key keeps its previous value in silver.
  - If the source has a reliable tie-break column (a sequence number), the contract names it in `Version order` instead.
- **Deletes**: a merge never deletes. If the ticket needs deletes, choose a soft-delete flag (`is_deleted`, from a deletion signal in the source) or a periodic overwrite from a full extract, and write the choice in the contract's `Deletes` field.
- **Late rows in gold**: an overwrite recomputes everything, so late rows are absorbed by the next run. With a merge in gold, the contract says which periods each run recomputes (e.g. the last 7 days).

### Reject or filter?

- **Reject** a row that is **wrong**: it doesn't parse, its key is null, a value is outside the allowed values, or it conflicts with another version (see "Ties"). The row goes to `_rejected` with a reason, and someone should fix the source.
- **Filter** a row that is **valid but out of scope** (test orders, another country). Write the filter in the contract's `Scope filter` field, and count it in the reconciliation.
- Never reject rows to filter them, and never filter rows to hide bad data.
- **Threshold**: by default the run fails when more than 5 % of the rows read are rejected, so bad data doesn't flow silently. Set another threshold, or none, only from the rejection rate measured on the samples, written in `Data observations`.

### Source drift

What the pipeline does when the source structure changes after delivery:

| Change in the source | Bronze | Silver |
|---|---|---|
| A new column | Keeps it: the batch write merges the schema | Selects only the contract columns and logs a warning naming the new column |
| A missing column, or a renamed one (missing + new) | Writes what it received | Fails the run before any write |
| A retyped column (typed formats only) | Fails the run | n/a |

A new column enters silver only through a ticket, as an additive contract change. Write in the design's `Risks` how each drift is detected.

## Evidence for a non-default choice

A choice outside the "Default" column is recorded where the last column says. When that is an ADR, the ADR has:
- **the pressure, measured**: volume, run time, read pattern, or the number of needs sharing dimensions, as figures, with how they were measured;
- **why the default doesn't hold** under that pressure;
- **the trigger to revisit**: the measure that would prove the choice wrong (e.g. "the table is still under 1 million rows in six months: remove the partitioning").

When it is the contract, the contract field gives the observation that justifies it (e.g. "Threshold: 15 %, 11 % of the sample rows have no delivery date, a known source defect").

A hypothetical pressure ("it might grow", "someone may need history") is not evidence. Keep the default: bronze lets you rebuild the table later.

## Anti-patterns

| Anti-pattern | Instead |
|---|---|
| Mixed grain: order headers and lines, or detail and total rows, in one table | One table per grain |
| A silver table per file or extract (`silver.orders_2024`, `silver.orders_export_v2`) | One table per business entity; the file is lineage (`_source`), not a table |
| A gold table modeled on the source schema | Model it on the consumer's question |
| One metric name, two formulas (`revenue` including tax in one gold table, excluding it in another) | Write the formula in the contract; a different formula gets a different name (`revenue_excl_tax_eur`) |
| A key that changes or depends on read order: email, label, row number, UUID | See "Key" |
| Money in `Float64`, reconciled with an exact equality | `Decimal(18, 2)` (see "Columns: types and names") |
| Keeping "the last row" of two conflicting versions in one batch | Reject both (`conflicting versions`) |
| History "just in case": SCD2 or snapshots that no ticket asks for | Current state; bronze keeps the past |
| Personal data copied to gold "in case" | Only the columns the ticket needs, hashed when only joined or counted |
| `_rejected` used as a bin for out-of-scope rows | A scope filter in the contract |
| A rule written only in prose ("amounts must be correct") | A `QR-n` with a threshold (see "Writing quality rules") |

## Templates

### Design: `docs/architecture/<ticket-id>-design.md`

`<ticket-id>` is the number of the ticket (work package) in OpenProject, e.g. `docs/architecture/123-design.md`.

```markdown
# #<ticket-id> <ticket title> — Design

## Scope
- In: <tables created or changed, and the need they serve>
- Out: <what this design deliberately doesn't build, and what is deferred>

## Flow
<Diagram in text: source -> bronze.x -> silver.y (+ silver.y_rejected) -> gold.z>

## Data observations
<What the samples showed, and how it was measured: volumes, formats, encodings, decimals, key uniqueness and nulls, ties, rejection rate, anomalies.>

## Tables
| Table | Layer | Grain | Key | History | Write mode | Partitioning | Contract |
|---|---|---|---|---|---|---|---|

## Impact on existing tables
<Only when the ticket changes a table whose contract is on main.>
| Table | Change | Additive / breaking | Downstream affected | Existing rows updated by |
|---|---|---|---|---|

## Modules
| Module | Function signature | Reads | Writes | Order in MODULES |
|---|---|---|---|---|
| `bronze/shop_orders.py` | `transform(df: pl.DataFrame, source: str, batch_id: str, ingested_at: datetime) -> pl.DataFrame` | `data/landing/shop/*.csv` | `bronze.shop_orders` | 1 |
| `silver/shop_orders.py` | `transform(df: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]` (valid, rejected) | `bronze.shop_orders` | `silver.shop_orders`, `silver.shop_orders_rejected` | 1 |

## Technical choices
| Choice | Alternatives rejected, and why | ADR |
|---|---|---|

## Replay and recovery
<Per table: what a second run does. How to rebuild it from scratch. Backfill steps, if any.>

## Risks
| Risk | Detected by | Response |
|---|---|---|
| <e.g. the source adds a column> | <e.g. warning in the silver log> | <e.g. a ticket adds it to the contract if needed> |
| <e.g. the source renames a column> | <e.g. silver fails on the missing column> | <e.g. contract update, ADR if breaking> |

## Dependencies
<New Python dependencies needed, and why. Each one needs the user's approval.>

## Configuration
<New environment variables (names only, never values), what they hold, and whether they're secrets. They go in `.env.example`.>
```

- The module table is what lets the data-engineer and the qa-analyst work in parallel. Give exact `transform()` signatures: the run timestamp, the batch ID and the source name are parameters, never read inside `transform()`. `run()` has the standard parameters (`source_uri`, `table_uri`, `storage_options`, `run_ts`; `medallion-architecture`, "Anatomy of a table module"): name its signature only when a table has several inputs (one `<input>_uri` each).
- `Technical choices` holds every choice, default or not, in one line. Only the ones the "Decisions at a glance" table records in an ADR get one.
- `Risks` lists what could break the tables after delivery (source drift, key collisions, growth, late files), each with the rule, log or failure that reveals it.
- The design doesn't list test fixtures: the qa-analyst builds them from the samples.

### Bronze contract: `docs/architecture/contracts/bronze.<domain>_<entity>.md`

Bronze has no key, history, version order or rejection: silver owns them. Its contract says how to read the source and how to recognize a batch.

```markdown
# Contract — bronze.<domain>_<entity>

- Description: <the source entity, as received>
- Location: s3://bronze/<domain>_<entity>
- Source: <data/landing/<source>/<file pattern> | <endpoint and parameters, never a secret>>
- Format: <CSV | Excel | JSON | NDJSON | Parquet | API JSON>
- Reading: <encoding, separator, header line, footer lines to skip, quoting> | n/a
- Batch: `_batch_id` = <file name + content hash | endpoint + extraction window>
- Empty source: fail the run | log "nothing to ingest"
- Expected volume: <rows per batch, batches per run>
- Partitioning: `_ingestion_date`
- Write mode: batch replace on `_batch_id`
- Upstream: <source system>
- Downstream: <silver tables>

## Columns
| Name (as in the source) | Type (String for text formats, native otherwise) | Description |
|---|---|---|
| `_ingested_at` | Datetime(us, UTC) | Run timestamp |
| `_ingestion_date` | Date | Date of `_ingested_at`, partition column |
| `_source` | String | File name, or endpoint and parameters |
| `_batch_id` | String | See `Batch` |

## Quality rules
- QR-1 [run logs]: rows written = rows read from the source, per batch.
- QR-2 [test only]: ingesting the same batch twice leaves the row count unchanged.
- QR-3 [test only]: between <a> and <b> rows per batch.

## Changes
- YYYY-MM-DD (#<ticket-id>): created.
```

- `Columns` lists the columns the source had when the contract was written. A column the source adds later is kept by bronze (see "Source drift") and added here by the next ticket that touches the table.

### Silver and gold contract: `docs/architecture/contracts/<layer>.<domain>_<entity>.md`

```markdown
# Contract — <layer>.<domain>_<entity>

- Description: <what one row represents, and the need it serves>
- Location: s3://<layer>/<domain>_<entity>
- Grain: one row per <...>
- Primary / unique key: <columns>
- History: current state | snapshot per <date column> | SCD2
- Version order: <column that decides the latest version per key> | tie-break: <column> or default (exact duplicates dropped, conflicting versions rejected) (silver)
- Deletes: not propagated | soft-delete via <column> | periodic overwrite
- Scope filter: <condition on valid rows that are left out, or none>
- Expected volume: <order of magnitude per run and in total>
- Partitioning: <column or none>
- Write mode: <merge on key | overwrite | merge on <columns>, recomputing <period>>
- Upstream: <tables or sources>
- Downstream: <tables or consumers>

## Columns
| Name | Type (Polars) | Nullable | Source | Description | Allowed values / format |
|---|---|---|---|---|---|

## Quality rules
- QR-1 [run fails | run logs | test only]: <testable rule, e.g. "order_id is unique and non-null">
- QR-2 [...]: <e.g. "amount_eur >= 0 for every row">
- QR-3 [...]: <reconciliation with upstream>

## Rejected table (silver)
- Location: s3://silver/<domain>_<entity>_rejected
- Columns: every column of `bronze.<domain>_<entity>` as read, technical columns included, plus `_reject_reason` (String, reasons joined with "; ").
- Write mode: batch replace on `_batch_id`, as in bronze.
- Rules:
  - <condition> -> `_reject_reason = "<text>"`
  - same key and same version order, different values -> `_reject_reason = "conflicting versions"`
- Threshold: the run fails above 5 % of the rows read | <x> %, because <observation> | none, because <observation>

## Changes
- YYYY-MM-DD (#<ticket-id>): created.
```

- **Columns**: technical columns included (see "Technical columns per layer"). `Source` is the bronze column a silver column comes from (the rename mapping), or, in gold, the silver column or the formula (e.g. `sum(silver.shop_orders.amount_eur) where status = 'paid'`). `Allowed values / format` holds the unit, the allowed values or the format, and, for a nullable gold metric, what a null means.
- **Personal data**: start the description with `[PII]` and say in which layers the column is kept (see "Personal data").
- **Expected volume** gives the qa-analyst the bounds for the volume checks. Write it from the data observations.
- Gold has no `Rejected table` section: a row that is wrong in gold is a silver defect.

### Writing quality rules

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

Leave the default only when a breach must stop the pipeline (e.g. orphans that would make a gold metric wrong: `run fails`). The qa-analyst writes one test per rule, whatever its level; the data-engineer codes the `run fails` and `run logs` rules in `run()`, and the conformity review checks them.

### ADR: `docs/architecture/adr/NNNN-<title>.md`

```markdown
# ADR-NNNN — <title>

- Status: proposed | accepted | superseded by ADR-NNNN
- Date: YYYY-MM-DD
- Ticket: #<id>
- Supersedes: ADR-NNNN | none

## Context
<The problem and its constraints.>

## Evidence
<The measured pressure: figures and how they were measured. For a convention exception or a breaking change, the fact that forces it.>

## Decision

## Alternatives considered
<Each option and why it lost. The default is always one of them.>

## Consequences
<What gets easier, what gets harder, and what it would cost to reverse.>

## Revisit when
<The measure or event that would make this decision wrong.>
```

Write an ADR for:
- a breaking schema change;
- an exception to a layer convention;
- a new dependency;
- partitioning or incremental processing;
- facts/dimensions in gold;
- a history model (snapshot or SCD2);
- any choice someone would question in six months.

Don't write one for choices that follow the defaults: one line in the design's `Technical choices` is enough. When an ADR replaces another, set the old one's status to "superseded by ADR-NNNN" in the same commit.

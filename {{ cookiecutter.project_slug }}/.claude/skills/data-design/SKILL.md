---
name: data-design
description: Decision rules, anti-patterns and templates for the data architect's documents in docs/architecture/ (technical design, per-table data contracts, ADRs). Covers where to split tables, choosing the grain, the key, the gold shape, the history model, version order, deletes, reject vs filter, partitioning and incremental processing, and the evidence a non-default choice needs. Use when designing or changing tables, writing or changing a data contract, or recording an architecture decision.
---

# Data design

This skill says **how to decide** and **what to write**. The principles every design follows, the workflow and the pre-handoff checklist are in the data-architect agent file. How each layer is implemented is in the `medallion-architecture` skill. Apply them; don't copy them into the documents.

| Question | Where |
|---|---|
| Which tables, grain, key, shape, history, write mode? | This skill: Decisions |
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
| Deletes in the source | Not propagated | The ticket needs them: soft-delete flag or periodic overwrite | Contract |
| Out-of-scope rows | Filtered, with the filter in the contract | Never rejected (see "Reject or filter?") | Contract |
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

### History

| Need in the ticket | Model | Key | Write |
|---|---|---|---|
| Current values only | Current state | Entity key | Merge (silver), overwrite (gold) |
| Values at regular dates ("stock at the end of each day") | Periodic snapshot, `snapshot_date` column | Entity key + `snapshot_date` | Replace the rows of that `snapshot_date` |
| Exact validity period of each version | SCD2: `valid_from`, `valid_to`, `is_current` | Entity key + `valid_from` | Merge that closes the previous version |

- Prefer a snapshot to SCD2: it is idempotent per date and simple to test. Use SCD2 only when the ticket needs exact change dates.
- Bronze keeps every batch, so history can be rebuilt later from bronze. "We may need history some day" is not a reason to model it now.

### Late, corrected and deleted rows

- **Version order**: the contract names the column that decides the latest version of a key. By default it is `_ingested_at`, so a corrected file wins. Use a source update timestamp when the source can deliver an older version after a newer one, and say how ties are broken.
- **Deletes**: a merge never deletes. If the ticket needs deletes, choose a soft-delete flag (`is_deleted`, from a deletion signal in the source) or a periodic overwrite from a full extract, and write the choice in the contract's `Deletes` field.
- **Late rows in gold**: an overwrite recomputes everything, so late rows are absorbed by the next run. With a merge in gold, the contract says which periods each run recomputes (e.g. the last 7 days).

### Reject or filter?

- **Reject** a row that is **wrong**: it doesn't parse, its key is null, or a value is outside the allowed values. The row goes to `_rejected` with a reason, and someone should fix the source.
- **Filter** a row that is **valid but out of scope** (test orders, another country). Write the filter in the contract's `Scope filter` field, and count it in the reconciliation.
- Never reject rows to filter them, and never filter rows to hide bad data.

## Evidence for a non-default choice

Any choice outside the "Default" column needs an ADR with:
- **the pressure, measured**: volume, run time, read pattern, or the number of needs sharing dimensions, as figures, with how they were measured;
- **why the default doesn't hold** under that pressure;
- **the trigger to revisit**: the measure that would prove the choice wrong (e.g. "the table is still under 1 million rows in six months: remove the partitioning").

A hypothetical pressure ("it might grow", "someone may need history") is not evidence. Keep the default: bronze lets you rebuild the table later.

## Anti-patterns

| Anti-pattern | Instead |
|---|---|
| Mixed grain: order headers and lines, or detail and total rows, in one table | One table per grain |
| A silver table per file or extract (`silver.orders_2024`, `silver.orders_export_v2`) | One table per business entity; the file is lineage (`_source`), not a table |
| A gold table modeled on the source schema | Model it on the consumer's question |
| One metric name, two formulas (`revenue` including tax in one gold table, excluding it in another) | Write the formula in the contract; a different formula gets a different name (`revenue_excl_tax_eur`) |
| A key that changes or depends on read order: email, label, row number, UUID | See "Key" |
| History "just in case": SCD2 or snapshots that no ticket asks for | Current state; bronze keeps the past |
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
<Diagram in text: source -> bronze.x -> silver.y -> gold.z>

## Data observations
<What the samples showed, and how it was measured: volumes, formats, encodings, key uniqueness and nulls, anomalies.>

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
| `bronze/shop_orders.py` | `transform(df: pl.DataFrame, source: str, batch_id: str) -> pl.DataFrame` | `data/landing/shop/*.csv` | `bronze.shop_orders` | 1 |

## Technical choices
| Choice | Alternatives rejected, and why | ADR |
|---|---|---|

## Replay and recovery
<Per table: what a second run does. How to rebuild it from scratch. Backfill steps, if any.>

## Risks
| Risk | Detected by | Response |
|---|---|---|
| <e.g. the source renames a column> | <e.g. schema validation fails the run> | <e.g. contract update, ADR if breaking> |

## Dependencies
<New Python dependencies needed, and why. Each one needs the user's approval.>

## Configuration
<New environment variables (names only, never values), what they hold, and whether they're secrets. They go in `.env.example`.>
```

- The module table is what lets the data-engineer and the qa-analyst work in parallel. Give exact signatures.
- `Technical choices` holds every choice, default or not, in one line. Only the non-default ones get an ADR.
- `Risks` lists what could break the tables after delivery (source drift, key collisions, growth, late files), each with the rule, log or failure that reveals it.

### Data contract: `docs/architecture/contracts/<layer>.<domain>_<entity>.md`

```markdown
# Contract — <layer>.<domain>_<entity>

- Description: <what one row represents>
- Owner: data-architect
- Status: draft (ticket #<id>) | on main (merged YYYY-MM-DD)
- Location: s3://<layer>/<domain>_<entity>
- Grain: one row per <...>
- Primary / unique key: <columns>
- History: current state | snapshot per <date column> | SCD2
- Version order: <column that decides the latest version per key, and the tie-break> (silver)
- Deletes: not propagated | soft-delete via <column> | periodic overwrite
- Scope filter: <condition on valid rows that are left out, or none>
- Expected volume: <order of magnitude per run and in total>
- Partitioning: <column or none>
- Write mode: <append by _batch_id | merge on key | overwrite>
- Upstream: <tables or sources>
- Downstream: <tables or consumers>

## Columns
| Name | Type (Polars) | Nullable | Description | Allowed values / format |
|---|---|---|---|---|

## Quality rules
- QR-1: <testable rule, e.g. "order_id is unique and non-null">
- QR-2: <e.g. "amount_eur >= 0 for every row">
- QR-3: <reconciliation with upstream>

## Rejection rules (silver)
- <Condition> -> rejected with `_reject_reason = "<text>"`
- Rejection threshold: fail the run above <x> % of rows read | none

## Changes
- YYYY-MM-DD: created.
```

- **Columns**: for a personal data column, start its description with `[PII]` and say in which layer it is kept, masked or dropped. For a gold metric, put its formula and its unit in "Allowed values / format" (e.g. `sum(silver.shop_orders.amount_eur) where status = 'paid'`), and what a null means if it is nullable.
- **Expected volume** gives the qa-analyst the bounds for the volume checks. Write it from the data observations.

### Writing quality rules

Each `QR-n` names the table, the columns, a comparison and its threshold, so the test has one obvious expected value. Cover the kinds that apply: uniqueness, completeness, validity, reconciliation, referential integrity, volume.

| Not testable | Testable |
|---|---|
| "No duplicates" | QR-1: `order_id` is unique and non-null. |
| "Amounts are correct" | QR-2: `amount_eur >= 0` for every row. |
| "Consistent with silver" | QR-3: `sum(revenue_eur)` = `sum(silver.shop_orders.amount_eur)` where `status = 'paid'`. |
| "Customers are known" | QR-4: every `customer_id` is in `silver.shop_customers.customer_id` (0 orphans). |
| "Enough data" | QR-5: between 1,000 and 50,000 rows per run. |

The qa-analyst writes one test per rule.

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

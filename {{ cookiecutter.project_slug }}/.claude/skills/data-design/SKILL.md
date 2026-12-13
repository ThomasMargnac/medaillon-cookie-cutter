---
name: data-design
description: Templates and modeling rules for the data architect, covering the technical design, per-table data contracts and ADRs in docs/architecture/. Use when designing tables, writing or changing a data contract, or recording an architecture decision.
---

# Data design

## Modeling rules for a small project

- The simplest model that meets the ticket. Every table states why it exists.
- **Bronze**: one table per source entity, faithful to the source. All-String columns for text formats.
- **Silver**: one table per business entity, at a stated grain, with a business key. Invalid rows go to `<table>_rejected`.
- **Gold**: one table per need documented in the ticket. Choose the shape for the consumer:
  - an aggregate or wide table for one dashboard or one endpoint (the default);
  - facts/dimensions only when several gold needs share the same dimensions.
- **Write modes** follow the layer conventions in `CLAUDE.md` 1.4. Justify any exception in an ADR.
- **Partitioning**: bronze by `_ingestion_date` (the convention). Elsewhere, partition only when a table exceeds a few million rows and is read by that column. Small Delta tables don't benefit from it.
- **Incremental processing** (watermark) in silver: only when a full read of bronze becomes slow. Otherwise, merge the full bronze read: it's idempotent and simple.
- Look at real samples before deciding keys: check that candidate keys are unique and non-null in the data, and write down what you checked.

## Design: `docs/architecture/<ticket-id>-design.md`

`<ticket-id>` is the number of the ticket (work package) in OpenProject, e.g. `docs/architecture/123-design.md`.

```markdown
# #<ticket-id> <ticket title> — Design

## Flow
<Diagram in text: source -> bronze.x -> silver.y -> gold.z>

## Data observations
<What the samples showed: volumes, formats, encodings, key uniqueness, anomalies.>

## Tables
| Table | Layer | Grain | Key | Write mode | Partitioning | Contract |
|---|---|---|---|---|---|---|

## Modules
| Module | Function signature | Reads | Writes | Order in MODULES |
|---|---|---|---|---|
| `bronze/shop_orders.py` | `transform(df: pl.DataFrame, source: str, batch_id: str) -> pl.DataFrame` | `data/landing/shop/*.csv` | `bronze.shop_orders` | 1 |

## Technical choices
<Short list. Link ADRs for the non-trivial ones.>

## Dependencies
<New Python dependencies needed, and why. Each one needs the user's approval.>

## Configuration
<New environment variables (names only, never values), what they hold, and whether they're secrets. They go in `.env.example`.>
```

The module table is what lets the data-engineer and the qa-analyst work in parallel. Give exact signatures.

## Data contract: `docs/architecture/contracts/<layer>.<domain>_<entity>.md`

```markdown
# Contract — <layer>.<domain>_<entity>

- Description: <what one row represents>
- Owner: data-architect
- Status: draft (ticket #<id>) | on main (merged YYYY-MM-DD)
- Location: s3://<layer>/<domain>_<entity>
- Grain: one row per <...>
- Primary / unique key: <columns>
- Partitioning: <column or none>
- Write mode: <append by _batch_id | merge on key | overwrite>
- Upstream: <tables or sources>
- Downstream: <tables or consumers>

## Columns
| Name | Type (Polars) | Nullable | Description | Allowed values / format |
|---|---|---|---|---|

## Quality rules
- QR-1: <testable rule, e.g. "amount_eur >= 0">
- QR-2: <e.g. "row count >= silver.shop_orders rows minus rejected rows">
- QR-3: <reconciliation with upstream>

## Rejection rules (silver)
- <Condition> -> rejected with `_reject_reason = "<text>"`

## Changes
- YYYY-MM-DD: created.
```

Each quality rule must be testable. The qa-analyst writes one test per rule.

## ADR: `docs/architecture/adr/NNNN-<title>.md`

```markdown
# ADR-NNNN — <title>

- Status: proposed | accepted | superseded by ADR-NNNN
- Date: YYYY-MM-DD

## Context
## Decision
## Alternatives considered
## Consequences
```

Write an ADR for:
- a breaking schema change;
- an exception to a layer convention;
- a new dependency;
- partitioning or incremental processing;
- any choice someone would question in six months.

Don't write one for choices that simply follow the conventions.

# Design template: `docs/architecture/<ticket-id>-design.md`

`<ticket-id>` is the OpenProject work package number, e.g. `docs/architecture/123-design.md`, or the local ID of a ticket created in fallback mode (`CLAUDE.md` 2.7), e.g. `docs/architecture/L1-design.md`.

```markdown
# #<ticket-id> <ticket title> — Design

## Scope
- In: <tables created or changed, and the need they serve>
- Out: <what this design deliberately doesn't build, and what is deferred>

## Flow
<Diagram in text: source -> bronze.x -> silver.y (+ silver.y_rejected) -> gold.z>

## Data observations
<What the samples showed, and how it was measured: volumes, formats, encodings, decimals, key uniqueness and nulls, ties, rejection rate, rows that look out of scope, anomalies.>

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
<New Python dependencies needed, and why. Each one needs the PO's approval.>

## Configuration
<New environment variables (names only, never values), what they hold, and whether they're secrets. They go in `.env.example`.>
```

- **Modules** is what lets the data-engineer and the qa-analyst work in parallel. Give exact `transform()` signatures: the run timestamp, the batch ID and the source name are parameters, never read inside `transform()`. `run()` has the standard parameters (`medallion-architecture`, "Anatomy of a table module"): name its signature only when a table has several inputs (one `<input>_uri` each).
- **Technical choices** holds every choice that has no contract field (gold shape, watermark...), and every choice that leaves a default, one line each with the measured fact behind it. The `ADR` column is filled only for the cases in "When to write an ADR".
- **Risks** lists what could break the tables after delivery (source drift, key collisions, growth, late files), each with the rule, log or failure that reveals it.
- The design doesn't list test fixtures: the qa-analyst builds them from the samples.

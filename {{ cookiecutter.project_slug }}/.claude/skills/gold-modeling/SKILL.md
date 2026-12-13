---
name: gold-modeling
description: How to build gold tables from silver with Polars. Gold tables are usage-oriented, one per documented need (aggregates, wide tables, or facts and dimensions). Covers grain, joins without fan-out, aggregations, consumer-friendly types and overwrite or merge. Use when designing, adding or changing a module in src/<package>/gold/.
---

# Gold modeling

Gold = **business-ready tables, one per need documented in a ticket** (a dashboard, an API endpoint, a report). Consumers read them as they are, with no joins and no business logic on their side.

## Rules

- Table `s3://gold/<domain>_<entity>`, module `gold/<domain>_<entity>.py`. Name tables after what they hold (`sales_daily`, `customer_summary`, `fact_orders`, `dim_customer`).
- Reads from **silver only**, never bronze.
- One stated **grain** per table, and `KEY` = the grain columns, validated unique before writing.
- `SCHEMA` copied from the contract. **The columns are a contract with the consumer**: renaming, removing or retyping a column is a breaking change. It needs a contract update, an ADR, and, once the contract is on `main`, the PO's approval (`CLAUDE.md` 2.5).
- **Write**: `full_load` (overwrite) by default, since gold tables are cheap to recompute. Use a merge only when the contract says so (large history, partial recompute).

## Shapes

- **Aggregate or wide table** (the default): one table serving one dashboard or one endpoint, with dimensions denormalized next to the metrics.
- **Facts/dimensions**: when several gold needs share dimensions. `dim_*` has one row per member with a stable key; `fact_*` holds the measures at the event grain with the dimension keys.

## Building the table

1. Start from the silver table at the target grain (or the finest one, then aggregate).
2. **Joins**: `how="left"` from the main table unless dropping rows is specified. Prevent fan-out:
   ```python
   df = df.join(dim, on="customer_id", how="left", validate="m:1")   # fails if dim isn't unique
   ```
3. **Aggregations**: `group_by(KEY).agg(...)`. Name each metric explicitly, with the unit in the name (`revenue_eur`, `nb_orders`).
4. **Precompute** what consumers would otherwise recompute: labels, flags, ratios, period columns.
5. **Types**:
   - flat columns only (no List or Struct);
   - `pl.Date` for days, `pl.Datetime` in UTC for timestamps;
   - `pl.Float64` for amounts, or `pl.Decimal` when exact cents matter.
   For each nullable metric, the contract says what a null means.
6. Log rows read per input and rows written.

## Writing (in `run()`)

```python
validate_columns(df, SCHEMA)
dupes = df.filter(pl.struct(KEY).is_duplicated())
if dupes.height:
    raise ValueError(f"Duplicate keys on {KEY}: {dupes.select(KEY).unique().head(5).to_dicts()}")
full_load(df, table_uri, storage_options)
```

`transform()` takes one DataFrame argument per silver input, so the tests don't need storage.

## Checklist

- [ ] Grain, key and columns match the contract; the consumer need is documented in the ticket.
- [ ] No join fan-out (`validate="m:1"`) and no unintended row loss.
- [ ] Metrics checked against a hand-computed example (the qa-analyst will too).
- [ ] Module registered in `gold/__main__.py`.

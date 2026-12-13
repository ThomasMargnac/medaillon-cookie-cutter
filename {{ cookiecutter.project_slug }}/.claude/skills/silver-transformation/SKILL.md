---
name: silver-transformation
description: How to turn bronze tables into clean, typed, deduplicated silver tables with Polars, covering renaming, casting, European formats, rejected rows, deduplication, validation and merge on business key. Use when designing, adding or changing a module in src/<package>/silver/.
---

# Silver transformation

Silver = **one clean table per business entity**, typed as in its data contract and deduplicated on its business key. It's the layer everything downstream trusts.

## Rules

- Table `s3://silver/<domain>_<entity>`, module `silver/<domain>_<entity>.py`. Rejected rows go to `s3://silver/<domain>_<entity>_rejected`.
- Reads from bronze only.
- `SCHEMA` and `KEY` constants copied from the data contract.
- **Write: merge (upsert) on the business key** with `incremental_load`.

## Transformation steps

1. **Rename** with an explicit mapping dict, as in the contract (`df.rename(RENAMES)`).
2. **Clean strings**: `str.strip_chars()`. Turn empty strings and the placeholders listed in the contract (`""`, `"-"`, `"N/A"`) into null.
3. **Parse and cast** each column with `strict=False`. European decimals: `str.replace(",", ".")` before casting (or `parse_european_decimal_columns`). Dates: `str.to_date(format, strict=False)` / `str.to_datetime(...)`.
4. **Flag invalid rows** instead of failing the whole run:
   - a value that was present but failed to parse;
   - a null in a non-nullable column or in the key;
   - a value outside the allowed values in the contract.
5. **Split**: valid rows continue; invalid rows go to `_rejected` with the **raw values** and a `_reject_reason`.
6. **Deduplicate on `KEY`**, keeping the latest: `df.sort("_ingested_at").unique(subset=KEY, keep="last", maintain_order=True)`. A merge fails if the source has duplicate keys, so this step is mandatory.
7. **Select the contract columns** in order (`cast_to_schema(df, SCHEMA)` or `df.select(SCHEMA.names())`).

Pattern for steps 3 to 5 (tested with Polars):

```python
typed = raw.with_columns(
    pl.col("order_id").cast(pl.Int64, strict=False),
    pl.col("amount").str.replace(",", ".").cast(pl.Float64, strict=False),
)
reasons = pl.concat_list(
    pl.when(pl.col("order_id").is_null()).then(pl.lit("null key: order_id")),
    pl.when(raw["amount"].is_not_null() & pl.col("amount").is_null()).then(pl.lit("invalid amount")),
).list.drop_nulls().list.join("; ")
flagged = typed.with_columns(reasons.alias("_reject_reason"))
valid = flagged.filter(pl.col("_reject_reason") == "").drop("_reject_reason")
rejected = raw.with_columns(flagged["_reject_reason"]).filter(pl.col("_reject_reason") != "")
```

Keep `transform()` pure: return both frames (`tuple[pl.DataFrame, pl.DataFrame]`) or expose `split_valid_rejected()` separately, as the design says.

## Writing (in `run()`)

```python
validate_columns(valid, SCHEMA, skip_full_null_check=NULLABLE_COLUMNS)   # schema drift fails the run
predicate = " AND ".join(f"source.{k} = target.{k}" for k in KEY)
incremental_load(valid, table_uri, predicate, storage_options)
```

- **Rejected table**: keep `_batch_id` on the rejected rows and write them with the same batch replace as bronze, so re-runs don't duplicate them.
- **Missing or unexpected columns** (schema drift in bronze) fail the run. Rejection is for bad values, not a broken structure.
- **Rejection rate**: if the contract sets a threshold (e.g. more than 5 % rejected), fail above it. Bad data shouldn't flow silently.
- A merge doesn't delete rows that disappeared from the source. If deletions matter, the contract says how (soft-delete flag, periodic overwrite).
- Log rows read, valid, rejected and written.

## Checklist

- [ ] `SCHEMA`, `KEY` and the rejection rules match the contract exactly.
- [ ] Invalid values go to `_rejected` with a clear reason; structural drift fails.
- [ ] Deduplicated before the merge; running twice gives the same table.
- [ ] Module registered in `silver/__main__.py`, after its bronze dependencies have run.

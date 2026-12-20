---
name: medallion-architecture
description: End-to-end patterns for the bronze -> silver -> gold medallion pipeline with Polars and Delta Lake (deltalake) on RustFS. Covers the role and write mode of each layer, the anatomy of a table module, bronze ingestion from files and REST APIs (idempotent append per batch, technical columns), silver conformation (typing, rejected rows, deduplication, merge on key), gold modeling (grain, joins without fan-out, aggregates), incremental processing, the run order, validation and reconciliation between layers, and per-layer table maintenance. Use when designing, adding, changing, reviewing or running any table in src/<package>/bronze/, silver/ or gold/.
---

# Medallion architecture

One pipeline, three layers, data flowing one way. Each layer has **one responsibility**, so any table can be rebuilt from the layer before it.

This skill says **how** each layer is coded. **Which** choice to make (grain, key, types, history, ties, rejection threshold, gold shape, write mode, partitioning, incremental processing) is decided in the `data-design` skill and written in the contract: follow the contract.

```
data/landing/<source>/ | REST API
        │  ingest as received (append per _batch_id)
        ▼
s3://bronze/<domain>_<entity>          raw, faithful to the source
        │  type, clean, reject, deduplicate (merge on key)
        ▼
s3://silver/<domain>_<entity>          one clean table per business entity
s3://silver/<domain>_<entity>_rejected
        │  join, aggregate, publish (overwrite or merge)
        ▼
s3://gold/<domain>_<entity>            one table per documented need
```

## Architecture overview

| Layer | Purpose | Reads | Write mode | Schema | Profile | Consumers |
|---|---|---|---|---|---|---|
| Bronze | Keep the source as received, so silver can be rebuilt | Landing files, APIs | Append, idempotent per `_batch_id` (batch replace) | Schema-on-read: all-String for text formats, native types otherwise | Write-heavy, append-only, partitioned by `_ingestion_date` | Silver only |
| Silver | Conform: one clean, typed, deduplicated table per business entity | Bronze only | Merge on the business key (`incremental_load`) | Enforced: `SCHEMA` and `KEY` from the contract | Balanced: merged every run, read by gold | Gold, analysts |
| Gold | Publish: business-ready tables, one per need in a ticket | Silver only | Overwrite (`full_load`) by default, merge when the contract says so | Strictly governed: the columns are a contract with the consumer | Read-optimized: flat, precomputed, small | Dashboards, APIs, reports |

Names: table `<layer>.<domain>_<entity>` -> `s3://<layer>/<domain>_<entity>`, module `src/<package>/<layer>/<domain>_<entity>.py`. snake_case; technical columns start with `_`.

## Must / Prefer / Avoid

### Must

- **One table = one module**, registered in its layer's `__main__.py` (`MODULES`) in dependency order. Each exposes `run()` with no arguments.
- **Delta everywhere**, written with `utils.load` (`full_load`, `incremental_load`) or `deltalake`, with `utils.config.STORAGE_OPTIONS`.
- **The contract is the schema**: `SCHEMA` and `KEY` constants are copied from `docs/architecture/contracts/<layer>.<domain>_<entity>.md`, never inferred from the data past bronze.
- **Technical columns in bronze** (`_ingested_at`, `_ingestion_date`, `_source`, `_batch_id`); silver carries `_batch_id`, `_source` and `_ingested_at` of the kept version, gold none (`data-design`, "Technical columns per layer").
- **Quality rules between bronze and silver**: bad values go to `<table>_rejected` with a `_reject_reason`; a missing or retyped column fails the run.
- **Quality rules marked `run fails` or `run logs`** in the contract are coded in `run()`; `test only` rules need nothing beyond the transform.
- **Validate the schema before every write** (`validate_columns`) and **check after each layer**: rows read = rows written + rejected + duplicates dropped (+ rows filtered on purpose, as the contract says), logged at `info`.
- **Idempotent**: running a module twice on the same input gives the same table. A run that fails halfway is simply run again: no state outside the tables.
- **Run in order**: bronze, then silver, then gold. The runner stops at the first failure, so a downstream table is never built on a failed upstream one.

### Prefer

- **Full reads, then merge**: it is idempotent and simple. Incremental processing (watermark) only when the design asks for it (`data-design`).
- **The lazy API** for reads (`pl.scan_delta`), selecting the needed columns and filtering early, then one `collect()`.
- **Pure `transform()` functions** (DataFrames and plain values in, DataFrame out), with all I/O, the clock and the environment in `run()`.
- **Helpers in `utils/`** only once a second table needs them, with unit tests.

### Avoid

- Skipping silver (gold reading bronze), or writing to an upstream layer.
- Business logic, renaming or typing in bronze; a plain append without batch replace.
- `datetime.now()` or randomness in a key or in `transform()`.
- Side files, checkpoints or watermarks stored outside the tables.
- Hardcoded endpoints or credentials: `STORAGE_OPTIONS` and environment variables only.
- Collecting a whole table to count it or to read one column; row-wise Python (`map_elements`, `iter_rows`); pandas or Spark.
- `vacuum`, or any delete or overwrite of existing data, without the PO's go-ahead (stop case, `CLAUDE.md` 2.5).
- Partitioning a table the contract doesn't partition (bronze: `_ingestion_date`; elsewhere only with an ADR, `data-design`).

## Anatomy of a table module

Every layer follows the same shape, so a reader always knows where the I/O is.

```python
"""Silver table shop_orders: one row per order. Contract: docs/architecture/contracts/silver.shop_orders.md."""

import logging
from datetime import UTC, datetime

import polars as pl

from <package>.utils.config import STORAGE_OPTIONS
from <package>.utils.load import incremental_load
from <package>.utils.schema import validate_columns

logger = logging.getLogger(__name__)

SOURCE_URI = "s3://bronze/shop_orders"
TABLE_URI = "s3://silver/shop_orders"
SCHEMA = pl.Schema({"order_id": pl.Int64, "amount_eur": pl.Decimal(18, 2), "order_date": pl.Date})
KEY = ["order_id"]


def transform(df: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """<numpy docstring, see .claude/rules/coding-rules.md 4.1>"""
    ...  # pure: no I/O, no clock, no environment; returns (valid, rejected)


def run(
    source_uri: str = SOURCE_URI,
    table_uri: str = TABLE_URI,
    storage_options: dict[str, str] | None = STORAGE_OPTIONS,
    run_ts: datetime | None = None,
) -> None:
    """<numpy docstring>"""
    run_ts = run_ts or datetime.now(UTC)
    raw = pl.scan_delta(source_uri, storage_options=storage_options).collect()
    df, rejected = transform(raw)  # rejected: batch replace at f"{table_uri}_rejected", see "Silver: conform"
    validate_columns(df, SCHEMA)
    incremental_load(df, table_uri, " AND ".join(f"source.{k} = target.{k}" for k in KEY), storage_options)
    logger.info("silver.shop_orders: %d rows read, %d rows written", raw.height, df.height)
```

The design gives the exact `transform()` signature: the qa-analyst writes its tests against it before the code exists. If a transform needs the run timestamp, the batch ID or the source name, they are parameters.

`run()` always takes these four parameters, defaulting to the module's constants, so the runner calls it with no argument and the integration tests point it at `tmp_path` with a fixed `run_ts`:
- `source_uri`: the upstream table, or the landing folder in bronze. A table with several inputs takes one `<input>_uri` per input instead (`orders_uri`, `customers_uri`);
- `table_uri`: the table written. The rejected table is `f"{table_uri}_rejected"`;
- `storage_options`: `STORAGE_OPTIONS`, or `None` for a local path;
- `run_ts`: the run timestamp, timezone-aware UTC. It is read from the clock only here, when it is `None`, and passed to whatever stamps a time.

Inside `run()`, use the parameters, never the constants.

## Bronze: ingest as received

Bronze keeps the source **as it was received**. No cleaning, no renaming, no business logic.

### Rules

- **Text formats (CSV, Excel, HTML) are stored as all-String columns.** Typing belongs to silver. A failed cast must never block ingestion.
- Already-typed formats (Parquet, JSON, API responses) keep their native types. Nested JSON objects stay as Struct/List columns, or as a JSON string if their shape varies.
- Keep the source column names. Only fix names Delta rejects (empty, duplicated): suffix them and note it in the `DELIVERY` comment.
- **A new source column is kept**: the batch write merges the schema (`schema_mode="merge"`), and older rows read it as null. Silver ignores it until a ticket adds it to the contract.
- Technical columns:
  - `_ingested_at`: `run_ts`, the run timestamp (`pl.lit(run_ts, dtype=pl.Datetime("us", "UTC"))`). Not `utils.schema.add_timestamp_column`, which reads the clock itself;
  - `_ingestion_date`: date of `_ingested_at`, the partition column;
  - `_source`: file name, or API endpoint and parameters (never a secret);
  - `_batch_id`: **deterministic** identifier of what was ingested: file name plus content hash, or endpoint plus extraction window. The same input gives the same `_batch_id`.
- **Idempotent append**: writing a batch replaces the rows of that `_batch_id`. Re-running never duplicates.

### Idempotent append per batch

```python
from deltalake import DeltaTable, write_deltalake

def append_batch(df: pl.DataFrame, table_uri: str, batch_id: str, storage_options) -> None:
    if not DeltaTable.is_deltatable(table_uri, storage_options=storage_options):
        write_deltalake(table_uri, df.to_arrow(), partition_by=["_ingestion_date"], storage_options=storage_options)
        return
    escaped = batch_id.replace("'", "''")
    write_deltalake(
        table_uri,
        df.to_arrow(),
        mode="overwrite",
        predicate=f"_batch_id = '{escaped}'",
        partition_by=["_ingestion_date"],
        schema_mode="merge",  # a new source column is added, not refused
        storage_options=storage_options,
    )
```

The first bronze table that needs this moves it to `utils/load.py` with tests.

`_batch_id` for a file: `f"{path.name}:{hashlib.sha256(path.read_bytes()).hexdigest()[:12]}"`. A corrected file with the same name gets a new batch, and the old batch stays. The contract says whether silver keeps the latest batch per key.

### Files

- Land them in `data/landing/<source>/`. `run()` ingests every file there by default: re-ingesting known files is harmless, thanks to the batch replace.
- Readers:
  ```python
  pl.read_csv(path, infer_schema=False, separator=";")   # all String
  pl.read_excel(path, infer_schema_length=0)             # needs fastexcel: a dependency, ask first
  pl.read_parquet(path); pl.read_json(path); pl.read_ndjson(path)
  ```
- **Encoding**: Polars reads UTF-8 only. For Latin-1/cp1252: `pl.read_csv(io.StringIO(path.read_bytes().decode("cp1252")), infer_schema=False)`. Check accents on a sample.
- Look at the raw file before writing the reader: separator, header row, footer lines, quoting.
- An empty file or an empty folder is an explicit error (or an explicit "nothing to ingest" log, as the contract says), never a silent empty write.

### REST APIs

- **Client**: the stdlib `urllib.request` is enough for JSON APIs. A dedicated HTTP library is a new dependency: it goes through the design and the user's approval.
- **Secrets**: API keys come from environment variables, read in `utils/config.py` (add the name to `.env.example`, without its value). Never log them or write them in `_source`.
- **Timeouts** on every request (e.g. 30 s).
- **Retries** with exponential backoff on network errors, 429 and 5xx (3 to 5 attempts). Honour `Retry-After`. Never retry other 4xx errors: fail with the response body. Pattern (`try` / `except` / `else`, see 4.3 in `.claude/rules/coding-rules.md`):
  ```python
  import json
  import time
  import urllib.error
  import urllib.request

  MAX_ATTEMPTS = 4
  RETRYABLE_STATUS = {429, 500, 502, 503, 504}


  def fetch_json(url: str, headers: dict[str, str]) -> object:
      """<numpy docstring, see .claude/rules/coding-rules.md 4.1>"""
      for attempt in range(1, MAX_ATTEMPTS + 1):
          request = urllib.request.Request(url, headers=headers)
          try:
              with urllib.request.urlopen(request, timeout=30) as response:
                  body = response.read()
          except urllib.error.HTTPError as exc:
              if exc.code not in RETRYABLE_STATUS or attempt == MAX_ATTEMPTS:
                  logger.error("GET %s failed with HTTP %d: %s", url, exc.code, exc.read()[:500])
                  raise
              retry_after = exc.headers.get("Retry-After", "")
              delay = int(retry_after) if retry_after.isdigit() else 2**attempt
              logger.warning("GET %s returned HTTP %d, retry %d/%d in %ds", url, exc.code, attempt, MAX_ATTEMPTS, delay)
          except (urllib.error.URLError, TimeoutError) as exc:
              if attempt == MAX_ATTEMPTS:
                  logger.error("GET %s failed after %d attempts: %s", url, attempt, exc)
                  raise
              delay = 2**attempt
              logger.warning("GET %s failed (%s), retry %d/%d in %ds", url, exc, attempt, MAX_ATTEMPTS, delay)
          else:
              return json.loads(body)
          time.sleep(delay)
      raise AssertionError("unreachable")
  ```
  Log the URL without its credentials: an API key passed in the query string goes in a header instead.
- **Pagination**: follow the API's scheme (page/offset, cursor, `next` link) until exhausted. Guard against infinite loops with a max-page limit that fails loudly.
- **Rate limits and quotas**: respect them. A paid or quota-limited API beyond sampling is a stop case (`CLAUDE.md` 2.5): post a `QUESTION` and stop.
- **Extraction window**: for incremental APIs (`updated_since`), the window bounds are part of `_batch_id`. Read the last successful bound from the bronze table (`max` of a column), never from a side file.
- **Raw responses**: one row per API record. Keep the response fields as they are.

At the end of `run()`, log the source, `_batch_id`, the rows read and the rows written.

## Silver: conform

Silver = **one clean table per business entity**, typed as in its contract and deduplicated on its business key. It is the layer everything downstream trusts.

### Rules

- Reads from bronze only. Rejected rows go to `s3://silver/<domain>_<entity>_rejected`.
- `SCHEMA` and `KEY` constants copied from the contract.
- **Write: merge (upsert) on the business key** with `incremental_load`.

### Transformation steps

1. **Rename** with an explicit mapping dict, taken from the `Source` column of the contract (`df.rename(RENAMES)`).
2. **Clean strings**: `str.strip_chars()`. Turn empty strings and the placeholders listed in the contract (`""`, `"-"`, `"N/A"`) into null.
3. **Parse and cast** each column to its contract type with `strict=False` (money: `pl.Decimal(18, 2)`). European decimals: `str.replace(",", ".")` before casting (or `parse_european_decimal_columns`). Dates: `str.to_date(format, strict=False)` / `str.to_datetime(...)`.
4. **Flag invalid rows** instead of failing the whole run:
   - a value that was present but failed to parse;
   - a null in a non-nullable column or in the key;
   - a value outside the allowed values in the contract.
5. **Split**: valid rows continue; invalid rows go to `_rejected` with the **raw values** and a `_reject_reason`.
6. **Deduplicate on `KEY`**, in three moves (a merge fails if the source has duplicate keys, so this step is mandatory):
   - among rows with the same key **and** the same version order value (the contract's `Version order`, `_ingested_at` by default), drop exact duplicates (same values on every non-technical column), counted as duplicates dropped;
   - rows still sharing a key and a version order value are conflicting versions: all of them go to `_rejected` with `_reject_reason = "conflicting versions"`;
   - keep the latest version per key: `df.sort(VERSION_ORDER).unique(subset=KEY, keep="last", maintain_order=True)`.
7. **Select the contract columns** in order (`cast_to_schema(df, SCHEMA)` or `df.select(SCHEMA.names())`). A bronze column the contract doesn't list is dropped here: log a warning naming it.

Pattern for steps 3 to 5:

```python
typed = raw.with_columns(
    pl.col("order_id").cast(pl.Int64, strict=False),
    pl.col("amount").str.replace(",", ".").cast(pl.Decimal(18, 2), strict=False),
)
reasons = pl.concat_list(
    pl.when(pl.col("order_id").is_null()).then(pl.lit("null key: order_id")),
    pl.when(raw["amount"].is_not_null() & pl.col("amount").is_null()).then(pl.lit("invalid amount")),
).list.drop_nulls().list.join("; ")
flagged = typed.with_columns(reasons.alias("_reject_reason"))
valid = flagged.filter(pl.col("_reject_reason") == "").drop("_reject_reason")
rejected = raw.with_columns(flagged["_reject_reason"]).filter(pl.col("_reject_reason") != "")
```

Keep `transform()` pure: return both frames (`tuple[pl.DataFrame, pl.DataFrame]`, valid then rejected) or expose `split_valid_rejected()` separately, as the design says.

### Writing (in `run()`)

```python
validate_columns(valid, SCHEMA, skip_full_null_check=NULLABLE_COLUMNS)   # a missing contract column fails the run
predicate = " AND ".join(f"source.{k} = target.{k}" for k in KEY)
incremental_load(valid, table_uri, predicate, storage_options)
```

- **Rejected table**: the bronze columns as read (technical columns included) plus `_reject_reason`, written with the same batch replace as bronze, so re-runs don't duplicate them. It is described in the silver contract's `Rejected table` section.
- **A missing or retyped column** fails the run before any write. Rejection is for bad values, not a broken structure. An unexpected bronze column is not drift for silver: it is dropped at step 7 with a warning.
- **Rejection rate**: fail before any write above the contract's threshold (5 % of the rows read by default). Bad data must not flow silently.
- A merge doesn't delete rows that disappeared from the source. If deletions matter, the contract says how (soft-delete flag, periodic overwrite).
- Log rows read, valid, rejected, duplicates dropped and written.

### Incremental processing (when the design asks for it)

By default silver reads the whole bronze table and merges: idempotent and simple. When that becomes slow, the design (with an ADR) switches to a watermark taken **from the target table**, never from a side file. Silver must then carry `_ingested_at`:

```python
target_exists = DeltaTable.is_deltatable(table_uri, storage_options=storage_options)
source = pl.scan_delta(source_uri, storage_options=storage_options)
if target_exists:
    watermark = (
        pl.scan_delta(table_uri, storage_options=storage_options)
        .select(pl.col("_ingested_at").max())
        .collect()
        .item()
    )
    source = source.filter(pl.col("_ingested_at") > watermark)
raw = source.collect()
```

A re-ingested bronze batch gets a new `_ingested_at`, so it is picked up. The design also says how to rebuild from scratch (a full read with the same code, as a backfill: a stop case if it overwrites data).

## Gold: publish

Gold = **business-ready tables, one per need documented in a ticket** (a dashboard, an API endpoint, a report). Consumers read them as they are, with no joins and no business logic on their side.

### Rules

- Name tables after what they hold (`sales_daily`, `customer_summary`, `fact_orders`, `dim_customer`).
- Reads from **silver only**, never bronze.
- One stated **grain** per table, and `KEY` = the grain columns, validated unique before writing.
- `SCHEMA` copied from the contract. **The columns are a contract with the consumer**: renaming, removing or retyping a column is a breaking change. It needs a contract update, an ADR, and, once the contract is on `main`, the PO's approval (`CLAUDE.md` 2.5).
- **Write** as the contract says: `full_load` (overwrite) by default, `incremental_load` when the contract says merge.
- No technical columns and no personal data unless the contract lists them (`data-design`).

### Shapes

The contract says which shape (the rule is in `data-design`):
- **Aggregate or wide table**: one table serving one dashboard or one endpoint, with dimensions denormalized next to the metrics.
- **Facts/dimensions**: `dim_*` has one row per member with a stable key; `fact_*` holds the measures at the event grain with the dimension keys.

### Building the table

1. Start from the silver table at the target grain (or the finest one, then aggregate).
2. **Joins**: `how="left"` from the main table unless dropping rows is specified. Prevent fan-out:
   ```python
   df = df.join(dim, on="customer_id", how="left", validate="m:1")   # fails if dim isn't unique
   ```
3. **Aggregations**: `group_by(KEY).agg(...)`. Name each metric explicitly, with the unit in the name (`revenue_eur`, `nb_orders`).
4. **Precompute** what consumers would otherwise recompute: labels, flags, ratios, period columns.
5. **Types** as in the contract (rules in `data-design`, "Columns: types and names"): flat columns only, money in `pl.Decimal(18, 2)`. For each nullable metric, the contract says what a null means.
6. **Sort** by the column consumers filter on most (usually the date) before writing: Delta file statistics then let readers skip files.

`transform()` takes one DataFrame argument per silver input, so the tests don't need storage.

### Writing (in `run()`)

```python
validate_columns(df, SCHEMA)
dupes = df.filter(pl.struct(KEY).is_duplicated())
if dupes.height:
    raise ValueError(f"Duplicate keys on {KEY}: {dupes.select(KEY).unique().head(5).to_dicts()}")
full_load(df, table_uri, storage_options)
```

Log rows read per input and rows written.

## End-to-end flow

### Adding a source, from landing to gold

1. **Look at the data**: a sample of the source (columns, types, nulls, key candidates, formats, encoding, volume).
2. **Contracts**: one per table (the `_rejected` table is a section of the silver contract), with grain, key, write mode and `QR-n` reconciliation rules (`data-design` skill).
3. **Bronze** module: ingest, register in `bronze/MODULES`, run `python -m <package>.bronze`, read the table back.
4. **Silver** module: conform, register in `silver/MODULES` after its bronze dependencies, run `python -m <package>.silver`, check the reconciliation with bronze.
5. **Gold** module: publish, register in `gold/MODULES` after its silver dependencies, run `python -m <package>.gold`, check the metrics against a hand-computed example.
6. **Whole pipeline**: `python -m <package>` (needs RustFS running, `docker compose ps`), then **a second run**: the tables must not grow or change.

Don't stop after writing the code: a table is done when it has been run, read back and reconciled.

### Validation after each layer

| After | Check |
|---|---|
| Bronze | Rows written = rows read from the source; one `_batch_id` per input; re-run gives the same row count. |
| Silver | Rows read = valid + rejected (+ filtered on purpose); valid - duplicates dropped = rows written; `KEY` unique and non-null; rejection rate under the contract's threshold. |
| Gold | `KEY` unique; no fan-out (row count at the expected grain); metrics reconcile with silver (e.g. sum of `revenue_eur` = sum of silver amounts in scope). |

Read the tables back lazily to check them:

```python
pl.scan_delta("s3://silver/shop_orders", storage_options=STORAGE_OPTIONS).select(
    pl.len().alias("rows"),
    pl.col("order_id").n_unique().alias("distinct_keys"),
    pl.col("order_id").null_count().alias("null_keys"),
).collect()
```

## Table maintenance per layer

Maintenance is done **only when the design asks for it**, after a measured problem (many small files, slow reads).

| Layer | Profile | Maintenance when needed |
|---|---|---|
| Bronze | Write-heavy, many small appends | `DeltaTable(uri, storage_options=...).optimize.compact()` on old partitions |
| Silver | Merged every run, read by gold | `optimize.compact()` after many merges |
| Gold | Read-heavy, rewritten by overwrite | Sorting before the write is usually enough; `optimize.z_order([<filter columns>])` for a large table read by several columns |

`vacuum` deletes files and breaks time travel: always `dry_run=True` first, and the real run is a stop case (`CLAUDE.md` 2.5).

## Checklists

**Bronze**
- [ ] All-String columns for text formats; source names kept.
- [ ] Technical columns present; deterministic `_batch_id`; running twice gives the same table.
- [ ] Empty source handled explicitly.
- [ ] Timeouts, retries and pagination guard for APIs; no secret in code, logs or `_source`.
- [ ] Module registered in `bronze/__main__.py`.

**Silver**
- [ ] `SCHEMA`, `KEY` and the rejection rules match the contract exactly.
- [ ] Invalid values and conflicting versions go to `_rejected` with a clear reason; a missing or retyped column fails; an unexpected column is dropped with a warning.
- [ ] Deduplicated before the merge; running twice gives the same table.
- [ ] Rows read = valid + rejected (+ filtered), logged; the rejection threshold and the other `run fails` / `run logs` rules coded in `run()`.
- [ ] Module registered in `silver/__main__.py`, after its bronze dependencies.

**Gold**
- [ ] Grain, key and columns match the contract; the consumer need is documented in the ticket.
- [ ] Reads silver only; no join fan-out (`validate="m:1"`) and no unintended row loss.
- [ ] Metrics checked against a hand-computed example (the qa-analyst will too).
- [ ] Module registered in `gold/__main__.py`, after its silver dependencies.

**Whole pipeline**
- [ ] `python -m <package>` passes, and a second run changes nothing.
- [ ] Every layer's counts reconcile with the one before.

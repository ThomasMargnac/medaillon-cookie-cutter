---
name: bronze-ingestion
description: How to ingest raw data into the bronze layer from files (CSV, Excel, JSON, Parquet) and REST APIs as raw Delta tables, using idempotent append per batch, technical columns and partitioning by ingestion date. Use when designing, adding or changing a source or a module in src/<package>/bronze/.
---

# Bronze ingestion

Bronze keeps the source **as it was received**, so silver can always be rebuilt from it. No cleaning, no renaming, no business logic.

## Rules

- Table `s3://bronze/<domain>_<entity>`, module `bronze/<domain>_<entity>.py`.
- **Text formats (CSV, Excel, HTML) are stored as all-String columns.** Typing belongs to silver. A failed cast must never block ingestion.
- Already-typed formats (Parquet, JSON, API responses) keep their native types. Nested JSON objects stay as Struct/List columns, or as a JSON string if their shape varies.
- Keep the source column names. Only fix names Delta rejects (empty, duplicated): suffix them and note it in the `DELIVERY` comment.
- Technical columns:
  - `_ingested_at`: timestamp of the run (`add_timestamp_column(df, "_ingested_at")`);
  - `_ingestion_date`: date of `_ingested_at`, the partition column;
  - `_source`: file name, or API endpoint and parameters;
  - `_batch_id`: **deterministic** identifier of what was ingested: file name plus content hash, or endpoint plus extraction window. The same input gives the same `_batch_id`.
- **Idempotent append**: writing a batch replaces the rows of that `_batch_id`. Re-running never duplicates.

## Idempotent append per batch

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
        storage_options=storage_options,
    )
```

The first bronze table that needs this moves it to `utils/load.py` with tests.

`_batch_id` for a file: `f"{path.name}:{hashlib.sha256(path.read_bytes()).hexdigest()[:12]}"`. A corrected file with the same name gets a new batch, and the old batch stays. Say in the contract whether silver keeps the latest batch per key.

## Files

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

## REST APIs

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
- **Extraction window**: for incremental APIs (`updated_since`), the window bounds are part of `_batch_id`. Store the last successful bound in the bronze table (`max` of a column) rather than in a side file.
- **Raw responses**: one row per API record. Keep the response fields as they are.

## Logging

At the end of `run()`, log the source, `_batch_id`, the rows read and the rows written.

## Checklist

- [ ] All-String columns for text formats; source names kept.
- [ ] Deterministic `_batch_id`; running twice gives the same table.
- [ ] Empty source handled explicitly.
- [ ] Timeouts, retries and pagination guard for APIs; no secret in code or logs.
- [ ] Module registered in `bronze/__main__.py`.

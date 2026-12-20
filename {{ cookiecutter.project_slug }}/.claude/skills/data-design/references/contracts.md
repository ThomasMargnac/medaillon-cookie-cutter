# Contract templates

One contract per table, in `docs/architecture/contracts/<layer>.<domain>_<entity>.md`. The `_rejected` table is a section of the silver contract.

## Bronze: `bronze.<domain>_<entity>.md`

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

`Columns` lists the source columns when the contract is written. A column the source adds later is kept by bronze ("Source drift") and added here by the next ticket that touches the table.

## Silver and gold: `<layer>.<domain>_<entity>.md`

```markdown
# Contract — <layer>.<domain>_<entity>

- Description: <what one row represents, and the need it serves>
- Location: s3://<layer>/<domain>_<entity>
- Grain: one row per <...>
- Primary / unique key: <columns>
- History: current state | snapshot per <date column> | SCD2
- Version order: <column that decides the latest version per key> | tie-break: <column> or default (exact duplicates dropped, conflicting versions rejected) (silver)
- Deletes: not propagated | soft-delete via <column> | periodic overwrite (PO decision <D-n> when the source can delete)
- Scope filter: <condition from the ticket> | none
- Expected volume: <order of magnitude per run and in total>
- Partitioning: <column, with the measure that justifies it> | none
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

- **Columns**: technical columns included ("Technical columns per layer"). `Source` is the bronze column a silver column comes from (the rename mapping), or, in gold, the silver column or the formula (e.g. `sum(silver.shop_orders.amount_eur) where status = 'paid'`). `Allowed values / format` holds the unit, the allowed values or the format, the time zone of a date derived from an instant, and, for a nullable gold metric, what a null means.
- **Personal data**: start the description with `[PII]` and say in which layers the column is kept ("Personal data").
- **Expected volume** gives the qa-analyst the bounds for the volume checks. Write it from the data observations.
- Gold has no `Rejected table` section: a row that is wrong in gold is a silver defect.

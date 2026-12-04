---
name: data-testing
description: How the QA analyst tests a medallion project with pytest and Polars. Covers unit tests of transform functions, integration tests on fixtures in tmp_path, data quality tests on the real Delta tables, mapping tests to acceptance criteria and contract rules, and the QA report. Use when writing, running or reporting tests.
---

# Data testing

Tests are written **from the spec and the data contracts, not from the code**. A test whose expected value was read off the implementation proves nothing.

## Traceability

Every acceptance criterion (`AC-n` in the spec) and every quality rule (`QR-n` in a contract) gets at least one test. Put the ID in the test name or docstring so the QA report can map them:

```python
def test_silver_shop_orders_qr2_amount_non_negative(...):
    """QR-2 (contracts/silver.shop_orders.md): amount_eur >= 0."""
```

## Level 1: unit (`tests/unit/<layer>/test_<module>.py`)

- Test each `transform()` behaviour, using the signature from the design: casting, rejection rules, deduplication, joins, aggregations, technical columns.
- **Small inline DataFrames** (2 to 5 rows). Each row exists for a reason: the duplicate, the null key, the malformed value.
- Use **hand-computed** expected values, compared with `polars.testing.assert_frame_equal`.
- Error paths: `pytest.raises(ValueError, match=...)`.
- Follow the existing style in `tests/unit/utils/`: fixtures in the layer's `conftest.py`, named `df_<function>_<case>`; `pytest_lazy_fixtures.lf` for parametrization; a string block at the top of the file listing what the tests ensure.

## Level 2: integration (`tests/integration/<layer>/`)

- Chain `run()` calls on **fixtures** (`tests/fixtures/<source>/`: small, anonymized real-format samples). Delta tables live in `tmp_path`, with `storage_options=None`. No Docker.
- Test at least:
  - a bronze ingestion per source format (encoding, separator, real headers);
  - **idempotency**: run twice, same tables (`assert_frame_equal(..., check_row_order=False)`);
  - the bronze -> silver -> gold chain for the main acceptance criteria;
  - rejected rows landing in `_rejected` with the expected reasons.
- APIs: never call the real API. Monkeypatch the fetch function to return recorded responses from `tests/fixtures/`, including a paginated case and an error or retry case.

```python
def test_silver_shop_orders_is_idempotent(tmp_path, bronze_shop_orders_df):
    bronze, silver = str(tmp_path / "bronze"), str(tmp_path / "silver")
    full_load(bronze_shop_orders_df, bronze)
    run(source_uri=bronze, table_uri=silver, storage_options=None)
    first = pl.read_delta(silver)
    run(source_uri=bronze, table_uri=silver, storage_options=None)
    assert_frame_equal(pl.read_delta(silver), first, check_row_order=False)
```

## Level 3: data quality (`tests/data_quality/<layer>/`)

These run on the **real tables** produced by `python -m {{ cookiecutter.project_slug }}`, read-only, through the `storage_options` fixture in `tests/data_quality/conftest.py` (which skips them when RustFS is unreachable). One test per contract rule:

- **schema**: columns and types equal the contract;
- **uniqueness** of the key;
- **nullability** of the non-nullable columns;
- **allowed values** and ranges;
- **volume**: non-empty, and within expected bounds when the contract gives them;
- **reconciliation between layers**: silver rows + rejected rows = distinct bronze keys; gold totals = silver totals.

```python
def test_silver_shop_orders_key_unique(storage_options):
    df = pl.read_delta("s3://silver/shop_orders", storage_options=storage_options)
    assert df.filter(pl.struct(KEY).is_duplicated()).height == 0
```

Never write to `s3://` from a test.

## Running

```bash
.venv/bin/pytest tests/unit tests/integration   # unit + integration
.venv/bin/pytest tests/data_quality             # data quality (after `python -m {{ cookiecutter.project_slug }}`, RustFS running)
```

pytest exits with code 5 when it collects no tests (e.g. an empty `tests/data_quality/` on a new project). That isn't a failure.

During the build phase, the code may not exist yet. List the tests that can't import or fail, and that's expected. Don't weaken a test to make it pass.

## QA report: comment on the task work package

Post it on the work package named in your brief. Each iteration is a new comment: never edit a past report.

```markdown
**[qa-analyst] QA report — iteration N**

### Scope
<Tables, modules and spec version tested.>

### Tests run
| Level | Passed | Failed | Skipped |
|---|---|---|---|

### Coverage
| Requirement | Tests |
|---|---|
| AC-1 | test_... |
| QR-2 (silver.shop_orders) | test_... |

### Defects
| ID | Severity | Description | Reproduction | Code defect or contract ambiguity? |
|---|---|---|---|---|
| DEF-1 | major | Duplicate order_id in silver | `pytest tests/data_quality/silver/test_shop_orders.py::test_..._key_unique` | Code |

### Verdict
Ready | Not ready — <why>
```

`DEF-n` IDs are local to the report. The project-manager turns the defects into Bug work packages. In a re-test, refer to a defect by its Bug work package (`#<id>`) when one exists.

Severities:
- **blocking**: wrong or lost data in a gold output, a non-idempotent run, a crash;
- **major**: a contract rule violated, an acceptance criterion not met;
- **minor**: cosmetic, a log or a message, no effect on the data.

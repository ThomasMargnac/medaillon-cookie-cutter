---
name: data-testing
description: How the QA analyst tests a medallion project with pytest and Polars. Covers unit tests of transform functions, integration tests on fixtures in tmp_path, data quality tests on the real Delta tables, mapping tests to acceptance criteria and contract rules, and the QA report. Use when writing, running or reporting tests.
---

# Data testing

Tests are written **from the spec and the data contracts, not from the code**. A test whose expected value was read off the implementation proves nothing.

## Test first

Tests are the red step of Test Driven Development (see "Code quality rules" in `CLAUDE.md`): you write them **before** the data-engineer writes the code, from the signatures in the design.

1. Write the tests for a module from its contract and the acceptance criteria.
2. Run them. Each one must fail **for the right reason**: `ModuleNotFoundError` / `ImportError` because the module doesn't exist yet, or an assertion on the expected value. A test that fails on its own error (typo, broken fixture, wrong signature compared with the design) is fixed now. A test that already passes before the code exists tests nothing: rewrite it.
3. List the failing tests in your report: they are the data-engineer's target. The data-engineer never changes them.

Every defect you report later also gets its reproduction test first: it fails until the fix, then stays in the suite as a regression test.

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
.venv/bin/pytest tests/unit tests/integration --cov   # unit + integration, with coverage (fails under 80 %)
.venv/bin/pytest tests/data_quality             # data quality (after `python -m {{ cookiecutter.project_slug }}`, RustFS running)
```

pytest exits with code 5 when it collects no tests (e.g. an empty `tests/data_quality/` on a new project). That isn't a failure.

During the build phase, the code may not exist yet. List the tests that can't import or fail, and that's expected. Don't weaken a test to make it pass.

Test code passes `.venv/bin/pre-commit run --all-files` like the rest: ruff, mypy (annotations optional in `tests/`, but the bodies are type-checked) and gitleaks. Use `logging` or assertions, never `print`. Fixtures contain no secret and no real personal data.

## Coverage

- In the test phase, always run with `--cov`. The terminal report lists the coverage of `src/` per file, with the `Missing` lines; the run fails under 80 % (`pyproject.toml`, `[tool.coverage.report]`).
- Under the threshold, or a contract rule in a `Missing` line: write the missing test from the contract. If the uncovered code isn't described by any document, it's either a contract gap or dead code: report it as a defect, don't write a test from the code.
- Never write a test whose only purpose is to execute lines: every test asserts a behaviour from a document. Never lower the threshold or add `# pragma: no cover`.

## QA report: comment on the task work package

Post it on the work package named in your brief. Each iteration is a new comment: never edit a past report.

```markdown
**[qa-analyst] QA report — iteration N**

### Scope
<Tables, modules and spec version tested.>

### Tests run
| Level | Passed | Failed | Skipped |
|---|---|---|---|

### Code coverage
`src/` coverage: NN % (threshold 80 %). Files under the threshold: ...

### Requirements coverage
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
- **blocking**: wrong or lost data in a gold output, a non-idempotent run, a crash, a regression (a test that passed before now fails), a secret found by gitleaks;
- **major**: a contract rule violated, an acceptance criterion not met, coverage under 80 %, a mypy error in `src/`;
- **minor**: cosmetic, a log or a message, no effect on the data.

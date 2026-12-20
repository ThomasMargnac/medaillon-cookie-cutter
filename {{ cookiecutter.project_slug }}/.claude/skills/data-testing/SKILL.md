---
name: data-testing
description: How tests are written, run and judged in this medallion project with pytest and Polars, by the qa-analyst (red-step tests, verification) and the data-engineer (tests of its utils/ helpers, reading the red tests and their failures). Covers the test matrix and the design techniques that turn each acceptance criterion and contract rule into cases, testing a quality rule by its enforcement level, assertions that pin down behaviour (mutation check, no tautology, realistic fixtures, safe parametrize IDs), personal data, unit tests of transform functions, integration tests of run() in tmp_path, fixture files and coverage. Its references cover reading pytest results, triaging failures, the TEST comment and the severities. Use when writing, running, triaging or reporting tests.
---

# Data testing

Tests are written **from the spec and the data contracts, not from the code**. A test whose expected value was read off the implementation proves nothing.

This skill says **how** to test. **When** and in which order (red step, verification, re-test, a contested test) is in the qa-analyst's instructions; the TDD loop is in `CLAUDE.md` 3.

Read when needed:
- [references/pytest-results.md](references/pytest-results.md): exit codes, reading a run, triaging a failure. Before judging any run.
- [references/test-comment.md](references/test-comment.md): the `TEST` comment templates, `DEF-n` IDs and severities. Before posting a `TEST`.

## Traceability

Every acceptance criterion (`AC-n` in the ticket's description) and every quality rule (`QR-n` in a contract) gets at least one test. Put the ID in the test name or docstring so the `TEST` comment can map them:

```python
def test_silver_shop_orders_qr2_amount_non_negative(...):
    """QR-2 (contracts/silver.shop_orders.md): amount_eur >= 0."""
```

## Test matrix

Completeness is measured with the matrix, not with a number of tests or a coverage percentage. Build it before writing any test and put it in the red-step `TEST` comment. It has one row per case:

| Requirement | Case | Technique | Level | Test |
|---|---|---|---|---|
| QR-2 | `amount_eur` = 0 is kept | Boundary values | unit | `test_silver_shop_orders_qr2_amount_zero_kept` |
| QR-2 | `amount_eur` = -0.01 goes to `_rejected` (`negative_amount`) | Boundary values | unit | `test_silver_shop_orders_qr2_amount_negative_rejected` |
| AC-1 | re-run of the same batch leaves silver unchanged | State transitions | integration | `test_silver_shop_orders_is_idempotent` |
| QR-5 | between 1,000 and 50,000 rows per run | — | — | `Non couvert` : règle `test only` sans contrôle dans `run()`, invérifiable sur fixture |

Rules:

- **Expand each requirement into its cases.** "QR-2: `amount_eur >= 0`" is a heading, not one case: below, at and above the boundary, and null if the column is nullable.
- **One assertion per independent case.** Each stated boundary (before / at / after), empty input, rejection reason or write-mode state gets its own row. A parametrized happy path doesn't stand in for any of them.
- **Stop when a new case catches no new bug.** A case is worth adding when it would fail under a plausible bug that no other case catches (see "Mutation check"). Two inputs that take the same path and break the same way are one case: parametrize them or keep one.
- **Every row ends with a test name**, or `Non couvert` with the reason (a `QUESTION`, a blocker, a rule nothing can check on a fixture). Never drop a row.

### Design techniques

Derive the cases from the contracts with these techniques, applied to data:

| Technique | Applied to | Typical cases |
|---|---|---|
| Equivalence partitioning | Each typed column, each source format | One valid value per class; one invalid value per rejection reason |
| Boundary values | Ranges, dates, lengths, volumes, thresholds | Min, max, just outside; null; empty string; empty input frame; a single row |
| Decision tables | Rejection rules, gold rules with several conditions | One row per combination the contract defines, including a row that breaks several rules when the contract says which reason wins |
| State transitions | Write modes: append per `_batch_id`, merge, overwrite | Empty target; first run; re-run with the same batch (idempotency); new batch; updated key; late or out-of-order row |
| Negative testing | Structure and errors | Missing column, or wrong type in a typed source, fails before any write; a new source column is kept in bronze and ignored by silver (no failure); API error and retry; unreadable file |
| Reconciliation | Between layers | Counts and totals bronze → silver + `_rejected` → gold |

Data has its own traps: encodings and accents, separators and decimal commas, leading or trailing spaces, case, a duplicated key whose rows differ (which one wins), time zones and date formats. Cover the ones the source can produce.

## Testing a quality rule by its enforcement level

Each `QR-n` says where it is enforced (`data-design`, "Writing quality rules"). That decides the test:

| Level | What the code does | Test | Assert |
|---|---|---|---|
| `run fails` | `run()` checks the rule and raises before writing | integration | The exception (`pytest.raises(<type>, match=<stable part>)`) **and** nothing written: the target and `_rejected` tables don't exist after a first run (`DeltaTable.is_deltatable(uri)` is false), or keep their version (`DeltaTable(uri).version()`) after a later one |
| `run logs` | `run()` computes the figure and logs it | integration | The reconciliation, by reading each table back from its own URI (see "No tautology"). Never the log text |
| `test only` | Nothing beyond the transform | unit | The output of `transform()` |

- **Thresholds** (rejection rate, volume bounds marked `run fails`): one case just under the threshold (the run succeeds and writes) and one just over (it raises and writes nothing). With the default threshold, "fails above 5 %": 1 rejected row out of 20 passes (exactly 5 %), 1 out of 19 fails.
- **Large inputs** for a threshold or a volume bound are built in `conftest.py` with Polars (`pl.int_range`, `pl.repeat`), deterministically, never with random sampling and never as a big file in `tests/fixtures/`.
- **A `test only` rule that only real data can show** (a volume bound, a rate on the real source) has nothing to test on a fixture: give it a `Non couvert` row with that reason and a line in `Points d'attention`. It is not a `QUESTION`.

## Assertions that pin down behaviour

A test that would also pass with wrong code gives a false green. Check each test against these rules before the red-step `TEST`.

### Mutation check

Each test must fail under at least one plausible bug in the code it targets. Two quick questions for every test: would it fail if `transform()` returned its input unchanged? If it returned an empty frame with the right schema? If not, the assertions are too weak.

Typical bugs in a medallion pipeline, and the case that catches them:

| Code under test | Plausible bug | Case that catches it |
|---|---|---|
| Range rule (`amount_eur >= 0`) | `>` instead of `>=` | A row exactly at the boundary |
| Cast or parse | `strict=False` turns a malformed value into a silent null | A malformed value: assert it lands in `_rejected`, not as a null in the valid rows |
| Rejection rule | Rows dropped instead of written to `_rejected`, or the wrong reason | Assert the `_rejected` frame with its `_reject_reason`, not only the valid rows |
| Deduplication on `KEY` | `keep="first"` or `"any"`, or no sort before `unique` | A duplicated key whose rows differ, with the latest one **not** last in the input order |
| Merge (`incremental_load`) | Insert instead of update, or a predicate on the wrong column | An existing key with a changed value: one row, with the new value |
| Append per `_batch_id` | Append without replacing the batch | The same batch run twice: same row count |
| Gold join | Inner instead of left, or fan-out | A fact with no match in the dimension; an exact row count at the grain |
| Aggregation | Wrong function (`mean` for `sum`), wrong group key, nulls counted | Groups of at least two rows with different values, and a null in the metric |
| Dates and time zones | Naive vs UTC, wrong day | A timestamp near midnight in the source's time zone |
| `run fails` rule | Checked after the write, or not at all | A breach: assert the exception and that no table was written |
| Hashed `[PII]` column | No normalization before hashing, or the raw value kept | Two spellings of one value (case, spaces) giving the same hand-computed hash |

### No tautology

The expected value is written by hand, from the documents. It is never computed by the code under test, nor by a copy of its logic:

- don't build `expected` with the same Polars expression as the code (`expected = df.filter(pl.col("amount_eur") >= 0)`): write the expected frame literally;
- don't derive one side of a reconciliation from the other (`rejected = bronze - silver`, then `silver + rejected == bronze` is always true): read each side from its own table;
- don't call `transform()` to build the fixture of a test that checks `transform()`.

### Realistic fixtures

Never give the parameter under test a value that makes the bug invisible. Empty frames and single rows are boundary cases in their own right, never the main case of a behaviour.

| Behaviour | Degenerate fixture (proves nothing) | Realistic fixture |
|---|---|---|
| Deduplication | One row per key | At least two rows for one key, with different values and `_ingested_at` |
| Merge | Empty target table only | Target already holding the key, plus a new key |
| Idempotency | Two runs on two different `tmp_path` targets | Two runs on the same target, with two different `run_ts` |
| Aggregation | One row per group (`sum` = `mean` = `max`) | Several rows per group, with different values |
| Join | Every key matches (inner = left) | One key without a match |
| Rejection rate threshold | No rejected row | Rejected rows just under and just over the threshold |
| Time zones | UTC data only | Data in the source's time zone, across a day boundary |

### Assert the contract, nothing incidental

Assert what a document defines: columns, types, values, keys, `_reject_reason`, counts. Don't make a test depend on what no document defines, or it fails on a harmless change:

- row order: `check_row_order=False` unless the contract defines an order (Polars `unique` and `group_by` don't keep it by default);
- log messages, the number of calls to an internal helper, the full text of an error message (match its stable part with `match=`). The one exception is personal data, below: its absence from the logs is a rule;
- the clock: `run()` and the transforms that stamp a time take it as a parameter (`run_ts`). Pass a fixed, timezone-aware value and assert exactly that value. If the design's signature has no such parameter, that is a testability gap: post a `QUESTION`.

Strengthen weak assertions:

| Weak | Why | Strong |
|---|---|---|
| `assert df.height > 0`, `assert not df.is_empty()` | Passes with wrong rows | `assert_frame_equal(result, expected)` on a hand-written frame |
| `assert result.height == 3` alone | Right count, wrong rows | The count and the content, or the set of keys |
| `assert "amount_eur" in df.columns` | Passes with the wrong type or values | `assert result.schema == EXPECTED_SCHEMA`, taken from the contract |
| `assert rejected.height == 1` | Passes with the wrong row or reason | Assert the rejected key and its `_reject_reason` |
| `pytest.raises(Exception)` | Also catches a typo in the test | `pytest.raises(ValueError, match="...")` |

### Parametrization and test IDs

- Parametrize the inputs that prove **the same behaviour** (three malformed date formats, same rejection reason). A different behaviour (another reason, a boundary, the empty input) is a separate test.
- Test IDs end up in the pytest output and in the `TEST` comment. With `lf("df_<function>_<case>")`, the ID is the fixture name: good. With literal values, pytest builds the ID from the data, so pass explicit `ids=["comma_decimal", "null_key"]`: short, ASCII, naming the case. Accents, control characters, long strings and personal-looking values belong in the data, never in the ID.
- Never clean up a tricky value (an accent, a non-breaking space, a control character) to make a test or a report easier: it is the case being tested.

## Personal data

For each column marked `[PII]` in a contract, test what the contract says about it:

- **Absent from gold** (the default): the schema assertion against the contract already proves it. Don't add a separate `not in columns` test.
- **Hashed in gold**: the expected hash is a literal in the test, computed once by hand from the normalized value, with the normalized input in a comment. The input frame holds two spellings of the same value (`" Jane.Doe@Example.com"`, `"jane.doe@example.com"`): both must give that literal.
- **Never in the logs**: run `run()` with `caplog.set_level(logging.DEBUG)` and assert that no `[PII]` value of the fixture appears in any `record.getMessage()`, rejected rows included.
- Kept in bronze, silver and `_rejected`: nothing to test beyond the schema.

The values themselves are fake (see "Fixture files").

## Unit tests (`tests/unit/<layer>/test_<module>.py`)

- Test each `transform()` behaviour, using the signature from the design: casting, rejection rules, deduplication, joins, aggregations, technical columns.
- **Input frames live in the layer's `conftest.py`**, as fixtures named `df_<function>_<case>` and passed with `pytest_lazy_fixtures.lf`. Each one is small (2 to 5 rows), and each row carries a comment naming its case: the duplicate, the null key, the malformed value.
- **The expected frame is written literally in the test**, next to its assertion, with hand-computed values, and compared with `polars.testing.assert_frame_equal`.
- Error paths: `pytest.raises(ValueError, match=...)`.
- A string block at the top of each test file lists what its tests ensure.
- `tests/unit/utils/` is the model for this structure (conftest, naming, `lf`, string block). Its assertions predate this skill: follow "Assertions that pin down behaviour", not them.
- The data-engineer's tests of a new `utils/` helper follow the same rules, in `tests/unit/utils/`.

## Integration tests

| Folder | What it tests |
|---|---|
| `tests/integration/<layer>/` | One table's `run()` |
| `tests/integration/pipeline/` | A chain of `run()` calls across layers (bronze → silver → gold) |

`run()` takes its inputs and outputs as parameters, defaulting to the module's constants (`medallion-architecture`, "Anatomy of a table module"): `source_uri` (one `<input>_uri` per input when there are several), `table_uri`, `storage_options` and `run_ts`. Tests pass paths in `tmp_path`, `storage_options=None` and a fixed `run_ts`; the rejected table is at `f"{table_uri}_rejected"`. No Docker, no real bucket.

Test at least:
- a bronze ingestion per source format (encoding, separator, real headers), from `tests/fixtures/<source>/`;
- **idempotency** of each table (below);
- each `run fails` rule, and the `run logs` reconciliation;
- rejected rows landing in `_rejected` with the expected reasons;
- the bronze → silver → gold chain for the main acceptance criteria, in `tests/integration/pipeline/`.

**Idempotency** is tested like a real re-run: the same input, the same target, a **later** `run_ts`.
- Bronze stamps the run time: compare every column except `_ingested_at` and `_ingestion_date`, then assert that the replaced batch carries the second `run_ts`.
- Silver and gold read no clock: compare the whole table.

```python
FIXTURES = Path(__file__).parents[2] / "fixtures"
RUN_1 = datetime(2026, 3, 1, 23, 30, tzinfo=UTC)
RUN_2 = datetime(2026, 3, 2, 8, 0, tzinfo=UTC)
CLOCK_COLUMNS = ["_ingested_at", "_ingestion_date"]


def test_bronze_shop_orders_rerun_same_batch_is_idempotent(tmp_path):
    """AC-1: re-ingesting the same file changes nothing but the run time."""
    landing, table = str(FIXTURES / "shop"), str(tmp_path / "shop_orders")
    run(source_uri=landing, table_uri=table, storage_options=None, run_ts=RUN_1)
    first = pl.read_delta(table)
    run(source_uri=landing, table_uri=table, storage_options=None, run_ts=RUN_2)
    second = pl.read_delta(table)
    assert_frame_equal(second.drop(CLOCK_COLUMNS), first.drop(CLOCK_COLUMNS), check_row_order=False)
    assert second["_ingested_at"].unique().to_list() == [RUN_2]
```

**APIs**: never call the real API. Monkeypatch the fetch function to return recorded responses from `tests/fixtures/`, including a paginated case and an error or retry case.
- Patch the name **where the module under test looks it up**: `monkeypatch.setattr("{{ cookiecutter.project_slug }}.bronze.shop_api.fetch_page", fake)`, not the library or the module that defines it, or the real call still happens.
- A test that needs more than three patches means the design has no seam for it: report it as a testability gap, don't patch internals.

## Fixture files (`tests/fixtures/<source>/`)

Built by the qa-analyst from the samples in `data/landing/<source>/`, committed by the data-engineer with the tests.

- **Small**: about 20 rows per file at most, each one there for a case. Larger volumes are generated in `conftest.py` (see "Thresholds").
- **Same format as the source**: encoding, separator, decimal comma, BOM, header row, footer lines, quoting. The bytes that make the source hard to read are the point: check them after writing the file (`file`, or by reading its bytes), since an editor can silently re-encode it.
- **Anonymized**: fake names, emails on `example.com`, fictitious phone numbers, identifiers replaced while keeping their format (length, prefix, leading zeros). Keep amounts and dates, or shift them consistently without moving a value across a boundary under test. No real personal data, and no secret or token, including in the headers of a recorded API response.
- **Documented**: a `README.md` in the folder lists each file and, for each row or record, the case it carries.
- **API responses**: one JSON file per recorded response, named after its scenario (`orders_page_1.json`, `orders_page_2_last.json`). Errors (429, 5xx, timeout) are raised by the fake fetch function, not stored as files.

## Running

```bash
.venv/bin/pytest tests/unit tests/integration --cov   # unit + integration, with coverage (fails under 80 %)
.venv/bin/pre-commit run --files <test files>         # new, untracked test files
```

During the red step, the code doesn't exist yet: run with `--continue-on-collection-errors` and check that each test fails for the right reason ([references/pytest-results.md](references/pytest-results.md)). Don't weaken a test to make it pass.

Test code passes pre-commit like the rest: ruff, mypy (annotations optional in `tests/`, but the bodies are type-checked) and gitleaks. Use `logging` or assertions, never `print`.

## Coverage

- In verification, always run with `--cov`. The terminal report lists the coverage of `src/` per file, with the `Missing` lines; the run fails under 80 % (`pyproject.toml`, `[tool.coverage.report]`).
- Under the threshold, or a contract rule in a `Missing` line: write the missing test from the contract. If the uncovered code isn't described by any document, it's either a contract gap or dead code: report it as a defect, don't write a test from the code.
- Never write a test whose only purpose is to execute lines: every test asserts a behaviour from a document. Never lower the threshold or add `# pragma: no cover`.
- Reaching 80 % proves that lines ran, not that rules hold: a merge can be fully covered and still never be tested on an existing key. The matrix decides when the tests are complete; coverage is a check on top.

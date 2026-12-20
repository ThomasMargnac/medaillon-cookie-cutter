---
name: data-testing
description: How tests are written, run and judged in this medallion project (pytest, Polars, Delta tables in tmp_path). Used by the qa-analyst to turn acceptance criteria and contract rules into failing tests and to verify a delivery, and by the data-engineer to test its utils/ helpers and to read and triage the red tests. Covers test naming, the test matrix, testing a quality rule by its enforcement level, assertions that catch wrong code, the layout of unit and integration tests, and coverage. Its references give the cases each behaviour needs, the fixture files (personal data, APIs, large inputs), reading pytest results, and the TEST comment with its severities. Use when writing, running, triaging or reporting tests.
---

# Data testing

This skill says **how** to test. What binds the whole team is not repeated here: the TDD loop (`CLAUDE.md` 3), the test folders, the commands and the coverage threshold (`CLAUDE.md` 5), and the coding rules, which tests follow too (`.claude/rules/coding-rules.md`). **When** to test, and the principles behind it, are in the qa-analyst's agent file. The `run()` and `transform()` signatures come from the design and the module anatomy (`medallion-architecture`). Each `QR-n` and its enforcement level come from the contracts (`data-design`).

Tests are written **from the ticket, the design and the contracts, never from the code**.

Read when needed:

| Reference | When |
|---|---|
| [references/test-cases.md](references/test-cases.md) | Building the matrix: the cases each behaviour needs, and the bug each case catches |
| [references/fixtures.md](references/fixtures.md) | Writing fixture files, testing personal data, faking an API, generating a large input |
| [references/pytest-results.md](references/pytest-results.md) | Before judging any run: exit codes, triaging a failure |
| [references/test-comment.md](references/test-comment.md) | Before posting a `TEST`: templates, `DEF-n`, severities |

## Naming

A test's name ties it to what it checks, so the pytest output and the `TEST` comment can be read without opening the code.

| Tests of | Name | Example |
|---|---|---|
| A table (`transform()` or `run()`) | `test_<layer>_<table>_<requirement>_<case>` | `test_silver_shop_orders_qr2_amount_zero_kept` |
| A `utils/` helper | `test_<function>_<case>` | `test_parse_european_decimal_columns_null_kept` |

- `<requirement>` is the ID in lowercase: `ac1`, `qr2`. A test checking several requirements takes the main one in its name and lists every one in its docstring.
- `<case>` names the case in a few ASCII words (`amount_negative_rejected`, `rerun_same_batch`), never with a data value.
- The docstring starts with the IDs and their source: `"""QR-2 (contracts/silver.shop_orders.md): amount_eur = 0 is kept."""`

## The test matrix

Completeness is judged on the matrix, not on a number of tests or a coverage percentage. Build it before writing any test, and put it in the red-step `TEST` comment. One row per case:

| Requirement | Case | Test |
|---|---|---|
| QR-2 | `amount_eur` = 0 is kept | `test_silver_shop_orders_qr2_amount_zero_kept` |
| QR-2 | `amount_eur` = -0.01 goes to `_rejected` (`negative amount`) | `test_silver_shop_orders_qr2_amount_negative_rejected` |
| AC-1 | re-running the same batch leaves silver unchanged | `test_silver_shop_orders_ac1_rerun_same_batch` |
| QR-5 | between 1,000 and 50,000 rows per run | `Non couvert` : règle `test only` que seules les données réelles peuvent montrer |

- **Every `AC-n` of the ticket and every `QR-n` of its contracts becomes cases**, with [references/test-cases.md](references/test-cases.md). "QR-2: `amount_eur >= 0`" is a heading, not a case: below, at and above the boundary, and null if the column is nullable.
- **One test per case that can fail on its own**: each boundary, rejection reason, empty input or write-mode state. Parametrize only the inputs that take the same path and fail the same way (three malformed date formats, one reason).
- **Stop when a new case would catch no new bug.** Two inputs that break the same way are one case.
- **Every row ends with a test name, or `Non couvert` and its reason** (a pending `QUESTION`, a blocker, a rule no fixture can show). A row is never dropped.

## Testing a quality rule by its enforcement level

Each `QR-n` says where it is enforced. That decides the test:

| Level | What the code does | Test | Assert |
|---|---|---|---|
| `run fails` | `run()` checks the rule and raises before writing | integration | `pytest.raises(<type>, match=<stable part>)` **and** nothing written: after a first run, the target and `_rejected` aren't Delta tables (`DeltaTable.is_deltatable(uri)` is false); after a later run, they keep their version (`DeltaTable(uri).version()`) |
| `run logs` | `run()` computes the figure and logs it | integration | The reconciliation, each table read back from its own URI. Never the log text |
| `test only` | Nothing beyond the transform | unit | The output of `transform()` |

- **A threshold** gets one case just under it (the run writes) and one just over (it raises, nothing written). With the default "fails above 5 %": 1 rejected row out of 20 passes (exactly 5 %), 1 out of 19 fails. Build the large input as [references/fixtures.md](references/fixtures.md) says.
- **A `test only` rule that only real data can show** (a volume bound, a rate on the real source) gets a `Non couvert` row with that reason and a line in `Points d'attention`. It is not a `QUESTION`.

## Assertions that catch wrong code

A test that also passes with wrong code is a false green. Check every test against these rules before the red-step `TEST`.

1. **It fails under a plausible bug.** Would it still pass if `transform()` returned its input unchanged? An empty frame with the right schema? Then the assertions are too weak. [references/test-cases.md](references/test-cases.md) names the bug each case targets.
2. **The expected value is written by hand**, literally, from the documents:
   - never computed with the code's own expression (`expected = df.filter(pl.col("amount_eur") >= 0)`);
   - never built by calling `transform()` in a test of `transform()`;
   - in a reconciliation, each side is read from its own table, never derived from the other (with `rejected = bronze - silver`, `silver + rejected == bronze` always holds).
3. **The fixture makes the bug visible.** A deduplication needs two rows for one key with different values; a merge, a target that already holds the key; a join, a key with no match; an aggregation, several different rows per group; an idempotency test, two runs on the same target. Empty frames and single rows are boundary cases, never the main case of a behaviour.
4. **Assert the content, not a sign of it:**

   | Weak | Why | Strong |
   |---|---|---|
   | `assert df.height > 0` | Passes with wrong rows | `assert_frame_equal(result, expected)` on a hand-written frame |
   | `assert result.height == 3` alone | Right count, wrong rows | The count and the content, or the set of keys |
   | `assert "amount_eur" in df.columns` | Passes with the wrong type | `assert result.schema == SCHEMA`, with the schema written from the contract |
   | `assert rejected.height == 1` | Passes with the wrong row or reason | The rejected key and its `_reject_reason` |
   | `pytest.raises(Exception)` | Also catches a typo in the test | `pytest.raises(ValueError, match="...")` |

5. **Assert only what a document defines**, or the test breaks on a harmless change:
   - row order: `check_row_order=False`, unless the contract defines an order;
   - never the text of a log (personal data excepted, see [references/fixtures.md](references/fixtures.md)), the number of calls to a helper, or the full text of an error: match its stable part;
   - the clock: pass a fixed, timezone-aware `run_ts` and assert exactly that value. A `transform()` that stamps a time without a `run_ts` in its design signature is a testability gap: post a `QUESTION`.
6. **A tricky value stays tricky.** An accent, a non-breaking space or a control character is the case under test: never clean it up. It belongs in the data, not in a test ID: when parametrizing with literal values, pass `ids=[...]`, short and ASCII.

## Unit tests

`tests/unit/<layer>/test_<table>.py` tests `transform()`; `tests/unit/utils/test_<module>.py` tests a helper, the data-engineer's included.

- **Input frames are fixtures** in the folder's `conftest.py`, named `df_<function>_<case>`: 2 to 5 rows, each with a comment naming its case. A test takes a fixture as an argument; `pytest_lazy_fixtures.lf` serves only to run one test over several fixtures.
- **The expected frame is written in the test**, next to its assertion, and compared with `polars.testing.assert_frame_equal`.
- **A string block** at the top of the file lists what its tests ensure.
- Error paths: `pytest.raises(<type>, match=...)`.

```python
# tests/unit/silver/conftest.py
@pytest.fixture
def df_transform_amount_boundaries() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "order_id": ["1", "2"],
            "amount": ["0,00", "-0,01"],  # 1: at the boundary, kept; 2: just below, rejected
        }
    )
```

```python
# tests/unit/silver/test_shop_orders.py
"""
Tests for silver.shop_orders transform().

These tests ensure that:
- an amount of 0 is kept and a negative amount is rejected (QR-2)
"""

import polars as pl
from polars.testing import assert_frame_equal

from {{ cookiecutter.project_slug }}.silver.shop_orders import transform


def test_silver_shop_orders_qr2_amount_negative_rejected(df_transform_amount_boundaries):
    """QR-2 (contracts/silver.shop_orders.md): a negative amount goes to _rejected."""
    _, rejected = transform(df_transform_amount_boundaries)
    expected = pl.DataFrame({"order_id": ["2"], "amount": ["-0,01"], "_reject_reason": ["negative amount"]})
    assert_frame_equal(rejected.select(expected.columns), expected)
```

## Integration tests

| Folder | Tests |
|---|---|
| `tests/integration/<layer>/` | One table's `run()` |
| `tests/integration/pipeline/` | A chain of `run()` calls, bronze → silver → gold |

Tests call `run()` with URIs in `tmp_path`, `storage_options=None` and a fixed `run_ts`; the rejected table is at `f"{table_uri}_rejected"`. They read the tables back with `pl.read_delta(uri)`. No Docker, no real bucket, no real API.

Test at least:
- a bronze ingestion per source format, from `tests/fixtures/<source>/`;
- the idempotency of every table (below);
- each `run fails` rule, and the `run logs` reconciliation;
- the rejected rows in `_rejected`, with their reasons;
- the bronze → silver → gold chain for the main acceptance criteria.

**Idempotency** is tested like a real re-run: the same input, the same target, a **later** `run_ts`. Bronze stamps the run time: compare every column but `_ingested_at` and `_ingestion_date`, then check that the replaced batch carries the second `run_ts`. Silver and gold read no clock: compare the whole table.

```python
FIXTURES = Path(__file__).parents[2] / "fixtures"
RUN_1 = datetime(2026, 3, 1, 23, 30, tzinfo=UTC)
RUN_2 = datetime(2026, 3, 2, 8, 0, tzinfo=UTC)
CLOCK_COLUMNS = ["_ingested_at", "_ingestion_date"]


def test_bronze_shop_orders_ac1_rerun_same_batch(tmp_path):
    """AC-1: re-ingesting the same file changes nothing but the run time."""
    landing, table = str(FIXTURES / "shop"), str(tmp_path / "shop_orders")
    run(source_uri=landing, table_uri=table, storage_options=None, run_ts=RUN_1)
    first = pl.read_delta(table)
    run(source_uri=landing, table_uri=table, storage_options=None, run_ts=RUN_2)
    second = pl.read_delta(table)
    assert_frame_equal(second.drop(CLOCK_COLUMNS), first.drop(CLOCK_COLUMNS), check_row_order=False)
    assert second["_ingested_at"].unique().to_list() == [RUN_2]
```

## Red step and coverage

- **Red step**: the code doesn't exist yet. Run with `--continue-on-collection-errors` and check that each test fails for the right reason ([references/pytest-results.md](references/pytest-results.md)).
- **Uncovered code**: when coverage is under the threshold, or a contract rule sits in a `Missing` line, write the missing test from the contract. Code that no document describes is a contract gap or dead code: report it as a defect, never test it from the code.
- **No test only to run lines.** Every test asserts a behaviour a document defines. A merge can be fully covered and never tested on an existing key: the matrix decides when the tests are complete, coverage is a check on top.

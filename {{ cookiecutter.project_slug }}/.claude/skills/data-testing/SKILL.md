---
name: data-testing
description: How the QA analyst tests a medallion project with pytest and Polars. Covers the test matrix that maps each acceptance criterion and contract rule to its cases, assertions that pin down behaviour (mutation check, no tautology, realistic fixtures, safe parametrize IDs), unit tests of transform functions, integration tests on fixtures in tmp_path, reading pytest results and triaging failures, coverage, and the TEST comment. Use when writing, running or reporting tests.
---

# Data testing

Tests are written **from the spec and the data contracts, not from the code**. A test whose expected value was read off the implementation proves nothing.

## Test first

Tests are the red step of Test Driven Development (`CLAUDE.md` 3): you write them **before** the data-engineer writes the code, from the signatures in the design. You never commit them: the data-engineer commits them with its code.

1. Build the test matrix (below) from the contract and the acceptance criteria, then write the tests for the module.
2. Run them (with `--continue-on-collection-errors`, see "Reading the results"). Each one must fail **for the right reason**: `ModuleNotFoundError` / `ImportError` because the module doesn't exist yet, or an assertion on the expected value. A test that fails on its own error (typo, broken fixture, wrong signature compared with the design) is fixed now. A test that already passes before the code exists tests nothing: rewrite it.
3. Check them with `.venv/bin/pre-commit run --files <your test files>` (untracked files are skipped by `--all-files`).
4. List the failing tests in your `TEST` comment to Data Engineer: they are its target. The data-engineer never changes them.

Every blocking or major defect you report later also gets its reproduction test first (not committed): it fails until the fix, then the data-engineer commits it with the fix and it stays in the suite as a regression test.

## Traceability

Every acceptance criterion (`AC-n` in the ticket's description) and every quality rule (`QR-n` in a contract) gets at least one test. Put the ID in the test name or docstring so the `TEST` comment can map them:

```python
def test_silver_shop_orders_qr2_amount_non_negative(...):
    """QR-2 (contracts/silver.shop_orders.md): amount_eur >= 0."""
```

## Test matrix

Completeness is measured with the matrix, not with a number of tests or a coverage percentage. Build it before writing any test and put it in the red-step `TEST` comment (template below). It has one row per case:

| Requirement | Case | Technique | Level | Test |
|---|---|---|---|---|
| QR-2 | `amount_eur` = 0 is kept | Boundary values | unit | `test_silver_shop_orders_qr2_amount_zero_kept` |
| QR-2 | `amount_eur` = -0.01 goes to `_rejected` (`negative_amount`) | Boundary values | unit | `test_silver_shop_orders_qr2_amount_negative_rejected` |
| AC-1 | re-run of the same batch leaves silver unchanged | State transitions | integration | `test_silver_shop_orders_is_idempotent` |

The techniques are those of the QA analyst's instructions. Rules:

- **Expand each requirement into its cases.** "QR-2: `amount_eur >= 0`" is a heading, not one case: below, at and above the boundary, and null if the column is nullable.
- **One assertion per independent case.** Each stated boundary (before / at / after), empty input, rejection reason or write-mode state gets its own row. A parametrized happy path doesn't stand in for any of them.
- **Stop when a new case catches no new bug.** A case is worth adding when it would fail under a plausible bug that no other case catches (next section). Two inputs that take the same path and break the same way are one case: parametrize them or keep one.
- **Every row ends with a test name**, or `Non couvert` with the reason (a `QUESTION`, a blocker). Never drop a row.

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
| Idempotency | Two runs on two different `tmp_path` targets | Two runs on the same target |
| Aggregation | One row per group (`sum` = `mean` = `max`) | Several rows per group, with different values |
| Join | Every key matches (inner = left) | One key without a match |
| Rejection rate threshold | No rejected row | Rejected rows just under and just over the threshold |
| Time zones | UTC data only | Data in the source's time zone, across a day boundary |

### Assert the contract, nothing incidental

Assert what a document defines: columns, types, values, keys, `_reject_reason`, counts. Don't make a test depend on what no document defines, or it fails on a harmless change:

- row order: `check_row_order=False` unless the contract defines an order (Polars `unique` and `group_by` don't keep it by default);
- log messages, the number of calls to an internal helper, the full text of an error message (match its stable part with `match=`);
- a clock-dependent value (`_ingested_at`): the design passes the run timestamp as a parameter; assert the exact value you passed. If the design doesn't, that is a testability gap: post a `QUESTION`.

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
  - Patch the name **where the module under test looks it up**: `monkeypatch.setattr("{{ cookiecutter.project_slug }}.bronze.shop_api.fetch_page", fake)`, not the library or the module that defines it, or the real call still happens.
  - A test that needs more than three patches means the design has no seam for it: report it as a testability gap, don't patch internals.

```python
def test_silver_shop_orders_is_idempotent(tmp_path, bronze_shop_orders_df):
    bronze, silver = str(tmp_path / "bronze"), str(tmp_path / "silver")
    full_load(bronze_shop_orders_df, bronze)
    run(source_uri=bronze, table_uri=silver, storage_options=None)
    first = pl.read_delta(silver)
    run(source_uri=bronze, table_uri=silver, storage_options=None)
    assert_frame_equal(pl.read_delta(silver), first, check_row_order=False)
```

## Running

```bash
.venv/bin/pytest tests/unit tests/integration --cov   # unit + integration, with coverage (fails under 80 %)
```

During the red step, the code doesn't exist yet. List the tests that can't import or fail, and that's expected. Don't weaken a test to make it pass.

Test code passes `.venv/bin/pre-commit run --all-files` like the rest: ruff, mypy (annotations optional in `tests/`, but the bodies are type-checked) and gitleaks. Use `logging` or assertions, never `print`. Fixtures contain no secret and no real personal data.

### Reading the results

A run is judged on its exit code and its summary line, never on a partial view of the output.

| Exit code | Meaning |
|---|---|
| 0 | Every collected test passed (skipped ones included: count them) |
| 1 | At least one test failed, or coverage is under 80 % with every test passing (`Required test coverage of 80% not reached`): that one is a coverage defect, not a failing test |
| 2 | Interrupted, usually by a collection error: **no test ran** |
| 5 | No test collected: a path, a `-k` filter or a node ID that matches nothing. Check the command |

- **Red step**: an `ImportError` in a test file is a collection error, and by default pytest then runs no test at all, in any file. Add `--continue-on-collection-errors` so the other files still run and you can check that each test fails for the right reason.
- **Count what ran.** `--collect-only -q` lists the collected tests: check that every test of the matrix is there. `-rfEs` prints the failures, errors and skips with their reason at the end of the run.
- **A skipped test isn't a passed test.** Report it in the `Ignorés` column with its reason, and say in `Points d'attention` that it didn't run.
- **Keep the exit code.** Don't pipe pytest into `tail` or `grep`: the exit code becomes the filter's. Read the full output, or redirect it to a file and read that.
- **Report the last run only.** The figures in the `TEST` comment come from the summary line of the final run, on the commit you tested. After any change to a test, run again.

### Triaging a failure

Read the error before touching anything. The expected value is never moved toward the actual output: if your hand computation was wrong, recompute it from the document and say so in the comment.

| Symptom | Phase | Meaning | Action |
|---|---|---|---|
| `ModuleNotFoundError` / `ImportError` on the module under test | Red | Expected: the code doesn't exist yet | List it in the `TEST` comment |
| `fixture 'x' not found`, `NameError`, `SyntaxError`, an error raised in `conftest.py` or while building a fixture | Any | Test defect | Fix your test |
| `ColumnNotFoundError` / `SchemaError` raised from a fixture | Any | The fixture doesn't match the contract | Fix the fixture from the contract |
| `TypeError` (unexpected or missing argument) calling `transform()` or `run()` | Red | Your call doesn't match the design's signature | Fix the test from the design |
| Same, or `ImportError` on a name the design defines | Verification | The code doesn't match the design | Defect, quoting the design |
| `AssertionError` from `assert_frame_equal` or a rule check | Verification | Code defect or contract ambiguity | Diagnose and classify (QA analyst's instructions) |
| A test passes, fails on reruns or depends on the test order | Any | Non-determinism: row order, clock, shared path | In the test (no `check_row_order=False`, a shared target), fix it. In the code (`unique` with `keep="any"`, a merge on a non-unique key), it's a defect |
| A test passes before the code exists | Red | The test tests nothing | Rewrite it (mutation check) |

## Coverage

- In verification, always run with `--cov`. The terminal report lists the coverage of `src/` per file, with the `Missing` lines; the run fails under 80 % (`pyproject.toml`, `[tool.coverage.report]`).
- Under the threshold, or a contract rule in a `Missing` line: write the missing test from the contract. If the uncovered code isn't described by any document, it's either a contract gap or dead code: report it as a defect, don't write a test from the code.
- Never write a test whose only purpose is to execute lines: every test asserts a behaviour from a document. Never lower the threshold or add `# pragma: no cover`.
- Reaching 80 % proves that lines ran, not that rules hold: a merge can be fully covered and still never be tested on an existing key. The matrix decides when the tests are complete; coverage is a check on top.

## TEST comment on the ticket

In French, following the template in `CLAUDE.md` 2.4, with these sections after the four items. Each iteration is a new comment: never edit a past one.

- **Red step**: to Data Engineer, with the matrix and the failing tests. The status stays `In progress`.
- **Verification**: to Project Manager, with the sections below. Set `Tested` (every criterion OK, no blocking or major defect) or `Test failed`.

In both, cite **exact test names** (`test_silver_shop_orders_qr2_amount_zero_kept`), never a file or an area ("tests silver"). A requirement with no test gets a `Non couvert` row with the reason. It is never left out.

```markdown
[QA Analyst → Data Engineer] TEST — Étape rouge : N tests en échec

- Fait : tests écrits pour <modules> à partir du design et des contrats. Branche `<branche>` (commit `<id>`).
- Livrables :
    - Branche : `<branche>` (commit `<id>`)
    - Fichiers : <fichiers de test, non commités>
- Points d'attention : <hypothèses, risques couverts en priorité, cas non couverts et pourquoi>.
- Attendu : implémentation jusqu'au vert, sans modifier les tests.

### Matrice de tests
| Exigence | Cas | Technique | Niveau | Test |
|---|---|---|---|---|
| QR-2 (silver.shop_orders) | amount_eur = 0 conservé | Valeurs limites | unit | test_silver_shop_orders_qr2_amount_zero_kept |

### Tests en échec
| Test | Raison de l'échec |
|---|---|
| tests/unit/silver/test_shop_orders.py (tout le fichier) | ModuleNotFoundError : module absent |
| test_silver_shop_orders_qr3_unknown_currency_rejected | AssertionError : module existant, la règle QR-3 n'est pas encore implémentée (0 ligne rejetée, 1 attendue) |
```

```markdown
[QA Analyst → Project Manager] TEST — Vérification, itération N : OK | KO

- Fait : <périmètre testé : tables, modules>. Branche `<branche>` (commit `<id>`).
- Livrables :
    - Branche : `<branche>` (commit `<id>`)
    - Fichiers : <tests de reproduction non commités, le cas échéant>
- Points d'attention : <défauts mineurs, tests ignorés ou non lancés et pourquoi>.
- Attendu : <recette du PO | correction par le Data Engineer>.

### Tests lancés
| Niveau | OK | KO | Ignorés |
|---|---|---|---|

### Couverture du code
Couverture de `src/` : NN % (seuil 80 %). Fichiers sous le seuil : ...

### Couverture des exigences
| Exigence | Tests |
|---|---|
| AC-1 | test_... |
| QR-2 (silver.shop_orders) | test_... |

### Défauts
| ID | Gravité | Description | Reproduction | Défaut de code ou ambiguïté du contrat ? |
|---|---|---|---|---|
| DEF-1 | majeur | order_id en double dans silver | `pytest tests/integration/silver/test_shop_orders.py::test_..._key_unique` | Code |
```

`DEF-n` IDs are local to the ticket: keep the same ID for the same defect across iterations. Agents never create a work package for a defect: the PO decides whether one deserves its own ticket.

Severities:
- **bloquant**: wrong or lost data in a gold output, a non-idempotent run, a crash, a regression (a test that passed before now fails), a secret found by gitleaks;
- **majeur**: a contract rule violated, an acceptance criterion not met, coverage under 80 %, a mypy error in `src/`;
- **mineur**: cosmetic, a log or a message, no effect on the data. Listed in `Points d'attention`; doesn't prevent `Tested`.

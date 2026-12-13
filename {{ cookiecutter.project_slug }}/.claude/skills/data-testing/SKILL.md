---
name: data-testing
description: How the QA analyst tests a medallion project with pytest and Polars. Covers unit tests of transform functions, integration tests on fixtures in tmp_path, data quality tests on the real Delta tables, mapping tests to acceptance criteria and contract rules, and the TEST comment. Use when writing, running or reporting tests.
---

# Data testing

Tests are written **from the spec and the data contracts, not from the code**. A test whose expected value was read off the implementation proves nothing.

## Test first

Tests are the red step of Test Driven Development (`CLAUDE.md` 3): you write them **before** the data-engineer writes the code, from the signatures in the design. You never commit them: the data-engineer commits them with its code.

1. Write the tests for a module from its contract and the acceptance criteria.
2. Run them. Each one must fail **for the right reason**: `ModuleNotFoundError` / `ImportError` because the module doesn't exist yet, or an assertion on the expected value. A test that fails on its own error (typo, broken fixture, wrong signature compared with the design) is fixed now. A test that already passes before the code exists tests nothing: rewrite it.
3. Check them with `.venv/bin/pre-commit run --files <your test files>` (untracked files are skipped by `--all-files`).
4. List the failing tests in your `TEST` comment to Data Engineer: they are its target. The data-engineer never changes them.

Every blocking or major defect you report later also gets its reproduction test first (not committed): it fails until the fix, then the data-engineer commits it with the fix and it stays in the suite as a regression test.

## Traceability

Every acceptance criterion (`AC-n` in the ticket's description) and every quality rule (`QR-n` in a contract) gets at least one test. Put the ID in the test name or docstring so the `TEST` comment can map them:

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

During the red step, the code doesn't exist yet. List the tests that can't import or fail, and that's expected. Don't weaken a test to make it pass.

Test code passes `.venv/bin/pre-commit run --all-files` like the rest: ruff, mypy (annotations optional in `tests/`, but the bodies are type-checked) and gitleaks. Use `logging` or assertions, never `print`. Fixtures contain no secret and no real personal data.

## Coverage

- In verification, always run with `--cov`. The terminal report lists the coverage of `src/` per file, with the `Missing` lines; the run fails under 80 % (`pyproject.toml`, `[tool.coverage.report]`).
- Under the threshold, or a contract rule in a `Missing` line: write the missing test from the contract. If the uncovered code isn't described by any document, it's either a contract gap or dead code: report it as a defect, don't write a test from the code.
- Never write a test whose only purpose is to execute lines: every test asserts a behaviour from a document. Never lower the threshold or add `# pragma: no cover`.

## TEST comment on the ticket

In French, following the template in `CLAUDE.md` 2.4, with these sections after the four items. Each iteration is a new comment: never edit a past one.

- **Red step**: to Data Engineer, with the list of failing tests and why each fails. The status stays `In progress`.
- **Verification**: to Project Manager, with the sections below. Set `Tested` (every criterion OK, no blocking or major defect) or `Test failed`.

```markdown
[QA Analyst → Project Manager] TEST — Vérification, itération N : OK | KO

- Fait : <périmètre testé : tables, modules>. Branche `<branche>` (commit `<id>`).
- Livrables :
    - Branche : `<branche>` (commit `<id>`)
    - Fichiers : <tests de reproduction non commités, le cas échéant>
- Points d'attention : <défauts mineurs, tests data quality non lancés et pourquoi>.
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
| DEF-1 | majeur | order_id en double dans silver | `pytest tests/data_quality/silver/test_shop_orders.py::test_..._key_unique` | Code |
```

`DEF-n` IDs are local to the ticket: keep the same ID for the same defect across iterations. Agents never create a work package for a defect: the PO decides whether one deserves its own ticket.

Severities:
- **bloquant**: wrong or lost data in a gold output, a non-idempotent run, a crash, a regression (a test that passed before now fails), a secret found by gitleaks;
- **majeur**: a contract rule violated, an acceptance criterion not met, coverage under 80 %, a mypy error in `src/`;
- **mineur**: cosmetic, a log or a message, no effect on the data. Listed in `Points d'attention`; doesn't prevent `Tested`.

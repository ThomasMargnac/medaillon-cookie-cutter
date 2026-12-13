# {{ cookiecutter.project_slug }}

## 1. Context

Small data platform built by a team of AI agents coordinated by a project manager (see section 2). Favour simple, readable code over abstractions, but every table must be correct, tested and re-runnable.

**Language**: everything written in the repository and in OpenProject is in English: code, comments, docs, work packages, reports, briefs, messages between agents. Only the project manager's questions and summaries to the user are in French.

### 1.1. Medallion architecture

```
data/landing/<source>/  ->  s3://bronze      ->  s3://silver       ->  s3://gold
raw files (git-ignored)     raw, as received     clean, typed          business-ready
```

- Each layer is a bucket of Delta Lake tables on RustFS (S3-compatible storage).
- Data flows one way: a module never writes to an upstream layer.
- One table = one Python module. A table can run alone, with its layer, or as part of the whole pipeline (see the commands in 1.2).
- Each layer has a runner, `<layer>/__main__.py`, which lists the layer's modules in dependency order in `MODULES` and runs them with `utils.runner.run_modules`. The runner logs every failure with its traceback and stops the run, so a table module lets the errors it can't handle propagate (see 4.3).
- No orchestrator and no Makefile: pipelines run as Python modules (`python -m`).

### 1.2. Tech stack

- **Python 3.13**, dependencies managed with **Poetry** (`.venv/` in the project).
- **Polars** for every transformation. No pandas, no Spark.
- **Delta Lake** (`deltalake`) on **RustFS**, run locally with Docker Compose.
- **pytest** + `pytest-lazy-fixtures` + `pytest-cov` (coverage threshold: 80 %).
- **pre-commit** hooks: **ruff** (lint + format), **mypy** (types), **gitleaks** (secrets), **commitizen** (commit messages).

### 1.3. Layout

```
src/{{ cookiecutter.project_slug }}/
├─ bronze/<domain>_<entity>.py   one module per table
├─ bronze/__main__.py            MODULES: ordered list of bronze tables to run
├─ silver/  gold/                same structure
└─ utils/                        shared helpers (below)
tests/
├─ fixtures/<source>/            small anonymized sample files
├─ unit/<layer>/                 pure transform() tests
└─ integration/<layer>/          run() chains on fixtures, Delta tables in tmp_path
```

When a second table needs a helper, move it to `utils/` with a docstring (see 4.1) and unit tests.

### 1.4. Medallion conventions

| Layer | Content | Write | Rules |
|---|---|---|---|
| Bronze | Raw data, faithful to the source | Append, idempotent per `_batch_id` | No business transformation. Technical columns `_ingested_at`, `_source`, `_batch_id`, partitioned by `_ingestion_date`. |
| Silver | Clean, typed, deduplicated | Merge on the business key (`incremental_load`) | Types from the data contract. Invalid rows go to `s3://silver/<table>_rejected` with `_reject_reason`. |
| Gold | Business-ready, usage-oriented | Overwrite (`full_load`) or merge (`incremental_load`) | One table = one need documented in a ticket. Aggregates, wide tables or facts/dimensions. |

- Table names: `<layer>.<domain>_<entity>` -> `s3://<layer>/<domain>_<entity>`. snake_case. Technical columns start with `_`.

### 1.5. Credentials & endpoints

- **Environment variables only.** Credentials and the endpoint come only from environment variables. `utils.config` reads them and exposes `STORAGE_OPTIONS`: use it, never build your own.
- **`.env`:** loaded only when `ENV=dev` (the default). Never commit it.
- **No credentials needed** for unit and integration tests, which run on local Delta tables in `tmp_path` with `storage_options=None`. Only `tests/data_quality` and pipeline runs need RustFS.

## 2. Team protocol
### 2.1. Core rules
 
- **OpenProject is the single source of truth.** Anything that matters (decisions, deliveries, questions, test results) is written as a comment on the ticket. If it is not on the ticket, it does not exist for the team.
- **One ticket at a time.** No new ticket starts until the previous one is `Tested`, `On hold` or `Closed`.
- **Autonomy by default.** Agents decide on their own, except in the cases listed in section 2.5.
- **Tickets belong to the PO** (the human). Agents **comment** and **change statuses**. They do not create tickets and do not edit the description, fields or attachments.
 
### 2.2. The team
 
| Agent | Runs as | Responsible for | Does not |
|---|---|---|---|
| project-manager | Main session | Checking the DoR, orchestrating, routing exchanges, tracking statuses, escalating | Write code, settle technical choices |
| data-architect | Subagent | Design, ADRs, code review | Implement |
| data-engineer | Subagent | Implementing on the ticket branch | Change the data model without the architect's agreement, merge |
| qa-analyst | Subagent | Checking acceptance criteria and data quality | Fix production code |
 
**Who decides when agents disagree:**
- Design and data model → data-architect
- Whether an acceptance criterion is met → qa-analyst
- Scope, priority, interpretation of the need → PO

### 2.3. Workflow (OpenProject default statuses)

| Status | Set by | Meaning for the team |
|---|---|---|
| `New` · `In specification` · `Specified` · `Confirmed` | PO | PO's backlog. No agent sets these and no comment is posted. Work starts only when the PO gives the Project Manager a ticket ID. |
| `In progress` | Project Manager | DoR met. Project Manager posts `PLAN` to Data Architect. Data Architect posts `DESIGN` to Data Engineer (+ ADR if structural). Data Engineer implements and posts `DELIVERY` to Data Architect. Data Architect posts `REVIEW`: KO → to Data Engineer, the ticket stays here; OK → to QA Analyst and sets `Developed`. |
| `Developed` | Data Architect (`REVIEW` OK) · Data Engineer (fix with no model impact) | Code reviewed and on the ticket branch. Project Manager launches QA Analyst. |
| `In testing` | QA Analyst | QA Analyst is testing; nobody else changes the branch. Ends with `TEST` to Project Manager. |
| `Test failed` | QA Analyst | `TEST` lists the KO points. Project Manager launches Data Engineer, who fixes and posts `DELIVERY` to QA Analyst (to Data Architect for a new `REVIEW` if the fix touches the model). 2nd time on the same ticket → Project Manager sets `On hold`. |
| `Tested` | QA Analyst | `TEST` OK on every criterion. Project Manager checks the DoD, posts `PLAN` (ready for acceptance, how to check) and hands over to the PO in the session. The team stops. |
| `On hold` | Project Manager | Waiting for the PO: DoR not met, `QUESTION` only the PO can answer, destructive action approval, external blocker, 2nd `Test failed`. Project Manager posts `PLAN` with the reason and asks the PO in the session. Nobody works on the ticket. Once the PO answers, Project Manager posts `PLAN` and restores the previous status. |
| `Closed` | PO | Accepted and merged. Done. |
| `Rejected` | PO | Abandoned. No further work, branch left as is. |

**Active statuses:** `In progress`, `Developed`, `In testing`, `Test failed`. Only one ticket may be in an active status at a time.

### 2.4. Comment format
 
Every comment is written following this template:
```
[<SENDER> → <RECIPIENT>] <TYPE> — <one-line summary>

- Fait :<describing what has been done>.
- Livrables :
    - Branche : `<git branch name>` (commit `<commit ID>`)
    - Fichiers : `<file-path if necessary>`, `<file-path if necessary>`.
- Points d'attention : <what should team members be aware of>.
- Attendu : <next step>.
```

- **Senders / recipients:** `Project Manager`, `Data Architect`, `Data Engineer`, `QA Analyst`
- **Types:** `PLAN`, `DESIGN`, `DELIVERY`, `REVIEW`, `TEST`, `QUESTION`
 
The agents share one OpenProject account. The header is therefore the only way to know who is speaking: it is mandatory.

No long code blocks in comments: point to the file and commit instead.

### 2.5. When to stop and ask the PO
 
Agents stop **only** in the following cases:
1. **Ambiguous or incomplete ticket**: lacks of precision, contradictory or untestable criteria.
2. **Two `Test failed`** on the same ticket.
3. **ticket is `Tested`**: acceptance by the PO.
4. **External blocker**: missing access, unavailable source, missing credentials.
 
Subagents cannot ask the PO directly. They post the comment `QUESTION`, stop and hand back to the PM. The PM asks the PO in the session and sets the ticket to `On hold` if the answer has to be waited for.
 
Outside these cases, agents decide on their own and explain their choices in their comments.

### 2.6. Git
 
- One branch per ticket, created from an up-to-date `main`: `<type>/<id>-<short-slug>`, where `<type>` is a Conventional Commits type matching the main nature of the work (`feat`, `fix`, `refactor`, `perf`, `docs`, `chore`…) and `<id>` is the OpenProject ID (e.g. `feat/123-ingestion-clients`, `fix/145-null-emails`).
- Commits follow [Conventional Commits](https://www.conventionalcommits.org): `<type>(<optional scope>): <description>`, imperative, lowercase, no OpenProject reference (e.g. `feat(clients): add customer deduplication`, `test(clients): add uniqueness checks`). Breaking change → `!` after the type/scope.
- Agents commit and push **only to the ticket branch**. They never write to `main`, never merge and never use `--force`.
- The PO merges during acceptance.

## 3. Methodology

Test Driven Development (TDD) means writing the test before the code. Every change follows a short cycle of three steps, named after the colours test runners use to show results: red for a failing test, green for a passing one.

1. **Red: write a failing test.** Write the test that describes the expected behaviour, from the spec and the contract. Run it and check that it fails for the right reason: the function doesn't exist yet or returns the wrong value, not a typo or an import error in the test itself. A test that passes straight away proves nothing.
2. **Green: make it pass.** Write the minimal code that makes the test pass, nothing more. Don't add behaviour that no test describes.
3. **Refactor: clean up.** Improve the code (naming, duplication, readability) without changing its behaviour. Run the tests after each change: they must stay green.

Repeat the cycle for the next behaviour.

In the team: the qa-analyst writes the failing tests from the contracts before the data-engineer implements (phase 3). The data-engineer follows the same loop for the helpers it adds to `utils/`, with unit tests in `tests/unit/utils/`. A fix starts with a test that reproduces the defect.

## 4. Coding rules

These rules apply to everything in `src/` and `tests/`. Tools enforce what they can (ruff and mypy in pre-commit); the data-architect checks the rest in the conformity review.

### 4.1. Docstring

#### 4.1.1 Expected

Every function and method in `src/`, public or private, has a numpy-style docstring with these parts:

- **Short description**: one sentence, on the line after the opening `"""`, ending with a period.
- **Long description**: what the function does and why, in a few sentences. It covers business rules, references to the spec (`AC-n`) and side effects such as writing a file or calling an API.
- **Parameters**: one entry per parameter, written `<name> : <type>` with a space before and after the colon, followed by an indented description of what is expected (format, allowed values, default behaviour). The types match the type hints.
- **Returns**: the return type, followed by an indented description of what is returned. Omit this section when the function returns `None`.
- **Raises**: one entry per exception that the function raises itself or lets through on purpose, with what triggers it. Omit this section when the function raises nothing explicitly.
- Keep the docstring up to date when the signature or behaviour changes.
- Test functions in `tests/` don't follow this template. Their docstring names the acceptance criteria (`AC-n`) they cover.

**Checked by**: ruff checks missing docstrings on public functions, the section format, the first line, and that every parameter is documented. It doesn't check private functions (`_name`), the content of `Returns` and `Raises`, or the types. The data-architect checks those.

#### 4.1.2 Do

```python
def parse_decimal(value: str, decimal_separator: str = ",") -> float:
    """
    Parse a decimal number written with a custom decimal separator.

    Replaces the decimal separator with a period, then converts the result
    to a float. Thousands separators are not supported.

    Parameters
    ----------
    value : str
        The number to parse, e.g. "12,50".
    decimal_separator : str
        The character used as decimal separator. Defaults to ",".

    Returns
    -------
    float
        The parsed number.

    Raises
    ------
    ValueError
        If `value` is not a valid number once the separator is replaced.
    """
```

A test function:

```python
def test_parse_decimal_with_comma_separator() -> None:
    """AC-2: a number written with a comma decimal separator is parsed as a float."""
```

#### 4.1.3 Don't

```python
def parse_decimal(value: str, decimal_separator: str = ",") -> float:
    """parse the value"""
```

- The short description is vague, starts without a capital letter and doesn't end with a period.
- There is no long description, and `Parameters`, `Returns` and `Raises` are missing: the caller doesn't know what `"12,50"` gives, what the default separator is or what can fail.

```python
def parse_decimal(value: str, decimal_separator: str = ",") -> float:
    """
    Parse a decimal number.

    Parameters
    ----------
    value: int
        The value.

    Returns
    -------
    float
        The result.
    """
```

- `value: int` has no space before the colon, and the type doesn't match the hint (`str`).
- "The value." and "The result." say nothing about the expected format or what is returned.
- `decimal_separator` is not documented.
- `Raises` is missing, although the function can raise `ValueError`.

### 4.2. Logging

#### 4.2.1 Expected

- Every output goes through `logging`. Declare `logger = logging.getLogger(__name__)` at module level, then call `logger.debug/info/warning/error/exception`. `print` is forbidden.
- Use lazy formatting: pass the values as arguments (`logger.info("Imported %d records from %s", n, path)`) rather than building the message with an f-string.
- Use the right level:

| Level | When |
|---|---|
| `debug` | Details that are only useful when diagnosing a problem |
| `info` | Normal progress: items read, processed, written |
| `warning` | An anomaly that the program survives |
| `error` / `exception` | A failure (`exception` also logs the traceback) |

- Never log secrets (passwords, tokens, API keys, URLs with credentials), personal data or whole records containing personal data. Log counts, field names and URLs without credentials instead.

**Checked by**: ruff `T20` forbids `print`. The data-architect checks levels, formatting and the content of the messages.

#### 4.2.2 Do

```python
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def import_customers(path: Path) -> int:
    logger.info("Reading customers from %s", path)
    ...
    if n_invalid:
        logger.warning("Skipped %d invalid records", n_invalid)
    logger.info("Imported %d customers", n_imported)
    return n_imported
```

#### 4.2.3 Don't

```python
print(f"Imported {n} customers")                 # print is forbidden
logger.info(f"Imported {n} customers")           # not lazy
logger.debug("Connecting with token %s", token)  # leaks a secret
logger.warning("Invalid customer: %s", customer) # may leak personal data
```

### 4.3. Errors

#### 4.3.1 Expected

- Use `try` / `except` / `else`. `try` holds only the code that can fail. `except` catches **specific** exceptions (`ValueError`, `KeyError`, `FileNotFoundError`, `urllib.error.HTTPError`...). `else` holds what runs when the `try` succeeded.
- Never write a bare `except:`, and never write an `except Exception` that doesn't re-raise.
- Never silence an error. When you catch one, log it with context and without sensitive data, then either:
  - re-raise it, using `raise ValueError("...") from exc` to add context; or
  - handle it: retry, set the invalid item aside and record why, or use an explicit fallback written in the spec.
- Catch an error only where you can do something about it. Retrying a network call is the typical case. Otherwise, let it propagate to the caller.

**Checked by**: ruff flags bare `except:`. The data-architect checks the rest.

#### 4.3.2 Do

```python
def parse_quantity(raw: str) -> int:
    try:
        quantity = int(raw)
    except ValueError as exc:
        logger.error("Invalid quantity %r", raw)
        raise ValueError(f"Quantity must be an integer, got {raw!r}") from exc
    else:
        return quantity
```

#### 4.3.3 Don't

```python
try:
    process(order)
except Exception:  # blind catch, no re-raise
    pass           # the error is silenced

try:
    lines = read_lines(path)
except FileNotFoundError as exc:
    logger.error("File not found: %s", exc)
    lines = []     # logged but swallowed: the caller thinks the file was empty
```

### 4.4. Types

#### 4.4.1 Expected

- Annotate the parameters and return type of every function in `src/`; otherwise mypy `strict` fails. In `tests/`, annotations are optional, but the code is still type-checked.
- Avoid `Any` and `# type: ignore`. When one is needed, name the error code and add a comment explaining why.

**Checked by**: mypy in pre-commit (`strict`), on `src/` and `tests/`. The data-architect checks that each `Any` or `# type: ignore` is justified.

#### 4.4.2 Do

```python
def apply_discount(
    prices: dict[str, float],
    rate: float,
    rounding: int | None = None,
) -> dict[str, float]:
    ...


import some_lib  # type: ignore[import-untyped]  # lib ships no stubs
```

#### 4.4.3 Don't

```python
def apply_discount(prices, rate, rounding=None):  # no annotations
    ...


def clean(record: Any) -> Any:  # Any hides type errors
    ...


import some_lib  # type: ignore  # no error code, no reason
```

## 5. Testing rules

### 5.1. Test types

| Folder | What it tests | Runs on |
|---|---|---|
| `tests/unit/<layer>/` | Pure `transform()` functions and `utils/` helpers | Local, no Docker |
| `tests/integration/<layer>/` | `run()` chains on fixtures, with Delta tables in `tmp_path` and `storage_options=None` | Local, no Docker |

- Unit and integration tests use the small anonymized sample files in `tests/fixtures/<source>/` and temporary directories (`tmp_path`). They never touch the real buckets.
- A test's docstring names the `AC-n` / `QR-n` it covers (see 4.1 and the `data-testing` skill).

### 5.2. Running the checks

Run every command from the project root.

**Pytest (unit and integration)**

```bash
.venv/bin/pytest tests/unit                                  # unit tests only
.venv/bin/pytest tests/integration                           # integration tests only
.venv/bin/pytest tests/unit tests/integration                # both
.venv/bin/pytest tests/unit/silver/test_shop_orders.py::test_dedupe_on_key   # a single test (TDD red/green loop)
```

**Coverage**

```bash
.venv/bin/pytest tests/unit tests/integration --cov                           # fails under 80 %
.venv/bin/pytest tests/unit tests/integration --cov --cov-report=term-missing # also lists the uncovered lines
```

The threshold applies to unit and integration tests together: don't measure coverage on one folder alone, it would fail.

**Ruff, mypy and gitleaks**

They run through pre-commit, so they use the same versions and configuration as the hooks. The hook ids below must match `.pre-commit-config.yaml`.

```bash
.venv/bin/pre-commit run ruff --all-files          # ruff lint
.venv/bin/pre-commit run ruff-format --all-files   # ruff format
.venv/bin/pre-commit run mypy --all-files          # mypy (strict), on src/ and tests/
.venv/bin/pre-commit run gitleaks --all-files      # gitleaks (secrets)

.venv/bin/pre-commit run --all-files               # all hooks at once (required by the Definition of Done)
```

- `ruff-format` rewrites the files it formats and reports a failure: run the command again to check that it passes.
- Without `--all-files`, pre-commit only checks the staged files.

## 6. Definition of Done

Work that changes `src/` or `tests/` is done only when every item below is true.

**Branch**

1. The work is on the ticket's feature branch (`feat/<ticket-id>-<slug>` or `fix/<ticket-id>-<slug>`, see 2.6), never on `main`.

**Checks** (commands in 5.2)

2. `.venv/bin/pytest tests/unit tests/integration --cov` passes: the previous tests still pass (no regression), the new tests pass, and coverage stays at or above 80 %.
3. `.venv/bin/pre-commit run --all-files` passes: ruff lint and format, mypy, gitleaks.
4. When RustFS is running, `python -m {{ cookiecutter.project_slug }}` pass. When it isn't running, say so in the report.

**Content**

5. Every acceptance criterion (`AC-n`) covered by the brief is covered by at least one test that names it.
6. The work relies on no ticket amendment still pending validation (see 2.2).
7. The coding rules (section 4) and the secrets rules (7.2) are followed.
8. The documentation follows the code: docstrings, data contract (plus an ADR when the change is breaking), `.env.example` and README for a new environment variable.

**Commit and report**

9. The changes are committed on the feature branch with a Conventional Commit message that references the work package, e.g. `feat(silver): dedupe orders [OP#124]`. Nothing is pushed or merged (see 2.2).
10. The implementation notes are posted on the ticket, and the report is returned to the project-manager.

A test that can't pass yet (code not written, contract ambiguity) is listed in the report, never skipped, weakened or deleted to reach done.

Each agent's own Definition of Done adds to this one.
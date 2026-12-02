# {{ cookiecutter.project_slug }}

Medallion data platform (bronze -> silver -> gold), built by a team of AI agents coordinated by a project manager. Python + Polars, Delta Lake tables on S3-compatible storage (RustFS, run locally with Docker Compose).

This is a small project. Favour simple, readable code over abstractions, but every table must be correct, tested and re-runnable.

**Language**: everything written in the repository is in English: code, comments, docs, reports, briefs, messages between agents. Only the project manager's questions and summaries to the user are in French.

## Stack

- **Python 3.13**, dependencies managed with **Poetry** (`.venv/` in the project).
- **Polars** for every transformation. No pandas, no Spark.
- **Delta Lake** (`deltalake`) on **RustFS**: one bucket per layer, `s3://bronze`, `s3://silver`, `s3://gold`.
- Raw source files land in `data/landing/<source>/` (git-ignored).
- **pytest** + `pytest-lazy-fixtures`. **ruff** and **commitizen** through pre-commit.
- No orchestrator and no Makefile: pipelines run as Python modules (`python -m`), tools are called directly.

## Commands

```bash
POETRY_VIRTUALENVS_IN_PROJECT=true poetry install   # install dependencies in .venv/
.venv/bin/pre-commit run --all-files                # ruff lint + format
.venv/bin/pytest tests/unit tests/integration       # unit + integration tests (local, no Docker)
.venv/bin/pytest tests/data_quality                 # data quality tests on the produced tables (needs RustFS)

.venv/bin/python -m {{ cookiecutter.project_slug }}          # run the whole pipeline: bronze -> silver -> gold (needs `docker compose up`)
.venv/bin/python -m {{ cookiecutter.project_slug }}.silver   # run one layer
.venv/bin/python -m {{ cookiecutter.project_slug }}.silver.<domain>_<entity>   # run one table
```

## Layout

```
src/{{ cookiecutter.project_slug }}/
├─ bronze/<domain>_<entity>.py   one module per table
├─ bronze/__main__.py            MODULES: ordered list of bronze tables to run
├─ silver/  gold/                same structure
└─ utils/                        shared helpers (see below)
tests/
├─ fixtures/<source>/            small anonymized sample files
├─ unit/<layer>/                 pure transform() tests
├─ integration/<layer>/          run() chains on fixtures, Delta tables in tmp_path
└─ data_quality/<layer>/         checks on the real tables (read-only)
docs/                            team documents (see "Documents")
```

## Table module contract

Every table module (any layer) has the same shape, so the layer runners, the tests and a future scheduler can all run it:

```python
"""<Layer> table <domain>_<entity>.

Contract: docs/architecture/contracts/<layer>.<domain>_<entity>.md
"""
import logging

TABLE_URI = "s3://silver/<domain>_<entity>"
SCHEMA = pl.Schema(...)        # silver/gold: output schema from the data contract
KEY = ["..."]                  # silver/gold: business key from the data contract

logger = logging.getLogger(__name__)

def transform(df: pl.DataFrame) -> pl.DataFrame: ...   # pure: DataFrames in, DataFrame out

def run(
    source_uri: str = SOURCE_URI,
    table_uri: str = TABLE_URI,
    storage_options: dict[str, str] | None = STORAGE_OPTIONS,
) -> None: ...                 # read -> transform -> validate -> write, logs rows read/written/rejected

if __name__ == "__main__":
    run()
```

- URIs are parameters with defaults, so tests can run `run()` on local Delta tables in `tmp_path` with `storage_options=None`.
- `run()` takes no required argument. It must be **idempotent**: running it twice neither duplicates nor loses data.
- Register the module in its layer's `__main__.py` (`MODULES`), in dependency order.

## Medallion conventions

| Layer | Content | Write | Rules |
|---|---|---|---|
| Bronze | Raw data, faithful to the source | append, idempotent per `_batch_id` | No business transformation. Technical columns `_ingested_at`, `_source`, `_batch_id`, partitioned by `_ingestion_date`. |
| Silver | Clean, typed, deduplicated | merge (upsert on business key) | Types from the data contract. Invalid rows go to `s3://silver/<table>_rejected` with `_reject_reason`. |
| Gold | Business-ready, usage-oriented | overwrite or merge | One table = one need documented in a spec. Aggregates, wide tables or facts/dimensions. |

Layer details are in the skills `bronze-ingestion`, `silver-transformation` and `gold-modeling`.

- Table names: `<layer>.<domain>_<entity>` -> `s3://<layer>/<domain>_<entity>`. snake_case. Technical columns start with `_`.
- Schema changes go through the data contract first, plus an ADR when breaking.
- Secrets only through environment variables. New variables go in `template.env` and the README.

## Existing utils: use them, don't rewrite them

- `utils.config.STORAGE_OPTIONS`: S3 credentials and endpoint from env (`dev.env` when `ENV=dev`).
- `utils.load.full_load(df, table_uri, storage_options)`: overwrite.
- `utils.load.incremental_load(df, table_uri, predicate, storage_options)`: merge (upsert) on `predicate`, e.g. `"source.id = target.id"`. Creates the table if missing.
- `utils.schema.validate_columns`, `cast_to_schema`, `add_timestamp_column`.
- `utils.numerical.parse_european_decimal_columns`.
- `utils.runner.run_modules(modules)`: runs table modules in order with logging (used by the layers' `__main__.py`).

When a helper is needed by a second table, move it to `utils/` with a numpy docstring and unit tests.

## Identifiers and Git

- IDs: `SPEC-NNN`, `TASK-NNN`, `D-NNN` (decisions), `ADR-NNNN`, `BUG-NNN`.
- One branch per feature: `feat/<id>-<slug>` or `fix/<id>-<slug>`, created by the data-engineer at the start of the build.
- **Agents never commit, merge, push or rewrite history.** The user commits and merges after milestone J2. The J2 dossier proposes Conventional Commit messages that include the task ID, e.g. `feat(silver): dedupe orders [TASK-002]`.

## Documents (`docs/`)

| Path | Owner | Content |
|---|---|---|
| `backlog.md`, `decisions.md`, `project-log.md` | project-manager only | Tasks and statuses, decision log, kickoff notes and closing reviews |
| `specs/<SPEC-ID>-<slug>.md` | project-manager | Functional spec |
| `milestones/<SPEC-ID>-J1.md`, `-J2.md` | project-manager | Milestone dossiers |
| `architecture/<SPEC-ID>-design.md`, `contracts/`, `adr/` | data-architect | Design, data contracts, ADRs |
| `architecture/<TASK-ID>-review.md` | data-architect | Conformity review |
| `implementation/<TASK-ID>-notes.md` | data-engineer | Implementation notes |
| `qa/<SPEC-ID>-report.md` | qa-analyst | QA report |

A message points to documents; it doesn't copy them. Anything that must outlive the conversation is written in `docs/`.

## Team protocol

The project-manager is the only agent that talks to the user and the only one that launches agents. Specialists never talk to each other: everything goes through the project-manager.

### Brief (project-manager -> agent)

```markdown
## Brief — <TASK-ID> <title>
- Phase: <Design | Build | Test | Fix | Review>
- Objective: <one sentence>
- Inputs: <paths to read: spec, design, contracts, previous reports>
- Expected outputs: <paths to create or update>
- Acceptance criteria: <testable list>
- Constraints: <branch, files out of scope, guardrails>
- Decisions already made: <D-NNN references>
```

### Report (agent -> project-manager), always the last thing an agent writes

```markdown
## Report — <TASK-ID>
- Status: DONE | PARTIAL | BLOCKED | NEEDS_INPUT
- Summary: <3 lines max>
- Artifacts: <paths created or modified>
- Questions: <only if NEEDS_INPUT>
- Risks / remarks: <optional>
- Suggested next step: <optional>
```

`PARTIAL` = progress but incomplete. `BLOCKED` = technical impossibility. `NEEDS_INPUT` = a decision is needed to continue.

### Questions

No silent assumptions. A specialist who needs a decision stops and returns `NEEDS_INPUT` with:

```markdown
- Q1: <question>
  - Context: <why it matters, which artifact is affected>
  - Options: A) ... B) ... C) ...
  - Recommendation: <option + reason>
  - Blocking: yes | no
```

A question answered by a document must cite it (`D-012`, `contracts/silver.shop_orders.md`).

## Guardrails

Any agent facing one of these cases stops and returns `NEEDS_INPUT`. The project-manager asks the user before:

- deleting or fully rewriting a Delta table outside `tests/` (including `VACUUM`, deleting a bucket or files in `data/`);
- any Git action beyond creating or switching a feature branch: commit, merge, push, rebase, reset;
- calling a paid or rate-limited API beyond sampling;
- adding a Python dependency not planned in the design;
- changing a data contract approved at milestone J1.

Also:
- No secret, token or personal data in the repository or in documents.
- Tests use fixtures and temporary directories. `tests/data_quality/` reads the real tables and never writes.

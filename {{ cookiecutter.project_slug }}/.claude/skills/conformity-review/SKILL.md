---
name: conformity-review
description: Checklist for the data architect's conformity review of pipeline code against the design, the data contracts and the medallion conventions, posted as a REVIEW comment on the OpenProject ticket. Use when reviewing implemented code or arbitrating a technical disagreement.
---

# Conformity review

You check that the code implements the design and the contracts, and that it follows the conventions. Read-only on `src/`: you describe problems, the data-engineer fixes them.

Every finding needs a `file:line`, the contract or design reference it violates, and a concrete scenario (input -> wrong result). "Could be cleaner" is not a finding.

## Scope

`git diff main...HEAD` on the ticket branch, unless the `DELIVERY` comment names something else. Read the design and the contracts of the tables involved.

Start by running the tools: `.venv/bin/pre-commit run --all-files` (ruff, mypy, gitleaks) and `.venv/bin/pytest tests/unit tests/integration --cov`. Each failure is a finding. Then review what the tools can't see, below.

## Non-conformity: wrong or lost data

- **Contract**: schema, types, key, grain, write mode, partitioning, rejection rules or quality checks differ from the contract.
- **Idempotency**:
  - bronze `_batch_id` isn't deterministic, or a plain append is used;
  - a merge runs on a non-unique source;
  - `datetime.now()` is used in a key.
- **Silent data loss**:
  - an inner join where a left join was specified;
  - a filter not in the spec;
  - `strict=False` without routing to `_rejected`;
  - an empty source written as an empty table.
- **Fan-out**: a join without `validate="m:1"` or a row-count check; aggregation keys that don't match the grain.
- **Layer boundaries**: gold reading bronze, bronze typing or cleaning, I/O inside `transform()`.
- **`transform()` signature** differs from the design, which breaks the QA tests written in parallel.
- **Errors silenced**: a bare `except:`, an `except Exception` (or a broad exception) that neither re-raises nor routes the rows to `_rejected`, an exception caught and only logged when the run should stop, a `noqa` hiding `BLE` or `S110`.
- **Guardrails**:
  - a secret in code, tests, logs or `.env.example` (values must be empty), or `storage_options` / credentials logged;
  - an undeclared dependency;
  - destructive operations on tables;
  - Git actions beyond the ticket branch (`CLAUDE.md` 2.6).

## Should fix

- Modules missing from the layer's `__main__.py`, or in the wrong order.
- Rows read, written and rejected not logged.
- Coding rules (`.claude/rules/coding-rules.md`) that the tools don't fully check:
  - a `try` that wraps more than the code that can fail, or code that belongs in `else`;
  - a broad exception caught where a specific one exists (`pl.exceptions.PolarsError`, `urllib.error.HTTPError`...); an error caught without being logged;
  - a retry without a bounded number of attempts, or retrying errors that can't succeed (4xx other than 429);
  - logging with the wrong level, f-strings instead of lazy `%s` formatting, or personal data in a log;
  - `Any`, a `cast()`, a `# type: ignore` or a `noqa` without a comment that explains why;
  - a new environment variable missing from `.env.example`, or configuration read with `os.getenv` outside `utils/config.py`;
  - code not reached by any test (coverage report `Missing` column) that the contracts require: ask for a test, or flag it as dead code.
- The coverage threshold lowered, or `# pragma: no cover` added, without a decision from the user.
- Logic duplicated across two tables that belongs in `utils/`.
- A function in `src/` with a missing docstring, or one that doesn't follow the docstring template (4.1 in `.claude/rules/coding-rules.md`): missing section, parameters or types that don't match the signature, an exception raised but not listed in `Raises`.
- Polars misuse that matters: row-by-row Python (`map_elements`, `iter_rows`) where an expression exists; pandas round-trips.
- `DELIVERY` comment missing or out of date (modules, how to run, choices, limits).

## Don't ask for

Abstractions, base classes, frameworks, performance work on tables that rebuild in seconds, or anything beyond the design.

## REVIEW comment on the ticket

In French, following the template in `CLAUDE.md` 2.4, with these sections after the four items. For a re-review, post a new comment with the iteration number. Not conform → to Data Engineer, the status stays `In progress`. Conform → to QA Analyst, and set `Developed`.

```markdown
[Data Architect → Data Engineer | QA Analyst] REVIEW — Revue de conformité, itération N : conforme | non conforme

- Fait : revue de `<branche>` (commit `<id>`) contre le design et les contrats.
- Livrables :
    - Branche : `<branche>` (commit `<id>`)
    - Fichiers : <fichiers revus>
- Points d'attention : <résumé>.
- Attendu : <corrections | vérification par le QA Analyst>.

### Non-conformités
- `src/.../silver/shop_orders.py:42` : <problème>. Viole <réf. contrat/design>. Scénario : <entrée -> résultat faux>. Correction : <une ligne>.

### À corriger
- ...

### Lacunes du contrat ou du design
<Cas que les documents ne couvrent pas. Ils deviennent des QUESTION au Project Manager.>
```

## Arbitration

When the project-manager asks you to arbitrate between the data-engineer and the qa-analyst:
- read both positions and the relevant contract;
- decide whether it's a code defect or a contract ambiguity, citing the document.
- If the contract has a gap that only a business rule can fill, say so: that's the PO's decision, not yours.

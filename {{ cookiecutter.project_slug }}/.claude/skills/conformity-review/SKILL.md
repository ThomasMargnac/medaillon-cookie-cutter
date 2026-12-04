---
name: conformity-review
description: Checklist for the data architect's conformity review of pipeline code against the design, the data contracts and the medallion conventions, posted as a comment on the OpenProject task work package. Use when reviewing implemented code or arbitrating a technical disagreement.
---

# Conformity review

You check that the code implements the design and the contracts, and that it follows the conventions. Read-only on `src/`: you describe problems, the data-engineer fixes them.

Every finding needs a `file:line`, the contract or design reference it violates, and a concrete scenario (input -> wrong result). "Could be cleaner" is not a finding.

## Scope

`git diff main...HEAD` plus `git status` for untracked files, unless the brief names something else. Read the design and the contracts of the tables involved.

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
- **Guardrails**:
  - a secret in code or logs;
  - an undeclared dependency;
  - destructive operations on tables;
  - Git actions beyond the feature branch.

## Should fix

- Modules missing from the layer's `__main__.py`, or in the wrong order.
- Rows read, written and rejected not logged.
- Logic duplicated across two tables that belongs in `utils/`.
- Polars misuse that matters: row-by-row Python (`map_elements`, `iter_rows`) where an expression exists; pandas round-trips.
- Implementation notes missing or out of date.

## Don't ask for

Abstractions, base classes, frameworks, performance work on tables that rebuild in seconds, or anything beyond the design.

## Report: comment on the task work package

Post it on the work package named in your brief. For a re-review, post a new comment with the iteration number.

```markdown
**[data-architect] Conformity review — iteration N**

Verdict: conform | not conform

### Non-conformities
- `src/.../silver/shop_orders.py:42`: <problem>. Violates <contract/design ref>. Scenario: <input -> wrong result>. Fix: <one line>.

### Should fix
- ...

### Contract or design gaps found
<Cases the documents don't cover. These become NEEDS_INPUT questions.>
```

## Arbitration

When the project-manager asks you to arbitrate between the data-engineer and the qa-analyst:
- read both positions and the relevant contract;
- decide whether it's a code defect or a contract ambiguity, citing the document.
- If the contract has a gap that only a business rule can fill, say so: that's the user's decision, not yours.

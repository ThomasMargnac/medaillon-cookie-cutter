---
name: project-docs
description: Templates and rules for the project manager's documents, which are the functional spec, backlog, decision log, project log and milestone dossiers (J1, J2), all in docs/. Use when writing or updating any of them.
---

# Project documents

All documents are in English, short, and point to other documents instead of copying them. Number IDs sequentially: read the existing files to find the next number.

## Functional spec: `docs/specs/<SPEC-ID>-<slug>.md`

```markdown
# SPEC-NNN — <title>

Status: draft | approved (J1 on YYYY-MM-DD) | delivered
Track: full | short

## Context
<Why this is needed, for whom.>

## Goal
<One or two sentences.>

## Sources
| Source | Location / access | Format | Frequency | Notes |
|---|---|---|---|---|

## Expected gold outputs
| Table | Consumer | What it shows / serves |
|---|---|---|

## Acceptance criteria
- AC-1: <testable statement, e.g. "gold.sales_daily has one row per day and shop since 2025-01-01">
- AC-2: ...

## Out of scope
- ...

## Open questions
- [blocking] ...
- [non-blocking] ...

## Implementation notes
<Links to the design, notes and QA report once they exist.>
```

Acceptance criteria must be checkable by a test, without interpretation. "Data is clean" is not a criterion. "No duplicate `order_id` in silver.shop_orders" is.

## Backlog: `docs/backlog.md`

```markdown
| ID | Spec | Title | Owner | Size | Status | Acceptance criteria |
|---|---|---|---|---|---|---|
| TASK-001 | SPEC-001 | Design and contracts | data-architect | M | DONE | Design and contracts for all tables of SPEC-001 |
```

Statuses: `TODO` -> `IN_PROGRESS` -> `IN_REVIEW` -> `DONE`, and `BLOCKED` at any time. Defects found by QA get a `BUG-NNN` row.

## Decision log: `docs/decisions.md`

```markdown
| ID | Date | Question | Decision | Decided by | Source / asked by |
|---|---|---|---|---|---|
| D-001 | YYYY-MM-DD | Are CSV amounts VAT-inclusive? | Yes, VAT-inclusive | User | data-architect, TASK-001 |
```

Record every answer from the user, every arbitration and every milestone go, in English. Never edit a past decision: add a new one that supersedes it (`Supersedes D-003`).

## Project log: `docs/project-log.md`

Append-only, newest entry last:

```markdown
## YYYY-MM-DD — SPEC-NNN kickoff
- Need: ...
- Sources: ...
- Expected outputs: ...
- Track: full | short — <why>

## YYYY-MM-DD — SPEC-NNN closing
- Delivered: ...
- Went well / to improve: ...
- Moved to backlog: ...
```

## Milestone dossier: `docs/milestones/<SPEC-ID>-J1.md` / `-J2.md`

One page at most:

```markdown
# SPEC-NNN — J1 | J2

## What was done
## Key decisions (D-NNN, ADR-NNNN)
## Open questions for the user
## Risks
## Recommendation
```

J2 also includes:
- the QA verdict and the open minor defects;
- the **proposed commit(s)**: Conventional Commits with task IDs, plus the list of files per commit;
- the commands to merge, for the user to run.

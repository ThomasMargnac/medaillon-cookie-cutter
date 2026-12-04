---
name: project-docs
description: Templates and rules for what the project manager writes in OpenProject, which is the functional spec, task and bug work packages, decisions, kickoff and closing notes, and milestone dossiers (J1, J2). Use when creating or updating any of them.
---

# Project documents in OpenProject

Everything here is written in OpenProject, in English, short, and points to other work packages and files instead of copying them. The rules on who writes what, comment headers and statuses are in `CLAUDE.md` ("OpenProject").

OpenProject descriptions and comments are Markdown. Reference work packages as `#<id>` and files by their path in the repository.

## Functional spec: description of the spec work package

The user wrote the top of the description. Keep it as it is and add the spec **below** it:

```markdown
---
## Spec

Track: full | short
Status: draft | approved (J1 on YYYY-MM-DD) | delivered

### Context
<Why this is needed, for whom.>

### Goal
<One or two sentences.>

### Sources
| Source | Location / access | Format | Frequency | Notes |
|---|---|---|---|---|

### Expected gold outputs
| Table | Consumer | What it shows / serves |
|---|---|---|

### Acceptance criteria
- AC-1: <testable statement, e.g. "gold.sales_daily has one row per day and shop since 2025-01-01">
- AC-2: ...

### Out of scope
- ...

### Open questions
- [blocking] ...
- [non-blocking] ...

### Links
<Design: docs/architecture/<spec-id>-design.md, contracts, ADRs, once they exist.>
```

Acceptance criteria must be checkable by a test, without interpretation. "Data is clean" is not a criterion. "No duplicate `order_id` in silver.shop_orders" is.

If the user changes the request later, update the spec and say what changed in a comment.

## Task work package

Child of the spec, type Task. Subject: an imperative title (`Design and contracts`, `Implement silver.shop_orders`). Description:

```markdown
Owner: data-architect | data-engineer | qa-analyst
Size: S | M | L

### Acceptance criteria
- ...

### Inputs
<Work packages, files, decisions (#<spec-id>/D<n>).>
```

## Bug work package

Child of the spec, type Bug. Created by you when triaging a QA report or a conformity review. Description:

```markdown
Severity: blocking | major | minor
Found in: <QA report or review comment, on #<task-id>, iteration N>
Owner: data-engineer

### Description
### Reproduction
<Command or test, e.g. `pytest tests/data_quality/silver/test_shop_orders.py::test_..._key_unique`>

### Fix iterations
<One line per iteration: date, what changed, re-test verdict. Stop at 3 and ask the user.>
```

## Decision: comment on the spec work package

```markdown
**[project-manager] Decision #<spec-id>/D<n>**
- Question: Are CSV amounts VAT-inclusive?
- Decision: Yes, VAT-inclusive.
- Decided by: User | data-architect | project-manager
- Asked by: data-architect, #<task-id>
- Supersedes: #<spec-id>/D<m> (only if it replaces a past decision)
```

Record every answer from the user, every arbitration and every milestone go. Number decisions by reading the decision comments already on the spec. Never edit a past decision: add a new one that supersedes it.

## Kickoff notes: comment on the spec work package

```markdown
**[project-manager] Kickoff**
- Need: ...
- Sources: ...
- Expected outputs: ...
- Track: full | short — <why>
```

## Milestone dossier: comment on the spec work package

One page at most:

```markdown
**[project-manager] Milestone J1 | J2**

### What was done
### Key decisions (#<spec-id>/D<n>, ADR-NNNN)
### Open questions for the user
### Risks
### Recommendation
```

J2 also includes:
- the QA verdict and the open minor defects (their Bug work packages);
- the **proposed commit(s)**: Conventional Commits that reference the work packages (`[OP#<id>]`), plus the list of files per commit;
- the commands to merge, for the user to run.

## Closing review: comment on the spec work package

```markdown
**[project-manager] Closing**
- Delivered: ...
- Went well / to improve: ...
- Left open: <Bug work packages>
```

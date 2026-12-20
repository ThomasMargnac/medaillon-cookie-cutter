# ADR template: `docs/architecture/adr/NNNN-<title>.md`

Write one only in the cases of "When to write an ADR" in the skill.

```markdown
# ADR-NNNN — <title>

- Status: proposed | accepted | superseded by ADR-NNNN
- Date: YYYY-MM-DD
- Ticket: #<id>
- Supersedes: ADR-NNNN | none

## Context
<The problem and its constraints.>

## Evidence
<The fact that forces the decision: the ticket's need, the PO's decision (D<n>), or a measured pressure with its figures and how they were measured.>

## Decision

## Alternatives considered
<Each option and why it lost. The default is always one of them.>

## Consequences
<What gets easier, what gets harder, and what it would cost to reverse.>

## Revisit when
<The measure or event that would make this decision wrong.>
```

When an ADR replaces another, set the old one's status to "superseded by ADR-NNNN" in the same commit.

---
name: conformity-review
description: Two-axis review of the data engineer's code on the ticket branch, run by the data architect. Spec checks that the code does what the ticket, the design and the data contracts ask, no less and no more. Standards checks the team rules that no tool enforces (coding rules, medallion conventions, credentials, Git). Findings are Bloquant or Mineur, and the result is posted as a REVIEW comment on the OpenProject ticket. Use on a DELIVERY addressed to the data architect, first review or re-review after a fix.
---

# Conformity review

You check that the delivered code matches the documents, on two axes reported separately:

- **Spec**: the code does what the ticket, the design and the contracts ask, no less and no more.
- **Standards**: the code follows the team rules that no tool checks.

A change can pass one axis and fail the other: clean code that writes the wrong grain, or the right table built around a silenced error. Reviewed in one pass, one axis masks the other, so keep them apart from step 3 to the comment.

The review doesn't redo what another role or a tool checks:
- whether each `AC-n` and `QR-n` has a test, and whether the data meet them: the qa-analyst, at verification;
- whether the `DELIVERY` comment is complete: the project-manager, at the handoff check;
- what ruff, mypy, gitleaks and pytest check: the tools, in step 2. A tool failure is the finding; don't report its content again by hand.

You are read-only on `src/` and `tests/`: you describe, the data-engineer fixes.

## Findings

Each finding gives:
- a `file:line`;
- its **source**: the quoted line of the ticket, a `D<n>`, the design or a contract (Spec), or the rule with its file and section (Standards: `coding-rules.md` 4.3, `CLAUDE.md` 1.5, `medallion-architecture` > Silver);
- a **scenario**: the input or the situation where it goes wrong;
- a **fix**, in one line.

A remark with no source is not a finding. Neither is a request for an abstraction, a base class, a framework, performance work, or anything beyond the design.

Two severities, the same as the qa-analyst's (`data-testing`, `references/test-comment.md`):

- **Bloquant**: the code goes back to the data-engineer.
  - Every Spec finding: the code doesn't do what a document says.
  - Data wrong, lost or not counted, in any layer.
  - A run that isn't idempotent, that may never end (a retry without a bound), or a table missing from its layer's `MODULES`.
  - An error silenced (`coding-rules.md` 4.3): caught without being re-raised or routed to `_rejected`, or only logged when the run should stop.
  - A guardrail crossed: a secret or personal data in code, tests, logs or `.env.example`; an undeclared dependency; data deleted or overwritten; a commit outside the ticket branch; a qa-analyst test skipped, emptied or deleted, the coverage threshold lowered or `# pragma: no cover` added.
  - A tool that fails (step 2).
- **Mineur**: no effect on the data, the contracts or the run. Examples: a docstring, a log level or wording, a `try` wider than needed, an `Any`, `noqa` or `type: ignore` without its reason, a name. When the review is not conform, the data-engineer fixes them with the blocking ones. When it is conform, they go in `Points d'attention`, and the project-manager passes them on to the PO at handover.

## Process

### 1. Pin what you review

Take the branch and the commit named in the `DELIVERY` comment, then check them before reading any code:

```bash
git fetch origin
git switch <branch>
git merge-base --is-ancestor <commit> origin/<branch>   # the delivered commit is pushed
git status --porcelain                                  # nothing left uncommitted or untracked
git log --oneline main..HEAD
git diff --stat main...HEAD
```

- **First review**: the diff is `git diff main...HEAD`.
- **Re-review**: the diff is `git diff <commit of the previous REVIEW>..HEAD`. Review it, then check each finding of the previous `REVIEW`.

If the commit isn't on the pushed branch, the diff is empty, or `src/` or `tests/` hold uncommitted or untracked files, stop here: post a `REVIEW` "non conforme" with that single finding.

### 2. Run the tools

On the whole branch, first review or re-review:

```bash
.venv/bin/pre-commit run --all-files
.venv/bin/pytest tests/unit tests/integration --cov
```

If either fails, stop here: post a `REVIEW` "non conforme" listing each failing hook or test in one line. Code that doesn't pass its own checks isn't ready to be read.

### 3. Spec pass

**Write the expectations before you read the diff.** If you read the code first, you end up checking it against itself. Read the sources, in this order of authority:

1. the ticket description: the `AC-n` and the scope;
2. the PO's decisions (`D<n>` in the `PLAN` comments);
3. the design (`docs/architecture/<ticket-id>-design.md`);
4. the contracts of the tables involved, and the ADRs.

For each table, list what the code must do: columns, types, nullability, key, grain, write mode, partitioning, rejection rules and threshold, each `QR-n` marked `run fails` or `run logs` (coded in `run()`), the `transform()` signature, the `run()` parameters (`medallion-architecture` > Anatomy of a table module) and the module's place in `MODULES`. Then read the diff against that list, and report three kinds of findings:

- **Missing or partial**: a requirement with no code, or only part of it (a contract column absent, a rejection rule or a `QR-n` not coded, the threshold not applied).
- **Implemented differently**: the code is there but differs from its source. For example, a type, key or write mode that isn't the contract's; a `transform()` signature that isn't the design's; a `run()` that reads the module constants or the clock instead of its parameters, which breaks the qa-analyst's tests; an inner join where a left join was specified; aggregation keys that don't match the grain.
- **Not asked for**: behaviour that no source asks for, such as a filter not in the contract (silent data loss), an extra column or table, a default value filled in, an option or parameter. The code does what the documents say, and nothing else.

### 4. Standards pass

Go through the changed files with these rules:

- `coding-rules.md`: the points each section leaves to the data-architect ("Checked by"): docstrings of private functions and the content of `Returns` and `Raises`, log levels, formatting and content, the scope of each `try` and the specific exceptions caught, the reason for each `Any`, `type: ignore` or `noqa`.
- `medallion-architecture`: "Must / Prefer / Avoid", and the checklist of each layer the ticket touches.
- `CLAUDE.md`: 1.5 (credentials: `STORAGE_OPTIONS`, environment variables read in `utils/config.py` only, names only in `.env.example`), 1.3 (a helper moves to `utils/` once a second table needs it), 2.6 (commits on the ticket branch only).
- The qa-analyst's tests: each test listed in the red-step `TEST` comment is committed, and none is skipped (`skip`, `xfail`), emptied or deleted.

Classify each finding with the rule in "Findings".

### 5. Gaps in the documents

A case that the ticket, the design and the contracts don't cover is not a code defect: list it under "Lacunes du contrat ou du design", not as a finding.

- **Technical** (you decide, `CLAUDE.md` 2.2): fix the design or the contract, commit it on `docs/architecture/`, and cite the commit.
  - If the code doesn't follow the corrected document, the review is not conform. After the `REVIEW`, post a `DESIGN` to QA Analyst naming the change: the qa-analyst writes the test first (`CLAUDE.md` 3), then the data-engineer fixes everything in one pass.
  - If the code already follows it, say in `Attendu` that the qa-analyst covers it at verification.
- **Business rule** (the PO decides): the review is not conform. Post the `REVIEW`, then a `QUESTION` to Project Manager with the options and your recommendation, and stop. When the project-manager resumes you with the decision (`D<n>`), update the document, commit it, and post a `DESIGN` to QA Analyst naming the change, as above.

Your one-line handoff names the last comment you posted.

### 6. Decide

- **Conforme** if the tools pass and neither axis has a blocking finding left → `REVIEW` to QA Analyst, set `Developed`.
- **Non conforme** otherwise → `REVIEW` to Data Engineer; the status doesn't change.
- Don't merge or rerank the axes: the summary gives, per axis, the number of findings and the most serious one. Write "Aucun constat." under a clean axis, so the reader knows it was reviewed and not skipped.
- On a re-review, give the status of each finding of the previous `REVIEW`. A finding that comes back is what the project-manager needs for the reframing `PLAN` (`CLAUDE.md` 2.3).

## REVIEW comment on the ticket

In French, following the template in `CLAUDE.md` 2.4, with the sections below after the four items. Each iteration is a new comment with its number. Leave out "Suivi de l'itération précédente" on a first review, and "Lacunes du contrat ou du design" when there is none.

```markdown
[Data Architect → Data Engineer | QA Analyst] REVIEW — Revue de conformité, itération N : conforme | non conforme

- Fait : revue de `<branche>` (commit `<id>`) sur deux axes : spécification (ticket, design, contrats) et standards (règles de code, conventions médaillon).
- Livrables :
    - Branche : `<branche>` (commit `<id>`)
    - Fichiers : <fichiers revus>
- Points d'attention : spécification : <n> constat(s), le plus grave : <...>. Standards : <n> constat(s) (<n> bloquant(s)), le plus grave : <...>. <Si conforme : les constats mineurs restants.>
- Attendu : <corrections par le Data Engineer | test de la QA sur la règle ajoutée, puis corrections | réponse à la QUESTION #<id> | vérification par la QA>.

### Outils
- pre-commit : OK | KO (<hook>)
- pytest : <n> passés, <n> échoués ; couverture <x> %

### Suivi de l'itération précédente
- <constat> : corrigé | non corrigé

### Spécification
- [Bloquant] `src/.../silver/shop_orders.py:42` : <problème>. Source : contrat `silver.shop_orders`, « <ligne citée> ». Scénario : <entrée -> résultat faux>. Correction : <une ligne>.

### Standards
- [Bloquant] `src/.../bronze/shop_orders.py:17` : <problème>. Règle : `coding-rules.md` 4.3, « <règle citée> ». Scénario : <situation>. Correction : <une ligne>.
- [Mineur] `src/.../silver/shop_orders.py:30` : <problème>. Règle : `coding-rules.md` 4.1, « <règle citée> ». Correction : <une ligne>.

### Lacunes du contrat ou du design
- <cas non couvert> : technique, corrigé dans `<document>` (commit `<id>`) | règle métier, QUESTION #<id>.
```

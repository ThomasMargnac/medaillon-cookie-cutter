---
name: conformity-review
description: Two-axis review of the data engineer's code on the ticket branch, run by the data architect. Spec checks that the code implements the ticket, the design and the data contracts, no less and no more. Standards checks that it follows CLAUDE.md, the coding rules and the medallion conventions. The result is posted as a REVIEW comment on the OpenProject ticket. Use on a DELIVERY addressed to the data architect, on a re-review after a fix, or to arbitrate a technical disagreement.
---

# Conformity review

You review the code on two axes and report them separately:

- **Spec**: does the code implement what the ticket, the design and the contracts ask for, no less and no more?
- **Standards**: does the code follow the team's rules (`CLAUDE.md`, `.claude/rules/coding-rules.md`, the `medallion-architecture` skill)?

A change can pass one axis and fail the other: clean, well-logged code that writes the wrong grain, or a correct table built around a silenced exception. Reviewed in one pass, one axis masks the other. Keep them apart from the first step to the comment.

You are read-only on `src/` and `tests/`: you describe problems, and the data-engineer fixes them.

## Findings

Every finding has:
- a `file:line`;
- its **source**: the line it violates, quoted, from the ticket, the design or a contract (Spec), or the rule and its file and section (Standards);
- a concrete **scenario**: the input that leads to a wrong result, or the situation where the rule bites;
- a **fix**, in one line.

And a severity:
- **Non-conformity** (blocking): data wrong or lost, a contract broken, a guardrail crossed.
- **Should fix** (blocking): the data is right, but a rule is broken in a way that will cost later (errors, logs, docs, tests).
- **Judgement call** (not blocking): a smell from the baseline in step 4, labelled "possible <smell>", never presented as a violation. At most three per review. The data-engineer may decline one with a reason, and you don't raise it again.

"Could be cleaner" with no source and no scenario is not a finding. Don't report by hand what a tool already flags: the tool failure is the finding.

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
- **Re-review** (iteration N > 1): the fix is `git diff <commit of the previous REVIEW>..HEAD`. Review it, then check each finding of the previous `REVIEW`. Run the tools on the whole branch anyway.

If the commit isn't on the pushed branch, the diff is empty, or `src/` or `tests/` hold uncommitted or untracked files, stop here. Post a `REVIEW` "not conform" with that single finding: code that wasn't delivered isn't worth reviewing.

### 2. Run the tools

```bash
.venv/bin/pre-commit run --all-files
.venv/bin/pytest tests/unit tests/integration --cov --cov-report=term-missing
```

- A failing test that names an `AC-n` or a `QR-n` is a Spec non-conformity. Any other failing test is a Standards non-conformity.
- A pre-commit failure (ruff, mypy, gitleaks) is a Standards finding: a non-conformity for gitleaks, should fix otherwise.
- Keep the `Missing` column of the coverage report for step 4.

### 3. Spec pass

**Write the expectations before you read the diff.** Read the sources, in this order of authority:

1. the ticket description: the `AC-n` and the scope;
2. the PO's decisions (`D<n>` in the `PLAN` comments);
3. the design (`docs/architecture/<ticket-id>-design.md`);
4. the contracts of the tables involved, and the ADRs.

For each table, list what the code must do: columns, types, nullability, key, grain, write mode, partitioning, rejection rules, each `QR-n`, the `transform()` signature, and the module's place in `MODULES`. Only then read the diff against that list. If you read the code first, you end up checking it against itself.

Report three kinds of findings, each with the quoted source line:

- **Missing or partial**: a requirement with no code, or only part of it. Examples: a contract column absent, a rejection rule not implemented, a `QR-n` marked `run fails` not checked in `run()` or one marked `run logs` not computed or not logged, the rejection threshold not applied, an `AC-n` covered by no test.
- **Implemented wrong**: the code is there but differs from its source:
  - schema, types, nullability, key, grain, write mode or partitioning differ from the contract;
  - the `transform()` signature differs from the design, or `run()` doesn't take the standard parameters (`medallion-architecture`, "Anatomy of a table module") or reads the constants or the clock instead of them, which breaks the QA tests written in parallel;
  - the order in `MODULES` differs from the design;
  - an inner join where a left join was specified, or aggregation keys that don't match the grain.
- **Not asked for** (scope creep): behaviour that no source asks for, such as a filter not in the contract (silent data loss), an extra column or table, a default value filled in, or a parameter or option. Not asking for it is enough: the code does what the documents say, and nothing else.

A case that the documents don't cover is not a code defect. It goes in "Gaps in the contract or the design": if it is technical, fix the design (new commit on `docs/architecture/`); if it is a business rule, post a `QUESTION`.

### 4. Standards pass

Sources: `CLAUDE.md`, `.claude/rules/coding-rules.md`, the `medallion-architecture` skill. Cite the file and the section (`coding-rules.md` 4.3, `CLAUDE.md` 1.4, `medallion-architecture` > Silver).

**Non-conformity: wrong or lost data, guardrails**
- **Idempotency**:
  - the bronze `_batch_id` isn't deterministic, or a plain append is used;
  - a merge runs on a non-unique source;
  - `datetime.now()` is used in a key.
- **Silent data loss**:
  - `strict=False` without routing the rows to `_rejected`;
  - an empty source written as an empty table.
- **Fan-out**: a join without `validate="m:1"` (or `"1:1"`) or a row-count check.
- **Layer boundaries**: gold reading bronze, bronze typing or cleaning, I/O inside `transform()`.
- **Errors silenced**: a bare `except:`, or an `except Exception` (or another broad exception) that neither re-raises nor routes the rows to `_rejected`. Also an exception caught and only logged when the run should stop, or a `noqa` hiding `BLE` or `S110`.
- **Tests tampered with**: a qa-analyst test changed, skipped (`skip`, `xfail`) or deleted; the coverage threshold lowered, or `# pragma: no cover` added, without a decision from the user.
- **Guardrails**:
  - a secret in code, tests, logs or `.env.example` (values must be empty), or `storage_options` or credentials logged;
  - an undeclared dependency;
  - destructive operations on tables;
  - Git actions beyond the ticket branch (`CLAUDE.md` 2.6).

**Should fix**
- Modules missing from the layer's `__main__.py`.
- Rows read, written and rejected not logged.
- Coding rules that the tools don't fully check:
  - a `try` that wraps more than the code that can fail, or code that belongs in `else`;
  - a broad exception caught where a specific one exists (`pl.exceptions.PolarsError`, `urllib.error.HTTPError`...); an error caught without being logged;
  - a retry with no bound on the number of attempts, or a retry of errors that can't succeed (4xx other than 429);
  - logging at the wrong level, f-strings instead of lazy `%s` formatting, or personal data in a log;
  - `Any`, a `cast()`, a `# type: ignore` or a `noqa` without a comment that explains why;
  - a new environment variable missing from `.env.example`, or configuration read with `os.getenv` outside `utils/config.py`;
  - code required by the contracts that no test reaches (`Missing` column): ask for a test, or flag it as dead code.
- Logic duplicated across two tables that belongs in `utils/`.
- A function in `src/` with a missing docstring, or one that doesn't follow the docstring template (`coding-rules.md` 4.1). That means a missing section, parameters or types that don't match the signature, or an exception raised but not listed in `Raises`.
- Polars misuse that matters: row-by-row Python (`map_elements`, `iter_rows`) where an expression exists; pandas round-trips.
- The `DELIVERY` comment is missing or out of date (modules, how to run, choices, limits, measured figures).

**Judgement calls: the smell baseline**

They apply even where the rules say nothing, under two conditions:
- **The repo always wins.** If a rule or "Don't ask for" below allows what a smell would flag, drop the smell. One case is a helper that stays in its module until a second table needs it (`CLAUDE.md` 1.3). Another is a Polars method chain, which is idiomatic and not a message chain.
- **Never blocking.** A smell is a heuristic: say "possible", quote the lines, and propose the fix.

Each smell below gives what to look for, then the fix:
- **Mysterious name**: a function, variable or alias whose name says nothing about what it holds (`df2`, `tmp`, `res`, `flag`). → Rename it. If no honest name comes, the step does too much.
- **Long transform**: a `transform()` that chains several steps (typing, cleaning, deduplication, rejection) without naming them. → One private function per step (`medallion-architecture` > Silver > Transformation steps).
- **Duplicated code**: the same chain of expressions in two places within one module. → A private function or a named expression.
- **Magic literal**: a column name, a status value or a threshold written as a literal several times, instead of `SCHEMA`, `KEY` or a named constant. → Use the constant.
- **Speculative generality**: a parameter, option, hook or configuration for a need that no ticket has. → Delete it, and inline the code until a real need shows up.
- **Middle man**: a function that only forwards its arguments to a `utils` helper. → Call the helper directly.

### 5. Decide and post

- **Conform** only if the tools pass and neither axis has a non-conformity or a should fix left. Judgement calls never change the verdict.
- **Don't merge or rerank across axes.** Each axis has its own section. The summary gives, per axis, the number of findings and the most serious one. It doesn't pick a single worst problem overall: that would bring back the masking the two axes exist to prevent.
- Write "Aucun constat." under a clean axis, so that the reader knows it was reviewed and not skipped.
- On a re-review, give the status of each finding from the previous `REVIEW`. A finding that comes back is what the project-manager needs for the reframing `PLAN` (`CLAUDE.md` 2.3).

## REVIEW comment on the ticket

Write it in French, following the template in `CLAUDE.md` 2.4, with the sections below after the four items. In French, the severities are `Non-conformité`, `À corriger` and `Suggestion`. Each iteration is a new comment with its number. Not conform → to Data Engineer, and the status stays `In progress`. Conform → to QA Analyst, and set `Developed`.

```markdown
[Data Architect → Data Engineer | QA Analyst] REVIEW — Revue de conformité, itération N : conforme | non conforme

- Fait : revue de `<branche>` (commit `<id>`) sur deux axes : spécification (ticket, design, contrats) et standards (CLAUDE.md, règles de code, conventions médaillon).
- Livrables :
    - Branche : `<branche>` (commit `<id>`)
    - Fichiers : <fichiers revus>
- Points d'attention : spécification : <n> constat(s), le plus grave : <...>. Standards : <n> constat(s), le plus grave : <...>.
- Attendu : <corrections | vérification par le QA Analyst>.

### Outils
- pre-commit : OK | KO (<hook>)
- pytest : <n> passés, <n> échoués ; couverture <x> %

### Suivi de l'itération précédente
<Re-review uniquement.>
- <constat> : corrigé | non corrigé | suggestion refusée (<raison>)

### Spécification
- [Non-conformité] `src/.../silver/shop_orders.py:42` : <problème>. Source : contrat `silver.shop_orders`, « <ligne citée> ». Scénario : <entrée -> résultat faux>. Correction : <une ligne>.

### Standards
- [À corriger] `src/.../bronze/shop_orders.py:17` : <problème>. Règle : `coding-rules.md` 4.3, « <règle citée> ». Scénario : <situation>. Correction : <une ligne>.
- [Suggestion] `src/.../silver/shop_orders.py:30` : possible <smell>. <Pourquoi>. Correction : <une ligne>. Non bloquant.

### Lacunes du contrat ou du design
<Cases the documents don't cover. Fixed in the design, or turned into a QUESTION to the Project Manager.>
```

## Don't ask for

Abstractions, base classes, frameworks, performance work on tables that rebuild in seconds, or anything beyond the design.

## Arbitration

When the project-manager asks you to arbitrate between the data-engineer and the qa-analyst:
- read both positions and the relevant contract;
- decide whether it's a code defect or a contract ambiguity, citing the document;
- if the contract has a gap that only a business rule can fill, say so: that's the PO's decision, not yours.

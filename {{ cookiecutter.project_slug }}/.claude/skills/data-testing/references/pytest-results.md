# Reading pytest results and triaging failures

A run is judged on its exit code and its summary line, never on a partial view of the output.

## Exit codes

| Exit code | Meaning |
|---|---|
| 0 | Every collected test passed (skipped ones included: count them) |
| 1 | At least one test failed, or coverage is under 80 % with every test passing (`Required test coverage of 80% not reached`): that one is a coverage defect, not a failing test |
| 2 | Interrupted, usually by a collection error: **no test ran** |
| 5 | No test collected: a path, a `-k` filter or a node ID that matches nothing. Check the command |

## Reading a run

- **Red step**: an `ImportError` in a test file is a collection error, and by default pytest then runs no test at all, in any file. Add `--continue-on-collection-errors` so the other files still run and you can check that each test fails for the right reason.
- **Count what ran.** `--collect-only -q` lists the collected tests: check that every test of the matrix is there. `-rfEs` prints the failures, errors and skips with their reason at the end of the run.
- **A skipped test isn't a passed test.** Report it in the `Ignorés` column with its reason, and say in `Points d'attention` that it didn't run.
- **Keep the exit code.** Don't pipe pytest into `tail` or `grep`: the exit code becomes the filter's. Read the full output, or redirect it to a file and read that.
- **Report the last run only.** The figures in the `TEST` comment come from the summary line of the final run, on the commit you tested. After any change to a test, run again.

## Triaging a failure

Read the error before touching anything. The expected value is never moved toward the actual output: if a hand computation was wrong, recompute it from the document and say so in the comment.

| Symptom | Phase | Meaning | Action |
|---|---|---|---|
| `ModuleNotFoundError` / `ImportError` on the module under test | Red | Expected: the code doesn't exist yet | List it in the `TEST` comment |
| `fixture 'x' not found`, `NameError`, `SyntaxError`, an error raised in `conftest.py` or while building a fixture | Any | Test defect | Fix the test |
| `ColumnNotFoundError` / `SchemaError` raised from a fixture | Any | The fixture doesn't match the contract | Fix the fixture from the contract |
| `TypeError` (unexpected or missing argument) calling `transform()` or `run()` | Red | The call doesn't match the design's signature | Fix the test from the design |
| Same, or `ImportError` on a name the design defines | Verification | The code doesn't match the design | Defect, quoting the design |
| `AssertionError` from `assert_frame_equal` or a rule check | Verification | Code defect or contract ambiguity | Diagnose and classify ([test-comment.md](test-comment.md), "Severities") |
| A test passes, fails on reruns or depends on the test order | Any | Non-determinism: row order, clock, shared path | In the test (no `check_row_order=False`, a shared target, no fixed `run_ts`), fix it. In the code (`unique` with `keep="any"`, a merge on a non-unique key), it's a defect |
| A test passes before the code exists | Red | The test tests nothing | Rewrite it (`SKILL.md`, "Assertions that catch wrong code") |

"Fix the test" is the qa-analyst's job. The data-engineer never edits a qa-analyst test: when one looks wrong, it posts a `QUESTION` naming the test and the document it contradicts.

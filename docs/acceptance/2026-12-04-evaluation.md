# Acceptance results

December 4, 2026. These runs evaluate impact analysis independently of the check that source citations match their original locations.

## Historical evaluation across services

The first two evaluations on this page used an earlier fixture. Their results belong to that version. The [shop example](../../tests/fixtures/shop) now illustrates the skill in the README. The earlier fixture can be inspected at its [original revision](https://github.com/coehoan/spec-impact/tree/9aa1226fd2c45659a709ee76c27462c565a6984a/tests/fixtures).

The request changed how long an action should remain available after a state transition. One agent inspected the fixture unaided. A second agent used the skill on a clean copy. Both worked without the expected findings.

| Observation | Result with the skill |
|---|---|
| Writer and indirect reader | Located the status write and a separate component that rejected the status before checking the date. Identified the reader as the edit site and cited the writer to explain the link. |
| Same word in another feature | Excluded a label that used the same status word for an unrelated record. |
| External consumer | Cited the local event and its consumer registration. The consumer's behavior remained unknown. |
| Verifiable output | Verified 6 of 6 citations and saved an internal report plus architecture notes. |

The unaided agent also found the primary edit, the unrelated status, and the external boundary. Both runs found the same affected components. The skill run also produced verified citations and persistent records.

For a follow-up run, a daily export was registered in the disposable workspace. Its query selected records by status alone. All six earlier citations still matched. The skill reopened the prior records, discovered the registered job, and identified the new query as another edit site. Eight of eight citations matched. The earlier report remained byte-for-byte identical after saving the update.

## Two Excel editions

An independent agent compared two workbooks with two rules in reversed row order. It matched the rules by ID. R-10 only moved, while R-20 changed when an action was allowed. The Korean internal report cited R-20 at `Access policy!A3:B3` in the original and `Access policy!A2:B2` in the revision, then traced the revised rule to the component that enforced it. All four document citations and seven code citations passed verification.

## A blind comparison with a public change

**Request.** A group that displays option defaults in help should pass that behavior to nested commands unless the child supplies an explicit setting.

An independent agent inspected a source export of Pallets Click at `0ad4e7985a919041ec590a4d672afb44f05dd162`. It received the request, source, and skill. It saved its report before the reviewer opened the upstream diff. The helper verified all 23 submitted citations. [Pre-change source](https://github.com/pallets/click/tree/0ad4e7985a919041ec590a4d672afb44f05dd162)

| Category | Prediction | Upstream change |
|---|---|---|
| Runtime | Change how `Context.__init__` initializes `show_default` when the child supplies `None`. Keep explicit `True` and `False`. | The implementation makes that change in the predicted constructor. |
| Documentation | Update the parameter documentation on the context class. | The PR updates that docstring. |
| Tests | Add a nested-help regression near the formatting tests. | The regression covers that behavior in `tests/test_context.py`. The predicted test file differs. |
| Release notes | The report omitted a release-note update. | The PR also changes `CHANGES.rst`. |

The report distinguished the edit site from existing callers and renderers, and it identified useful regression cases. Citation accuracy alone would not have exposed the missed release note or the difference in test location. Results are from this single historical change. [Upstream diff](https://github.com/pallets/click/pull/1566/files)

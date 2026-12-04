# spec-impact implementation plan

> **For agentic workers:** Use superpowers:subagent-driven-development or superpowers:executing-plans. Track completed steps with checkboxes.

**Goal:** Install a reusable skill that traces the impact of a requested behavior change and produces an internal report with reproducible source citations.

**Architecture:** The agent investigates the workspace and owns the findings. A small Python command-line tool reads evidence, verifies citations against their sources, and saves local records. Each reported item distinguishes its impact assessment from its citation verification results.

**Tech stack:** Python 3.12, argparse, pathlib, hashlib, json, unittest, pypdf, openpyxl, python-docx, and python-pptx. Load format-specific packages only when the corresponding reader is used. Declare tested dependency ranges in the distributable skill.

**Spec:** [spec-impact design](../specs/2026-12-03-spec-impact-design.md)

## Global constraints

- Write repository Markdown and Git commit messages in English. Write runtime reports in the user's language.
- Inspect projects read-only. Keep project records under the user's home in `.spec-impact/projects/<project-id>/`.
- The agent classifies findings as change required, verification only, or further confirmation required. The script verifies source excerpts. Internal reports use declarative statements and leave effort and scheduling to the user.
- Package `SKILL.md`, helper scripts, their dependencies, and any bundled references together under `skills/spec-impact/`. A helper must resolve its resources from the installation, regardless of the current project directory.

## Review focus

1. A writer and reader in separate services can share a business rule without sharing a call path. An unrelated component can use the same term.
2. A correct quote can refer to the wrong repository, revision, or copy of a specification.
3. Moving rows or slides can change a locator while leaving a requirement unchanged. Image-only or encrypted content can leave gaps.
4. A new consumer can invalidate the architecture notes even if every previously cited line still matches.
5. Separate workspaces with the same name and overlapping report runs must retain distinct, complete records.

## Task 1 — Trace one change from a meeting note to a verified report

**Files:** `skills/spec-impact/SKILL.md`, `skills/spec-impact/scripts/spec_impact.py`, `skills/spec-impact/scripts/evidence.py`, `tests/test_evidence.py`, and a small multi-service example under `tests/fixtures/subscription/`.

- [ ] Write the sample request, expected findings, and a regression test for stale quotes. Keep expected findings outside the example workspace. Include a writer, an indirectly affected reader, an unrelated status with the same spelling, and a publisher whose consumer cannot be inspected.
- [ ] Run the baseline on the example before supplying the skill. Record what the agent found and missed. Run `python -m unittest discover -s tests -p test_evidence.py` and confirm the new checker tests fail for the unimplemented behavior.
- [ ] Implement `python scripts/spec_impact.py verify MANIFEST.json`. The manifest maps repository aliases to roots and supplies evidence IDs, relative file paths, one-based inclusive line ranges, and excerpts. Check line contents after normalizing line endings. Detect missing inputs, out-of-range lines, and mismatched excerpts. Reject paths that resolve outside the declared root. Print structured results by evidence ID and return a nonzero status when any item remains unverified.
- [ ] Write discovery and reporting instructions in `SKILL.md`. Start with the actual entry points and service boundaries. Document the linking data or contract and both ends of an indirect dependency. Track inaccessible consumers and distinguish a cited writer from the actual edit site.
- [ ] Rerun the checker tests. Exercise the skill on the example without handing the analyzing agent the answer key. Accept the result only if it identifies the reader, cites the writer, excludes the unrelated feature, and leaves the external consumer conditional. Commit the workflow and checker together.

## Task 2 — Extract and verify document evidence

**Files:** `skills/spec-impact/scripts/documents.py`, `skills/spec-impact/requirements.txt`, `skills/spec-impact/references/evidence-format.md`, and `tests/test_documents.py`.

- [ ] Build temporary PDF, XLSX, PPTX, and DOCX fixtures with known passages and locations. Cover a layout-only change, a real policy change, a wrong locator containing similar text, and a page or region without extractable text.
- [ ] Implement `extract FILE` as a subcommand of the same CLI. Emit a source fingerprint, text, format-specific locators, and extraction limitations. Use PDF pages, worksheet/cell ranges, slide/shape or table-cell locations, and Word headings with paragraph or table locations. Keep source ordering for reading and use semantic content when comparing editions.
- [ ] Extend `verify` to reopen the specified source, check its identity and the excerpt at the supplied locator, and expose failures per item. Keep the two editions distinct. For a meeting note, bind citations to the captured text from that run. Document the manifest schema and provide one copyable example.
- [ ] Run `python -m unittest discover -s tests -p test_documents.py`. Confirm that citations can be located in every supported format and that unavailable or unreadable material produces a stated limitation. Commit document support.

## Task 3 — Preserve records and recheck the next run

**Files:** `skills/spec-impact/scripts/records.py`, `skills/spec-impact/references/report.md`, and `tests/test_records.py`.

- [ ] Add `project WORKSPACE` to return the record directory and available prior reports. Derive a stable ID from the canonical primary workspace path and a readable basename. Keep extra repositories as named roots for that run.
- [ ] Add `save WORKSPACE --report FILE --architecture FILE`. Use a unique run identifier for each report. Publish complete files atomically; handle concurrent writers so successful reports are preserved and architecture updates cannot silently overwrite a newer baseline. Test with an isolated home directory.
- [ ] Define the report fields and a read-first workflow. Record roots, commits or working tree state, request source, coverage, findings, locators, verification results, and blind spots. At the start of the next investigation, rediscover executable components and check changed and untracked inputs, even if previous citations still match.
- [ ] Run `python -m unittest discover -s tests -p test_records.py`. Verify separate records for same-named workspaces, concurrent saves, stale line numbers, and preservation of earlier reports. Add a new consumer to a copy of the example between two investigations and check that the second report finds it. Commit history support.

## Task 4 — Evaluate and install the finished skill

**Files:** `README.md` and the distributable directory `skills/spec-impact/`.

- [ ] Run the skill on a clean export of Pallets Click at `0ad4e7985a919041ec590a4d672afb44f05dd162`. Give a fresh analyzing agent only that source and this request: “When a group opts to show option defaults in help, nested commands should inherit that behavior unless the child explicitly overrides the setting.” Freeze the report before a separate reviewer opens [Click PR #1566](https://github.com/pallets/click/pull/1566). Score runtime changes, tests, and release notes separately from citation accuracy.
- [ ] Run the entire suite with `python -m unittest discover -s tests -v`, validate the skill metadata with the installed skill-creator validator, and run `git diff --check`.
- [ ] Document requirements, installation, invocation with a meeting note or document pair, and how to inspect local records. Install the distributable directory into the user's skill directory. Compare installed file contents with the source and run the installed helper from an unrelated directory.
- [ ] Report observed test results, the installed location, and any format or coverage limitations. Commit the documentation and acceptance evidence in English.

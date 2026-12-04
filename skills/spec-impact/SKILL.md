---
name: spec-impact
description: Assess how a change request, meeting note, or revised specification affects a local software project. Use for cross-service impact analysis, scope reviews, and internal findings with source-verified file, line, and document citations.
---

# spec-impact

Investigate the requested change as an engineer reviewing the current project. Deliver an internal report in the user's language. Inspect the target projects read-only. Use the bundled helper to check citations and keep project records.

## Start the investigation

Locate `scripts/spec_impact.py` relative to this skill. Run it with Python 3.12+ and an absolute script path, keeping drafts and the evidence manifest in a separate temporary directory. See [evidence-format.md](references/evidence-format.md) for document locators and the JSON manifest.

1. Run `project WORKSPACE` first. Read its architecture file, if present, and prior reports relevant to the request. Keep the returned generation for the final save. List the primary workspace and related repositories supplied by the user. Record their revisions and local changes (or current file snapshots for non-Git sources).
2. Capture the exact supporting sentence from a meeting note in a UTF-8 scratch text file and include it in the final report so the input remains identifiable. For an old/new document pair, run `extract FILE` on each edition, keep both fingerprints, and match headings, row identifiers, business terms, and contents across editions. Determine the behavioral difference. Record unreadable pages, regions, worksheets or external inputs that could affect the conclusion.
3. Describe the behavior before and after the proposed change. Separate what the request says, what the implementation does, and what is still ambiguous.

## Trace effects through the architecture

Discover current deployable services, entry points, routes, jobs, data stores, event registrations, and UI clients from the active workspace. Recheck these registrations and current files on subsequent runs: a new or untracked consumer can change the scope while every old citation remains valid.

For each changed rule, identify which component writes the state and which components interpret it. Follow calls, storage mappings, event bindings, cache invalidation, scheduled work, API responses and independently implemented business rules as relevant. Trace a producer and a reader even when there is no shared function name. Search for actual connections and contradictory evidence. A matching word by itself warrants inspection; connect it to the data, contract or behavior before treating it as an impact.

For an indirect finding, cite both ends and explain the connecting field, table, payload, key, or rule. Distinguish a line that establishes a dependency from the location that needs editing. When source ends at a partner boundary, cite the local boundary and state how the conclusion depends on the external behavior. Identify existing behavior that already satisfies the change and needs regression coverage. Record uninspected areas that could change the result.

## Verify and preserve the report

Prepare one manifest with distinct source editions, repository roots and evidence IDs. Code citations use nonblank excerpts from UTF-8 files (a UTF-8 byte order mark is supported). Run `verify MANIFEST.json`. Exit 0 means all cited excerpts matched. Exit 1 means one or more citations remain unverified; read the per-item results. Exit 2 indicates an invocation or input-reading error. Reopen mismatches and correct the locator or quote. Where verification remains impossible, retain a labeled limitation and reassess any conclusion that relied on it. Citation checks establish that quoted content exists at the stated position. Determine actual impact and search coverage separately.

Follow [report.md](references/report.md) for the report and records workflow. Use findings such as **change required**, **verification only**, and **further confirmation required**, with a separate citation status. Use declarative internal prose; leave partner communications, effort estimates, size ratings, and scheduling to the user.

Write the report and updated architecture to scratch files. Use `save WORKSPACE --report REPORT --architecture ARCH --expected-generation GENERATION`. If the generation changed, reopen the records, reconcile newer information and retry with the current generation. Return the saved report location and the most consequential finding or remaining uncertainty.

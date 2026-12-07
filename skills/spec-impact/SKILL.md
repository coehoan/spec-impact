---
name: spec-impact
description: Assess how a change request, meeting note, or revised specification affects a local software project. Use for cross-service impact analysis, scope reviews, and internal findings with source-verified file, line, and document citations.
---

# spec-impact

Investigate the requested change as an engineer reviewing the current project. Deliver a standalone HTML report with a diagram of the affected flow and findings linked to source evidence. Save a companion Markdown report for future investigations and an HTML evidence view when findings have additional excerpts. Inspect the target projects read-only.

Use the language the user requests for the report. Otherwise, use the primary language of the user's current request, falling back to the surrounding conversation when the request contains only a command, filenames, or attachments. Default to English if the conversation gives no language signal. Set the analysis `language` accordingly and use it for the prose, diagram and work type labels, HTML controls, and Markdown report. Quote source evidence verbatim.

## Start the investigation

Locate `scripts/spec_impact.py` relative to this skill. Run it with Python 3.12+ and an absolute script path, keeping drafts and the evidence manifest in a separate temporary directory. See [evidence-format.md](references/evidence-format.md) for document locators and the JSON manifest.

1. Run `project WORKSPACE` first. Read its architecture file, if present, and relevant reports from `history`, which selects Markdown when both formats exist. Keep the returned generation for the final save. List the primary workspace and related repositories supplied by the user. Record their revisions and local changes (or current file snapshots for non-Git sources).
2. Capture the exact supporting sentence from a meeting note in a UTF-8 scratch text file and include it in the final report so the input remains identifiable. For an old/new document pair, run `extract FILE` on each edition, keep both fingerprints, and match headings, row identifiers, business terms, and contents across editions. Determine the behavioral difference. Record unreadable pages, regions, worksheets or external inputs that could affect the conclusion.
3. Describe the behavior before and after the proposed change. Separate what the request says, what the implementation does, and what is still ambiguous.

## Trace effects through the architecture

Discover current deployable services, entry points, routes, jobs, data stores, event registrations, and UI clients from the active workspace. Recheck these registrations and current files on subsequent runs: a new or untracked consumer can change the scope while every old citation remains valid.

For each changed rule, identify which component writes the state and which components interpret it. Follow calls, storage mappings, event bindings, cache invalidation, scheduled work, API responses and independently implemented business rules as relevant. Trace a producer and a reader even when there is no shared function name. Search for actual connections and contradictory evidence. A matching word by itself warrants inspection; connect it to the data, contract or behavior before treating it as an impact.

For an indirect finding, cite both ends and explain the connecting field, table, payload, key, or rule. Distinguish a line that establishes a dependency from the location that needs editing. When source ends at a partner boundary, cite the local boundary and state how the conclusion depends on the external behavior. Identify existing behavior that already satisfies the change and needs regression coverage. Record uninspected areas that could change the result.

## Verify and preserve the report

Prepare one manifest with distinct source editions, repository roots and evidence IDs. Code citations use nonblank excerpts from UTF-8 files (a UTF-8 byte order mark is supported). Run `verify MANIFEST.json`. Exit 0 means all cited excerpts matched. Exit 1 means one or more citations remain unverified; read the per-item results. Exit 2 indicates an invocation or input-reading error. Reopen changed sources and reassess the behavior, edit location, and dependent findings against current evidence before updating the draft. Citation checks establish that quoted content exists at the stated position. Determine actual impact and search coverage separately.

Follow [report.md](references/report.md) for the report and records workflow. Use findings such as **change required**, **verification only**, and **further confirmation required**, with a separate citation status. Give each change finding a short, evidence-based work type in the report language. Mark existing lines that require edits with `edit_lines`. For new code, describe the work and insertion location in prose. Use declarative internal prose. Leave partner communications, effort estimates, size ratings, and scheduling to the user.

Use the [analysis JSON format](references/report.md#analysis-json) to describe the findings and the actual components and connections you traced. Give diagram connections short descriptions of what moves across them, and select the core nodes when the full flow has secondary branches. Write that JSON and the updated architecture notes to scratch files. Pass the same evidence manifest to `save WORKSPACE --analysis ANALYSIS.json --manifest MANIFEST.json --architecture ARCH.md --expected-generation GENERATION`. The helper rechecks citations for all outputs at save time and returns exit 1 without publishing if any citation needs reassessment. Follow the [recheck and retry workflow](references/report.md#recheck-changed-evidence) before saving, and mark only findings whose edit location or behavior you still cannot confirm. If the generation changed, reopen the records, reconcile newer information and retry with the current generation. Link to the saved HTML using the returned `report` path and summarize the most consequential finding or remaining uncertainty.

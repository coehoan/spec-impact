# Project records and internal reports

## Read earlier records

1. Run the installed helper with "project WORKSPACE" for the canonical primary workspace. Read the returned architecture file and relevant reports in `history`. It lists one file per run, using Markdown when available and HTML for earlier HTML-only runs. In an older HTML report, read expandable evidence and coverage too. Treat earlier conclusions as leads and verify them against the current sources. Keep the returned generation for this investigation.
2. Record the canonical paths, Git commits when present, and working tree states of the primary workspace and any additional named roots. Identify branch changes, staged and unstaged edits, and untracked source and configuration. For Git repositories, inspect "git status --short --untracked-files=all" and relevant changes in both the index and working tree.
3. Rediscover executable components from current entry points, build and deployment configuration, routes, workers, schedules, and consumer registrations. Include newly added and untracked components in that discovery even when earlier citations still match. Recheck changed citations and the evidence connecting producers, consumers, and independent implementations of the rule.
4. In scratch space, write the analysis JSON described below, the [evidence manifest](evidence-format.md), and UTF-8 Markdown architecture notes. In the notes, record current components, entry points, relevant data or event contracts, and coverage gaps. Run the following with the generation obtained at the start. If the generation changed, read the newer records and reconcile them with the evidence before retrying.

```text
python /path/to/skill/scripts/spec_impact.py save WORKSPACE --analysis ANALYSIS.json --manifest MANIFEST.json --architecture ARCH.md --expected-generation GENERATION
```

Each run writes matching `.md` and `.html` reports with the same base name under `~/.spec-impact/projects/<project-id>/reports/` and updates `architecture.md`. A run with additional finding evidence also saves a `-evidence.html` view. Return a link to the browser report from the `report` path. The `markdown` path identifies the companion history file, and `evidence_html` identifies the additional view when present. Use **Show full flow** to expand a focused diagram. Select an arrow or its label to highlight the connected components and read the connection description. Select it again or click outside the arrows to clear it. Local HTML source links open files on the machine where the analysis ran. The `reports` list contains all saved files, and `history` continues to identify one report per run.

Run `project WORKSPACE` to locate a project's saved reports. Set `SPEC_IMPACT_HOME` to store records in a different directory outside the analyzed workspace. The helper runs locally. Model processing follows your Codex provider configuration.

## Recheck changed evidence

1. `verify` reports unmatched citations by ID. If a citation fails at save time, `save` exits with status 1 and returns the IDs and reasons in `results` on stderr. It leaves the saved reports and architecture record untouched.
2. Find and read the current sources for each mismatch. Check whether the rule was moved, replaced, or already implements the request. Reassess the edit location and behavior, including other findings that relied on that evidence. Update the affected report text, findings, diagram and architecture notes as applicable. Refresh the evidence quotes, locators and `edit_lines`, then retry the save.
3. If an edit location or behavior still cannot be confirmed after reinspection, state the uncertainty and its scope. Set `recheck_reason` on the affected finding. Keep supported assessments for findings that can still be confirmed. When retaining a citation that could not be verified, add `--allow-unverified EVIDENCE_ID` for that particular citation on the next save. Repeat the option for each unresolved citation retained. A new mismatch in a different citation still requires reassessment.

## Report fields

Write declarative findings in the report language for internal review. Leave effort estimates, work sizing, and scheduling to the developer.

| Section | Include |
|---|---|
| Request and scope | The original request wording from the meeting note or chat, or both specification editions with their identities. Describe the requested behavior and relevant exceptions or conditional interpretations. |
| Baseline and coverage | Named repository roots, baseline commits and working tree states, executable components followed, and areas that could not be inspected. Include applicable document coverage limitations. |
| Finding and assessment | A statement of the observed impact and its reason. Use **Change required**, **Verification only**, or **Further confirmation required**. Explain what remains conditional when evidence is incomplete. |
| Requirement and evidence | Cite the applicable source wording and locator. Cite repository-relative paths and one-based line ranges for code. For indirect dependencies, cite both ends and identify the field, table, event binding, call path, or condition that establishes the relationship. For an inaccessible external consumer, cite the visible boundary and state when its unknown behavior could affect the outcome. |
| Required work or verification | State which behavior should change, where changes would apply, and how to verify the outcome. Identify any linked code cited for context whose behavior already meets the requirement. |
| Citation checks | Record each locator and whether the helper verified its excerpt. For an unverified citation, record why. Keep the citation result separate from the impact assessment. |

The HTML shows verified code lines marked for editing in that finding. Select **Show code** to see those lines and the source link. Open the companion Markdown from **View full evidence** next to the findings heading. When a finding cites further evidence, **View finding evidence** jumps to its excerpts in the evidence view. There, source locations and verification statuses are visible, and **Show code** expands each code excerpt. Keep a run's report files together so both links can resolve. The helper checks every citation, and the Markdown report retains the full excerpts, including supporting code and document evidence. The HTML keeps the analysis, verification steps, and citation warnings. The request and scope section carries the original request.

The HTML identifies document citations by filename and a readable location, such as a sheet and cell range. When an excerpt repeats the original request, the impact report shows the request once and keeps the source reference. The Markdown retains document fingerprints and complete extraction locators.

## Analysis JSON

Write the prose and graph labels in the report language. The example below uses the code evidence ID `e1` and the requirement ID `d1` from the [manifest example](evidence-format.md). For a real analysis, supply the actual components, citations, repository revision and working tree state.

Set `language` to the selected report language tag, such as `ko` or `en`. The renderer provides built-in controls for Korean and English. For any other language, provide translated values in `labels` for the keys in the English `LABELS` table in `scripts/html_report.py`.

```json
{
  "language": "en",
  "title": "Lower the free shipping threshold",
  "summary": "The checkout fee changes for orders from KRW 30,000 through 49,999.",
  "request": "Standard shipping is free for orders of KRW 30,000 or more.",
  "baseline": "shop, local source snapshot. The fee calculation was inspected in src/shipping.py.",
  "coverage": "Traced the subtotal into the standard shipping calculation.",
  "limitations": ["The carrier's billing rules were unavailable."],
  "findings": [
    {
      "id": "checkout",
      "kind": "change",
      "title": "Checkout",
      "work_types": ["Business logic change"],
      "summary": "Lower the threshold applied to the subtotal.",
      "reason": "The current calculation charges KRW 3,000 below KRW 50,000.",
      "check": "Check totals of KRW 29,999 and 30,000. The expected fees are KRW 3,000 and zero.",
      "evidence": ["d1", "e1"],
      "edit_lines": {"e1": [2]}
    }
  ],
  "diagram": {
    "title": "Shipping fee calculation",
    "lanes": [{"id": "order", "label": "Order"}],
    "nodes": [
      {"id": "subtotal", "lane": "order", "column": 0, "label": "Subtotal"},
      {"id": "fee", "lane": "order", "column": 1, "label": "Shipping fee", "finding": "checkout"}
    ],
    "edges": [{"from": "subtotal", "to": "fee", "label": "subtotal", "description": "The shipping rule evaluates the cart subtotal."}]
  }
}
```

- Use `change` for an edit, `verify` for behavior that needs a regression check, and `confirm` for an unresolved dependency. Each finding names the behavior, explains the assessment, gives a concrete check, and references evidence IDs from the manifest. For indirect effects, include evidence for both ends. If even the local boundary is unavailable, explain the gap in the finding and in `limitations`.
- Give each new `change` finding a `work_types` array with short action labels in the report language, such as “Add API endpoint”, “Change business logic”, or “Add table”. Derive the labels from the requested behavior and the inspected implementation. Use multiple labels when one finding calls for related changes with shared evidence, and use separate findings when the edit locations and checks differ. Older drafts can omit `work_types`.
- For a `change` finding, use `edit_lines` to map a code evidence ID in that finding to the exact one-based source lines to change. Each number must be inside the manifest's cited range. Keep supporting lines in the manifest excerpt for verification and Markdown history. Include the insertion point in the finding prose for new code. List an existing line only when this finding requires editing it. The HTML displays the selected lines after source verification and keeps them tied to their finding.
- Use the optional `recheck_reason` field to explain which edit location or behavior remains uncertain after reinspection. Both formats label that finding **Reassessment required**. A retained unverified citation selected in `edit_lines` also triggers this label and its last recorded code location. An unverified supporting citation alone only receives a citation warning.
- Use short, unique identifiers for findings, lanes, and nodes. Start each ID with an ASCII letter and continue with letters, digits, underscores or hyphens. Give each `change` or `verify` finding at least one node whose `finding` matches its ID. A node can stand alone if no connection is known. Multiple nodes may lead to the same finding. A context node, such as a shared table, can omit the finding link.
- Group nodes by the actual workflow or service boundary. Assign zero-based columns in reading order. An edge represents a traced relationship between node IDs. Use a short `label` for the relevant stored field, event, or contract and an optional one-sentence `description` of what flows or changes across the connection. Without a description, the label supplies the connection details. Put detailed reasoning in the linked finding and stop at the visible external boundary.
- For a graph with secondary branches, set `diagram.core_nodes` to a subset of unique node IDs that contains every change or verification node and the context nodes needed to trace their paths. Without an explicit subset, the helper starts with change and verification nodes and keeps their upstream context. The full view retains every node and traced connection. The report displays one view when the core and full flows have the same nodes.
- Include `findings` and the three diagram arrays even if they are empty. When evidence is unavailable, explain the limitation and show only established relationships. If the inspected change has no observable runtime impact, describe the coverage and cite the evidence supporting that conclusion. The helper also displays manifest citations that are independent of an individual finding, such as an original meeting note.
- If no excerpt could be obtained, use `{"evidence": []}` and state what was unavailable in `limitations`. The standalone verifier flags an empty manifest. The HTML save accepts it for an explicitly limited assessment. A finding without any evidence IDs must have kind `confirm`.

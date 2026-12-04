# Project records and internal reports

## Read earlier records

1. Run the installed helper with "project WORKSPACE" for the canonical primary workspace. Read the returned architecture file and relevant reports. Keep the returned generation for this investigation. Treat earlier conclusions as leads and verify them against the current sources.
2. Record the canonical paths, Git commits when present, and working tree states of the primary workspace and any additional named roots. Identify branch changes, staged and unstaged edits, and untracked source and configuration. For Git repositories, inspect "git status --short --untracked-files=all" and relevant changes in both the index and working tree.
3. Rediscover executable components from current entry points, build and deployment configuration, routes, workers, schedules, and consumer registrations. Include newly added and untracked components in that discovery even when earlier citations still match. Recheck changed citations and the evidence connecting producers, consumers, and independent implementations of the rule.
4. Draft the report and architecture notes as nonempty UTF-8 files in scratch space. The architecture notes record the current components, entry points, relevant data or event contracts, and coverage gaps. Run "save WORKSPACE --report FILE --architecture FILE --expected-generation GENERATION" using the generation obtained at the start. If the generation changed, read the newer records and reconcile them with the evidence before making a new save attempt.

Records live in the user's home under ".spec-impact/projects/<project-id>/". Each save adds a report under "reports/" and publishes the current "architecture.md". The record commands recover a save interrupted after it staged both documents.

## Report fields

Use the user's language and write declarative findings for internal review. Leave effort estimates, work sizing, and scheduling to the developer.

| Section | Include |
|---|---|
| Request and scope | The original request wording from the meeting note or chat, or both specification editions with their identities. Describe the requested behavior and relevant exceptions or conditional interpretations. |
| Baseline and coverage | Named repository roots, baseline commits and working tree states, executable components followed, and areas that could not be inspected. Include applicable document coverage limitations. |
| Finding and assessment | A statement of the observed impact and its reason. Use **Change required**, **Verification only**, or **Further confirmation required**. Explain what remains conditional when evidence is incomplete. |
| Requirement and evidence | Cite the applicable source wording and locator. Cite repository-relative paths and one-based line ranges for code. For indirect dependencies, cite both ends and identify the field, table, event binding, call path, or condition that establishes the relationship. For an inaccessible external consumer, cite the visible boundary and state when its unknown behavior could affect the outcome. |
| Required work or verification | State which behavior should change, where changes would apply, and how to verify the outcome. Identify any linked code cited for context whose behavior already meets the requirement. |
| Citation checks | Record each locator and whether the helper verified its excerpt. For an unverified citation, record why. Keep the citation result separate from the impact assessment. |

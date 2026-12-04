# spec-impact design

December 3, 2026. Draft for review before implementation.

## Purpose

A developer runs the skill in a local project after receiving a change request or a revised specification. The skill traces how the proposed change affects the system and produces an internal report. For each finding, it presents the evidence, the work required, the behavior to verify, and any questions that remain open. The developer uses the report to estimate effort and plan the schedule.

## Design choice

| Approach | Trade-offs | Decision |
|---|---|---|
| The agent both assesses impact and checks citations with its existing tools | Works across projects with little setup. The steps used to check evidence may vary between runs. | Alternative considered |
| The agent assesses impact and bundled local scripts check citations | The agent can adapt its investigation to each project. Scripts check citations consistently and require code to locate evidence in each supported format. | Selected |

The agent interprets the requested behavior, identifies relationships between components, evaluates the impact, and decides where to look next. The scripts check whether the quoted passage matches the source at the specified location. A finding also needs evidence that the relevant execution path is in use. Coverage of the overall investigation requires a separate assessment.

## Inputs and scope

- A meeting note or chat message is enough to start. Record what the request explicitly asks for and what the current code does. Mark interpretations that depend on an unspecified exception as conditional.
- When both original and revised specifications or product requirements are available, identify changes in behavior. Support PDF, Excel, PowerPoint, and Word. Compare the contents of rows and slides even when their order changes.
- Retain a locator for each document citation. Use a page number for a PDF, a worksheet and cell range for Excel, a slide and its table or text for PowerPoint, and a heading plus a paragraph or table for Word. For chat input, cite the wording captured at the start of the run. Identify any areas that could not be read, including older file formats, scanned pages, encrypted documents, and embedded images. Continue with a converted copy or another source when available.
- Start with the open workspace and any related repositories the user supplies. Identify which services, workers, or other processes run from each repository. When an external service's source is unavailable, trace the integration as far as the visible call, message, or contract. Flag an external unknown for follow-up when its behavior could change the conclusion.

## Assessing impact

1. If the project has previous records, read its architecture notes and any reports relevant to the request. Check the current entry points, build and deployment configuration, routes, and worker or batch registrations. Use framework conventions to decide where to look first.
2. Describe the change in terms of observable behavior. If a store lowers its free standard shipping threshold from KRW 50,000 to KRW 30,000, a shopper with KRW 40,000 in the cart should see free shipping in the cart and pay no shipping fee at checkout. Identify any interpretation for which evidence is incomplete.
3. Follow relevant calls, data writes and reads, message publishers and consumers, batch jobs, caches, API responses, and screens. Look for components that independently implement the same business rule. Cite the shared field or table, event binding, call path, or condition that establishes each link.
4. For each candidate, determine whether it needs a change, already meets the requirement and needs verification, or requires more information. Identify the lines that establish a connection and the lines that may actually need editing.
5. Write findings as statements for the developer's internal review. For an external dependency, explain what was observed, when it could affect the outcome, and what remains unknown. The user decides how to follow up with partners and how to estimate effort, schedules, or work size.

## Evidence checks and reporting

The report starts with the repositories examined, their baseline commits or working tree states, and any areas the agent could not inspect. Each finding cites the requirement, describes the expected impact and reasoning, links to the evidence, and identifies the change or verification needed. Cite both ends of an indirect dependency.

For a code citation, the bundled script takes a repository identifier, repository-relative path, one-based line range, and source excerpt. It reads that range from the working tree and compares it with the excerpt. For a document citation, it checks the quoted text at the format-specific locator in the identified source. If the location or quote cannot be confirmed, the agent looks again. If the evidence still cannot be verified, the report records the reason and marks the citation as unverified. A finding can have a verified citation and still describe a conditional impact.

### Example from a fictional online store

| Item | Finding |
|---|---|
| Requested behavior | Lower the free standard shipping threshold from KRW 50,000 to KRW 30,000. |
| Change required | Checkout calculates the fee from the merchandise subtotal. The cart separately calculates how much more the shopper needs to spend. Updating checkout alone would give a KRW 40,000 order free shipping while the cart still asks the shopper to spend KRW 10,000 more. [Checkout](../../../tests/fixtures/shop/checkout.py#L1-L3) · [Cart banner](../../../tests/fixtures/shop/cart.py#L1-L5) |
| Verification only | The receipt displays the fee saved at checkout. Check that a new qualifying order shows a zero shipping fee and an old order retains the fee originally charged. [Fee saved](../../../tests/fixtures/shop/checkout.py#L5-L8) · [Fee displayed](../../../tests/fixtures/shop/receipt.py#L1-L5) |
| Further confirmation required | The store sends a cart subtotal to an external marketplace. The local code does not show how the marketplace calculates the fee it displays. [Preview payload](../../../tests/fixtures/shop/marketplace.py#L1-L2) · [Consumer registration](../../../tests/fixtures/shop/services.toml#L6-L9) |
| Boundary to test | For carts of KRW 29,999 and KRW 30,000, compare the cart message, checkout fee, and receipt against the new threshold. |

The [shop fixture](../../../tests/fixtures/shop) contains the code for this example. In an actual report, cite the full repository-relative path and line range for each observation.

## Installation and local records

The user's skill installation directory contains `SKILL.md` and `scripts/`. Keep project records under `.spec-impact/projects/<project-id>/` in the user's home directory. Store the current architecture in `architecture.md` and preserve a separate report for each run in `reports/`.

Distinguish workspaces even when their projects have the same name. On the next run, read the previous records and check whether a branch switch, uncommitted changes, or newly added services or consumers affect the investigation. Recheck changed citations and architecture details against the current working tree. Preserve earlier reports when updating the architecture notes.

## Acceptance scenarios

- Start from a one-line meeting note and trace a write and a read in services that never call each other directly. Cite both ends. Include an unrelated feature that uses the same term and check whether the report flags it unnecessarily.
- Compare a layout-only document edit with a real policy change. For each of the four supported formats, check that a reader can locate the quoted passage in the source.
- When an external consumer's implementation is unavailable, cite the internal publishing site and identify where visibility ends. Describe the external impact as conditional.
- Detect a stale citation when the line number is still valid but its contents have changed. On a second run, update the evidence from the current code and preserve the previous report.
- Analyze a public example at the commit preceding an actual change, then compare the report with the change. Review correct findings, omissions, and false positives separately from citation accuracy.

Use `spec-impact` as the working name. The implementation plan will cover extraction libraries, the number and command-line interfaces of helper scripts, the cache format, and handling report filename collisions.

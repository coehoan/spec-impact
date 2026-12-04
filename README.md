# spec-impact

A Codex skill for tracing a change request through the services that implement it. Give it a meeting note or two editions of a specification. It follows the affected behavior through the current workspace and writes an internal report with source locations you can check.

For example, a subscription service can publish a cancellation event while a scanner service reads the subscription status directly from a shared table. The report identifies the write as evidence, the access check as a potential edit, and an inaccessible partner consumer as an open dependency. A bundled Python helper checks that the cited lines or document passages actually contain the quoted text.

## Install

You need a skill-capable agent and Python 3.12 or later. To install for the current Windows user from a fresh clone, run these PowerShell commands from the repository root:

```powershell
$skillsDir = Join-Path ([Environment]::GetFolderPath('UserProfile')) '.agents/skills'
New-Item -ItemType Directory -Force -Path $skillsDir | Out-Null
$skillDir = Join-Path $skillsDir 'spec-impact'
if (Test-Path -LiteralPath $skillDir) { throw "Skill already installed at $skillDir" }
Copy-Item -LiteralPath 'skills/spec-impact' -Destination $skillDir -Recurse
python -m pip install -r (Join-Path $skillDir 'requirements.txt')
python (Join-Path $skillDir 'scripts/spec_impact.py') --help
```

Use the same Python interpreter for installation and execution. The dependencies provide readers for PDF, XLSX, PPTX and DOCX. Code and UTF-8 text checks use the standard library. When updating, replace the installed skill package with the new version. Reports are stored separately.

## Use in a project

Open the relevant workspace, start a chat that can discover the installed skill, and describe the requested behavior. If the change crosses repositories, include any related local roots you want inspected.

```text
$spec-impact Customers who cancel should still be able to scan through
the last day of their paid term. Trace who writes and who consumes the
subscription state, and show which changes need follow-up.
```

Or supply both editions of a document:

```text
$spec-impact Compare specs/subscription-policy-v1.xlsx with
specs/subscription-policy-v2.xlsx and assess the impact on this workspace.
```

The agent writes in your language and separates findings that need a change, behavior that needs regression verification, and dependencies that require confirmation. Each finding includes its requirement, reasoning, location, and citation-check result. The report also records the scope it could inspect. You decide the estimate, schedule, and communication with other teams.

## Reopen earlier records

The agent consults previous architecture notes and relevant reports before analyzing the current sources. To locate a workspace's records yourself:

```powershell
python (Join-Path $skillDir 'scripts/spec_impact.py') project (Get-Location).Path
```

Personal records live in `~/.spec-impact/projects/<project-id>/`. Each save preserves the report and updates `architecture.md`. Set `SPEC_IMPACT_HOME` to use a different records directory outside the analyzed project. The helper runs locally. Model processing follows your agent's provider configuration.

## Evidence and coverage

The helper checks code lines at their cited repository-relative paths. Office and PDF citations identify both a source edition and a location inside it. Scans, embedded images, legacy binary files and encrypted documents can require a readable copy. Reports identify any resulting gaps. See the [evidence format](skills/spec-impact/references/evidence-format.md) and [report fields](skills/spec-impact/references/report.md).

The [acceptance results](docs/acceptance/2026-12-04-evaluation.md) show a cross-service investigation and a blind comparison against a public pull request, including the findings the agent missed.

To run the regression suite after installing the document dependencies:

```sh
python -m unittest discover -s tests -v
```

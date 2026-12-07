# spec-impact

**English** · [한국어](README.ko.md)

Find out what needs to change when a requirement changes. Give this Codex skill a meeting note or two versions of a specification. It traces direct calls and indirect effects through shared databases and events in your local workspace.

The HTML report shows what needs editing, verification, or further confirmation, with an impact diagram and verified file and line references. Findings with additional excerpts link directly to them in a separate evidence view. The skill saves a Markdown copy for future analyses. Reports follow the conversation language by default, and you can request a specific language.

Start with the core flow and expand the full diagram when more context is needed. Select an arrow to see what flows between the connected components.

## Try it

Open the project you want to analyze and describe the change.

```text
$spec-impact Our shop is lowering the free shipping threshold from ₩50,000 to ₩30,000. What needs to change?
```

To compare versions, attach both files or give their paths. The skill supports text, Markdown, PDF, Excel, PowerPoint, and Word. [Supported formats and citation locations](skills/spec-impact/references/evidence-format.md)

### Example report

Checkout and the cart banner apply the shipping threshold separately. The report identifies both edits, calls for a receipt check, and flags the marketplace rule for confirmation. [Example shop](tests/fixtures/shop)

![Free shipping report with the checkout connection selected and the threshold line highlighted](docs/images/free-shipping-report-en.png)

Reports are saved under `~/.spec-impact/projects/<project-id>/reports/`. The HTML opens offline. [Report guide and saved records](skills/spec-impact/references/report.md)

## Install for Codex

For a first-time Windows installation, use **Python 3.12 or later**. Clone the repository and run these commands in PowerShell from its root.

```powershell
$skillsDir = Join-Path $env:USERPROFILE '.agents/skills'
$skillDir = Join-Path $skillsDir 'spec-impact'
if (Test-Path -LiteralPath $skillDir) { throw "Already installed at $skillDir" }

python -m pip install -r ./skills/spec-impact/requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Could not install document readers." }
New-Item -ItemType Directory -Force -Path $skillsDir | Out-Null
Copy-Item -LiteralPath './skills/spec-impact' -Destination $skillDir -Recurse
python (Join-Path $skillDir 'scripts/spec_impact.py') --help
```

Start a new Codex chat in the project you want to analyze and use `$spec-impact`. Include the paths of related local repositories if the change spans them.

## Validation

Run `python -m unittest discover -s tests -v` from the repository root. [Evaluation results and limitations](docs/acceptance/2026-12-04-evaluation.md)

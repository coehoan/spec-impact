# spec-impact

**English** · [한국어](README.ko.md)

Find out what needs to change when a requirement changes. Give this Codex skill a meeting note or two versions of a specification. It traces the behavior through your local workspace, including services that share a database or exchange events without calling each other directly. Each analysis produces a standalone HTML report in your language. Select an affected component in the diagram to open its finding, source excerpts and line numbers.

## Try it

Open the project you want to analyze. If you've already attached the documents or discussed the change, a short request is enough:

```text
$spec-impact What does this change affect?
```

You can also start from a single sentence:

```text
$spec-impact Our shop is lowering the free shipping threshold from ₩50,000 to ₩30,000. What needs to change?
```

### What the report looks like

**A shopper with ₩40,000 in their cart** pays ₩3,000 for shipping today. Under the new rule, shipping is free. Change only the checkout calculation and the shopper pays nothing for shipping while the cart still says “Add 10,000 KRW for free shipping.” [Example shop](tests/fixtures/shop)

![Generated free shipping report showing the shipping fee diagram and expanded checkout evidence with line numbers](docs/images/free-shipping-report-en.png)

| Where to look | Assessment | What to check on the ₩40,000 order |
|---|---|---|
| Checkout | Change required | Lower the threshold applied to the cart subtotal so the shipping charge drops from ₩3,000 to zero. [Fee calculation, lines 2–3](tests/fixtures/shop/checkout.py#L2-L3) |
| Cart banner | Change required | The banner calculates how much more the shopper needs to spend. Update its separate threshold so it displays “Free shipping.” [Banner, lines 2–5](tests/fixtures/shop/cart.py#L2-L5) |
| Receipt | Verification only | The receipt displays the shipping fee saved at checkout. Verify that a new order shows zero. [Order write, lines 5–8](tests/fixtures/shop/checkout.py#L5-L8) · [Receipt, lines 2–5](tests/fixtures/shop/receipt.py#L2-L5) |
| Shipping estimate on an external marketplace | Further confirmation required | The shop sends only the cart subtotal. Confirm how the marketplace calculates the estimate shown to its shoppers. [Outgoing data, lines 1–2](tests/fixtures/shop/marketplace.py#L1-L2) · [Recipient, lines 6–9](tests/fixtures/shop/services.toml#L6-L9) |

Open the saved HTML in a browser, including offline. Filter the list by assessment or expand a finding to read its rationale, source excerpts and suggested check. The bundled Python helper verifies quoted text at the cited location when saving and records any mismatch alongside the excerpt.

## Install for Codex

You need **Python 3.12 or later**. For a first-time Windows installation, run the following in PowerShell from the root of a local copy of this repository:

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

The last command should list `project`, `extract`, `verify`, and `save`. Start a new Codex chat in the workspace to use `$spec-impact`. Include any other local repositories that the change might touch. Use the same Python interpreter to install dependencies and run the helper.

## Compare documents

Attach the original and revised files, or give their paths. Identify which is newer if their names are ambiguous.

```text
$spec-impact Compare policy-v1.xlsx with policy-v2.xlsx and trace the changes into this project.
```

The skill accepts meeting notes, UTF-8 text or Markdown, PDF, Excel (`.xlsx`), PowerPoint (`.pptx`), and Word (`.docx`). Document citations retain the edition and a locator such as a PDF page, worksheet cell range, slide, or Word heading and paragraph. Scanned pages, embedded images, encrypted documents, and older Office formats may need a readable copy. The report identifies the resulting gaps. [Evidence formats](skills/spec-impact/references/evidence-format.md)

## Find earlier reports

The skill inspects the target workspace read-only and saves records under `~/.spec-impact/projects/<project-id>/`. Each run saves matching `.md` and `.html` files under `reports/` and updates `architecture.md`. Open the HTML to review the results. On a later run, the agent reads relevant Markdown reports and checks the current workspace for changes, including new consumers. Older single-format reports remain available.

To print the record locations, run this from the **project you analyzed**:

```powershell
$helper = Join-Path $env:USERPROFILE '.agents/skills/spec-impact/scripts/spec_impact.py'
python $helper project (Get-Location).Path
```

Set `SPEC_IMPACT_HOME` to use another records directory outside the analyzed workspace. The helper runs locally. Model processing follows your Codex provider configuration. The report supplies the evidence for scoping work. Effort estimates and schedules are left to the developer. [Report fields](skills/spec-impact/references/report.md)

## Validation

In a blind evaluation against a public Click pull request, the agent located the constructor that the maintainers changed. All 23 citations matched. It predicted a different test file and missed the release-note update. A separate Excel evaluation distinguished a rule that only moved rows from one whose policy changed. [Evaluation results](docs/acceptance/2026-12-04-evaluation.md)

To run the regression tests from this repository's root:

```sh
python -m unittest discover -s tests -v
```

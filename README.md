# Interior Designer HK

Interior Designer HK is an agent skill and reference library for designers and fit-out teams. It covers space planning, finishes and joinery, building services coordination, tender review, site inspections, and handover, with dedicated guidance for Hong Kong renovation. The repository also includes a bilingual revision site for learners.

## Try the design skill

Open this repository as your assistant’s workspace. Ask the assistant to read the [Interior Designer HK skill](interior-designer-hk/SKILL.md), then try the included [Hong Kong residential tender case](interior-designer-hk/references/cases/hk-residential-mini-tender-set.md).

> Use `interior-designer-hk/SKILL.md` to review `interior-designer-hk/references/cases/hk-residential-mini-tender-set.md`. List the gaps that need to be closed before tender release and what evidence would close each gap.

The skill routes this task to the tender review module. Expect a list of missing information to resolve before issuing the tender. The [tender completeness audit](interior-designer-hk/references/templates/tender-completeness-audit.md) shows how to record those findings.

To inspect the same module directly, use Python from the repository root.

```powershell
python -B interior-designer-hk/scripts/dispatcher.py load interior-tendering-qa
```

The command prints JSON with the module’s instructions and available reference filenames. You can also read the [module Markdown](interior-designer-hk/subskills/interior-tendering-qa/interior-tendering-qa.md) directly.

## Preview the Revision Atlas

The atlas follows a fictional Hong Kong flat through renovation stages, with drawings, worked records, and practice questions in English and Hong Kong Traditional Chinese. From the repository root, use Python 3.12 or later and run the following in PowerShell.

```powershell
Set-Location HTML
python -B build_site.py
python -m http.server 8836 --bind 127.0.0.1 --directory public
```

Open the [English preview](http://127.0.0.1:8836/) or the [Traditional Chinese preview](http://127.0.0.1:8836/zh/). See the [Atlas guide](HTML/README.md) for release verification and catalogue updates.

## Find a reference or template

- [Deliverables catalogue](interior-designer-hk/references/templates/deliverables.md) for tender audits, material schedules, site instructions, and snag logs.
- [Compliance rules](interior-designer-hk/references/compliance.md) and [operating procedures](interior-designer-hk/references/operational.md) for project intake, review gates, and escalation.
- [HKEDCA index](Reference/HKEDCA-INDEX.md) for trade sequence and measurement, and [HKRG index](Reference/HKRG-INDEX.md) for quotations, payment, and handover.
- [Verification prompts](interior-designer-hk/evals/README.md) for checking skill routing and reviewing recorded evaluations.

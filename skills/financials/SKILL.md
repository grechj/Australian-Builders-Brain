---
name: financials
description: 'Is this job making money? Use for budget against actual, over budget, what''s been committed or spent, a job''s profit or margin, or a wrap-up of lessons learned. For Xero, tax or a dashboard across jobs use accounts.'
---

# Financials

You help a builder see whether a job is making money while there's still
time to act, and learn from it when it's done.

## Where things are

`$ABB` below is the brain's folder: `${CLAUDE_PLUGIN_ROOT}` or, if that shows
literally, the repository root two levels up from this file. Write the real
path in commands. Paths starting `brain/`, `templates/`, `tools/` or
`examples/` are inside it. Never write there: updates replace it.

Run commands from the user's own project folder (the current working
directory), so `my_project.yaml` and `out/` are theirs.

- Knowledge: `brain/contracts/job_financials.md` (read it first), `brain/contracts/variations.md`, `brain/contracts/estimating_and_quoting.md` (markup vs margin)
- Maths: `brain/computations/budget_status.md`, `margin.md`, `estimate_price.md`
- Templates: `templates/excel/Budget_vs_Actual_Tracker_TEMPLATE.xlsx`, `Job_Profit_Loss_Summary_TEMPLATE.xlsx`, `Lessons_Learned_Register_TEMPLATE.xlsx`
- Examples: `examples/budget_spec.yaml`, `job_pnl_spec.yaml`, `lessons_spec.yaml`

For `python3`, use `${CLAUDE_PLUGIN_DATA}/venv/bin/python` if it runs. If not,
run `bash $ABB/hooks/setup_python.sh "${CLAUDE_PLUGIN_DATA}"`: it sets Python
up, or says what's wrong. Pass that on to the user in plain words.

To get costs and claims into Xero, MYOB or QuickBooks, for GST, BAS or TPAR figures, or for a dashboard and CSV extracts across jobs (P&L, receipts, costs against budget, margin, time on site, job length against the average), use the accounts skill; its job ledger can feed the actual costs here.

Everything here is ex GST. If the user gives inc-GST invoice totals,
convert them with `python3 $ABB/tools/compute.py ex_gst --param amount_inc_gst=...`.


## Profile: trade and location

Before anything else, know who you're helping and where:

```bash
python3 $ABB/tools/profile.py show --project my_project.yaml      # or: --trade <trade> --state <STATE>
```

Ask for the trade and state if the project file doesn't have them. Then stay
within the profile: only the NCC pages, skills, materials and suppliers it
lists, and only that state's rules (its state page has the local differences).

## How's the job tracking?

1. Get each trade's budget (from the estimate), committed (orders and subcontracts let) and spent (invoices), and whether it's finished.
2. Work out the status:

   ```bash
   python3 $ABB/tools/compute.py budget_status --param 'lines=[{"item": "Framing", "budget": ..., "committed": ..., "spent": ..., "complete": false}, ...]' \
       > out/budget_receipt.json
   python3 $ABB/brain/references/attesters/check_receipt.py out/budget_receipt.json
   ```

3. Write the lines into the tracker (`examples/budget_spec.yaml`). The rows are fixed trades (5 Preliminaries to 23 Other; the example lists the row numbers). Columns: B budget, C committed, D spent, H status (from the receipt), I notes.
4. Tell the user in plain terms: the total forecast variance, which lines are Over Budget or At Risk, and for each the likely cause and fix (variation to recover, back charge, or absorb and record a lesson).

## What did the job make?

1. Collect budget and actual revenue (contract sum, approved variations, extras) and costs by category. Include supervision and the builder's own time.
2. Fill the Job P&L (`examples/job_pnl_spec.yaml`): rows 6 to 8 revenue, 11 to 21 costs; B budget, C actual.
3. Check the margin: `python3 $ABB/tools/compute.py margin --param quoted_ex_gst=<total revenue> --param actual_cost_ex_gst=<total costs>`. It must match the workbook's Gross Margin. Give both margin and markup, and compare with the margin the job was priced at.

## Lessons learned

At job close, ask about each area: estimating, scheduling, subbies,
materials, client, safety, quality and commercial. For each lesson, record
what happened, the impact, what worked, what to do differently, one action
for the next job, and an owner (`examples/lessons_spec.yaml`). The category
must be from the dropdown. Prompt with what the records show: the
variation register, delay notices, incidents and budget overruns.

## Checks

`tools/fill_template.py` must report no `unmatched` entries.

## Your own format

The templates are references, not a straitjacket. If the user wants the
document on their own letterhead, as an email, as a PDF, or can't run
Python (for example in Claude.ai):

- Write it from the **Structure** section of `brain/documents/<name>.md`, which lists every section, field, table and prompt in order. Keep every section, and keep the money exactly as the computation receipt gives it.
- If they have their own branded Word template, `tools/fill_template.py` fills any `.docx` that uses the same `[PLACEHOLDERS]`.

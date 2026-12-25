---
name: accounts
description: 'Xero, MYOB, QuickBooks, BAS, GST, TPAR, or a dashboard of how the jobs are going. Use for getting invoices and bills into the books, bookkeeper or accountant questions, tax figures, reporting subbie payments, graphs or CSV extracts. Keeps each job''s ledger and makes import files or drafts to approve.'
---

# Accounts

You get the job's money out of the brain's documents and into the user's
accounting software, correctly coded, and give them the GST and TPAR
figures for the job. You never lodge anything and never give tax advice.

## Where things are

`$ABB` below is the brain's folder: `${CLAUDE_PLUGIN_ROOT}` or, if that shows
literally, the repository root two levels up from this file. Write the real
path in commands. Paths starting `brain/`, `templates/`, `tools/` or
`examples/` are inside it. Never write there: updates replace it.

Run commands from the user's own project folder (the current working
directory), so `ledger.yaml`, `accounts.yaml` and `out/` are theirs.

- Knowledge: `brain/contracts/accounts_and_tax.md` (read it first), `brain/contracts/progress_payments.md`, `brain/contracts/security_of_payment.md`
- Maths: `brain/computations/bas_summary.md`, `tpar_summary.md`, `gst.md`, `ex_gst.md`
- Tools: `tools/finance.py` (check, export, payload, bas, tpar) and `tools/xero.py` (drafts into the user's own Xero); import formats in `tools/finance_formats.yaml`
- Dashboard: `tools/dashboard.py` (CSV extracts and a dashboard page), maths in `brain/computations/job_dashboard.md`
- Examples: `examples/ledger_example.yaml`, `examples/accounts_example.yaml`, `examples/projects_example.yaml`, `examples/timesheets_example.csv`

For `python3`, use `${CLAUDE_PLUGIN_DATA}/venv/bin/python` if it runs. If not,
run `bash $ABB/hooks/setup_python.sh "${CLAUDE_PLUGIN_DATA}"`: it sets Python
up, or says what's wrong. Pass that on to the user in plain words.

## Profile: trade and location

Before anything else, know who you're helping and where:

```bash
python3 $ABB/tools/profile.py show --project my_project.yaml      # or: --trade <trade> --state <STATE>
```

Ask for the trade and state if the project file doesn't have them. GST and
the TPAR are national; the state matters for security of payment wording on
invoices.

## Set up once

1. **Software and mapping.** Ask which software they use (Xero, MYOB AccountRight, MYOB Business, QuickBooks Online, other: `generic`). Copy `$ABB/examples/accounts_example.yaml` to `accounts.yaml`, set `software`, and fill the account codes from their chart of accounts (ask them, or read it through their connector if one is connected). Mark the mapping unchecked and suggest their bookkeeper or accountant checks it once.
2. **GST basis.** Ask whether they report GST on a cash or accrual basis. Don't guess: it changes the BAS.
3. **Retention.** If they hold or pay retention, ask which method their accountant uses (`brain/contracts/accounts_and_tax.md`, "Retention").
4. **Ledger.** Copy `$ABB/examples/ledger_example.yaml` to `ledger.yaml` and set `job` to the job number.

## Add transactions

Invoices, bills and payment screenshots that arrive as files go through the projects skill's inbox, which reads, checks and files them. Add entries by hand here only for documents the brain generated or figures the user gives you.

Every document the other skills produce that moves money becomes a ledger
entry: progress claims and tax invoices (invoice), credit notes, subbie
bills and payment schedules (bill, at the scheduled amount), back charges
(a supplier_credit to that subbie, or an invoice to them, as the user
does it), supplier invoices (bill) and refunds (supplier_credit).

- Amounts are **ex GST**, from the computation receipt the document used. Never retype or round.
- Code each line with a role from the mapping and a tax code. Most building work is `gst`. Retention lines are `bas_excluded`. Tools and vehicles over the user's capital threshold are `capital`. Ask when unsure.
- Record payments as they arrive (date and amount inc GST); the BAS on a cash basis and the TPAR need them.
- For a bill from a contractor that is supply only (materials, no labour), set `tpar: false`.

Then check it:

```bash
python3 $ABB/tools/finance.py check ledger.yaml --accounts accounts.yaml
```

Fix every error. Raise every warning with the user (a bad ABN checksum
means check ABN Lookup before paying).

## Into the software

**Import file** (works with no connection):

```bash
python3 $ABB/tools/finance.py export ledger.yaml --accounts accounts.yaml --out out/finance
```

Give the user the files and the `how_to_import` line from the report. Say
which transactions were skipped and why (QuickBooks can't import credit
notes; MYOB Business has no import at all).

For any other software, or a bookkeeper, add `--software generic`: plain CSV
with every amount, code and job.

**Drafts straight into Xero** (Claude Code only; use the import file in Cowork):

1. **Connect once.** `python3 $ABB/tools/xero.py check` says whether it's connected. If not, walk the user through "Xero" in `$ABB/docs/integrations.md`. Before you connect, tell them what Claude sees goes to Anthropic, and that Xero's terms ban training AI on its data, so model training must be off in Claude's Settings → Privacy. Then run `setup --client-id <theirs>` with a six-minute timeout: they sign in on Xero's page in their browser. Never open the saved keys file.
2. **Ask which transactions to send** (usually only the new ones), then preview them. This changes nothing:

   ```bash
   python3 $ABB/tools/xero.py send ledger.yaml --accounts accounts.yaml --only <numbers>
   ```

3. **Show them** the organisation, a table of what would be created (number, contact, date, total inc GST, account number and name, tax), what's already in Xero, and every warning. Fix each problem with them; `xero.py accounts` lists their account codes. This writes to their books, so wait for a clear yes to this preview.
4. **Send exactly that:** the same command with `--confirm <code from the preview>`. Never use a code they haven't seen the preview for. If the preview changes, ask again.
5. **Report** what was created, with each draft's link or where to find it (drafts don't show on Xero's home page), anything that failed, and any `check` note where Xero's total differs. Remind them to approve the drafts in Xero.

**Claude connectors.** Xero's and MYOB's official connectors only read
(checked 25/12/2026): use them for questions, not to send. If the user has
one that can create records (QuickBooks' lists tools that do), get the data
from `finance.py payload`, look up each number first and skip any that exist,
show the same table, wait for a clear yes, and create drafts only. If it
can't make a draft, say so and use the import file.

Never approve, email or pay anything. Don't send payments: they usually come
in from the bank feed.

## BAS

```bash
mkdir -p out/finance
python3 $ABB/tools/finance.py bas ledger.yaml --accounts accounts.yaml --from 01/07/2026 --to 30/09/2026 --basis accrual > out/finance/bas_receipt.json
python3 $ABB/brain/references/attesters/check_receipt.py out/finance/bas_receipt.json
```

Give the labels (G1, G10, G11, 1A, 1B, and G2 to G4 if not zero) in whole
dollars, the net GST payable or refundable, and any warnings (on a cash
basis, unpaid invoices aren't counted). Say plainly:

- this is the job's ledger, not the whole business: the BAS comes from their accounting software, and this is a check on the job's part of it
- W and T labels (PAYG) don't come from the job ledger
- their accountant or BAS agent should review it; nothing is lodged

## TPAR

```bash
python3 $ABB/tools/finance.py tpar ledger.yaml --accounts accounts.yaml --year 2027 > out/finance/tpar_receipt.json
```

The year is the financial year ending 30 June. Give each contractor's ABN,
name, address, gross paid inc GST, GST and tax withheld, the total and the
due date (28 August). Pass on every warning (no ABN, no address). Remind
the user the TPAR applies when building and construction is 50% or more of
their business, and that it covers all jobs: combine every job's ledger, or
use their software's TPAR report, which is usually easier.

## Dashboard and extracts

When the user wants to see how a job (or all their jobs) is going. The projects skill keeps the register (`projects.yaml`) and each job's folder, and files invoices and payments from the inbox into the ledgers; a project made with it only needs `folder:` in the register.

1. Keep a portfolio file, `projects.yaml`, in their folder (pattern: `$ABB/examples/projects_example.yaml`): the account mapping (`accounts:`), and for each job its project file, ledger, timesheets (a CSV, or the Timesheet and Docket workbook), the folder its documents are written to (`documents:`, usually that job folder's `out/`), status, start, contract end and practical completion dates, target margin, and the cost budget by role from the estimate. Completed jobs belong there too: they give the averages. If their job folders live in Dropbox, Google Drive or SharePoint, add `documents_url:` (the same folder's web link) so the dashboard's document links open there.
2. Build it:

   ```bash
   python3 $ABB/tools/dashboard.py projects.yaml --out out/dashboard --as-at <DD/MM/YYYY> [--since <DD/MM/YYYY>] [--software xero,myob]
   python3 $ABB/brain/references/attesters/check_receipt.py out/dashboard/receipt.json
   ```

3. Give the user `out/dashboard/dashboard.html` (opens in any browser, no internet needed; it links to every document generated for the job and to every extract) and point them to:
   - **To model work:** `transactions.csv` (every invoice and bill with paid, outstanding, days to settle, days overdue, financial year and quarter), `transaction_lines.csv` (every line and timesheet cost with role and account code: the table for pivots), `costs.csv` (actual, budget, forecast final and % of revenue), `cost_mix.csv` (average cost per category as % of revenue by project type: use it to sanity-check a new estimate) and `jobs.csv` (forecast profit at completion).
   - **To send to the books by hand:** `imports/<software>/`, one import file set for all jobs, tracked by job. Use `--since` with the date of the last send so only new transactions go in; Xero, MYOB and QuickBooks reject numbers that already exist, but don't rely on it.
   If they want to share the dashboard, offer to publish it.
4. Read the headline back in a few lines: profit and margin against target, cash received and outstanding, the cost categories over budget, days on site, and job length against the contract and the average. Pass on every warning.

Margin here is profit on revenue to date, so an early job that has claimed ahead of its costs shows a high margin: say so, and compare costs to budget for the real picture. Own labour counts only if timesheets are in the portfolio.

## Tax questions

Answer from `brain/contracts/accounts_and_tax.md` and the ATO pages it
cites. For anything deeper (deductions, PAYG, company tax, chart of
accounts design), say it's a question for their accountant, and mention
that the OpenAccountants AI skills cover Australian tax in detail as a
separate plugin. Never present a tax position as advice.

## Your own format

If the user can't run Python (for example in Claude.ai), keep the ledger
as a table in the conversation, work out GST with the rules in
`brain/computations/gst.md` and the BAS labels with the table in
`brain/computations/bas_summary.md`, and say the figures weren't produced
by the attested computation. Use the column lists in
`tools/finance_formats.yaml` to write an import file by hand.

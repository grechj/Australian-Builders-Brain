# Australian Builder's Brain: the full guide

Everything the brain does, how it's built and how to contribute. For the quick start, see the [README](../README.md).

## What's inside

| Folder | What it is |
|---|---|
| [`brain/`](../brain/index.md) | The knowledge base: lifecycle stages, construction phases, contract topics, state rules, the NCC, plain-English code and material guides, the template catalogue and the money computations. Plain markdown in [Google's Open Knowledge Format](https://github.com/GoogleCloudPlatform/open-knowledge-format), kept up by an agent using [Karpathy's LLM-wiki pattern](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f). |
| [`skills/`](../skills/) | Claude skills that turn the brain plus your job details into finished documents. |
| [`templates/`](../templates/) | 64 Word, Excel and PDF templates (variations, claims, security of payment, notices, WHS, handover...). |
| [`tools/`](../tools/) | Python that fills templates, runs the money maths and lints the brain. |
| [`examples/`](../examples/) | A fictional project file and variation, for trying it out. |

## Try it

```bash
python3 tools/compute.py variation_price --param labour=1200 --param materials=1450 --param plant=150 --param margin_pct=20
```

```bash
python3 tools/fill_template.py templates/word/Priced_Variation_Notice_TEMPLATE.docx --project examples/project_example.yaml --spec examples/var_001_spec.yaml --out out/VAR-001_Priced_Variation_Notice.docx
```

```bash
python3 tools/ncc_lookup.py search "wet area waterproofing shower" --volume housing_provisions
```

```bash
python3 tools/ncc_lookup.py guides "deck balustrade height" --trade carpenter
```

Or ask Claude: *"What's the minimum balustrade height on a deck in Queensland?"* or *"Price a variation for rock in the footings: $1,200 labour,
$1,450 tip fees, $150 excavator, 2 days delay."*

## Profiles: trade and location

Everyone sets a **trade** and a **state or territory** (in the project file,
or when asking), and the brain shows only what applies:

- **Trade** ([`brain/trades/`](../brain/trades/index.md)): 22 trades, from electrician to roofer to tiler, plus `builder`, which sees everything. An electrician sees 13 NCC parts (smoke alarms, energy, lighting); a builder sees all 230. Each trade also gets its own skills, takeoff jobs, typical materials and supplier types.
- **Location** ([`brain/states/`](../brain/states/index.md)): each state's NCC variations (generated from the code), state-only Parts (for example Victoria's plumbing Parts for HVAC and stormwater), regulator and licensing, climate and materials (cyclonic regions, H2S vs H2F treated framing, BASIX in NSW), and freight and cost notes.

```bash
python3 tools/profile.py trades
```

```bash
python3 tools/profile.py show --trade sparky --state QLD
```

## Plain-English guides

[`brain/guides/`](../brain/guides/index.md) answers the questions trades
actually ask, in their words, before sending them to the code:

- **Code guides** ([`brain/guides/code/`](../brain/guides/code/index.md)): decks, balconies and stairs; wet area waterproofing; termite management; building in bushfire-prone areas; energy efficiency; smoke alarms; ceiling and room heights; footings and slabs. Each gives the figures, the clauses in **both NCC 2022 and 2025**, what changed between them, and the state variations that matter.
- **Material guides** ([`brain/guides/materials/`](../brain/guides/materials/index.md)): timber treatment and grades, fixings and corrosion, decking, plasterboard and linings, concrete, membranes and sealants, insulation, sarking and wraps, paint systems. Standards are referenced, never copied.

**Every figure is pinned to the code.** Each guide lists, in its
frontmatter, the NCC sentence behind every number it states. `okf_lint.py`
fails if that sentence is no longer on the page, and every link into the
NCC must land on a real clause, so a guide can't quietly drift from the
code.

```bash
python3 tools/ncc_lookup.py guides "how high do I waterproof a shower wall" --trade tiler
```

The `ncc` skill starts from a guide when one fits, the `materials` skill
uses the material guides to set the spec before a takeoff, and
`profile.py show` lists the guides for each trade.

## Using the templates

The 64 templates in `templates/` are references for producing your own
documents quickly:

- **Fill them as they are.** `tools/fill_template.py` fills the Word and Excel templates from your project file, and the skills do this for you.
- **Use your own branding.** Put the same `[PLACEHOLDERS]` (listed in [project fields](../brain/fields/project_fields.md)) in your own letterhead `.docx` and fill that instead.
- **Use any format.** Each template's page in [`brain/documents/`](../brain/documents/index.md) has a **Structure** outline: every section, field, table and prompt in order. Claude can write the document from it as an email, a PDF or anything else, without opening the template.
- **The PDF checklists and handouts are built from brain pages** (`tools/build_pdfs.py`). Edit the page, rebuild, and the PDF follows.

## Pricing materials (materials skill)

Each user prices their own job; no Bunnings account or keys are needed:

- Keep your own price list (`python3 tools/price_list.py new my_prices.csv`). It is matched to each takeoff, only on an exact size, length, grade and treatment.
- For anything missing, give Claude the shelf price, or let it look up the Bunnings product page for that item. Each price is saved to your list with its link and date, so the next job needs fewer lookups.
- If you have your own approved [Bunnings API](https://developer.live.bunnings.com.au/explore) credentials, save them with `python3 tools/bunnings.py setup` and the skill uses them ([how to get them](integrations.md#bunnings-prices)).

Bunnings prices are a retail guide only; specialist suppliers often price
better. The brain never scrapes the Bunnings website (its terms allow
personal use only) and never stores anyone's prices.

**Takeoffs** cover timber decks, stud walls, plasterboard, concrete slabs,
paling fences, tiling, painting, electrical and plumbing rough-in, roofing,
cladding, insulation, sleeper retaining walls and pergolas. Every quantity
shows its arithmetic, and the tests are worked out by hand.

**The product catalogue** ([`tools/catalogue.yaml`](../tools/catalogue.yaml), page
[product catalogue](../brain/references/product_catalogue.md)) records what
materials are sold as: stock lengths, sheet sizes, pack sizes and coverage,
with no prices. Matching uses it to:

- read the pack size off the product's name (a 10 L tin, a 500 pack, a 1.35 x 30 m roll), so a box isn't priced as one screw;
- turn a per-metre price (`--unit metre`) into the board length the takeoff counts;
- buy the cheapest mix of pack sizes when your list has several (one 15 L and two 4 L tins for 23 L).

```bash
python3 tools/catalogue.py mix 23 --option 4:89 --option 10:199 --option 15:279
```

## Estimating from a house plan (plans skill)

Give Claude a plan (PDF, scan or photo). It writes the rooms, doors, windows
and building size into `plan.yaml`, marks each size as read, scaled or
assumed, and checks that the rooms add up to the outline. Then:

```bash
python3 tools/plan_estimate.py estimate examples/plan_example.yaml --prices examples/plan_prices_example.csv --max-age 9999 --out out/plan
```

(The example's prices are made up. Yours come from your own price list.)

Open `out/plan/estimate.html`: click a room to change its floor, walls,
tiles, paint or ceiling, switch the cladding or roof, or type a price, and
the total follows. **Save changes** downloads `plan_edits.json`, which
`--edits` puts back into the estimate. The choices live in
[`tools/plan_materials.yaml`](../tools/plan_materials.yaml).

It covers materials only. Slabs, footings, outside wall frames, lintels and
roof trusses come from the engineer or truss maker.

## Learning from use

The brain gets better the more it's used, without collecting anything
behind your back:

- **Your materials log.** Every product you save or price, and every materials line on a supplier bill filed through the inbox, goes in `materials_log.csv` in your folder: the product, its type, the supplier and the job. Never the price.
- **Your report.** `python3 tools/usage.py report` shows your most-used products by type, what's new to you in the last 90 days, what's taking over (stainless screws replacing class 4, say), and gaps in the catalogue.
- **Sharing, only if you say yes.** Every few months the brain may offer an anonymous summary: product names and counts, your trade and state, and no prices, jobs, clients, addresses or store names. You read all of it first, and you post it yourself as a GitHub issue. Say "never" and it won't ask again.
- **Back into the brain.** The maintainer collects shared summaries (`usage.py collect`), and `usage.py ingest` turns them into [what products trades are using](../brain/references/product_usage.md), the input for new catalogue sizes and guide updates.

## Checking ABNs, licences and insurance

At setup, the brain offers to check your ABN on ABN Lookup and your licence
on your state's public register, and records what they showed. A trade that
doesn't need a licence in its state (carpenters in the ACT, for example)
can say so, and the brain stops asking. Your public liability, home
warranty, contract works and professional indemnity cover go in your
profile, and the home page and session briefing warn you 30 days before
any of them expires. Subbies and new suppliers get the same ABN and
licence checks before they start or when their first invoice arrives. See
[checking ABNs, licences and insurance](../brain/playbooks/checking_registers.md).

## Your past jobs, look and rates (archive skill)

Say "look through my old jobs" and point it at a folder in Dropbox, Google
Drive, OneDrive, iCloud Drive or Box, or on your computer. It only reads.

- `tools/archive.py` finds the drive folders on the computer, lists the files by type and year, picks a few recent ones to read, and checks each document adds up. `rates` writes `my_rates.csv`, using the [business rates](../brain/computations/business_rates.md) computation.
- `tools/brand.py` finds the logo, colours and font in an old invoice, keeps your choice in `profile.yaml`, and makes branded templates in `templates/`. `tools/fill_template.py` then uses your look on everything it fills.
- If the drive isn't on the computer, Claude can use its Google Drive, Microsoft 365 or Dropbox connector instead.
- What a past job "left" is invoices less the bills found. It isn't profit: your own labour and overheads aren't in it.

## Projects and the inbox (projects skill)

Each job gets a number, a name, tags and a standard folder (`project.yaml`,
`ledger.yaml`, `timesheets.csv`, `inbox/`, `processed/`, `out/`), all listed
in one register, `projects.yaml`. Drop supplier invoices, subbie claims,
bank payment screenshots, dockets and site photos into a job's inbox, or
into the shared inbox (a subfolder named for a tag labels them). Claude
reads each one and works out which job it's for from the address, client or
order number on it. It checks the figures (lines add up to the total, GST
is 10%, ABN, tax invoice rules, not already entered in any job), then shows
you the entry. Once you say yes, it adds the entry to the job's ledger and
files the original as `processed/BILL_<supplier>_<number>.pdf`, linked from
the dashboard.

```bash
python3 tools/projects.py new projects.yaml --job SB-2027-014 --name "Banksia St extension" --tags banksia,citizen
```

```bash
python3 tools/projects.py inbox projects.yaml
```

Try it with the sample invoice and bank screenshot in `examples/inbox/`.

## Money into your accounts (accounts skill)

Claims, invoices and bills from the other skills go into a per-job ledger
(`ledger.yaml`), coded once to your own chart of accounts (`accounts.yaml`).
From there `tools/finance.py` writes import files for Xero, MYOB
AccountRight or QuickBooks Online, or plain CSV for anything else, and
`tools/xero.py` puts drafts straight into your own Xero after you approve them
([set-up](integrations.md)). `tools/finance.py` also works
out the job's BAS GST labels and the TPAR contractor payments as attested
computations. Nothing is lodged.

```bash
python3 tools/finance.py export examples/ledger_example.yaml --accounts examples/accounts_example.yaml --out out/finance
```

```bash
python3 tools/finance.py bas examples/ledger_example.yaml --accounts examples/accounts_example.yaml --from 01/07/2026 --to 30/09/2026 --basis accrual
```

### Project dashboard

List your jobs, current and finished, in a portfolio file and get CSV
extracts plus a dashboard page for each job: P&L and margin against target,
a forecast at completion, receipts and what's outstanding, costs against
budget, cash in and out by month, time on site, and job length against the
contract and your average. The dashboard links to every document generated
for the job (locally, or in Dropbox, Google Drive or SharePoint), and the
extracts include flat transaction tables for modelling, a cost mix by
project type for pricing new work, and Xero, MYOB or QuickBooks import files
covering every job.

```bash
python3 tools/dashboard.py examples/projects_example.yaml --as-at 31/10/2026 --out out/dashboard
```

## How it stays trustworthy

- **Money is never guessed.** GST, variation prices and margins come from
  [attested computations](../brain/computations/index.md): a single pinned
  Python source, a receipt for every run, and a checker that re-runs it.
- **Every page shows where it came from.** Sources, who wrote it, who checked
  it (`verified`) and when it goes stale are in each page's frontmatter.
  `draft` means nobody has checked it yet.
- **The state comes first.** Building law differs by state, so skills ask
  which state the job is in before drafting anything legal.
- **No copied copyright.** The NCC is used under its CC BY 4.0 licence.
  Australian Standards and HIA/MBA contract wording are referenced, never
  reproduced.

## Roadmap

| Skill | Templates | Status |
|---|---|---|
| `variations` | change request, builder variation, priced notice, approval, explanation, register, allowances, selections | **working** |
| `estimating` | estimate workbook, estimate to quote, quote comparison, margin sensitivity, clarifications, trade quote, quote acceptance | **working** |
| `contracts` | contract summary, scope of works, subcontract, trade scope, pre-construction checklist | **working** |
| `claims` | progress claim calculator and invoice, SOPA payment claim and payment schedule, trade tax invoice, payment register, subbie payments, retention, claim pack | **working** |
| `notices` | delay notification, site instruction, back charge, suspension, breach, termination | **working** |
| `site` | site diary, progress email, RFI, meeting minutes, construction program, timesheets and dockets, material orders, trade bookings, hold points | **working** |
| `safety` | SWMS, safety plan, toolbox talk, incident report, induction, inspection, subbie compliance | **working** |
| `handover` | PC checklist and notice, defects, as-builts, warranties, final claim, final account | **working** |
| `financials` | budget vs actual, job P&L, lessons learned | **working** |
| `start` | first-run setup: profile, jobs folder, a practice job, and what to ask for your trade; builds the home page | **working** |
| `projects` | project register, tags and folders; inbox for invoices, payment screenshots, dockets and photos, read, checked and filed per job | **working** |
| `accounts` | job ledger, account mapping, Xero / MYOB / QuickBooks / plain CSV files, drafts straight into Xero, BAS GST labels, TPAR, CSV extracts and project dashboard | **working** (import formats: Xero checked against Xero's help, MYOB and QuickBooks draft; Xero drafts untested against a real organisation) |
| `materials` | materials list and rough order of magnitude price for 14 kinds of job, priced per user from their own price list and Bunnings lookups (official API optional), with pack sizes and pack mixes from the product catalogue; material guides; learning from use | **working** (optional API client untested against live) |
| `plans` | house plan (PDF or photo) to a materials estimate on an editable page: rooms, finishes, cladding, roof, inside framing, insulation, wiring and plumbing rough-in | **new**: tried on one real set (a two-storey addition); check what it reads against yours |
| `ncc` | NCC 2025 and NCC 2022 lookups with clause citations, filtered by trade, state and edition; plain-English code guides with every figure pinned to the code | **working** |

Knowledge work still to do: verify and
split the [state rules](../brain/states/overview.md), verify the
[HIA/MBA clause map](../brain/contracts/hia_mba_clause_map.md) against current
editions, and turn the PDF checklists into wiki playbooks.

## Contributing

Read [`CONTRIBUTING.md`](../CONTRIBUTING.md), then [`AGENTS.md`](../AGENTS.md). In short: use `_` in names, put
`[UPPER_SNAKE_CASE]` placeholders in templates, give every brain page OKF
frontmatter, and run `python3 tools/okf_lint.py` and `python3 tools/test_examples.py` before opening a PR.
Builders who check a draft page against the source can add themselves to its
`verified` list. That is the most useful contribution of all.

## Install in detail

**Most people:** follow [Install it from GitHub](../README.md#install-it-from-github-5-minutes-no-terminal) in the README. It needs no terminal, and the brain isn't in Claude's own plugin directory yet. In a plain chat the skills still answer questions and write documents, but the jobs folder, inbox, home page and dashboard need Cowork or the Code tab, which can work in a folder on your computer.

**Claude Code in a terminal:**

```bash
claude plugin marketplace add grechj/Australian-Builders-Brain
```

```bash
claude plugin install australian-builders-brain@australian-builders-brain
```

To update later: `claude plugin update australian-builders-brain@australian-builders-brain`.

The first time a session starts, the plugin sets up its own Python
environment (Python 3.9 or later must be installed). If that fails, it says why at the start
of the session. To run set-up by hand and see the reason:
`bash hooks/setup_python.sh <data folder>`.

**Any other agent:** clone the repo and point the agent at `AGENTS.md`. In a
clone, install the tools' dependencies with `python3 -m pip install -r requirements.txt`.

**For a crew or a business:** each person installs it the same way and uses
their own Claude account. Share one jobs folder through Dropbox, Google Drive
or OneDrive, but let one person at a time do the filing, because two people
saving the same job at once can overwrite each other.

## Disclaimer

The brain is in beta: expect errors, and changes as it improves. The documents this produces are drafts. They are not legal advice. Check
them against your actual contract and your state's legislation, and get
advice from a lawyer or your industry association before relying on them in
a dispute.

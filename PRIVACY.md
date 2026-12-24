# Privacy

The Australian Builder's Brain is a set of instructions, templates and small
programs that run inside Claude on your own account. This project has no
servers, no accounts and no analytics. It collects nothing about you and
receives nothing from you. **Anthropic, which makes Claude, does receive what
Claude reads.**

## What goes to Anthropic

The brain's tools and your files are on your computer. Claude itself isn't: it
runs on Anthropic's servers. While you use the brain, these are sent there:

- everything you type, and any file or photo you attach
- the contents of files Claude opens: invoices, receipts, bank screenshots, plans, contracts, your profile and ledgers
- what the tools print for Claude, such as totals, client and supplier names, and draft invoices
- the short briefing at the start of each session in your jobs folder: your business name, your jobs, what's waiting and what's overdue

A file nobody opens isn't sent.

**What Anthropic does with it** (from its pages, checked 25 December 2026; theirs are the ones that count):

| | Free, Pro and Max | Team, Enterprise and API |
|---|---|---|
| Used to train Claude | It may be, unless you turn it off | No, unless your organisation opts in |
| Kept for | 30 days with training off, up to 5 years with it on (Claude Code) | Depends on the plan; 30 days for the API |

There are exceptions, such as content flagged for safety. Data is sent
overseas: for business plans Anthropic says it's stored in the US and may be
processed in several countries, including Australia. We found no option to
keep it in Australia only.

Read Anthropic's [privacy policy](https://www.anthropic.com/legal/privacy),
[Claude Code data page](https://code.claude.com/docs/en/data-usage),
[retention times](https://privacy.claude.com/en/articles/10023548-how-long-do-you-store-my-data)
and [server locations for business plans](https://privacy.claude.com/en/articles/7996890-where-are-your-servers-located-do-you-host-your-models-on-eu-servers).

**To limit it:**

1. Turn off training: in Claude, **Settings → Privacy → "Help improve our AI models"**.
2. Leave out what it doesn't need. It can write a variation without the client's bank details or a licence scan.
3. Remember it's other people's information too. Check any promise you've made to clients, subbies or a head contractor, and any government or defence contract, before you put their details in.
4. Never paste passwords or API keys into a chat.

## Where your information lives

Everything you give it (your business details, jobs, invoices, receipts,
photos, timesheets and the documents it writes) is saved as ordinary files in
the folder you choose, on your computer or in your own Dropbox, Google Drive
or OneDrive. Delete the folder and it's gone. Bank details you add for your
invoices, and the insurance policies you record, stay in `profile.yaml` in that folder.

If you connect Bunnings or Xero, those sign-ins are kept outside that folder,
in `~/.australian_builders_brain/keys.json`, which only your computer account
can read. Deleting your jobs folder doesn't delete them:
[how to remove them](docs/integrations.md).

## What it runs on your computer

- **At the start of each session**, a setup step creates a private Python environment in the plugin's own data folder and installs four open-source packages from the Python Package Index (python-docx, openpyxl, PyYAML and pdfplumber, at the exact versions in `hooks/requirements_runtime.txt`). It only installs them again when those versions change. It then reads the jobs folder you opened to give Claude a short briefing (what's in your inbox, what's overdue), and remembers where that folder is so it stays quiet in your other projects. The programs make no other connections, but the briefing goes to Anthropic, like anything else Claude sees.
- **When you ask for something**, Claude runs the brain's Python tools on the files in your folder: filling Word and Excel templates, working out GST and claims, reading invoice PDFs, building your home page and dashboard. These run on your computer and only read and write your folder.

- **Your past jobs, if you link them:** Claude lists the files in the folder you choose by name, then reads the ones you agree to. It never changes, moves or deletes them. The list, the figures it read (with job, client and supplier names if they were on the document), your logo and your rates are saved in your jobs folder (`archive/`, `brand/`, `my_rates.csv`). Delete them to clear them. Opening a file that's only online makes your drive's app download it.

## What it can send, only when you ask

- **Xero:** if you connect it and ask, the brain reads your account codes, tracking categories, and existing invoice, bill and credit note records to avoid duplicates. It creates draft invoices, bills and credit notes after you've seen them and said yes. The requests go from your computer to Xero. What the tool shows Claude, such as account names and draft details, goes to Anthropic. Xero bans using data from its API to train AI models, so turn off training first.
- **MYOB, QuickBooks and others:** the brain makes files you import yourself. If you connect your own accounting software to Claude, that connector's data goes through Anthropic.
- **Google Drive, OneDrive or Dropbox:** the brain has no login to your drive. It uses the folder the drive's own app keeps on your computer or, if you've connected the drive to Claude yourself, that connector, and only to read.
- **Bunnings prices:** if you have your own Bunnings developer API keys and save them on your computer, the materials skill sends Bunnings your search and store to look up prices. Otherwise Claude may open public Bunnings product pages you ask about. Nothing is stored except in your own price list file.
- **ABN and licence checks:** if you ask, or agree when it offers, Claude opens the public ABN Lookup page and your state's public licence register for the ABN or licence number in question, and records what they showed in your folder (`profile.yaml` for your own, the subbie tracker for subbies). It uses no keys or accounts, and nothing is looked up in the background.
- **Your materials log, and sharing it only if you say yes:** when the brain saves or uses one of your prices, or files a supplier's bill, it notes the product name, its type, the supplier and the job in `materials_log.csv` in your folder (never the price), so it can tell you what you use most and what's new. Every so often it may offer to share an anonymous summary to help improve the brain: product names and how often you used them, your trade and your state, with no prices, jobs, clients, addresses or store names. You see the whole summary first. If you agree, you get a link to post it yourself as an issue on the brain's public GitHub repository; nothing is sent unless you post it. Say "never" and it won't ask again. Delete the log file to clear it.
- **Building code links:** answers cite the NCC and link to ncc.abcb.gov.au; the code text itself is included in the plugin, so lookups don't go online.

## Contact

Questions or concerns: open an issue at
[github.com/grechj/Australian-Builders-Brain/issues](https://github.com/grechj/Australian-Builders-Brain/issues).

# Australian Builder's Brain

**Your paperwork, sorted.** A free set of Claude skills for Australian builders and tradies. Tell it what happened on site and it writes the quote, variation, claim, notice or SWMS. Drop in a supplier invoice and it reads it, checks it and files it against the job. It knows the National Construction Code for your state.

> [!WARNING]
> **This is a beta.** It will make mistakes, and it will change as it gets better. Check every document, price, date and building code answer before you use it, and keep your own copies of anything important. Found something wrong? [Tell us](https://github.com/grechj/Australian-Builders-Brain/issues/new/choose) (leave out client names and prices). [What's changed](CHANGELOG.md)

<!-- Keeps GitHub from joining the two boxes. -->

> [!IMPORTANT]
> **It runs on your computer, but it sends data to Anthropic.** Your files and the brain's tools stay on your machine. The thinking is done by Claude, Anthropic's AI, on Anthropic's servers. So what you type, and the contents of any file Claude reads (invoices, plans, client names, prices), goes to Anthropic, and you should expect it to be handled outside Australia. On Free, Pro and Max plans it may be used to train Claude unless you turn that off in **Settings → Privacy**. [What is sent, and how to limit it](PRIVACY.md#what-goes-to-anthropic)

![The home page: your jobs, what's in the inbox and what to ask](docs/images/home.png)

## What you can ask it

You don't need to learn anything or use the right words. Say it the way you'd
say it to someone in the office.

| When | Say something like | You get |
|---|---|---|
| **Setting up** | "Look through my old jobs in Dropbox" | Your logo and colours on every document, and your own rates to quote from |
| **Pricing** | "Quote a 6 x 4 m merbau deck" | A quote, with your margin worked out |
| | "What materials do I need for a 30 m² slab?" | A shopping list and a rough cost |
| | "Estimate the materials from this house plan" | A page where you swap materials and see the price move |
| **Won the job** | "I've just signed the Smith job: set it up" | Contract summary, scope, subcontracts, pre-start checklist |
| **On site** | "Sparky and chippie on today, rain this arvo" | Today's site diary |
| | "SWMS for roof work" | A safe work method statement to check and sign |
| | "Hit rock in the footings: $1,200 labour, 2 days" | A priced variation, ready to sign |
| | "Rain held us up three days last week" | A delay letter with the new finish date |
| | "How high does a deck balustrade have to be?" | A plain answer, with the building code clause for your state |
| **Getting paid** | "Do the frame stage claim" | The claim and its invoice |
| | "The client hasn't paid claim 3" | Your options under your state's payment laws |
| **Paperwork** | Drop an invoice or receipt in the inbox folder | Read, checked and filed against the job |
| | "Get this month's bills into Xero" | Drafts in Xero to approve, or a file to import (MYOB, QuickBooks and plain CSV too) |
| | "How are my jobs going?" | Profit, cash and costs for every job |
| **Finishing up** | "List the defects from today's walk-through" | Defects list, completion notice, warranties, final account |

It shows only what suits your trade (22 trades, plus builder) and your state.
You can also type `/` to pick a shortcut, such as `quote`, `plan`, `variation`,
`claim`, `invoice`, `inbox` or `today`.

## One job, start to finish

You say what happened. Each step uses what the last one saved.

```mermaid
flowchart LR
    A["Plans or a<br>description"] --> B["Materials list<br>and quote"]
    B --> C["Contract, scope<br>and subbies"]
    C --> D["SWMS, site diary,<br>variations, delays"]
    D --> E["Progress claims<br>and invoices"]
    E --> F["Defects, handover<br>and final account"]
    G["Bills and receipts<br>in the inbox"] --> H["Job ledger"]
    D --> H
    E --> H
    H --> I["Dashboard,<br>GST and TPAR figures"]
    H --> J["Draft invoices and bills<br>in your accounts"]
```

You check and approve each document and entry. See the pieces working with
made-up jobs in [`examples/`](examples/).

## Install it from GitHub (5 minutes, no terminal)

The brain **isn't in Claude's own plugin directory**, so searching for it there
won't find it. You add it from this GitHub page instead. You don't need a
GitHub account.

You need a Claude Pro or Max plan and the [Claude desktop app](https://claude.ai/download).

**Add the brain to Claude**

1. In your web browser, go to [claude.ai → Customize → Plugins](https://claude.ai/customize/plugins), then **Add → Add marketplace**.
2. Enter `grechj/Australian-Builders-Brain` and press **Sync**. This tells Claude to look on GitHub.
3. The brain now shows on the **Discover** tab. Find **Australian Builder's Brain** and click **Add**.
4. Turn on **Sync automatically**, so you get fixes as they come out.

**Set it up**

1. In the desktop app, open **Cowork**, then **Projects → +**. Choose **Start from scratch** and call it `Jobs` (or **Use an existing folder**, for example one in Dropbox, Google Drive or OneDrive so you can add photos from your phone).
2. Click the project to start a session. The brain says hello and offers to set you up.
3. Say **"set me up"**. It asks your trade, state and business details (or reads them off an old invoice), walks you through a practice job and shows you what to ask. You finish with a home page, a dashboard and a cheat sheet to print. The first session can take a little longer to start while it gets its tools ready.

**If that doesn't work, use the download**

1. Download [australian-builders-brain.zip](https://github.com/grechj/Australian-Builders-Brain/releases/latest/download/australian-builders-brain.zip). Don't unzip it, and don't use GitHub's green **Code** button: that's a different file.
2. In [Customize → Plugins](https://claude.ai/customize/plugins), choose **Add → Upload plugin** and pick the zip.
3. This way doesn't update itself. To update, download and upload it again.

**Using Claude Code in a terminal?** Run these two commands:

```bash
claude plugin marketplace add grechj/Australian-Builders-Brain
```

```bash
claude plugin install australian-builders-brain@australian-builders-brain
```

## What it looks like

A dashboard for every job: profit, margin, cash, costs against budget, time on site, and every document.

![A job's dashboard](docs/images/dashboard.png)

Documents come out filled in from one sentence, with the money worked out and checked:

<img src="docs/images/variation_notice.png" alt="A priced variation notice, filled in" width="520">

## Good to know

- **Your files stay in your folder.** This project has no server and gets nothing from you. Claude does send what it reads to Anthropic: [see how](PRIVACY.md#what-goes-to-anthropic).
- **Money is checked, not guessed.** GST, claims, variations, BAS and TPAR come from tested calculations, with a receipt you can verify.
- **Code answers are pinned to the code.** Every figure in a plain-English guide is checked against the NCC sentence it came from, every time the brain is updated, and every link lands on the clause it names.
- **Your old jobs are only read.** Link a folder of past jobs and it never changes, moves or deletes anything in it.
- **Your prices stay private.** The brain records what products are sold as (sizes and pack sizes), never what anyone paid. Your price list and materials log live in your folder, and nothing is shared unless you post it yourself.
- **You approve everything.** Nothing goes into your books or out the door until you say yes.
- **Drafts, not legal advice.** Check documents against your contract, and get advice on disputes.

## What it runs and sends

- **On your computer:** at the start of a session it sets up a private Python environment (four open-source packages from PyPI, pinned in `hooks/requirements_runtime.txt`) and reads your jobs folder to brief Claude on what's waiting. When you ask for a document or figures, its Python tools read and write files in your folder.
- **To Anthropic, whenever you use it:** what you type, the short briefing at the start of a session, and whatever Claude reads or a tool shows it. That's how Claude works; the brain can't turn it off.
- **Nothing to this project:** no accounts, servers, tracking or data collection.
- **Only when you ask:** draft invoices and bills to your own Xero (after you see and approve them), Bunnings price lookups with your own API keys or public product pages, checks of an ABN or licence on the public ABN Lookup and state licence registers, and an anonymous summary of the products you use, which you can choose to post to the brain's GitHub if it offers.

The details are in [PRIVACY.md](PRIVACY.md).

## If something goes wrong

| What you see | What to do |
|---|---|
| It doesn't say hello | Say **"set me up"**. If Claude doesn't know what you mean, check the plugin is switched on in **Customize → Plugins**. |
| It says Python isn't installed, or is too old | Install it from [python.org/downloads](https://www.python.org/downloads/), then start a new session. |
| It says the document tools couldn't be downloaded | Check your internet, then start a new session. Some work networks block the download: try your phone's hotspot. |
| It can't find your jobs | Open the same project or folder you set up in. |
| It can't see your Dropbox, Google Drive or OneDrive | In Cowork, add the drive's folder to your project. On a Mac, allow Claude in **System Settings → Privacy & Security → Files and Folders**. If the drive isn't on this computer, connect it in **Customize → Connectors**. |
| You're on Windows | Use **Cowork**. The Code tab on Windows hasn't been tested. |
| Something looks wrong in a document | Tell it what's wrong and it'll fix it. Always check before you send. |

Still stuck? [Tell us what happened](https://github.com/grechj/Australian-Builders-Brain/issues) (leave out client names and prices).

## Learn more

- [The full guide](docs/guide.md): every skill, template and tool, profiles, pricing, the inbox, accounts and the dashboard
- [Connect Bunnings, Xero, MYOB, QuickBooks or anything else](docs/integrations.md), and what's been tested
- [Changelog](CHANGELOG.md) · [Security](SECURITY.md)

## Help make it better

Use it, change it, build on it. The most useful help is from people on the
tools: check a draft page against its source, or tell us where a document
didn't suit your job. Developers can add file formats, connections and
calculations. Start with [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

- **Content, skills and templates** (`brain/` pages, `skills/`, `templates/`, `examples/`, docs): [CC BY 4.0](LICENSE_CONTENT). Use, adapt and share them, including commercially, as long as you credit "Australian Builder's Brain by Joshua Grech".
- **Code** (`tools/`, the Python in `brain/references/`): [MIT](LICENSE). The MIT licence covers only this code; everything else is CC BY 4.0.

NCC content: © Commonwealth of Australia and the States and Territories of
Australia, published by the Australian Building Codes Board, licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The National
Construction Code 2022 was provided by the Australian Building Codes Board under
the CC BY 4.0 licence.
Templates by Joshua Grech.

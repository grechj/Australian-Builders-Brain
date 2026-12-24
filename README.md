# Australian Builder's Brain

**Your paperwork, sorted.** A free set of Claude skills for Australian builders and tradies. Tell it what happened on site and it writes the quote, variation, claim, notice or SWMS. Drop in a supplier invoice and it reads it, checks it and files it against the job. It knows the National Construction Code for your state.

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
| | "Get this month's bills into Xero" | An import file, or drafts for you to approve (MYOB and QuickBooks too) |
| | "How are my jobs going?" | Profit, cash and costs for every job |
| **Finishing up** | "List the defects from today's walk-through" | Defects list, completion notice, warranties, final account |

It shows only what suits your trade (22 trades, plus builder) and your state.
You can also type `/` to pick a shortcut, such as `quote`, `plan`, `variation`,
`claim`, `invoice`, `inbox` or `today`.

## Get started (5 minutes, no terminal)

You need a Claude Pro or Max plan and the [Claude desktop app](https://claude.ai/download).

1. In your web browser, go to [claude.ai → Customize → Plugins](https://claude.ai/customize/plugins), then **Add → Add marketplace**.
2. Enter `grechj/Australian-Builders-Brain` and press **Sync**. On the **Discover** tab, find **Australian Builder's Brain** and click **Add**. Turn on **Sync automatically** to get updates.
3. In the desktop app, open **Cowork**, then **Projects → +**. Choose **Start from scratch** and call it `Jobs` (or **Use an existing folder**, for example one in Dropbox, Google Drive or OneDrive so you can add photos from your phone).
4. Click the project to start a session. The brain says hello and offers to set you up.
5. Say **"set me up"**. It asks your trade, state and business details (or reads them off an old invoice), walks you through a practice job and shows you what to ask. You finish with a home page, a dashboard and a cheat sheet to print. The first session can take a little longer to start while it gets its tools ready.

If adding the marketplace fails in the desktop app, do step 1 and 2 on claude.ai in a browser; the plugin then appears in the desktop app too. No luck either way? Download **australian-builders-brain.zip** from the [latest release](https://github.com/grechj/Australian-Builders-Brain/releases/latest) and use **Add → Upload plugin** instead (re-upload a new zip to update).

Using Claude Code in a terminal? `claude plugin install australian-builders-brain --marketplace grechj/Australian-Builders-Brain`

## What it looks like

A dashboard for every job: profit, margin, cash, costs against budget, time on site, and every document.

![A job's dashboard](docs/images/dashboard.png)

Documents come out filled in from one sentence, with the money worked out and checked:

<img src="docs/images/variation_notice.png" alt="A priced variation notice, filled in" width="520">

## Good to know

- **Your files stay yours.** Everything lives in your own folder. No accounts, no keys, nothing stored by this project.
- **Money is checked, not guessed.** GST, claims, variations, BAS and TPAR come from tested calculations, with a receipt you can verify.
- **Code answers are pinned to the code.** Every figure in a plain-English guide is checked against the NCC sentence it came from, every time the brain is updated, and every link lands on the clause it names.
- **Your old jobs are only read.** Link a folder of past jobs and it never changes, moves or deletes anything in it.
- **Your prices stay private.** The brain records what products are sold as (sizes and pack sizes), never what anyone paid. Your price list and materials log live in your folder, and nothing is shared unless you post it yourself.
- **You approve everything.** Nothing goes into your books or out the door until you say yes.
- **Drafts, not legal advice.** Check documents against your contract, and get advice on disputes.

## What it runs and sends

- **On your computer:** at the start of a session it sets up a private Python environment (four open-source packages from PyPI, pinned in `hooks/requirements_runtime.txt`) and reads your jobs folder to brief Claude on what's waiting. When you ask for a document or figures, its Python tools read and write files in your folder.
- **Nothing to this project:** no accounts, servers, tracking or data collection.
- **Only when you ask:** drafts to your own Xero, MYOB or QuickBooks (after you approve each one), Bunnings price lookups with your own API keys or public product pages, checks of an ABN or licence on the public ABN Lookup and state licence registers, and an anonymous summary of the products you use, which you can choose to post to the brain's GitHub if it offers.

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
- [Changelog](CHANGELOG.md) · [Contributing](AGENTS.md) (builders who check a draft page against the source make the biggest difference)

## Licence

- **Content, skills and templates** (`brain/` pages, `skills/`, `templates/`, `examples/`, docs): [CC BY 4.0](LICENSE_CONTENT). Use, adapt and share them, including commercially, as long as you credit "Australian Builder's Brain by Joshua Grech".
- **Code** (`tools/`, the Python in `brain/references/`): [MIT](LICENSE). The MIT licence covers only this code; everything else is CC BY 4.0.

NCC content: © Commonwealth of Australia and the States and Territories of
Australia, published by the Australian Building Codes Board, licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The National
Construction Code 2022 was provided by the Australian Building Codes Board under
the CC BY 4.0 licence.
Templates by Joshua Grech.

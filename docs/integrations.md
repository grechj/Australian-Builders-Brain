# Connecting Bunnings, Xero and other software

Everything here is optional. The brain works without any of it: it makes
import files for your accounting software, and prices materials from your own
price list.

| Software | Files to import | Drafts straight in | Tested |
|---|---|---|---|
| Xero | Yes (CSV) | Yes, `tools/xero.py` | Files checked against Xero's help. Drafts tried on Xero's Demo Company (AU): an invoice, bills, a supplier credit, job tracking and retention. **Not yet tried:** a real business, or credit notes to clients |
| MYOB AccountRight | Yes (tab-delimited) | No | Format from MYOB's help, not yet imported for real |
| MYOB Business | No invoice import in MYOB: use the plain CSV | No | |
| QuickBooks Online | Yes (CSV) | Only through a Claude connector that can create them | Draft format: check it against QuickBooks' sample file |
| Anything else, or your bookkeeper | Yes, plain CSV or JSON | No | Yes |
| Bunnings prices | | Your own API keys, `tools/bunnings.py` | Sign-in tested on a stand-in, **not yet on the real API** |

If you try one marked untested, please
[tell us how it went](https://github.com/grechj/Australian-Builders-Brain/issues).

**Where it runs.** The Bunnings and Xero connections are made for Claude Code
(a terminal, or the Code tab of the Claude desktop app). They haven't been
tried in Cowork. Use the import files there.

**Where the sign-ins live.** In `~/.australian_builders_brain/keys.json`, a
plain file only your computer account can read. It's outside your jobs folder,
so it doesn't sync to Dropbox or go to a client by accident. Never paste a
secret into a chat with Claude: chats go to Anthropic
([what is sent](../PRIVACY.md)).

In the commands below, `tools/` is the brain's folder. Ask Claude "what's the
full path to your Bunnings tool?" if you installed it as a plugin.

## Xero

You need Python 3.9 or later, and a Xero login that can add invoices and bills.

1. **Turn off model training in Claude first:** Settings → Privacy → "Help improve our AI models". Xero's [developer terms](https://developer.xero.com/xero-developer-platform-terms-conditions) ban using data from its API to train AI models.
2. Go to [developer.xero.com/app/manage](https://developer.xero.com/app/manage), sign in and add a new app. Choose the mobile or desktop type (PKCE). Xero's [Starter plan](https://developer.xero.com/pricing) is free for up to five connections.
3. Set the redirect URI to exactly `http://localhost:8765/callback`.
4. Copy the **client ID**. It isn't a secret, and there's no secret to copy.
5. Sign in. Your browser opens Xero's own page, where you choose the organisation. Try Xero's **Demo Company** first: log in at [my.xero.com](https://my.xero.com), choose **Try the Demo Company** under your list of organisations, and check the top left says Demo Company (AU):

   ```bash
   python3 tools/xero.py setup --client-id YOUR_CLIENT_ID
   ```

6. Print your account codes, and put the right ones in `accounts.yaml`:

   ```bash
   python3 tools/xero.py accounts
   ```

7. If you track jobs, add a tracking category called `Job` in Xero, with your job numbers as its options, spelled exactly as in the brain. Or add `--no-tracking` when you send.

Then see what would go in. This changes nothing:

```bash
python3 tools/xero.py send ledger.yaml --accounts accounts.yaml
```

It lists every draft, anything already in Xero, and a confirm code. Run it
again with `--confirm` and that code to create the drafts. If any figure
changes in between, the code stops working and nothing is sent.

It gives you a link to each draft invoice and bill. In Xero, they're under
**Sales → Invoices → Draft** and **Purchases → Bills → Draft**. Drafts don't
show on Xero's home page or in reports until you approve them.

It creates **drafts only**. It can't approve, email, pay, change or delete
anything. Payments aren't sent: match them from your bank feed. The access it
asks Xero for covers invoices, bills and credit notes, and reading your
settings; Xero has no narrower "drafts only" access.

To sign out and delete the sign-in:

```bash
python3 tools/xero.py disconnect
```

**Xero's own Claude connector** only reads (checked 25 December 2026). It's
good for questions like "who owes me money?", but it can't add invoices.

## Bunnings prices

Bunnings gives keys to approved developers, not to every customer. Many of its
APIs are for authorised partners, so you may be turned down. Without keys,
Claude can open single Bunnings product pages with you, or use your price list.

1. Register at [developer.sandbox.bunnings.com.au](https://developer.sandbox.bunnings.com.au) and create a team and an app.
2. Add the **Query Item**, **Query Pricing** and **Query Location** products. Sandbox needs no approval, but its products and prices are made up.
3. Ask for test access, then live. Bunnings [reviews each one](https://developer.live.bunnings.com.au/working-with-bunnings-apis), and wants to see it work in test first. Some products need partner status: ask your Bunnings contact, or use the portal's feedback form.
4. Save the keys. Run this yourself in a terminal, not through Claude. It tries them before saving:

   ```bash
   python3 tools/bunnings.py setup
   ```

5. Find your store's code, then look something up:

   ```bash
   python3 tools/bunnings.py stores "Newcastle"
   ```

   ```bash
   python3 tools/bunnings.py search "90x45 MGP10 treated pine" --store 6401
   ```

Read Bunnings' [API terms](https://developer.live.bunnings.com.au/terms)
before relying on it. Delete the keys with `python3 tools/bunnings.py forget`.

## MYOB, QuickBooks and everything else

The same ledger comes out in each format:

```bash
python3 tools/finance.py export ledger.yaml --accounts accounts.yaml --software myob
```

Use `--software quickbooks` for QuickBooks, or `--software generic` for plain
CSV files that any accounting software, spreadsheet or bookkeeper can use. One
row per line, with ex GST, GST and inc GST amounts, the account code, tax code
and job.

For your own code, the same data as JSON:

```bash
python3 tools/finance.py payload ledger.yaml --accounts accounts.yaml --software generic
```

MYOB's own Claude connector only reads (checked 25 December 2026).
QuickBooks' connector lists tools that create records. We haven't tried it, or
checked that it covers Australian accounts.

**Want to add another one?** A new file format is a block in
[`tools/finance_formats.yaml`](../tools/finance_formats.yaml), with no code. A
new live connection should follow [`tools/xero.py`](../tools/xero.py): preview
first, drafts only, and a test against a stand-in server.

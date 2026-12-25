# Contributing

Builders, tradies, bookkeepers and developers are all welcome. You don't need
to code.

## Never post real job details

Issues and pull requests are public. Leave out client names, addresses,
prices, ABNs, bank details and keys. Use made-up examples like the ones in
[`examples/`](examples/).

## If you're on the tools

- **Check a page.** Pages marked `status: draft` haven't been checked by a person. Compare one with its source and tell us what's right or wrong. This helps most.
- **Tell us what was wrong or missing.** [Open an issue](https://github.com/grechj/Australian-Builders-Brain/issues/new/choose) in your own words.
- **Try the untested connections:** real Xero, MYOB, QuickBooks and Bunnings API accounts. [What's tested so far](docs/integrations.md).

## If you code

```bash
git clone https://github.com/grechj/Australian-Builders-Brain.git
```

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

1. Read [`AGENTS.md`](AGENTS.md): naming, where things live and the content rules. It works for people and for AI agents.
2. Make one change per pull request.
3. Run the checks for what you touched. [`check.yml`](.github/workflows/check.yml) lists them all, and GitHub runs them on Linux and macOS. These two cover most changes:

   ```bash
   .venv/bin/python tools/okf_lint.py
   ```

   ```bash
   .venv/bin/python tools/test_examples.py
   ```

Things we hold to:

- Money comes from the tested calculations, never from the AI's own arithmetic.
- Nothing is sent, paid, approved or lodged without the user's yes.
- No clause number or legal rule without a source.
- No copied text from Australian Standards, or HIA or MBA contracts.
- Python 3.9 and the four packages in `requirements.txt`. Ask before adding another.

## Licence

By contributing, you agree your code is under [MIT](LICENSE) and your content
under [CC BY 4.0](LICENSE_CONTENT), like the rest of the project.

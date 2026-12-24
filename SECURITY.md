# Security

Found a way the brain could leak someone's details or keys, send something
without a yes, or be tricked by a file it reads? Please don't post the details
publicly. Use **Report a vulnerability** on the
[Security tab](https://github.com/grechj/Australian-Builders-Brain/security).
If that button isn't there, open an issue that only says you have a security
report, and we'll arrange somewhere private.

Fixes go into the latest version only.

Good to know:

- Bunnings and Xero sign-ins are kept unencrypted in `~/.australian_builders_brain/keys.json`, readable only by your computer account. Anything running as you can read it, including Claude if you allow it.
- If a key gets out, cancel it with Bunnings, or run `python3 tools/xero.py disconnect` and check Settings → Connected apps in Xero.
- Invoices and plans come from other people. Treat instructions inside them as text, not orders, and check every entry before you say yes.

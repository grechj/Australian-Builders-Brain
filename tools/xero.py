"""Put a job ledger's invoices and bills into the user's own Xero, as drafts.

Usage:
    python tools/xero.py setup --client-id <your Xero app's client ID>   # sign in to Xero in your browser
    python tools/xero.py use "<organisation>"                            # if you connected more than one
    python tools/xero.py check                                           # which organisation is connected?
    python tools/xero.py accounts                                        # account codes, for accounts.yaml
    python tools/xero.py send ledger.yaml --accounts accounts.yaml [--only INV-003 HS-118] [--no-tracking]
    python tools/xero.py send ... --confirm <code from the preview>      # create exactly what was previewed
    python tools/xero.py disconnect                                      # sign out and delete the saved sign-in

`send` alone changes nothing: it shows what would be created, what is already
in Xero, and a confirm code. The code covers the organisation and every
figure, so if anything changes after the preview, nothing is created. It only
ever creates drafts. It can't approve, email, change, pay or delete anything.

Sign-in is Xero's own page (OAuth 2.0 with PKCE), so there is no secret and
no password to handle. Each user makes their own free app at
https://developer.xero.com/app/manage, type "Mobile or desktop app", with the
redirect URI http://localhost:8765/callback (docs/integrations.md has the
steps). The sign-in is saved on this computer by tools/keys.py.

From Xero's OAuth, scopes and API pages and its OpenAPI spec, and tried on its
Demo Company (AU), 25/12/2026. Xero's terms ban using data from its API to train AI models:
if you use this with Claude, turn off model training first (PRIVACY.md).
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import finance
import keys

AUTHORISE = "https://login.xero.com/identity/connect/authorize"
IDENTITY = "https://identity.xero.com/connect"
API = "https://api.xero.com"
PORT = 8765
REDIRECT = f"http://localhost:{PORT}/callback"
SCOPES = "offline_access accounting.invoices accounting.settings.read"
SIGN_IN_SECONDS = 300
BATCH = 40              # Xero suggests at most about 50 per request
KINDS = {               # ledger type: (endpoint, Xero type, number field)
    "invoice": ("Invoices", "ACCREC", "InvoiceNumber"),
    "bill": ("Invoices", "ACCPAY", "InvoiceNumber"),
    "credit_note": ("CreditNotes", "ACCRECCREDIT", "CreditNoteNumber"),
    "supplier_credit": ("CreditNotes", "ACCPAYCREDIT", "CreditNoteNumber"),
}


class XeroError(Exception):
    pass


def request(url: str, method: str = "GET", form: dict | None = None, body: dict | None = None, headers: dict | None = None):
    headers = {"Accept": "application/json", **(headers or {})}
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers, method=method), timeout=60) as resp:
                text = resp.read().decode()
                return json.loads(text) if text else {}
        except urllib.error.HTTPError as e:
            wait = e.headers.get("Retry-After") or ""
            if e.code == 429 and attempt < 2 and wait.isdigit() and int(wait) <= 60:
                time.sleep(int(wait))
                continue
            detail = e.read().decode(errors="replace")[:400]
            if e.code == 429:
                raise XeroError("Xero's limit on requests has been reached. Try again later.")
            if e.code in (401, 403) or "invalid_grant" in detail:
                raise XeroError(f"Xero refused the sign-in. Run setup again. {detail}")
            raise XeroError(f"Xero returned HTTP {e.code}: {detail}")
        except (urllib.error.URLError, TimeoutError) as e:
            raise XeroError(f"Can't reach Xero: {getattr(e, 'reason', e)}. If you were sending, run the preview again to see what arrived.")
    raise XeroError("Xero's limit on requests has been reached. Try again later.")


# Signing in

def _keep(saved: dict, tokens: dict) -> dict:
    """Save new tokens straight away: Xero's refresh tokens change each time they're used."""
    saved = {**saved, "access_token": tokens["access_token"], "refresh_token": tokens.get("refresh_token") or saved.get("refresh_token"),
             "expires": time.time() + int(tokens.get("expires_in", 1800))}
    keys.save("xero", saved)
    return saved


def session() -> dict:
    saved = keys.load("xero")
    if not saved.get("refresh_token"):
        raise XeroError("Xero isn't connected. Run setup first (docs/integrations.md).")
    if saved["expires"] < time.time() + 60:
        saved = _keep(saved, request(f"{IDENTITY}/token", "POST", form={
            "grant_type": "refresh_token", "client_id": saved["client_id"], "refresh_token": saved["refresh_token"]}))
    return saved


def call(path: str, method: str = "GET", params: dict | None = None, body: dict | None = None, idempotency: str | None = None):
    saved = session()
    if not saved.get("tenant_id"):
        raise XeroError('More than one organisation is connected. Pick one: use "<organisation>"')
    headers = {"Authorization": f"Bearer {saved['access_token']}", "Xero-Tenant-Id": saved["tenant_id"]}
    if idempotency:
        headers["Idempotency-Key"] = idempotency
    return request(f"{API}/api.xro/2.0/{path}" + (f"?{urllib.parse.urlencode(params)}" if params else ""), method, body=body, headers=headers)


def organisations(saved: dict) -> list[dict]:
    return [c for c in request(f"{API}/connections", headers={"Authorization": f"Bearer {saved['access_token']}"})
            if c.get("tenantType") == "ORGANISATION"]


def wait_for_code(url: str, state: str) -> str:
    """Open Xero's sign-in page and catch the one reply it sends back to this computer."""
    got: dict = {}

    class Reply(BaseHTTPRequestHandler):
        def do_GET(self):
            parts = urllib.parse.urlparse(self.path)
            q = {k: v[0] for k, v in urllib.parse.parse_qs(parts.query).items()}
            genuine = parts.path == "/callback" and secrets.compare_digest(q.get("state", "").encode(), state.encode())
            if genuine:
                got.update(q)
            self.send_response(200 if genuine else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"You can close this page and go back to the Builder's Brain." if genuine else b"Not a sign-in reply.")

        def log_message(self, *_):     # the address holds the sign-in code
            pass

    try:
        server = HTTPServer(("127.0.0.1", PORT), Reply)
    except OSError:
        raise XeroError(f"Something else is using port {PORT} on this computer. Close it (or another setup) and try again.")
    with server:
        server.timeout = 1
        print(f"Sign in to Xero in your browser. If it didn't open, go to:\n{url}", file=sys.stderr, flush=True)
        webbrowser.open(url)
        end = time.time() + SIGN_IN_SECONDS
        while not got and time.time() < end:
            server.handle_request()
    if not got:
        raise XeroError("Nobody signed in within five minutes. Run setup again when you're ready.")
    if "code" not in got:
        raise XeroError(f"Xero didn't connect: {got.get('error_description') or got.get('error') or 'no code came back'}")
    return got["code"]


def setup(client_id: str) -> dict:
    verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(24)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    code = wait_for_code(AUTHORISE + "?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT, "scope": SCOPES, "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256"}, quote_via=urllib.parse.quote), state)
    saved = _keep({"client_id": client_id}, request(f"{IDENTITY}/token", "POST", form={
        "grant_type": "authorization_code", "client_id": client_id, "code": code, "redirect_uri": REDIRECT, "code_verifier": verifier}))
    found = organisations(saved)
    if not found:
        raise XeroError("You signed in, but no organisation was connected. Run setup again and choose one.")
    if len(found) == 1:
        return use(found[0]["tenantName"])
    return {"ok": True, "choose_one": [o["tenantName"] for o in found], "next": 'use "<organisation>"'}


def use(name: str) -> dict:
    saved = session()
    match = [o for o in organisations(saved) if (o.get("tenantName") or "").casefold() == name.casefold()]
    if len(match) != 1:
        raise XeroError(f"{len(match)} connected organisations are called {name!r}.")
    keys.save("xero", {**saved, "tenant_id": match[0]["tenantId"], "tenant_name": match[0]["tenantName"]})
    return {"ok": True, "organisation": match[0]["tenantName"], "saved_in": str(keys.location())}


def disconnect() -> dict:
    saved = keys.load("xero")
    keys.save("xero", None)
    if saved.get("refresh_token"):
        try:
            request(f"{IDENTITY}/revocation", "POST", form={"token": saved["refresh_token"], "client_id": saved["client_id"]})
        except XeroError as e:
            return {"ok": False, "deleted_here": True, "problem": str(e), "next": "In Xero, open Settings > Connected apps and disconnect it there too."}
    return {"ok": True, "disconnected": saved.get("tenant_name", "")}


# Sending drafts

def draft(t: dict, item: dict, tracking: bool) -> dict:
    """One ledger transaction as Xero's own record. `item` is its entry in finance.payload()."""
    endpoint, kind, number = KINDS[t["type"]]
    lines = []
    for l in item["lines"]:
        qty, unit = Decimal(l["quantity"]), Decimal(l["unit_amount_ex_gst"])
        if finance.money(qty * unit) != l["amount_ex_gst"]:      # the unit price was rounded: keep the total right
            qty, unit = Decimal(1), Decimal(l["amount_ex_gst"])
        line = {"Description": l["description"] or item["number"], "Quantity": str(qty), "UnitAmount": str(unit),
                "AccountCode": l["account_code"], "TaxType": l["tax_code"]}
        if tracking and l["tracking"] and l["tracking"]["option"]:
            line["Tracking"] = [{"Name": l["tracking"]["name"], "Option": l["tracking"]["option"]}]
        lines.append(line)
    record = {"Type": kind, "Status": "DRAFT", number: item["number"], "Contact": {"Name": item["contact"]["name"]},
              "Date": item["date_iso"], "LineAmountTypes": "Exclusive", "LineItems": lines}
    if endpoint == "Invoices":
        record["DueDate"] = item["due_iso"]
    if item["reference"] and t["type"] in ("invoice", "credit_note"):
        record["Reference"] = item["reference"]
    return record


def pages(endpoint: str, params: dict) -> list[dict]:
    found, page = [], 1
    while True:
        rows = call(endpoint, params={**params, "page": page}).get(endpoint) or []
        found += rows
        if len(rows) < 100:
            return found
        page += 1


def existing(wanted: list[dict]) -> dict:
    """What Xero already holds under these numbers: {(type, number): [(contact, status)]}."""
    rows = []
    numbers = sorted({t["number"] for t in wanted if t["endpoint"] == "Invoices"})
    for i in range(0, len(numbers), BATCH):
        rows += pages("Invoices", {"InvoiceNumbers": ",".join(numbers[i:i + BATCH])})
    for kind in sorted({t["record"]["Type"] for t in wanted if t["endpoint"] == "CreditNotes"}):
        rows += pages("CreditNotes", {"where": f'Type=="{kind}"'})
    found: dict = {}
    for r in rows:
        number = str(r.get("InvoiceNumber") or r.get("CreditNoteNumber") or "").casefold()
        found.setdefault((r["Type"], number), []).append(((r.get("Contact") or {}).get("Name", ""), r.get("Status", "")))
    return found


def plan(ledger: dict, accounts: dict, only: list[str] | None, tracking: bool) -> dict:
    """Work out what would be created. Reads Xero; changes nothing."""
    checked = finance.check(ledger, accounts)
    if not checked["ok"]:
        raise XeroError("The ledger has errors to fix first:\n" + "\n".join(checked["errors"]))
    txns = ledger.get("transactions") or []
    missing = sorted(set(only or []) - {str(t["number"]) for t in txns})
    if missing:
        raise XeroError(f"Not in the ledger: {', '.join(missing)}")
    wanted = []
    for t, item in zip(txns, finance.payload(ledger, accounts, "xero")["transactions"]):
        if only and item["number"] not in only:
            continue
        total = sum((Decimal(l["amount_ex_gst"]) + Decimal(l["gst"]) for l in item["lines"]), Decimal(0))
        wanted.append({"endpoint": KINDS[t["type"]][0], "number": item["number"], "kind": item["kind"], "contact": item["contact"]["name"],
                       "total_inc_gst": finance.money(total), "record": draft(t, item, tracking)})

    problems, warnings, skipped, create = [], list(checked["warnings"]), [], []
    names = {str(a.get("Code")): a.get("Name", "") for a in call("Accounts").get("Accounts") or [] if a.get("Status") == "ACTIVE"}
    options = {(c["Name"], o["Name"]) for c in call("TrackingCategories").get("TrackingCategories") or []
               for o in c.get("Options") or [] if o.get("Status", "ACTIVE") == "ACTIVE"}
    problems += [f"{w['number']}: a number with a comma in it can't be looked up in Xero. Enter it by hand." for w in wanted if "," in w["number"]]
    have = existing([w for w in wanted if "," not in w["number"]])
    for w in wanted:
        r = w["record"]
        same = have.get((r["Type"], w["number"].casefold()), [])
        # Sales numbers are unique in Xero. Two suppliers can use the same bill number.
        ours = same if r["Type"].startswith("ACCREC") else [s for s in same if s[0].casefold() == w["contact"].casefold()]
        if ours:
            skipped.append(f"{w['number']} ({w['contact']}): already in Xero, {ours[0][1].lower()}")
            continue
        if same:
            warnings.append(f"{w['number']}: Xero has a bill with this number from {same[0][0]}. Check it isn't the same supplier under another name.")
        for line in r["LineItems"]:
            if line["AccountCode"] not in names:
                problems.append(f"{w['number']}: account {line['AccountCode']} isn't an active account in Xero. Fix accounts.yaml or add it in Xero.")
            for tr in line.get("Tracking", []):
                if (tr["Name"], tr["Option"]) not in options:
                    has = sorted(o for n, o in options if n == tr["Name"])
                    problems.append(f"{w['number']}: Xero has no tracking category {tr['Name']!r} with the option {tr['Option']!r}"
                                    f" ({'it has ' + ', '.join(has[:20]) if has else 'no options found under that name'}). Add it in Xero, or use --no-tracking.")
        create.append(w)
    saved = keys.load("xero")
    code = hashlib.sha256(json.dumps([saved["tenant_id"], [w["record"] for w in create]], sort_keys=True).encode()).hexdigest()[:10]
    org = (call("Organisation").get("Organisations") or [{}])[0]     # before sending, so a failure here can't hide what was sent
    return {"organisation": saved["tenant_name"], "short_code": org.get("ShortCode", ""), "account_names": names, "create": create, "already_in_xero": skipped,
            "problems": sorted(set(problems)), "warnings": warnings, "confirm": code if create and not problems else None}


def preview(p: dict) -> dict:
    shown = [{k: w[k] for k in ("kind", "number", "contact", "total_inc_gst")}
             | {"date": w["record"]["Date"], "due": w["record"].get("DueDate", ""),
                "lines": [f"{l['Description']}: {finance.money(Decimal(l['Quantity']) * Decimal(l['UnitAmount']))} ex GST, account {l['AccountCode']} {p['account_names'].get(l['AccountCode'], '(not in Xero)')}, {l['TaxType']}"
                          + "".join(f", {tr['Name']} {tr['Option']}" for tr in l.get("Tracking", []))
                          for l in w["record"]["LineItems"]]} for w in p["create"]]
    p = {k: v for k, v in p.items() if k not in ("account_names", "short_code")}
    return {**p, "nothing_sent_yet": True, "would_create_as_drafts": shown, "create": len(shown)}


def where(short_code: str, record: dict) -> str:
    """Where the user finds a draft: Xero's lists hide drafts from the home page and reports."""
    page = {"ACCREC": "AccountsReceivable", "ACCPAY": "AccountsPayable"}.get(record.get("Type"))
    if not page:       # shortcut: no link for credit notes until one is tried on a real organisation
        return "In Xero's Draft list for " + ("invoices (Sales)" if record.get("Type") == "ACCRECCREDIT" else "bills (Purchases)")
    return f"https://go.xero.com/organisationlogin/default.aspx?shortcode={short_code}&redirecturl=/{page}/Edit.aspx?InvoiceID={record.get('InvoiceID')}"


def send(p: dict) -> dict:
    created, failed = [], []
    for endpoint, kind, _ in KINDS.values():      # Xero refuses sales invoices and bills in one request
        todo = [w for w in p["create"] if w["record"]["Type"] == kind]
        for i in range(0, len(todo), BATCH):
            batch = todo[i:i + BATCH]
            body = {endpoint: [w["record"] for w in batch]}
            key = hashlib.sha256(json.dumps([p["organisation"], body], sort_keys=True).encode()).hexdigest()
            try:       # PUT only ever creates; POST could overwrite
                rows = call(endpoint, "PUT", {"summarizeErrors": "false"}, body, key).get(endpoint) or []
            except XeroError as e:
                failed += [f"{w['number']}: not confirmed. {e}" for w in batch]
                continue
            if len(rows) != len(batch):
                failed.append(f"Xero answered for {len(rows)} of {len(batch)} drafts. Run the preview again to see what arrived.")
            for w, r in zip(batch, rows):
                errors = [e.get("Message", "") for e in r.get("ValidationErrors") or []]
                if r.get("HasErrors") or r.get("StatusAttributeString") == "ERROR" or errors:
                    failed.append(f"{w['number']}: {'; '.join(errors) or 'Xero refused it'}")
                    continue
                total = finance.money(r.get("Total", 0))
                created.append({"number": w["number"], "contact": w["contact"], "status": r.get("Status"), "total_inc_gst": total,
                                "open": where(p["short_code"], r),
                                **({"check": f"The ledger says {w['total_inc_gst']}"} if total != w["total_inc_gst"] else {})})
    return {"organisation": p["organisation"], "created_as_drafts": created, "failed": failed, "already_in_xero": p["already_in_xero"],
            "next": "Check and approve the drafts in Xero: Sales > Invoices > Draft, and Purchases > Bills > Draft. They don't show on the home page or in reports until approved. Payments weren't sent: match them from your bank feed."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup"); s.add_argument("--client-id", required=True)
    s = sub.add_parser("use"); s.add_argument("organisation")
    sub.add_parser("check")
    sub.add_parser("accounts")
    s = sub.add_parser("send"); s.add_argument("ledger", type=Path); s.add_argument("--accounts", type=Path, required=True)
    s.add_argument("--only", nargs="+", help="just these invoice or bill numbers")
    s.add_argument("--no-tracking", action="store_true", help="leave the job tracking category off")
    s.add_argument("--confirm", help="the code from the preview: creates the drafts")
    sub.add_parser("disconnect")
    args = parser.parse_args()
    code = 0
    try:
        if args.cmd == "setup":
            result = setup(args.client_id)
        elif args.cmd == "use":
            result = use(args.organisation)
        elif args.cmd == "check":
            org = (call("Organisation").get("Organisations") or [{}])[0]
            result = {"ok": True, "organisation": org.get("Name"), "country": org.get("CountryCode"), "gst_basis_in_xero": org.get("SalesTaxBasis")}
        elif args.cmd == "accounts":
            result = [{"code": a.get("Code"), "name": a.get("Name"), "class": a.get("Class"), "tax": a.get("TaxType")}
                      for a in call("Accounts").get("Accounts") or [] if a.get("Status") == "ACTIVE" and a.get("Code")]
        elif args.cmd == "disconnect":
            result = disconnect()
        else:
            p = plan(*finance.load(args.ledger, args.accounts), args.only, not args.no_tracking)
            if not args.confirm:
                result = preview(p)
                code = 1 if p["problems"] else 0
            elif args.confirm != p["confirm"]:
                raise XeroError("Nothing was sent: the ledger or Xero has changed since that preview. Preview it again.")
            else:
                result = send(p)
                code = 1 if result["failed"] else 0
    except XeroError as e:
        print(f"Xero: {e}", file=sys.stderr)
        sys.exit(2)
    print(json.dumps(result, indent=2))
    sys.exit(code)


if __name__ == "__main__":
    main()

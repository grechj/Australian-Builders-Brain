"""Check the Xero and Bunnings clients against stand-in servers on this computer.

Usage:
    python tools/test_integrations.py

The stand-in Xero keeps Xero's rules: PKCE sign-in, refresh tokens that work
once, sales numbers that are unique and bill numbers that aren't, and one type
of record per request (found on a real Demo Company, 25/12/2026).
It shows the brain keeps its promises (drafts only, nothing without the
preview's code, no duplicates). It can't show that the real services agree.
"""

import base64
import contextlib
import copy
import hashlib
import io
import json
import os
import stat
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlencode, urlparse

ROOT = Path(__file__).resolve().parent.parent
LEDGER, ACCOUNTS = str(ROOT / "examples/ledger_example.yaml"), str(ROOT / "examples/accounts_example.yaml")
sys.path.insert(0, str(ROOT / "tools"))
import bunnings  # noqa: E402
import keys  # noqa: E402
import xero  # noqa: E402

failures = 0
X = {"challenge": "", "refresh": "r0", "n": 0, "records": [], "writes": [], "options": ["SB-2027-014"], "reject": "",
     "orgs": [{"tenantId": "t1", "tenantType": "ORGANISATION", "tenantName": "Demo Company (AU)"}]}


def expect(name: str, got, want=True) -> None:
    global failures
    failures += got != want
    print(f"OK   {name}" if got == want else f"FAIL {name}: got {got!r}, want {want!r}")


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self, body, code=200):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def tokens(self):
        X["n"] += 1
        X["refresh"] = f"r{X['n']}"
        self.answer({"access_token": f"a{X['n']}", "refresh_token": X["refresh"], "expires_in": 1800})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"])).decode()
        path = urlparse(self.path).path
        if path == "/bunnings/token":
            ok = parse_qs(raw)["client_secret"] == ["right"]
            return self.answer({"access_token": "b", "expires_in": 3600} if ok else {"error": "invalid_client"}, 200 if ok else 401)
        f = {k: v[0] for k, v in parse_qs(raw).items()}
        if path == "/id/revocation":
            X["revoked"] = f["token"]
            return self.answer({})
        if f.get("grant_type") == "authorization_code":
            sent = base64.urlsafe_b64encode(hashlib.sha256(f["code_verifier"].encode()).digest()).rstrip(b"=").decode()
            if sent == X["challenge"] and f["code"] == "good":
                return self.tokens()
        elif f.get("grant_type") == "refresh_token" and f["refresh_token"] == X["refresh"]:
            return self.tokens()
        self.answer({"error": "invalid_grant"}, 400)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        name = u.path.rsplit("/", 1)[1]
        if self.headers["Authorization"] != f"Bearer a{X['n']}":
            return self.answer({}, 401)
        if name == "connections":
            return self.answer(X["orgs"])
        if name == "Organisation":
            return self.answer({"Organisations": [{"Name": "Demo Company (AU)", "ShortCode": "!abc"}]})
        if name == "Accounts":
            return self.answer({"Accounts": [{"Code": c, "Name": n, "Status": "ACTIVE"} for c, n in {
                "200": "Sales", "310": "Cost of Goods Sold", "429": "General Expenses", "710": "Office Equipment",
                "625": "Retentions Receivable", "807": "Retentions Payable"}.items()]})
        if name == "TrackingCategories":
            return self.answer({"TrackingCategories": [{"Name": "Job", "Options": [{"Name": o, "Status": "ACTIVE"} for o in X["options"]]}]})
        field = "InvoiceNumber" if name == "Invoices" else "CreditNoteNumber"
        rows = [r for r in X["records"] if field in r]
        if name == "Invoices":
            rows = [r for r in rows if r[field] in q["InvoiceNumbers"].split(",")]
        else:
            rows = [r for r in rows if q["where"] == f'Type=="{r["Type"]}"']
        at = (int(q["page"]) - 1) * 100
        self.answer({name: rows[at:at + 100]})

    def do_PUT(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        X["writes"].append({"tenant": self.headers["Xero-Tenant-Id"], "body": body})
        (name, rows), = body.items()
        if len({r["Type"] for r in rows}) > 1:
            return self.answer({"ErrorNumber": 10, "Message": "A request cannot contain both ACCREC and ACCPAY invoices."}, 400)
        out = []
        for r in copy.deepcopy(rows):
            number = r.get("InvoiceNumber") or r.get("CreditNoteNumber")
            if number == X["reject"]:
                out.append({**r, "HasErrors": True, "ValidationErrors": [{"Message": "Tax type isn't valid"}]})
                continue
            net = sum(float(l["Quantity"]) * float(l["UnitAmount"]) for l in r["LineItems"])
            gst = sum(round(float(l["Quantity"]) * float(l["UnitAmount"]) * 0.1 + 1e-9, 2) for l in r["LineItems"] if l["TaxType"] in ("INPUT", "OUTPUT", "CAPEXINPUT"))
            r["InvoiceID" if name == "Invoices" else "CreditNoteID"] = f"id-{number}"
            X["records"].append(r)
            out.append({**r, "Total": round(net + gst, 2)})
        self.answer({name: out})


def run(module, *args) -> tuple:
    """Run a tool's command line here, so it talks to the stand-in: (exit code, output, errors)."""
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with mock.patch.object(sys, "argv", ["tool", *args]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            module.main()
        except SystemExit as e:
            code = e.code or 0
    return code, json.loads(out.getvalue()) if out.getvalue() else None, err.getvalue()


def browser(url: str) -> None:
    """The user's browser: something else pokes the port first, then Xero's real reply arrives."""
    q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    X["challenge"], X["scope"], X["redirect"] = q["code_challenge"], q["scope"], q["redirect_uri"]
    back = q["redirect_uri"].replace("localhost", "127.0.0.1")

    def go():
        try:
            urllib.request.urlopen(f"{back}?{urlencode({'code': 'evil', 'state': 'guess'})}")
        except urllib.error.HTTPError as e:
            X["forged"] = e.code
        urllib.request.urlopen(f"{back}?{urlencode({'code': 'good', 'state': q['state']})}")
    threading.Thread(target=go, daemon=True).start()


def test_xero(tmp: Path) -> None:
    code, _, err = run(xero, "check")
    expect("not connected: says what to do", (code, "Run setup first" in err), (2, True))
    code, r, _ = run(xero, "setup", "--client-id", "app1")
    expect("sign-in works and picks the only organisation", (code, r["organisation"]), (0, "Demo Company (AU)"))
    expect("a forged reply is ignored", X["forged"], 400)
    expect("asks for the least access", X["scope"], "offline_access accounting.invoices accounting.settings.read")
    expect("the sign-in is readable by its owner only", stat.S_IMODE(keys.location().stat().st_mode), 0o600)

    send = ("send", LEDGER, "--accounts", ACCOUNTS)
    code, r, _ = run(xero, *send)
    total = r["create"]
    expect("preview sends nothing", (code, r["nothing_sent_yet"], X["writes"]), (0, True, []))
    shown = {w["number"]: w["total_inc_gst"] for w in r["would_create_as_drafts"]}
    expect("preview totals, by hand", (shown["INV-003"], shown["CE-2291"], shown["HTS-CR-881"]), ("100696.00", "7040.00", "352.00"))
    retention = [l for w in r["would_create_as_drafts"] for l in w["lines"] if "807" in l]
    expect("preview names each account, so a wrong code stands out", "account 807 Retentions Payable" in retention[0])
    expect("and the job each line is tagged to", retention[0].endswith(", Job SB-2027-014"))
    code, _, err = run(xero, *send, "--confirm", "0000000000")
    expect("a wrong code sends nothing", (code, "Nothing was sent" in err, X["writes"]), (2, True, []))
    changed = tmp / "ledger.yaml"
    changed.write_text(Path(LEDGER).read_text().replace("amount: 6400.00", "amount: 64000.00"))
    code, _, _ = run(xero, "send", str(changed), "--accounts", ACCOUNTS, "--confirm", r["confirm"])
    expect("a figure changed after the preview sends nothing", (code, X["writes"]), (2, []))

    X["options"] = ["B-2027-014"]      # a real slip, from the Demo Company test
    code, bad, _ = run(xero, *send)
    expect("a mistyped job shows what Xero has", "it has B-2027-014" in bad["problems"][0])
    X["options"] = []
    code, bad, _ = run(xero, *send)
    expect("a missing job in Xero is a problem, with no code", (code, bad["confirm"], "no tracking category" in bad["problems"][0]), (1, None, True))
    code, bad, _ = run(xero, *send, "--no-tracking")
    expect("unless tracking is left off", (code, bad["problems"]), (0, []))
    X["options"] = ["SB-2027-014"]

    saved = keys.load("xero")
    keys.save("xero", {**saved, "expires": 0})
    code, r, _ = run(xero, *send, "--confirm", r["confirm"])
    expect("an expired sign-in renews, and the drafts are made", (code, len(r["created_as_drafts"]), r["failed"]), (0, total, []))
    expect("the new refresh token is kept", keys.load("xero")["refresh_token"], X["refresh"])
    expect("Xero's totals match the ledger's", [c for c in r["created_as_drafts"] if "check" in c], [])
    links = {c["number"]: c["open"] for c in r["created_as_drafts"]}
    expect("each draft says where to open it", (links["INV-003"], links["HTS-CR-881"]),
           ("https://go.xero.com/organisationlogin/default.aspx?shortcode=!abc&redirecturl=/AccountsReceivable/Edit.aspx?InvoiceID=id-INV-003",
            "In Xero's Draft list for bills (Purchases)"))
    sent = [x for w in X["writes"] for rows in w["body"].values() for x in rows]
    expect("every one is a draft, to the right organisation", ({x["Status"] for x in sent}, {w["tenant"] for w in X["writes"]}), ({"DRAFT"}, {"t1"}))
    credit = [x for x in sent if x.get("CreditNoteNumber") == "HTS-CR-881"][0]
    expect("a supplier credit is a credit note with positive amounts", (credit["Type"], credit["LineItems"][0]["UnitAmount"]), ("ACCPAYCREDIT", "320.00"))

    code, r, _ = run(xero, *send)
    expect("sending again finds them all there", (r["create"], len(r["already_in_xero"]), r["confirm"]), (0, total, None))

    for x in X["records"]:
        if x.get("InvoiceNumber") == "CE-2291":
            x["Contact"]["Name"] = "Someone Else"
    code, r, _ = run(xero, *send, "--only", "CE-2291")
    expect("same bill number from another supplier: allowed, with a warning", (r["create"], "Someone Else" in " ".join(r["warnings"])), (1, True))
    X["reject"] = "CE-2291"
    code, r, _ = run(xero, *send, "--only", "CE-2291", "--confirm", r["confirm"])
    expect("a refusal is reported, not hidden", (code, r["created_as_drafts"], "Tax type isn't valid" in r["failed"][0]), (1, [], True))
    code, _, err = run(xero, *send, "--only", "NOPE")
    expect("a number that isn't in the ledger is refused", (code, "Not in the ledger" in err), (2, True))

    odd = {"number": "Q1", "reference": "", "date_iso": "2026-10-01", "due_iso": "2026-10-01", "contact": {"name": "A"},
           "lines": [{"description": "3 for $100", "quantity": "3", "unit_amount_ex_gst": "33.33", "amount_ex_gst": "100.00",
                      "account_code": "310", "tax_code": "INPUT", "tracking": None}]}
    line = xero.draft({"type": "bill"}, odd, True)["LineItems"][0]
    expect("a rounded unit price doesn't lose a cent", (line["Quantity"], line["UnitAmount"]), ("1", "100.00"))

    X["orgs"].append({"tenantId": "t2", "tenantType": "ORGANISATION", "tenantName": "Real Pty Ltd"})
    code, r, _ = run(xero, "setup", "--client-id", "app1")
    expect("two organisations: asks which", r["choose_one"], ["Demo Company (AU)", "Real Pty Ltd"])
    code, _, err = run(xero, *send)
    expect("and does nothing until told", (code, "Pick one" in err), (2, True))
    run(xero, "use", "Real Pty Ltd")
    expect("then uses that one", keys.load("xero")["tenant_id"], "t2")
    code, r, _ = run(xero, "disconnect")
    expect("disconnect signs out and forgets", (code, X["revoked"], keys.load("xero")), (0, X["refresh"], {}))


def test_bunnings() -> None:
    def setup(secret: str, env: str = "live"):
        bunnings._token.clear()
        with mock.patch("builtins.input", side_effect=[env, "id1"]), mock.patch("getpass.getpass", return_value=secret), \
                mock.patch.object(sys.stdin, "isatty", return_value=True, create=True):
            return run(bunnings, "setup")

    code, _, err = run(bunnings, "check")
    expect("no keys: points to setup", (code, "setup" in err), (2, True))
    with mock.patch.object(sys, "stdin", io.StringIO("")):
        code, _, err = run(bunnings, "setup")
    expect("setup won't take a secret through a chat", (code, "yourself in a terminal" in err), (2, True))
    code, _, _ = setup("wrong")
    expect("keys that don't work aren't saved", (code, keys.load("bunnings")), (2, {}))
    code, r, _ = setup("right")
    expect("keys that work are saved", (code, r["ok"], keys.load("bunnings")["client_id"]), (0, True, "id1"))
    expect("the secret is never printed", "right" in json.dumps(r), False)
    setup("wrong")
    expect("a bad replacement keeps the good keys", keys.load("bunnings")["client_secret"], "right")
    bunnings._token.clear()
    expect("saved keys are used", run(bunnings, "check")[0], 0)
    bunnings._token.clear()
    with mock.patch.dict(os.environ, {"BUNNINGS_CLIENT_ID": "x", "BUNNINGS_CLIENT_SECRET": "wrong"}):
        expect("environment variables win", run(bunnings, "check")[0], 2)
    expect("sandbox prices are called made up", "made up" in setup("right", "sandbox")[2])
    run(bunnings, "forget")
    expect("forget deletes them", keys.load("bunnings"), {})


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    clean = {k: v for k, v in os.environ.items() if not k.startswith("BUNNINGS_")}
    with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {**clean, "ABB_KEYS_FILE": f"{t}/k/keys.json"}, clear=True), \
            mock.patch.multiple(xero, IDENTITY=f"{base}/id", API=base), mock.patch("webbrowser.open", browser), \
            mock.patch.dict(bunnings.ENVIRONMENTS, {k: {**v, "token": f"{base}/bunnings/token"} for k, v in bunnings.ENVIRONMENTS.items()}):
        test_xero(Path(t))
        test_bunnings()
    print(f"\n{'all integration checks passed' if not failures else f'{failures} failed'}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()

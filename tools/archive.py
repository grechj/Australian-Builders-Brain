"""Past jobs: find the user's cloud drive, look through their old paperwork, and learn what they charge and pay.

Usage (in the jobs folder):
    python tools/archive.py find                          # Dropbox, Google Drive, OneDrive, iCloud Drive and Box folders on this computer
    python tools/archive.py link  "~/Dropbox/Old Jobs"    # remember a folder of past jobs (--remove to forget it)
    python tools/archive.py scan                          # list what's in it, by name only, and pick a few to read
    python tools/archive.py read  FILE [FILE ...]         # the words and figures in Word, Excel and PDF files
    python tools/archive.py add   record.json             # keep what was read off a quote, invoice or bill, after checking it adds up
    python tools/archive.py rates [--as-at DD/MM/YYYY]    # what they charge, what they pay, what past jobs left

The archive is only ever read: nothing in it is changed, moved or deleted.
A cloud drive is used through the folder its own app keeps on this computer,
so there are no logins here. What's learned goes in the jobs folder:

    archive/index.csv      every file found, by type
    archive/records.json   what was read off each document
    my_rates.csv           the rates, for quoting (ex GST)
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import re
import sys
from collections import Counter
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import compute  # noqa: E402
import finance  # noqa: E402

_spec = importlib.util.spec_from_file_location("builder_maths", ROOT / "brain/references/computations/builder_maths.py")
builder_maths = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(builder_maths)

MAX_FILES = 50_000
MAX_CHARS = 8_000
READABLE = {".docx", ".xlsx", ".xlsm", ".pdf", ".csv", ".txt"}
PICTURES = {".png", ".jpg", ".jpeg", ".heic", ".webp", ".tif", ".tiff"}
OLD_OFFICE = {".doc", ".xls", ".numbers", ".pages"}
GOOGLE = {".gdoc", ".gsheet"}  # links to Google Docs and Sheets: the words are only online
# First match wins, on the file's name and then on its folders' names.
KINDS = [("price list", r"price ?list|rate ?card|schedule of rates|my rates|charge ?out"),
         ("letterhead", r"letter ?head|logo|template|branding|business card"),
         ("variation", r"variations?|vars?|vo|change orders?|change requests?"),
         ("claim", r"claims?|progress payments?"),
         ("quote", r"quotes?|quotations?|estimates?|tenders?|proposals?|pricing"),
         ("invoice or bill", r"invoices?|inv|bills?|tax invoices?|receipts?|statements?|purchases?"),
         ("contract", r"contracts?|agreements?|subcontracts?|scope"),
         ("plans", r"plans?|drawings?|dwg|elevations?"),
         ("safety", r"swms|safety|whs|ohs|induction")]
SHORTLIST = {"price list": 3, "letterhead": 4, "quote": 8, "invoice or bill": 10, "variation": 3, "claim": 3}
LINE_KINDS = ("labour", "materials", "subcontract", "plant", "other")
TOLERANCE = Decimal("0.05")


# ------------------------------------------------------------------ cloud drives

def find(home: Path | None = None) -> dict:
    home = home or Path.home()
    names = {"dropbox": "Dropbox", "googledrive": "Google Drive", "google drive": "Google Drive", "my drive": "Google Drive",
             "onedrive": "OneDrive", "box": "Box", "sharepoint": "SharePoint"}
    places = []
    cloud = home / "Library" / "CloudStorage"
    try:
        places += sorted(cloud.iterdir()) if cloud.is_dir() else []
    except PermissionError:
        places.append(cloud)
    places += [p for p in sorted(home.iterdir()) if p.name.lower().startswith(tuple(names))]
    icloud = home / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
    if icloud.exists():
        places.append(icloud)
    found, seen = [], set()
    for p in places:
        if p.name.startswith(".") or not p.is_dir() or p.resolve() in seen:
            continue
        seen.add(p.resolve())
        service = "iCloud Drive" if p == icloud else next((v for k, v in names.items() if p.name.lower().startswith(k)), p.name)
        try:
            next(p.iterdir(), None)
            ok = True
        except PermissionError:
            ok = False
        found.append({"service": service, "folder": str(p), "can_read": ok})
    return {"drives": found, "blocked": [f["service"] for f in found if not f["can_read"]]}


def _profile(folder: Path) -> tuple[Path, str, dict]:
    path = folder / "profile.yaml"
    if not path.exists():
        raise SystemExit("No profile.yaml here yet: run setup first")
    text = path.read_text()
    return path, text, yaml.safe_load(text) or {}


def link(folder: Path, target: Path, remove: bool) -> dict:
    path, text, prof = _profile(folder)
    target = target.expanduser().resolve()
    linked = [x for x in prof.get("archive") or [] if x != str(target)]
    if not remove:
        if not target.is_dir():
            raise SystemExit(f"There's no folder at {target}")
        if target == folder.resolve() or folder.resolve() in target.parents and target.name in ("archive", "templates", "out", "inbox"):
            raise SystemExit("That's the jobs folder itself: choose the folder that holds the old jobs")
        linked.append(str(target))
    prof["archive"] = linked
    head = "".join(line + "\n" for line in text.splitlines() if line.startswith("#"))
    finance.save_text(path, head + yaml.safe_dump(prof, sort_keys=False, allow_unicode=True))
    return {"archive": linked}


# ------------------------------------------------------------------ looking through it

def kind_of(rel: Path) -> str:
    words = [re.sub(r"[^a-z0-9]+", " ", re.sub(r"([a-z])([A-Z])", r"\1 \2", x).lower()) for x in (rel.stem, " ".join(rel.parts[:-1]))]
    for text in words:
        for kind, pattern in KINDS:
            if re.search(rf"\b({pattern})\b|\binv\d", text) if kind == "invoice or bill" else re.search(rf"\b({pattern})\b", text):
                return kind
    return "photo" if rel.suffix.lower() in PICTURES else "other"


def scan(folder: Path, roots: list[Path] | None = None) -> dict:
    """What's there, from names, dates and sizes only. Nothing is opened, so nothing downloads."""
    _, _, prof = _profile(folder)
    roots = roots or [Path(x) for x in prof.get("archive") or []]
    if not roots:
        raise SystemExit("No past jobs folder linked yet: run `archive.py link` first")
    rows, problems, stopped = [], [], False
    jobs_folder = folder.resolve()
    for root in roots:
        if not root.is_dir():
            problems.append(f"{root} isn't there now: is the drive's app running and signed in?")
            continue
        for at, dirs, files in os.walk(root, onerror=lambda e: problems.append(f"can't open {e.filename}: {e.strerror}")):
            here = Path(at)
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and (here / d).resolve() != jobs_folder)
            for name in files:
                p = here / name
                ext = p.suffix.lower()
                if name.startswith((".", "~$")) or ext not in READABLE | PICTURES | OLD_OFFICE | GOOGLE:
                    continue
                if len(rows) >= MAX_FILES:
                    stopped = True
                    break
                try:
                    st = p.stat()
                except OSError:
                    continue
                rel = p.relative_to(root)
                rows.append({"file": str(p), "kind": kind_of(rel), "modified": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d"),
                             "size_kb": round(st.st_size / 1024, 1), "job_folder": rel.parts[0] if len(rel.parts) > 1 else "",
                             "online_only": "yes" if st.st_size and getattr(st, "st_blocks", 1) == 0 else ""})
            if stopped:
                break
    rows.sort(key=lambda r: r["modified"], reverse=True)
    out = folder / "archive"
    out.mkdir(exist_ok=True)
    with (out / "index.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["file", "kind", "modified", "size_kb", "job_folder", "online_only"])
        w.writeheader()
        w.writerows(rows)
    done = {r["file"] for r in _records(folder)}
    shortlist = {}
    for kind, limit in SHORTLIST.items():
        per_job, picked = Counter(), []
        for r in rows:  # newest first, spread across jobs so one big job doesn't set every rate
            if r["kind"] != kind or r["file"] in done or Path(r["file"]).suffix.lower() in OLD_OFFICE | GOOGLE or per_job[r["job_folder"]] >= 2:
                continue
            per_job[r["job_folder"]] += 1
            picked.append({k: r[k] for k in ("file", "modified", "online_only")})
            if len(picked) == limit:
                break
        if picked:
            shortlist[kind] = picked
    return {"files": len(rows), "by_kind": dict(Counter(r["kind"] for r in rows)), "by_year": dict(sorted(Counter(r["modified"][:4] for r in rows).items())),
            "online_only": sum(1 for r in rows if r["online_only"]),
            "google_docs": sum(1 for r in rows if Path(r["file"]).suffix.lower() in GOOGLE),
            "old_format": sum(1 for r in rows if Path(r["file"]).suffix.lower() in OLD_OFFICE),
            "read_first": shortlist, "index": str(out / "index.csv"), "stopped_early": stopped, "problems": problems[:20]}


def read_file(path: Path) -> dict:
    kind = path.suffix.lower()
    if kind in PICTURES:
        return {"file": str(path), "look": "a picture: open it and read it yourself"}
    if kind in OLD_OFFICE:
        return {"file": str(path), "problem": "an old file type: ask the user to save it as a PDF, Word (.docx) or Excel (.xlsx) file"}
    if kind in GOOGLE:
        return {"file": str(path), "problem": "a Google Doc or Sheet, which is only online: read it with the Google Drive connector, or ask the user to download it as Word, Excel or PDF"}
    lines = []
    try:
        if kind == ".docx":
            import docx
            from docx.table import Table
            for block in docx.Document(path).iter_inner_content():
                if isinstance(block, Table):
                    for row in block.rows:
                        cells = []
                        for c in row.cells:  # a merged cell comes back once per column
                            t = " ".join(c.text.split())
                            if not cells or cells[-1] != t:
                                cells.append(t)
                        lines.append(" | ".join(cells))
                elif block.text.strip():
                    lines.append(block.text.strip())
        elif kind in (".xlsx", ".xlsm"):
            import openpyxl
            wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
            for ws in wb:
                lines.append(f"## {ws.title}")
                for row in ws.iter_rows(max_row=400, values_only=True):
                    cells = [str(v).strip() for v in row if v not in (None, "")]
                    if cells:
                        lines.append(" | ".join(cells))
            wb.close()
        elif kind == ".pdf":
            import pdfplumber
            with pdfplumber.open(path) as pdf:
                lines = [t for pg in pdf.pages[:6] if (t := pg.extract_text() or "").strip()]
            if not lines:
                return {"file": str(path), "look": "a scan with no text in it: open it and read it yourself"}
        else:
            lines = [path.read_text(errors="replace")]
    except Exception as e:  # one damaged or locked file mustn't stop the rest
        return {"file": str(path), "problem": f"couldn't be read: {str(e)[:120] or type(e).__name__}"}
    text = "\n".join(lines)
    return {"file": str(path), "text": text[:MAX_CHARS], **({"cut_short": True} if len(text) > MAX_CHARS else {})}


# ------------------------------------------------------------------ what was learned

def _records(folder: Path) -> list[dict]:
    p = folder / "archive" / "records.json"
    return json.loads(p.read_text()) if p.exists() else []


def _number(value, what: str, errors: list) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        n = Decimal(str(value).replace(",", "").replace("$", "").strip())
        if n.is_finite():
            return n
    except InvalidOperation:
        pass
    errors.append(f"{what} isn't a number: {value!r}")
    return None


def _ex(value: Decimal) -> Decimal:
    return Decimal(builder_maths.ex_gst(value)["result"]["amount_ex_gst"].replace(",", ""))


def check_record(raw: dict) -> tuple[dict, list[str], list[str]]:
    errors, warnings = [], []
    kind = raw.get("kind")
    if kind not in ("quote", "invoice", "bill"):
        errors.append("kind is quote or invoice (theirs, to a client) or bill (from a supplier or subbie)")
    try:
        if datetime.strptime(str(raw.get("date")), "%d/%m/%Y").date() > date.today():
            errors.append(f"dated in the future: {raw.get('date')}")
    except ValueError:
        errors.append(f"date must be DD/MM/YYYY, got {raw.get('date')!r}")
    if not raw.get("file"):
        errors.append("file is missing: say which document this came from")
    if raw.get("prices") not in ("ex_gst", "inc_gst"):
        errors.append("prices must be ex_gst or inc_gst: check the document, and ask if it doesn't say")
    inc = raw.get("prices") == "inc_gst"
    lines, total = [], Decimal("0")
    for i, line in enumerate(raw.get("lines") or [], 1):
        name = f"line {i} ({line.get('item', '?')})"
        qty, rate, amount = (_number(line.get(k), f"{name} {k}", errors) for k in ("qty", "rate", "amount"))
        if not line.get("item"):
            errors.append(f"line {i} has no item")
        if line.get("category") not in LINE_KINDS:
            errors.append(f"{name}: category is one of {', '.join(LINE_KINDS)}")
        if amount is None and qty is not None and rate is not None:
            amount = qty * rate
        if amount is None:
            errors.append(f"{name} needs an amount, or a qty and a rate")
            continue
        if qty is not None and rate is not None and abs(qty * rate - amount) > max(TOLERANCE, abs(amount) / 200):
            errors.append(f"{name}: {qty} x {rate} isn't {amount}: read it again")
        if rate is not None and not line.get("unit"):
            errors.append(f"{name} has a rate but no unit")
        total += amount
        lines.append({"item": " ".join(str(line.get("item", "")).split()), "category": line.get("category"), "unit": line.get("unit", ""),
                      "qty": str(qty) if qty is not None else "", "rate": str(_ex(rate) if inc else rate) if rate is not None else "",
                      "amount": str(_ex(amount) if inc else amount)})
    stated = _number(raw.get("total"), "total", errors)
    if stated is None and not errors:
        errors.append("total is missing: copy it off the document, on the same basis as the lines")
    elif stated is not None and lines and not errors and abs(stated - total) > TOLERANCE:
        errors.append(f"the lines add up to ${total:,.2f} but the document says ${stated:,.2f}: read it again (a missed line, a discount, or GST mixed in)")
    if not lines:
        warnings.append("no lines: only the total is kept")
    if kind in ("invoice", "bill") and not raw.get("job"):
        warnings.append("no job given, so it won't count towards what a job left")
    record = {"file": raw.get("file"), "kind": kind, "date": raw.get("date"), "job": raw.get("job", ""), "supplier": raw.get("supplier", ""),
              "total_ex_gst": str(_ex(stated) if inc else stated) if stated is not None else "", "lines": lines}
    return record, errors, warnings


def add(folder: Path, raws: list[dict]) -> dict:
    records, report = {r["file"]: r for r in _records(folder)}, []
    for raw in raws:
        record, errors, warnings = check_record(raw)
        if not errors:
            records[record["file"]] = record  # reading a document again replaces what was kept
        report.append({"file": raw.get("file"), "kept": not errors, "errors": errors, "warnings": warnings})
    if any(r["kept"] for r in report):
        (folder / "archive").mkdir(exist_ok=True)
        finance.save_text(folder / "archive" / "records.json", json.dumps(list(records.values()), indent=1))
    return {"kept": sum(r["kept"] for r in report), "documents_so_far": len(records), "report": report}


def _cell(text: str) -> str:
    """Words from someone else's document must not run as a formula when the file opens in Excel."""
    return "'" + text if text[:1] in "=+-@\t" and text else text


def rates(folder: Path, as_at: str) -> dict:
    records = _records(folder)
    if not records:
        raise SystemExit("Nothing read from the archive yet: run scan, read a few documents, then add them")
    receipt = compute.run("business_rates", [f"records={json.dumps(records)}", f"on_date={as_at}"])
    (folder / "archive" / "rates_receipt.json").write_text(json.dumps(receipt, indent=2))
    r = receipt["result"]
    cols = ["you", "item", "category", "unit", "latest_ex_gst", "latest_date", "typical_ex_gst", "low_ex_gst", "high_ex_gst", "times_seen", "old", "supplier", "from"]
    with (folder / "my_rates.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for you, group in (("charge", r["sell"]), ("pay", r["cost"])):
            for x in group:
                w.writerow([you, _cell(x["item"]), x["category"], _cell(x["unit"]), x["latest"], x["latest_date"], x["typical"], x["low"], x["high"],
                            x["times"], "check: over a year old" if x["old"] else "", _cell(x["supplier"]), _cell(x["from"])])
    return {"rates_file": str(folder / "my_rates.csv"), "documents": r["documents"], "labour_rate_ex_gst": r["labour_rate_ex_gst"],
            "you_charge": r["sell"][:15], "you_pay": r["cost"][:15], "past_jobs": r["jobs"],
            "note": "All ex GST. 'left' is invoices less the bills found: it leaves out the owner's own labour, overheads and any missing bill."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("find")
    p = sub.add_parser("link"); p.add_argument("target", type=Path); p.add_argument("--remove", action="store_true")
    sub.add_parser("scan")
    p = sub.add_parser("read"); p.add_argument("files", nargs="+", type=Path)
    p = sub.add_parser("add"); p.add_argument("record", type=Path, help="JSON: one record or a list of them")
    p = sub.add_parser("rates"); p.add_argument("--as-at", default=date.today().strftime("%d/%m/%Y"))
    for s in sub.choices.values():
        s.add_argument("--folder", type=Path, default=Path("."), help="the jobs folder")
    a = parser.parse_args()
    if a.cmd == "find":
        out = find()
    elif a.cmd == "link":
        out = link(a.folder, a.target, a.remove)
    elif a.cmd == "scan":
        out = scan(a.folder)
    elif a.cmd == "read":
        out = [read_file(f) for f in a.files]
    elif a.cmd == "add":
        raw = json.loads(a.record.read_text())
        out = add(a.folder, raw if isinstance(raw, list) else [raw])
    else:
        out = rates(a.folder, a.as_at)
    print(json.dumps(out, indent=2))
    if a.cmd == "add" and any(not r["kept"] for r in out["report"]):
        sys.exit(1)


if __name__ == "__main__":
    main()

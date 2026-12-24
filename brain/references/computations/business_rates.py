"""What a business charges and pays, worked out from its own past documents.

The computation behind brain/computations/business_rates.md. Agents supply
the records read off each document; they never edit this file. If it changes,
update `computation_sha256` in that page (tools/okf_lint.py reports a mismatch).

All money is Decimal, ex GST, rounded half-up to the cent.
"""

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
SELL, COST = ("quote", "invoice"), ("bill",)
UNITS = {"hr": "hour", "hrs": "hour", "hours": "hour", "h": "hour", "days": "day", "sqm": "m2", "m²": "m2", "square metre": "m2",
         "lm": "m", "lineal metre": "m", "metre": "m", "metres": "m", "cum": "m3", "m³": "m3", "ea": "each", "no": "each",
         "item": "each", "items": "each", "weeks": "week", "tonne": "t", "tonnes": "t"}


def _money(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def _date(text: str) -> date:
    return datetime.strptime(str(text), "%d/%m/%Y").date()


def _median(values: list) -> Decimal:
    v = sorted(values)
    mid = len(v) // 2
    return v[mid] if len(v) % 2 else (v[mid - 1] + v[mid]) / 2


def _unit(text: str) -> str:
    u = str(text or "").strip().lower().rstrip(".")
    return UNITS.get(u, u)


def _rates(records: list, kinds: tuple, today: date, old_after: int) -> list:
    groups = {}
    for r in records:
        if r["kind"] not in kinds:
            continue
        for line in r["lines"]:
            if line.get("rate") in (None, ""):
                continue
            item, unit = " ".join(str(line["item"]).split()), _unit(line.get("unit"))
            g = groups.setdefault((item.lower(), unit), {"item": item, "unit": unit, "category": line.get("category", ""), "seen": {}})
            # A quote and its invoice are one price, not two: count a rate once per job.
            key = (r.get("job") or r["file"], _money(Decimal(str(line["rate"]))))
            when = _date(r["date"])
            if key not in g["seen"] or when > g["seen"][key][0]:
                g["seen"][key] = (when, r["file"], r.get("supplier", ""))
    out = []
    for g in groups.values():
        prices = [rate for _, rate in g["seen"]]
        (_, latest), (when, file, supplier) = max(g["seen"].items(), key=lambda kv: (kv[1][0], kv[0][1]))
        out.append({"item": g["item"], "unit": g["unit"], "category": g["category"], "times": str(len(prices)),
                    "latest": str(latest), "latest_date": when.strftime("%d/%m/%Y"), "typical": str(_money(_median(prices))),
                    "low": str(min(prices)), "high": str(max(prices)), "old": (today - when).days > old_after,
                    "supplier": supplier, "from": file})
    return sorted(out, key=lambda x: (-int(x["times"]), x["item"].lower()))


def business_rates(records: list, on_date: str, old_after_days: Decimal) -> dict:
    """Selling rates, buying rates and past job results from documents already read.

    records: [{"file", "kind": quote|invoice|bill, "date": DD/MM/YYYY, "job", "supplier",
               "total_ex_gst", "lines": [{"item", "category", "qty", "unit", "rate", "amount"}]}]
    A job's result needs at least one invoice and one bill. It is what was invoiced
    less the bills found, so the owner's own labour and any missing bill are not in it.
    """
    today, old_after = _date(on_date), int(old_after_days)
    jobs = {}
    for r in records:
        if r.get("job") and r["kind"] in ("invoice", "bill"):
            j = jobs.setdefault(r["job"], {"invoice": [], "bill": []})
            j[r["kind"]].append(Decimal(str(r["total_ex_gst"])))
    results = []
    for name, j in jobs.items():
        invoiced, billed = _money(sum(j["invoice"], Decimal("0"))), _money(sum(j["bill"], Decimal("0")))
        if not j["invoice"] or not j["bill"] or invoiced <= 0:
            continue
        left = invoiced - billed
        results.append({"job": name, "invoiced_ex_gst": str(invoiced), "bills_ex_gst": str(billed), "left_ex_gst": str(left),
                        "left_pct": str((left / invoiced * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)),
                        "invoices": str(len(j["invoice"])), "bills": str(len(j["bill"]))})
    sell = _rates(records, SELL, today, old_after)
    labour = [s for s in sell if s["category"] == "labour" and s["unit"] == "hour"]
    newest = max(labour, key=lambda s: _date(s["latest_date"]), default=None)
    return {"result": {"on_date": today.strftime("%d/%m/%Y"), "documents": str(len(records)), "sell": sell,
                       "cost": _rates(records, COST, today, old_after), "jobs": sorted(results, key=lambda x: x["job"]),
                       "labour_rate_ex_gst": newest["latest"] if newest else ""}, "fields": {}}

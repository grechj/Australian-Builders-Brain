"""Turn a house plan into a materials estimate you can see and change.

Claude reads the drawings and writes the plan down as a small YAML file
(examples/plan_example.yaml shows the shape). This tool does the rest.

Usage:
    python tools/plan_estimate.py pages plans.pdf --out out/plan_pages              # drawings as images, plus any text in them
    python tools/plan_estimate.py pages plans.pdf --out out/plan_pages --page 3 --crop 0,0,0.5,0.5 --dpi 300
    python tools/plan_estimate.py check plan.yaml                                   # does what was read hang together?
    python tools/plan_estimate.py estimate plan.yaml --prices my_prices.csv --out out/plan
    python tools/plan_estimate.py estimate plan.yaml --prices my_prices.csv --edits plan_edits.json --out out/plan

`estimate` writes, in --out:
    estimate.html          the plan and the estimate; change materials and prices and the total follows (offline)
    estimate.csv           the estimate table
    materials_lines.json   the lines for the materials_rom computation and the Materials Estimate workbook

"Save changes" on the page downloads plan_edits.json; pass it back with
--edits to rebuild with those choices. Quantities come from
tools/plan_materials.yaml (room finishes) and the materials_takeoff
computation (framing, cladding, roof, wiring and plumbing). Prices only ever
come from the user's own price list or the page.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import price_list  # noqa: E402

_spec = importlib.util.spec_from_file_location("materials", ROOT / "brain/references/computations/materials.py")
materials_py = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(materials_py)

CATALOGUE = yaml.safe_load((ROOT / "tools/plan_materials.yaml").read_text(encoding="utf-8"))
MATERIALS, SURFACES, HOUSE, ROOM_TYPES = (CATALOGUE[k] for k in ("materials", "surfaces", "house", "room_types"))
READ = ("dimension", "scaled", "assumed")
TILE_HEIGHT_M = 2.1  # wall tiles when the plan gives neither a height nor an area


class PlanError(Exception):
    pass


# --- geometry -------------------------------------------------------------

def _number(owner: str, where: dict, key: str, default=None, minimum: float = 0.0) -> float:
    value = where.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise PlanError(f"{owner}: {key} must be a number in metres (got {value!r})")
    if value < minimum or (minimum == 0.0 and default is None and value == 0):
        raise PlanError(f"{owner}: {key} can't be {value}")
    return float(value)


def _points(owner: str, raw) -> list[list[float]]:
    try:
        pts = [[float(x), float(y)] for x, y in raw]
    except (TypeError, ValueError):
        raise PlanError(f"{owner}: the outline must be a list of [x, y] corners") from None
    if len(pts) < 3 or _area(pts) <= 0:
        raise PlanError(f"{owner}: the outline needs at least three corners and an area")
    return pts


def _edges(pts):
    return zip(pts, pts[1:] + pts[:1])


def _area(pts) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in _edges(pts))) / 2


def _perimeter(pts) -> float:
    return sum(math.dist(a, b) for a, b in _edges(pts))


def _outside_corners(pts) -> int:
    turns = [(b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
             for a, b, c in zip(pts, pts[1:] + pts[:1], pts[2:] + pts[:2])]
    return max(sum(t > 0 for t in turns), sum(t < 0 for t in turns))


def _box(pts) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


# --- reading the plan file --------------------------------------------------

def load(path: Path) -> dict:
    """Read and measure a plan file. Raises PlanError for anything that can't be estimated."""
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise PlanError(f"{path} isn't valid YAML: {e}") from None
    if not isinstance(raw, dict) or not raw.get("rooms"):
        raise PlanError(f"{path} has no rooms")
    building = raw.get("building") or {}
    outline = _points("building", building.get("outline"))
    wall_height = _number("building", building, "wall_height_m")

    rooms = {}
    for r in raw["rooms"]:
        name = str(r.get("name") or "")
        if not name or name in rooms:
            raise PlanError(f"every room needs its own name (check {name or 'the unnamed room'!r})")
        kind = r.get("type")
        if kind not in ROOM_TYPES:
            raise PlanError(f"{name}: type must be one of {', '.join(ROOM_TYPES)}")
        if r.get("read") not in READ:
            raise PlanError(f"{name}: read must say how its size was found: {', '.join(READ)}")
        if r.get("points"):
            pts = _points(name, r["points"])
        else:
            x, y = _number(name, r, "x", minimum=-math.inf), _number(name, r, "y", minimum=-math.inf)
            w, d = _number(name, r, "w"), _number(name, r, "d")
            pts = [[x, y], [x + w, y], [x + w, y + d], [x, y + d]]
        height = _number(name, r, "height_m")
        open_m = _number(name, r, "open_m", 0)
        if open_m > _perimeter(pts):
            raise PlanError(f"{name}: open_m is longer than the room's edge")
        finishes = {s: "none" for s in SURFACES}
        for source in (ROOM_TYPES[kind], r.get("finishes") or {}):
            for surface, option in source.items():
                finishes[surface] = _option(SURFACES, surface, option, name)
        if r.get("wall_tile_m2") and "wall_tiles" not in (r.get("finishes") or {}) and finishes["wall_tiles"] == "none":
            finishes["wall_tiles"] = "tile_600x300"
        rooms[name] = {"name": name, "type": kind, "read": r["read"], "points": pts, "height": height, "open": open_m,
                       "existing": bool(r.get("existing")),
                       "ceiling_m2": _number(name, r, "ceiling_m2", 0), "wall_m2": _number(name, r, "wall_m2", 0),
                       "finishes": finishes, "openings": 0.0, "doors": 0.0,
                       "tile_height": _number(name, r, "wall_tile_height_m", TILE_HEIGHT_M),
                       "tile_m2": _number(name, r, "wall_tile_m2", 0)}

    openings, outside_openings, inside_doors = [], 0.0, 0
    for i, o in enumerate(raw.get("openings") or []):
        owner = str(o.get("id") or f"opening {i + 1}")
        width, height = _number(owner, o, "width_m"), _number(owner, o, "height_m")
        where = o.get("rooms") or []
        if not 1 <= len(where) <= 2 or any(n not in rooms for n in where):
            raise PlanError(f"{owner}: rooms must name one room (outside wall) or two (between them); got {where}")
        if o.get("kind") not in ("window", "door"):
            raise PlanError(f"{owner}: kind must be window or door")
        for n in where:
            rooms[n]["openings"] += width * height
            rooms[n]["doors"] += width if o["kind"] == "door" else 0
        inside = len(where) == 2 or bool(o.get("inside"))
        if not inside and not rooms[where[0]]["existing"]:
            outside_openings += width * height
        inside_doors += inside
        openings.append({"id": owner, "kind": o["kind"], "width": width, "height": height, "rooms": where,
                         "at": o.get("at"), "along": o.get("along", "x")})

    for r in rooms.values():
        edge = _perimeter(r["points"]) - r["open"]
        r["area"] = _area(r["points"])
        r["ceiling"] = r["ceiling_m2"] or r["area"]
        r["edge"] = edge
        r["walls"] = max(0.0, (r["wall_m2"] or edge * r["height"]) - r["openings"])
        r["skirting"] = max(0.0, edge - r["doors"])
        # Tiles to part height: that share of the wall, since where each opening sits isn't recorded.
        tiled = r["tile_m2"] or r["walls"] * min(1.0, r["tile_height"] / r["height"])
        r["tiled"] = min(tiled, r["walls"])

    indoor = [r for r in rooms.values() if r["type"] != "outdoor"]
    given = _number("building", building, "inside_wall_m", 0)
    outside = _number("building", building, "outside_wall_m", 0)
    if outside and not given:
        raise PlanError("building: give inside_wall_m as well as outside_wall_m; it can't be worked out from the rooms once a side joins an existing house")
    outside = outside or _perimeter(outline)
    x0, y0, x1, y1 = _box(outline)
    house = {
        "outside_wall_m": outside, "wall_height": wall_height, "outside_openings": outside_openings,
        "outside_walls": max(0.0, outside * wall_height - outside_openings),
        "outside_corners": int(_number("building", building, "outside_corners", 0)) or _outside_corners(outline),
        # Every inside wall is the edge of two rooms; every outside wall, of one.
        "inside_wall_m": given or (sum(r["edge"] for r in indoor) - outside) / 2,
        "inside_wall_given": bool(given), "inside_doors": inside_doors,
        "inside_height": max((r["height"] for r in indoor), default=wall_height),
        "insulated_ceiling": sum(r["ceiling"] for r in indoor if r["type"] != "garage" and not r["existing"]),
        "length": max(x1 - x0, y1 - y0), "width": min(x1 - x0, y1 - y0), "roof": building.get("roof") or {}, "cladding": building.get("cladding") or {}}
    choices = {p: part["default"] for p, part in HOUSE.items()}
    for part, option in (raw.get("house") or {}).items():
        choices[part] = _option(HOUSE, part, option, "house")
    return {"job": str(raw.get("job") or "House plan"), "state": raw.get("state") or "", "source": raw.get("source") or {},
            "stated_area": raw.get("stated_floor_area_m2"), "outline": outline, "rooms": rooms, "openings": openings,
            "house": house, "choices": choices, "electrical": raw.get("electrical"), "plumbing": raw.get("plumbing"),
            "not_shown": [str(n) for n in raw.get("not_shown") or []]}


def _option(table: dict, group: str, option: str, owner: str) -> str:
    if group not in table:
        raise PlanError(f"{owner}: {group!r} isn't one of {', '.join(table)}")
    if option not in table[group]["options"]:
        raise PlanError(f"{owner}: {group} can't be {option!r}; choose from {', '.join(table[group]['options'])}")
    return option


def warnings(plan: dict) -> list[str]:
    """What a person should look at before trusting the estimate."""
    out = []
    rooms = list(plan["rooms"].values())
    indoor = [r for r in rooms if r["type"] != "outdoor"]
    total, footprint = sum(r["area"] for r in indoor if not r["existing"]), _area(plan["outline"])
    if abs(total - footprint) > 0.1 * footprint:
        out.append(f"The rooms add up to {total:.1f} m² but the building outline is {footprint:.1f} m²: a room may be missing or misread.")
    if plan["stated_area"] and abs(footprint - plan["stated_area"]) > 0.05 * plan["stated_area"]:
        out.append(f"The outline is {footprint:.1f} m² but the drawing says {plan['stated_area']} m²: check the overall dimensions and what the stated area includes.")
    for i, a in enumerate(rooms):
        for b in rooms[i + 1:]:
            if len(a["points"]) == len(b["points"]) == 4:
                (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = _box(a["points"]), _box(b["points"])
                over = max(0, min(ax1, bx1) - max(ax0, bx0)) * max(0, min(ay1, by1) - max(ay0, by0))
                if over > 0.5:
                    out.append(f"{a['name']} and {b['name']} overlap by {over:.1f} m².")
        if a["openings"] > (a["wall_m2"] or a["edge"] * a["height"]):
            out.append(f"{a['name']}: its doors and windows are bigger than its walls.")
    if plan["house"]["inside_wall_m"] < 0:
        out.append("The rooms have less wall than the building outline, so inside walls can't be worked out: check the room sizes, or give building.inside_wall_m.")
    if len(plan["outline"]) != 4:
        out.append("The building isn't a simple rectangle: the roof is estimated over its overall length and width, so check it against the roof plan.")
    for how, words in (("scaled", "measured off the drawing, not written on it"), ("assumed", "assumed")):
        names = [r["name"] for r in rooms if r["read"] == how]
        if names:
            out.append(f"Sizes {words}: {', '.join(names)}. Confirm before ordering.")
    altered = [r["name"] for r in rooms if r["existing"]]
    if altered:
        out.append(f"Altered rooms in the existing house: {', '.join(altered)}. They're priced as fully relined and refinished, so change any finish that's staying.")
    for part in ("electrical", "plumbing"):
        if not plan[part]:
            out.append(f"No {part} counts, so {part} isn't in the estimate.")
    return out


# --- quantities ---------------------------------------------------------------

def measure(room: dict, kind: str, finishes: dict) -> float:
    """How much of a room one surface covers. The page's measure() is the same rule."""
    tiled = 0.0 if finishes["wall_tiles"] == "none" else room["tiled"]
    return {"floor": room["area"], "ceiling": room["ceiling"], "walls": room["walls"], "tiled": room["tiled"],
            "painted": room["walls"] - tiled, "wet": room["area"] + tiled,
            "perimeter": room["edge"], "skirting": room["skirting"]}[kind]


def _uses(uses: dict, amount: float) -> dict[str, float]:
    return {key: amount * rate * (1 + waste / 100) for key, (rate, waste) in uses.items()}


def _takeoff_job(plan: dict, job: dict) -> dict:
    h = plan["house"]
    if job["type"] == "cladding":
        sizes = {"length_m": h["outside_wall_m"], "height_m": h["wall_height"], "openings_m2": h["outside_openings"],
                 "external_corners": h["outside_corners"], **h["cladding"]}
    elif job["type"] == "roofing":
        roof = dict(h["roof"])
        sizes = {"building_length_m": h["length"], "building_width_m": h["width"], "roof_type": roof.pop("type", "gable"), **roof}
    else:
        sizes = {"length_m": max(0.0, h["inside_wall_m"]), "height_m": h["inside_height"], "openings": h["inside_doors"]}
    return {**{k: round(v, 3) if isinstance(v, float) else v for k, v in sizes.items()}, **job}


def _takeoff_lines(prefix: str, job: dict) -> list[dict]:
    try:
        result = materials_py.materials_takeoff(job)["result"]
    except (ValueError, ArithmeticError) as e:
        raise PlanError(f"{prefix}: {e}") from None
    return [{"id": f"{prefix}/{i['key']}", "item": i["item"], "spec": i["spec"], "quantity": float(i["quantity"]),
             "unit": i["unit"], "pack": 1, "search": i["search"], "basis": i["basis"]}
            for i in result["items"] if "(for reference)" not in i["item"] and float(i["quantity"]) > 0]


def _material_line(line_id: str, key: str, quantity: float, basis: str) -> dict:
    m = MATERIALS[key]
    return {"id": line_id, "item": m["item"], "spec": m["spec"], "quantity": round(quantity, 4), "unit": m["unit"],
            "pack": m["pack"], "search": m["search"], "basis": basis}


def house_options(plan: dict) -> dict:
    """Every whole-house option worked out, so the page can switch between them offline."""
    parts = {}
    for part, spec in HOUSE.items():
        options = {}
        for key, opt in spec["options"].items():
            prefix = f"{part}/{key}"
            if "takeoff" in opt:
                skip = opt["takeoff"]["type"] == "stud_wall" and plan["house"]["inside_wall_m"] <= 0
                lines = [] if skip else _takeoff_lines(prefix, _takeoff_job(plan, opt["takeoff"]))
            else:
                amount = plan["house"][opt["measure"]] if "measure" in opt else 0
                lines = [_material_line(f"{prefix}/{m}", m, q, f"{amount:.1f} m² with waste")
                         for m, q in _uses(opt.get("uses", {}), amount).items() if q > 0]
            options[key] = {"label": opt["label"], "lines": lines}
        parts[part] = {"label": spec["label"], "options": options}
    for part, kind in (("electrical", "electrical_rough_in"), ("plumbing", "plumbing_rough_in")):
        if plan[part]:
            parts[part] = {"label": part.capitalize(), "options": {
                "none": {"label": "Not included", "lines": []},
                "rough_in": {"label": "Rough-in from the counts", "lines": _takeoff_lines(part, {**plan[part], "type": kind})}}}
    return parts


def room_lines(plan: dict) -> list[dict]:
    """Room finishes added up across the house, so packs are rounded up once."""
    totals: dict[str, float] = {}
    where: dict[str, list[str]] = {}
    for room in plan["rooms"].values():
        for surface, spec in SURFACES.items():
            option = spec["options"][room["finishes"][surface]]
            for key, q in _uses(option["uses"], measure(room, spec["measure"], room["finishes"])).items():
                if q > 0:
                    totals[key] = totals.get(key, 0.0) + q
                    if room["name"] not in where.setdefault(key, []):
                        where[key].append(room["name"])
    return [_material_line(key, key, totals[key], ", ".join(where[key])) for key in MATERIALS if key in totals]


# --- prices and totals ---------------------------------------------------------

def find_price(line: dict, prices: list[dict], max_age: int) -> dict:
    """The user's own price for a line, on the same strict match the price list tool uses."""
    best = None
    for row in prices:
        s = price_list.fit(row, line["search"])
        age = price_list.age_days(row["checked_on"])
        if s[0] >= 0.6 and (age is None or age <= max_age) and (best is None or s > best[0]):
            best = (s, row)
    if not best:
        return {}
    row = best[1]
    e = price_list.effective(row, line["unit"])
    unit = (row.get("unit") or "").strip().lower()
    per_unit = unit in {line["unit"].lower(), "m2" if line["unit"] == "m²" else line["unit"].lower().rstrip("s")}
    metres = line["unit"] == "metres" and unit in price_list.PER_METRE
    pack = float(e["pack"]) if e["pack"] != 1 or per_unit or metres else line["pack"]
    return {"price": float(e["price"]), "pack": pack, "product": row["product"], "source": row["supplier"], "priced_on": row["checked_on"]}


def add_prices(lines: list[dict], prices: list[dict], max_age: int) -> None:
    for line in lines:
        line.update({"price": None, "product": "", "source": "", "priced_on": "", **find_price(line, prices, max_age)})


def apply_edits(plan: dict, edits: dict) -> dict:
    """Put the page's saved choices into the plan; returns its line changes (price, pack, quantity)."""
    if not isinstance(edits, dict) or edits.get("job") != plan["job"]:
        raise PlanError(f"these changes were saved for {edits.get('job') if isinstance(edits, dict) else None!r}, not {plan['job']!r}")
    for name, finishes in (edits.get("rooms") or {}).items():
        if name not in plan["rooms"]:
            raise PlanError(f"the changes name a room that isn't on the plan: {name}")
        for surface, option in finishes.items():
            plan["rooms"][name]["finishes"][surface] = _option(SURFACES, surface, option, name)
    for part, option in (edits.get("house") or {}).items():
        if part in HOUSE:
            _option(HOUSE, part, option, "house")
        elif part not in ("electrical", "plumbing") or option not in ("none", "rough_in"):
            raise PlanError(f"the changes name something that isn't on the plan: {part} {option}")
        plan["choices"][part] = option
    changes = edits.get("lines") or {}
    for line_id, change in changes.items():
        for key, value in change.items():
            if key not in ("price", "pack", "quantity") or isinstance(value, bool) or not isinstance(value, (int, float)) \
                    or not math.isfinite(value) or value < 0 or (key == "pack" and value == 0):
                raise PlanError(f"{line_id}: can't use {key} = {value!r}")
    return changes


def build(plan: dict, prices: list[dict], changes: dict, max_age: int = 90) -> dict:
    parts = house_options(plan)
    for part in parts:
        plan["choices"].setdefault(part, "rough_in")
    catalogue = [_material_line(key, key, 0, "") for key in MATERIALS]
    lines = room_lines(plan) + [l for part, p in parts.items() for l in p["options"][plan["choices"][part]]["lines"]]
    add_prices(catalogue + [l for p in parts.values() for o in p["options"].values() for l in o["lines"]] + lines, prices, max_age)
    known = {l["id"] for l in catalogue} | {l["id"] for p in parts.values() for o in p["options"].values() for l in o["lines"]}
    if set(changes) - known:
        raise PlanError(f"the changes name materials that aren't in this estimate: {', '.join(sorted(set(changes) - known))}")
    for line in lines:
        change = changes.get(line["id"], {})
        line.update(change)
        if "price" in change:
            line.update({"source": "entered on the estimate page", "priced_on": ""})
    rom_lines = [{"item": f"{l['item']} ({l['spec']})" if l["spec"] else l["item"], "quantity": _text(l["quantity"]), "takeoff_unit": l["unit"],
                  "pack_size": _text(l["pack"]), "unit_price_inc_gst": "" if l["price"] is None else _text(l["price"]),
                  "product": l["product"], "source": l["source"] or "not priced", "priced_on": l["priced_on"], "search": l["search"]} for l in lines]
    rom = materials_py.materials_rom(rom_lines, materials_py.Decimal(15), materials_py.Decimal(30))["result"]
    return {"plan": plan, "parts": parts, "catalogue": catalogue, "lines": lines, "rom_lines": rom_lines, "rom": rom, "changes": changes}


def _text(x: float) -> str:
    return f"{x:.4f}".rstrip("0").rstrip(".")


def packs(line: dict) -> int:
    return int(materials_py._ceil(materials_py.Decimal(_text(line["quantity"])) / materials_py.Decimal(_text(line["pack"]))))


def page_data(est: dict, drawn: dict) -> dict:
    """What the page needs. `drawn` is the finishes as read off the plan, to compare changes with."""
    plan = est["plan"]
    return {"job": plan["job"], "state": plan["state"], "source": plan["source"], "warnings": warnings(plan), "not_shown": plan["not_shown"],
            "outline": plan["outline"], "openings": plan["openings"], "rooms": list(plan["rooms"].values()),
            "surfaces": SURFACES, "parts": est["parts"], "materials": {m["id"]: m for m in est["catalogue"]},
            "drawn": drawn, "chosen": _choices(plan), "changes": est["changes"]}


def _choices(plan: dict) -> dict:
    return {"rooms": {n: dict(r["finishes"]) for n, r in plan["rooms"].items()}, "house": dict(plan["choices"])}


# --- commands -------------------------------------------------------------------

def cmd_pages(a) -> dict:
    import pypdfium2  # comes with pdfplumber, whose own text pass takes seconds a page on CAD drawings

    crop = None
    if a.crop:
        try:
            crop = [float(v) for v in a.crop.split(",")]
        except ValueError:
            pass
        if not crop or len(crop) != 4 or not (0 <= crop[0] < crop[2] <= 1 and 0 <= crop[1] < crop[3] <= 1):
            raise PlanError("--crop is left,top,right,bottom as fractions of the page, e.g. 0,0,0.5,0.5")
    try:
        pdf = pypdfium2.PdfDocument(a.pdf.read_bytes())
    except (OSError, pypdfium2.PdfiumError) as e:
        raise PlanError(f"can't open {a.pdf}: {e}") from None
    if a.page and not 1 <= a.page <= len(pdf):
        raise PlanError(f"{a.pdf} has {len(pdf)} pages")
    a.out.mkdir(parents=True, exist_ok=True)
    written = []
    for n in [a.page] if a.page else range(1, len(pdf) + 1):
        page = pdf[n - 1]
        name, cut = f"page_{n:02d}", (0, 0, 0, 0)
        if crop:
            (w, h), (x0, y0, x1, y1) = page.get_size(), crop
            cut = (x0 * w, (1 - y1) * h, (1 - x1) * w, y0 * h)  # left, bottom, right, top
            name += "_" + "_".join(str(round(v * 100)) for v in crop)
        image = a.out / f"{name}.png"
        page.render(scale=a.dpi / 72, crop=cut).to_pil().save(str(image), format="PNG")
        text = page.get_textpage().get_text_range()
        (a.out / f"page_{n:02d}.txt").write_text(text, encoding="utf-8")
        written.append({"page": n, "image": str(image), "text_characters": len(text)})
    return {"pages": written, "note": "0 text characters means a scan: read the sizes off the image"}


def cmd_check(a) -> dict:
    plan = load(a.plan)
    h = plan["house"]
    return {"rooms": {n: {"area_m2": round(r["area"], 2), "walls_m2": round(r["walls"], 2), "read": r["read"]} for n, r in plan["rooms"].items()},
            "outline_m2": round(_area(plan["outline"]), 2), "outside_wall_m": round(h["outside_wall_m"], 2),
            "inside_wall_m": round(h["inside_wall_m"], 2), "warnings": warnings(plan)}


def cmd_estimate(a) -> dict:
    plan = load(a.plan)
    prices = price_list.read(a.prices) if a.prices else []
    for part in ("electrical", "plumbing"):
        if plan[part]:
            plan["choices"].setdefault(part, "rough_in")
    drawn = _choices(plan)
    changes = {}
    if a.edits:
        try:
            changes = apply_edits(plan, json.loads(a.edits.read_text(encoding="utf-8")))
        except json.JSONDecodeError as e:
            raise PlanError(f"{a.edits} isn't a saved changes file: {e}") from None
    est = build(plan, prices, changes, a.max_age)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "materials_lines.json").write_text(json.dumps(est["rom_lines"], indent=2, ensure_ascii=False), encoding="utf-8")
    with (a.out / "estimate.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Item", "Spec", "Quantity", "Unit", "Pack size", "Packs", "Unit price inc GST", "Total inc GST", "Product", "Source", "Priced on", "Where / how worked out"])
        for l in est["lines"]:
            n = packs(l)
            w.writerow([l["item"], l["spec"], round(l["quantity"], 2), l["unit"], l["pack"], n, "" if l["price"] is None else f"{l['price']:.2f}",
                        "" if l["price"] is None else f"{n * l['price']:.2f}", l["product"], l["source"], l["priced_on"], l["basis"]])
    template = (ROOT / "tools/plan_template.html").read_text(encoding="utf-8")
    data = json.dumps(page_data(est, drawn), ensure_ascii=False).replace("<", "\\u003c")
    (a.out / "estimate.html").write_text(template.replace("/*__DATA__*/null", data), encoding="utf-8")
    rom = est["rom"]
    return {"page": str(a.out / "estimate.html"), "total_inc_gst": rom["total_inc_gst"], "total_ex_gst": rom["total_ex_gst"],
            "rom_range_inc_gst": [rom["rom_low_inc_gst"], rom["rom_high_inc_gst"]],
            "priced": f"{len(rom['lines'])} of {len(est['lines'])} materials", "not_priced": rom["unpriced"], "warnings": warnings(plan)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pages")
    p.add_argument("pdf", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--page", type=int)
    p.add_argument("--crop", help="left,top,right,bottom as fractions of the page, to zoom in")
    p.add_argument("--dpi", type=int, default=130)
    p = sub.add_parser("check")
    p.add_argument("plan", type=Path)
    p = sub.add_parser("estimate")
    p.add_argument("plan", type=Path)
    p.add_argument("--prices", type=Path, help="the user's own price list (tools/price_list.py)")
    p.add_argument("--edits", type=Path, help="plan_edits.json saved from the page")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--max-age", type=int, default=90, help="days before a price needs re-checking")
    a = parser.parse_args()
    try:
        result = {"pages": cmd_pages, "check": cmd_check, "estimate": cmd_estimate}[a.cmd](a)
    except (PlanError, FileNotFoundError) as e:
        raise SystemExit(f"Can't do that: {e}") from None
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Tests for plan estimates (tools/plan_estimate.py and its page).

Usage:
    python tools/test_plan.py

Figures marked "by hand" were worked out from the example plan's sizes. The
page's own calculation is run with Node and must match the tool's; without
Node that part is skipped (CI has it).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import plan_estimate as pe  # noqa: E402

EXAMPLE = ROOT / "examples/plan_example.yaml"
PRICES = pe.price_list.read(ROOT / "examples/plan_prices_example.csv")
tmp = Path(tempfile.mkdtemp())
failures = 0


def check(name: str, ok: bool, detail="") -> None:
    global failures
    failures += not ok
    print(("OK   " if ok else "FAIL ") + name + (f": {detail}" if not ok else ""))


def plan_with(change=None) -> dict:
    raw = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    if change:
        change(raw)
    path = tmp / "plan.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return pe.load(path)


def refused(change) -> bool:
    try:
        plan_with(change)
    except pe.PlanError:
        return True
    return False


def estimate(edits=None, prices=PRICES, change=None) -> tuple[dict, dict]:
    plan = plan_with(change)
    for part in ("electrical", "plumbing"):
        plan["choices"].setdefault(part, "rough_in")
    drawn = pe._choices(plan)
    changes = pe.apply_edits(plan, {"job": plan["job"], **edits}) if edits else {}
    return pe.build(plan, prices, changes, max_age=10 ** 6), drawn


def line(est: dict, line_id: str) -> dict:
    return next((l for l in est["lines"] if l["id"] == line_id), {})


# Reading the plan, by hand
plan = plan_with()
bed = plan["rooms"]["Bed 1"]
check("Bed 1 floor is 4.2 x 4.0", abs(bed["area"] - 16.8) < 1e-9)
# 16.4 m x 2.4 m = 39.36, less the 1.8 x 1.2 window and the 0.82 and 0.72 x 2.04 doors
check("Bed 1 walls less its openings", abs(bed["walls"] - 34.0584) < 1e-9, bed["walls"])
check("Living leaves out its open edge", abs(plan["rooms"]["Living"]["edge"] - 19.2) < 1e-9)
# rooms' walled edges 119.6 m less 44 m outside, shared by two rooms each
check("inside walls are shared by two rooms", abs(plan["house"]["inside_wall_m"] - 37.8) < 1e-9, plan["house"]["inside_wall_m"])
check("the example's only warning is about scaled sizes", len(pe.warnings(plan)) == 1 and "Laundry, Alfresco" in pe.warnings(plan)[0], pe.warnings(plan))
ell = [[0, 0], [6, 0], [6, 2], [2, 2], [2, 5], [0, 5]]
check("an L-shape has the right area, edge and corners", (pe._area(ell), pe._perimeter(ell), pe._outside_corners(ell), pe._outside_corners(ell[::-1])) == (18, 22, 5, 5))

# Misreadings are caught
check("a missing room is flagged", any("add up to" in w for w in pe.warnings(plan_with(lambda r: (r["rooms"].pop(6), r.update(openings=[]))))))
check("a stated area that doesn't match is flagged", any("drawing says" in w for w in pe.warnings(plan_with(lambda r: r.update(stated_floor_area_m2=140)))))
check("overlapping rooms are flagged", any("overlap" in w for w in pe.warnings(plan_with(lambda r: r["rooms"][0].update(w=5.2)))))
check("no wiring counts is flagged", any("electrical" in w for w in pe.warnings(plan_with(lambda r: r.pop("electrical")))))
for name, change in {
    "sizes in words": lambda r: r["rooms"][0].update(w="4200mm"),
    "a zero size": lambda r: r["rooms"][0].update(w=0),
    "an opening in a room that isn't there": lambda r: r["openings"][0].update(rooms=["Attic"]),
    "two rooms with one name": lambda r: r["rooms"][1].update(name="Bed 1"),
    "a size with no source": lambda r: r["rooms"][0].pop("read"),
    "a finish that isn't on the list": lambda r: r["rooms"][0].update(finishes={"floor": "marble"}),
}.items():
    check(f"refuses {name}", refused(change))

# An addition: one side joins the old house, a raked ceiling, and an altered room and door in the old house
def addition(r):
    r["building"].update(outside_wall_m=30, inside_wall_m=20, outside_corners=2)
    r["rooms"][0].update(existing=True)
    r["rooms"][6].update(ceiling_m2=40, wall_m2=60)
    r["openings"][7]["inside"] = True

added = plan_with(addition)
check("the board's own cover sets how many are needed", pe._takeoff_job(plan_with(lambda r: r["building"].update(cladding={"board_cover_mm": 120})), {"type": "cladding"})["board_cover_mm"] == 120)
check("walls against the old house aren't clad", (added["house"]["outside_wall_m"], added["house"]["outside_corners"], added["house"]["inside_wall_m"]) == (30, 2, 20))
# less Bed 1's window (existing room, 2.16) and D1 (inside, 1.8768)
check("openings in old walls don't come off the cladding", abs(plan["house"]["outside_openings"] - added["house"]["outside_openings"] - 2.16 - 1.8768) < 1e-9)
check("a door through an old wall counts as an inside door", added["house"]["inside_doors"] == plan["house"]["inside_doors"] + 1)
check("a raked ceiling uses its own area", pe.measure(added["rooms"]["Living"], "ceiling", added["rooms"]["Living"]["finishes"]) == 40)
check("raked walls use their own area", abs(added["rooms"]["Living"]["walls"] - (60 - plan["rooms"]["Living"]["openings"])) < 1e-9)
check("insulation covers the raked ceiling, not the old house", abs(added["house"]["insulated_ceiling"] - (plan["house"]["insulated_ceiling"] - 16.8 - 35.36 + 40)) < 1e-9)
check("altered rooms are pointed out", any("Altered rooms" in w and "Bed 1" in w for w in pe.warnings(added)))
check("refuses an addition with no inside wall length", refused(lambda r: r["building"].update(outside_wall_m=30)))

# Quantities, by hand
est, drawn = estimate()
check("carpet: 41.88 m² of bedrooms + 10%", abs(line(est, "carpet")["quantity"] - 46.068) < 1e-6 and pe.packs(line(est, "carpet")) == 47)
check("floor tiles: 18.64 m² of wet rooms + 10%", abs(line(est, "tile_300x300")["quantity"] - 20.504) < 1e-6)
check("roof and cladding come from the takeoff", {"roof/sheet/sheets", "cladding/board/boards", "internal_walls/pine_90/studs"} <= {l["id"] for l in est["lines"]})
check("exactly four boxes doesn't round up to five", pe.packs({"quantity": 5.76, "pack": 1.44}) == 4)

# The room rates are the materials_takeoff defaults
def takeoff(**job):
    return {i["key"]: float(i["quantity"]) for i in pe.materials_py.materials_takeoff(job)["result"]["items"]}

def packs_for(uses, amount):
    return {k: pe.packs({"quantity": q, "pack": pe.MATERIALS[k]["pack"]}) for k, q in pe._uses(uses, amount).items()}

board = takeoff(type="plasterboard", area_m2=87.3)
mine = packs_for(pe.SURFACES["wall_lining"]["options"]["board_10"]["uses"], 87.3)
check("plasterboard matches the takeoff", (mine["board_10"], mine["jointing_compound"], mine["joint_tape"]) == (board["sheets"], board["compound"], board["tape"]), (mine, board))
check("plasterboard screws match the takeoff", pe._uses({"s": [14, 0]}, 87.3)["s"] <= board["screws"] < pe._uses({"s": [14, 0]}, 87.3)["s"] + 1)
for surface, option, size in (("wall_tiles", "tile_600x300", (600, 300)), ("floor", "tile_600x600", (600, 600)), ("floor", "tile_300x300", (300, 300))):
    t = takeoff(type="tiling", area_m2=37.4, tile_length_mm=size[0], tile_width_mm=size[1], box_m2=pe.MATERIALS[option]["pack"])
    mine = packs_for(pe.SURFACES[surface]["options"][option]["uses"], 37.4)
    check(f"{option} matches the takeoff", (mine[option], mine["tile_adhesive"], mine["tile_grout"]) == (t["tiles"], t["adhesive"], t["grout"]), (mine, t))
paint = takeoff(type="painting", area_m2=100)["paint"]
check("paint matches the takeoff", abs(pe._uses(pe.SURFACES["wall_finish"]["options"]["wall_paint"]["uses"], 100)["wall_paint"] - paint) < 0.011)
check("membrane matches the takeoff", takeoff(type="tiling", area_m2=10, waterproofing_m2=10)["membrane"] == pe._uses(pe.SURFACES["waterproofing"]["options"]["membrane"]["uses"], 10)["membrane"])

# Prices
check("a price per m² isn't treated as a box", line(est, "tile_600x300")["pack"] == 1 and line(est, "tile_600x300")["price"] == 30)
check("a price per box uses the box's size", line(est, "board_10")["pack"] == 2.88)
check("old prices aren't used", pe.find_price(line(est, "carpet"), [{**r, "checked_on": "01/01/2020"} for r in PRICES], 90) == {})
check("no price list means nothing is priced", estimate(prices=[])[0]["rom"]["lines"] == [])

# Changes saved from the page
EDITS = {
    "nothing changed": None,
    "tiles in the living area": {"rooms": {"Living": {"floor": "tile_600x600"}}},
    "wall tiles taken off": {"rooms": {"Bathroom": {"wall_tiles": "none"}, "Bed 2": {"floor": "none"}}},
    "brick, tiled roof, no wiring": {"house": {"cladding": "brick", "roof": "tile", "electrical": "none"}, "lines": {"cladding/brick/bricks": {"price": 1.35}}},
    "typed prices, packs and quantities": {"rooms": {"Living": {"floor": "engineered_timber"}},
                                           "lines": {"engineered_timber": {"price": 89.95, "pack": 1.8}, "carpet": {"quantity": 50.4}, "roof/sheet/sheets": {"price": 23.455}}},
}
tiled, _ = estimate(EDITS["tiles in the living area"])
# living: 38.896 m² of hybrid becomes tiles; the hybrid left is 21.12 m² + 10% = 23.232
check("a swap moves the quantity across", abs(line(tiled, "tile_600x600")["quantity"] - 38.896) < 1e-6 and abs(line(tiled, "hybrid_plank")["quantity"] - 23.232) < 1e-6)
bare, _ = estimate(EDITS["wall tiles taken off"])
check("wall behind removed tiles gets painted", line(bare, "wall_paint_washable")["quantity"] > line(est, "wall_paint_washable")["quantity"])
for name, bad in {"another job": {"job": "Smith"}, "an unknown room": {"rooms": {"Attic": {"floor": "carpet"}}}, "a made-up line": {"lines": {"gold": {"price": 1}}},
                  "a negative price": {"lines": {"carpet": {"price": -1}}}, "a zero pack": {"lines": {"carpet": {"pack": 0}}}}.items():
    try:
        estimate(bad)
        check(f"refuses changes with {name}", False)
    except pe.PlanError:
        check(f"refuses changes with {name}", True)

# The page works out the same answer
template = (ROOT / "tools/plan_template.html").read_text(encoding="utf-8")
calc = re.search(r'<script id="calc">(.*?)</script>', template, re.S).group(1)
node = shutil.which("node")
if not node:
    check("Node is available in CI to test the page", not os.environ.get("CI"))
    print("SKIP the page's own calculation (no Node here)")
else:
    script = calc + """
const d = JSON.parse(require("fs").readFileSync(0, "utf8")), e = estimate(d, d.chosen, d.changes);
console.log(JSON.stringify({ total: e.total, lines: e.lines.map(l => [l.id, l.packs, l.total]) }));"""
    for name, edits in {**EDITS, "an addition": None}.items():
        e, d = estimate(edits, change=addition if name == "an addition" else None)
        run = subprocess.run([node, "-e", script], input=json.dumps(pe.page_data(e, d)), capture_output=True, text=True, encoding="utf-8")
        got = json.loads(run.stdout) if run.returncode == 0 else {"error": run.stderr[-300:]}
        want = [[l["id"], pe.packs(l)] for l in e["lines"]]
        check(f"page agrees: {name}", got.get("total") == float(e["rom"]["total_inc_gst"]) and [g[:2] for g in got.get("lines", [])] == want,
              (got.get("total"), e["rom"]["total_inc_gst"], got.get("error")))

# Commands, start to finish
def run(*args):
    return subprocess.run([sys.executable, str(ROOT / "tools/plan_estimate.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8")

hostile = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
hostile["job"] = "</script><script>alert(1)</script>"
(tmp / "hostile.yaml").write_text(yaml.safe_dump(hostile), encoding="utf-8")
r = run("estimate", tmp / "hostile.yaml", "--out", tmp / "out")
check("estimate writes the page, table and lines", r.returncode == 0 and all((tmp / "out" / f).exists() for f in ("estimate.html", "estimate.csv", "materials_lines.json")), r.stderr)
check("text on a plan can't run as code in the page", "<script>alert" not in (tmp / "out/estimate.html").read_text(encoding="utf-8"))
r = run("pages", tmp / "missing.pdf", "--out", tmp / "pages")
check("a missing drawing is a plain message", r.returncode == 1 and "Traceback" not in r.stderr, r.stderr)
r = run("check", tmp / "missing.yaml")
check("a missing file is a plain message", r.returncode == 1 and "Traceback" not in r.stderr, r.stderr)

# A one-page PDF written by hand: reportlab doesn't run on the Mac's own Python.
drawing = b"BT /F1 14 Tf 100 500 Td (BED 1  4200 x 4000) Tj ET"
objects = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
           b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 842 595]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
           b"<</Length %d>>stream\n%s\nendstream" % (len(drawing), drawing), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
pdf, offsets = b"%PDF-1.4\n", []
for i, body in enumerate(objects, 1):
    offsets.append(len(pdf))
    pdf += b"%d 0 obj%s endobj\n" % (i, body)
xref = len(pdf)
pdf += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
(tmp / "sheet.pdf").write_bytes(pdf + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % xref)
r = run("pages", tmp / "sheet.pdf", "--out", tmp / "pages")
r2 = run("pages", tmp / "sheet.pdf", "--out", tmp / "pages", "--page", 1, "--crop", "0,0,0.5,0.5", "--dpi", 200)
check("pages gives an image and the text of each sheet", r.returncode == 0 and (tmp / "pages/page_01.png").exists() and "4200 x 4000" in (tmp / "pages/page_01.txt").read_text(), r.stderr)
check("pages can zoom in", r2.returncode == 0 and len(list((tmp / "pages").glob("*.png"))) == 2, r2.stderr)
shutil.rmtree(tmp)
sys.exit(1 if failures else 0)

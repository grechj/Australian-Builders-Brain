"""The user's own look on every document: their logo, colour and font.

Usage (in the jobs folder):
    python tools/brand.py find old_invoice.docx old_quote.pdf     # logos, colours, fonts and saves the logos it finds
    python tools/brand.py set  --logo brand/logo_1.png --colour "#1F6F43" [--font Arial]
    python tools/brand.py make                                     # ready-to-use copies of every template

`set` keeps the choice in profile.yaml (`brand`) and the logo in brand/. From
then on tools/fill_template.py puts it on every document it fills. `make`
also writes blank branded copies, with the business details filled in, for
using by hand, in templates/. Change one and it's yours: it's used from then
on instead of the brain's, and never overwritten. The brain's own templates are never changed.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
from collections import Counter
from copy import copy
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
HOUSE_COLOUR = "003366"          # the navy the templates are drawn in
HOUSE_FONTS = {"Cambria", "Calibri"}
LOGO_BOX_CM = (6.0, 2.4)         # the templates' logo space
MADE = ".made_by_the_brain.json"   # what `make` wrote, so a copy the user has changed is never replaced
LOGO_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff"}


# ------------------------------------------------------------------ colour

def clean_colour(text: str) -> str:
    c = str(text).strip().lstrip("#").upper()
    if re.fullmatch(r"[0-9A-F]{3}", c):
        c = "".join(x * 2 for x in c)
    if not re.fullmatch(r"[0-9A-F]{6}", c):
        raise SystemExit(f"{text!r} isn't a colour: use six digits, for example #1F6F43")
    return c


def contrast_with_white(colour: str) -> float:
    def part(v: int) -> float:
        s = v / 255
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = (part(int(colour[i:i + 2], 16)) for i in (0, 2, 4))
    return 1.05 / (0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05)


def readable(colour: str) -> str:
    """The same colour, darkened only as far as white text on it needs (WCAG AA, 4.5 to 1)."""
    rgb = [int(colour[i:i + 2], 16) for i in (0, 2, 4)]
    while contrast_with_white("".join(f"{v:02X}" for v in rgb)) < 4.5:
        rgb = [int(v * 0.95) for v in rgb]
    return "".join(f"{v:02X}" for v in rgb)


def is_grey(colour: str) -> bool:
    v = [int(colour[i:i + 2], 16) for i in (0, 2, 4)]
    return max(v) - min(v) < 25


def logo_colour(image) -> str | None:
    """The strongest colour in a logo that isn't black, white or grey."""
    small = image.convert("RGBA")
    small.thumbnail((120, 120))
    shades = {}  # near-identical shades counted together, so a soft edge or a JPG's speckle doesn't split the vote
    for r, g, b, a in small.getdata():
        c = f"{r:02X}{g:02X}{b:02X}"
        if a > 128 and not is_grey(c):
            shades.setdefault((r // 16, g // 16, b // 16), Counter())[c] += 1
    return max(shades.values(), key=lambda s: sum(s.values())).most_common(1)[0][0] if shades else None


# ------------------------------------------------------------------ the user's brand

def load(*starts: Path | None) -> dict | None:
    """The brand in the nearest profile.yaml at or above any of these folders."""
    for start in starts:
        if start is None:
            continue
        for folder in [start.resolve(), *start.resolve().parents][:4]:
            p = folder / "profile.yaml"
            if p.exists():
                b = (yaml.safe_load(p.read_text()) or {}).get("brand") or {}
                if not b:
                    return None
                logo = folder / b["logo"] if b.get("logo") else None
                return {**b, "logo": logo if logo and logo.exists() else None, "missing_logo": bool(logo and not logo.exists()), "folder": folder}
    return None


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def own_copy(brand: dict | None, template: Path) -> Path | None:
    """The user's copy of this template, if they've changed it since `make` wrote it."""
    folder = brand["folder"] / "templates" if brand else None
    if not folder or not (folder / MADE).exists() or not (folder / template.name).exists():
        return None
    copy_ = folder / template.name
    return copy_ if json.loads((folder / MADE).read_text()).get(template.name) != _digest(copy_) else None


def on_docx(doc, brand: dict) -> None:
    from docx.oxml.ns import qn
    from docx.shared import Cm
    from PIL import Image

    colour, font = brand.get("colour"), brand.get("font")
    roots = [doc.element, doc.styles.element]
    for s in doc.sections:
        roots += [part._element for part in (s.header, s.footer) if not part.is_linked_to_previous]
    for root in roots:
        for el in root.iter():
            if colour:
                for attr in ("fill", "val", "color"):
                    if str(el.get(qn("w:" + attr))).upper() == HOUSE_COLOUR:
                        el.set(qn("w:" + attr), colour)
            if font and el.tag == qn("w:rFonts"):
                for attr in ("ascii", "hAnsi", "cs"):
                    if el.get(qn("w:" + attr)) in HOUSE_FONTS:
                        el.set(qn("w:" + attr), font)
    if brand.get("logo"):
        with Image.open(brand["logo"]) as im:
            w, h = im.size
        scale = min(LOGO_BOX_CM[0] / w, LOGO_BOX_CM[1] / h)
        in_tables = [p for t in doc.tables[:2] for cell in t._cells for p in cell.paragraphs]
        for p in [*doc.paragraphs[:3], *in_tables]:
            if p.text.strip() == "[LOGO]":
                for r in p.runs[1:]:
                    r.text = ""
                p.runs[0].text = ""
                p.runs[0].add_picture(str(brand["logo"]), width=Cm(w * scale))
                return


def on_xlsx(wb, brand: dict) -> None:
    colour = brand.get("colour")
    if not colour:
        return
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                if c.fill.fill_type and str(c.fill.fgColor.rgb)[-6:] == HOUSE_COLOUR:
                    f = copy(c.fill)
                    f.fgColor = "FF" + colour
                    c.fill = f
                if c.font.color is not None and str(c.font.color.rgb)[-6:] == HOUSE_COLOUR:
                    f = copy(c.font)
                    f.color = "FF" + colour
                    c.font = f


# ------------------------------------------------------------------ finding it in old documents

def _docx_look(path: Path) -> tuple[list, Counter, Counter]:
    import docx
    from docx.oxml.ns import qn

    doc = docx.Document(path)
    parts = [doc.part] + [p.part for s in doc.sections for p in (s.header, s.footer)]
    images, colours, fonts, seen = [], Counter(), Counter(), set()
    for part in parts:
        for rel in part.rels.values():
            if "image" in rel.reltype and not rel.is_external and rel.target_part.partname not in seen:
                seen.add(rel.target_part.partname)
                images.append(rel.target_part.blob)
        for el in part.element.iter():
            for attr in ("fill", "val"):
                v = str(el.get(qn("w:" + attr)) or "").upper()
                if re.fullmatch(r"[0-9A-F]{6}", v):
                    colours[v] += 1
            if el.tag == qn("w:rFonts") and el.get(qn("w:ascii")):
                fonts[el.get(qn("w:ascii"))] += 1
    return images, colours, fonts


def _pdf_look(path: Path) -> tuple[list, Counter, Counter]:
    import pdfplumber
    import pypdfium2
    from pypdfium2 import raw

    images, colours, fonts = [], Counter(), Counter()
    pdf = pypdfium2.PdfDocument(path)
    try:
        for obj in pdf[0].get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE]):
            buf = io.BytesIO()
            try:
                obj.get_bitmap(render=False).to_pil().save(buf, "PNG")
            except Exception:  # an image format it can't decode: the user can still give the logo file
                continue
            images.append(buf.getvalue())
    finally:
        pdf.close()

    def add(c, n: int = 1) -> None:
        if isinstance(c, (tuple, list)) and len(c) == 3 and all(isinstance(v, (int, float)) for v in c):
            colours["".join(f"{round(max(0, min(1, v)) * 255):02X}" for v in c)] += n
    with pdfplumber.open(path) as doc:
        for r in doc.pages[0].rects:
            add(r.get("non_stroking_color"), 20)
        for ch in doc.pages[0].chars:
            add(ch.get("non_stroking_color"))
            fonts[re.sub(r"^[A-Z]{6}\+", "", ch["fontname"]).split("-")[0].split(",")[0]] += 1
    return images, colours, fonts


def find(files: list[Path], folder: Path) -> dict:
    from PIL import Image

    out = {"logos": [], "colours": [], "fonts": [], "problems": []}
    colours, fonts, seen = Counter(), Counter(), set()
    dest = folder / "brand"
    for path in files:
        kind = path.suffix.lower()
        try:
            if kind == ".docx":
                images, c, f = _docx_look(path)
            elif kind == ".pdf":
                images, c, f = _pdf_look(path)
            elif kind in LOGO_TYPES:
                images, c, f = [path.read_bytes()], Counter(), Counter()
            else:
                out["problems"].append(f"{path.name}: give a Word file, a PDF or a picture")
                continue
        except Exception as e:  # one damaged file mustn't stop the others
            out["problems"].append(f"{path.name}: couldn't be read ({str(e)[:80]})")
            continue
        colours.update(c)
        fonts.update(f)
        for blob in images:
            try:
                im = Image.open(io.BytesIO(blob))
                im.load()
            except Exception:
                continue
            w, h = im.size
            key = hash(im.convert("RGB").resize((16, 16)).tobytes())
            if min(w, h) < 40 or key in seen:
                continue
            seen.add(key)
            dest.mkdir(parents=True, exist_ok=True)
            n = 1
            while (dest / f"logo_{n}.png").exists():
                n += 1
            save_logo(im, dest / f"logo_{n}.png")
            out["logos"].append({"file": f"brand/logo_{n}.png", "from": path.name, "size": f"{w}x{h}", "main_colour": logo_colour(im) or ""})
    out["colours"] = [c for c, _ in colours.most_common(40) if not is_grey(c)][:5]
    out["fonts"] = [f for f, _ in fonts.most_common(3)]
    return out


def save_logo(im, dest: Path) -> None:
    im = im if im.mode in ("RGB", "RGBA") else im.convert("RGBA")
    im.thumbnail((1200, 1200))
    im.save(dest, "PNG")


# ------------------------------------------------------------------ setting it and making the copies

def choose(folder: Path, logo: Path | None, colour: str | None, font: str | None) -> dict:
    import finance
    from PIL import Image

    path = folder / "profile.yaml"
    if not path.exists():
        raise SystemExit("No profile.yaml here yet: run setup first")
    text = path.read_text()
    prof = yaml.safe_load(text) or {}
    brand, notes = dict(prof.get("brand") or {}), []
    if logo:
        try:
            im = Image.open(logo)
            im.load()
        except Exception:
            raise SystemExit(f"{logo} isn't a picture Word can use: give a PNG or JPG")
        (folder / "brand").mkdir(exist_ok=True)
        if min(im.size) < 150:
            notes.append(f"the logo is only {im.size[0]}x{im.size[1]} pixels, so it may print blurry: ask for the original file")
        if not colour and not brand.get("colour"):
            colour = logo_colour(im)
        save_logo(im, folder / "brand" / "logo.png")
        brand["logo"] = "brand/logo.png"
    if colour:
        asked = clean_colour(colour)
        brand["colour"] = readable(asked)
        if brand["colour"] != asked:
            notes.append(f"#{asked} is too light for white text, so headings use a darker shade, #{brand['colour']}")
    if font:
        brand["font"] = font
    prof["brand"] = brand
    head = "".join(line + "\n" for line in text.splitlines() if line.startswith("#"))
    finance.save_text(path, head + yaml.safe_dump(prof, sort_keys=False, allow_unicode=True))
    return {"brand": brand, "notes": notes}


def make(folder: Path, out: Path) -> dict:
    import fill_template

    brand = load(folder)
    if not brand:
        raise SystemExit("No brand chosen yet: run `brand.py set` first")
    prof = yaml.load((folder / "profile.yaml").read_text(), Loader=yaml.BaseLoader) or {}
    values = {k.upper(): v for k, v in (prof.get("business") or {}).items() if v}
    written, kept = [], []
    record = out / MADE
    made = json.loads(record.read_text()) if record.exists() else {}
    for src in sorted([*(ROOT / "templates/word").glob("*.docx"), *(ROOT / "templates/excel").glob("*.xlsx")]):
        dest = out / src.name
        if dest.exists() and made.get(src.name) != _digest(dest):
            kept.append(src.name)  # the user has changed this one: it's theirs
            continue
        out.mkdir(parents=True, exist_ok=True)
        if src.suffix == ".docx":
            fill_template.fill_docx(src, dest, values, {}, {}, {}, brand=brand)
        else:
            fill_template.fill_xlsx(src, dest, values, {}, brand=brand)
        made[src.name] = _digest(dest)
        written.append(src.name)
    if written:
        record.write_text(json.dumps(made))
    return {"folder": str(out), "written": len(written), "kept_because_you_changed_them": kept,
            "details_filled": sorted(k.lower() for k in values)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("find"); p.add_argument("files", nargs="+", type=Path)
    p = sub.add_parser("set"); p.add_argument("--logo", type=Path); p.add_argument("--colour"); p.add_argument("--font")
    sub.add_parser("make")
    for name in ("find", "set", "make"):
        sub.choices[name].add_argument("--folder", type=Path, default=Path("."), help="the jobs folder")
    a = parser.parse_args()
    if a.cmd == "find":
        out = find(a.files, a.folder)
    elif a.cmd == "set":
        if not (a.logo or a.colour or a.font):
            raise SystemExit("Give a --logo, a --colour or a --font")
        out = choose(a.folder, a.logo, a.colour, a.font)
    else:
        out = make(a.folder, a.folder / "templates")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()

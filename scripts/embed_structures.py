#!/usr/bin/env python3
"""Dhanvantari — embed molecular structure images + 3D conformers.

Fetches 2D PNG + 3D SDF for the quick-search drugs from PubChem PUG REST,
composites each structure onto a WHITE card (black chemistry lines must stay
visible on the dark theme), and writes js/structure-data.js so the Molecular
Structure section renders in EVERY preview — including offline/sandboxed ones.

Regenerate:  python3 scripts/embed_structures.py
"""
import base64, io, json, os, sys, time, urllib.request
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUG = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name"

DRUGS = [
    "aspirin", "paracetamol", "ibuprofen", "metformin", "atorvastatin",
    "amoxicillin", "omeprazole", "amlodipine", "cetirizine", "azithromycin",
    "salbutamol", "diclofenac",
]
ALIASES = {
    "acetaminophen": "paracetamol",
    "albuterol": "salbutamol",
    "apap": "paracetamol",
    "asa": "aspirin",
    "voltaren": "diclofenac",
}

def fetch(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Dhanvantari-embed/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception as e:
            print(f"  retry {i+1} {e}", file=sys.stderr)
            time.sleep(1.2 * (i + 1))
    return None

def white_card(png_bytes, size=420, pad=18):
    im = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    im.thumbnail((size - 2 * pad, size - 2 * pad), Image.LANCZOS)
    card = Image.new("RGB", (size, size), (255, 255, 255))
    card.paste(im, ((size - im.width) // 2, (size - im.height) // 2), im)
    out = io.BytesIO()
    card.save(out, "PNG", optimize=True)
    return out.getvalue()

PLACEHOLDER_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="420" viewBox="0 0 420 420">'
    '<rect width="420" height="420" rx="18" fill="#f8fafc"/>'
    '<g stroke="#94a3b8" stroke-width="7" stroke-linecap="round" fill="none">'
    '<path d="M150 150 L210 118 L270 150 L270 214 L210 246 L150 214 Z"/>'
    '<path d="M210 118 L210 62 M270 214 L330 246 M150 214 L92 248"/></g>'
    '<circle cx="210" cy="62" r="11" fill="#64748b"/><circle cx="330" cy="246" r="11" fill="#64748b"/>'
    '<circle cx="92" cy="248" r="11" fill="#64748b"/>'
    '<text x="210" y="322" text-anchor="middle" font-family="Arial" font-size="21" fill="#475569">'
    'Structure image unavailable offline</text>'
    '<text x="210" y="352" text-anchor="middle" font-family="Arial" font-size="16" fill="#94a3b8">'
    'open the PubChem link below the image</text></svg>'
)

def main():
    entries = {}
    for name in DRUGS:
        print(f"• {name}")
        png = fetch(f"{PUG}/{name}/PNG?record_type=2d&image_size=400x400")
        sdf = fetch(f"{PUG}/{name}/SDF?record_type=3d")
        if not png:
            print(f"  !! no PNG for {name} — skipped", file=sys.stderr)
            continue
        img = base64.b64encode(white_card(png)).decode()
        sdf_txt = sdf.decode("utf-8", "replace") if sdf else ""
        entries[name] = {
            "img": "data:image/png;base64," + img,
            "sdf": sdf_txt,
        }
        print(f"  png {len(img)//1024}KB b64 · sdf {len(sdf_txt)//1024}KB")

    js = []
    js.append("/* Dhanvantari — embedded molecular structures.")
    js.append("   2D images (white cards, offline-proof) + real 3D conformers (SDF)")
    js.append("   from PubChem PUG REST. Regenerate: python3 scripts/embed_structures.py */")
    js.append("(function () {")
    js.append("  const E = " + json.dumps(entries, ensure_ascii=False, indent=2) + ";")
    js.append("  const A = " + json.dumps(ALIASES, ensure_ascii=False) + ";")
    js.append("  const SD = {};")
    js.append("  for (const k of Object.keys(E)) SD[k] = E[k];")
    js.append("  for (const k of Object.keys(A)) if (E[A[k]]) SD[k] = E[A[k]];")
    js.append("  window.STRUCTURE_DATA = SD;")
    js.append("  window.STRUCTURE_PLACEHOLDER = \"data:image/svg+xml;utf8,\" + encodeURIComponent("
               + json.dumps(PLACEHOLDER_SVG) + ");")
    js.append("  globalThis.STRUCTURE_DATA = SD;")
    js.append("})();")
    out = os.path.join(ROOT, "js", "structure-data.js")
    with open(out, "w") as f:
        f.write("\n".join(js) + "\n")
    print(f"wrote {out} ({os.path.getsize(out)//1024} KB, {len(entries)} compounds)")

if __name__ == "__main__":
    main()

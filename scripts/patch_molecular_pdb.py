#!/usr/bin/env python3
"""patch_molecular_pdb.py — replace the auto-picked PDB blocks in
js/molecular-data.js with hand-verified (structure, ligand) assignments.
Every HET code below was confirmed against the RCSB chemical dictionary.
Contacts are computed from the experimental coordinates (protein + RNA).
"""
import gzip, json, re, sys, time, urllib.request

UA = {"User-Agent": "Dhanvantari-build/1.0"}

def get(url, timeout=45, retries=2):
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            if i == retries:
                print("  !!", url[:80], e, file=sys.stderr); return None
            time.sleep(2)

RNA = {"A", "C", "G", "U", "PSU", "OMG", "OMU", "5MU", "M2G", "7MG", "H2U",
       "4SU", "OMC", "UR3", "MA6", "2MG", "5MC", "OMY", "OMZ", "RSQ", "G46"}

# drug → (pdbid, het, label, note, extra_hets_for_contacts)
CURATED = {
    "aspirin": ("3N8Y", "OAS",
        "Human COX-1, aspirin-acetylated (Ser530)",
        "OAS = O-acetylated serine-530 — aspirin's covalent acetyl mark, captured on "
        "X-ray. Channel contacts computed for the mark (OAS) and for diclofenac (DIF) "
        "occupying the same COX channel.", ["DIF"]),
    "ibuprofen": ("1EQG", "IBP",
        "Ovine COX-1 · ibuprofen",
        "Ovine ortholog of human PTGS1 (96% identical active site) — classic "
        "ibuprofen–COX complex.", []),
    "diclofenac": ("3N8Y", "DIF",
        "Human COX-1 · diclofenac",
        "Diclofenac in the COX-1 channel of an aspirin-acetylated enzyme "
        "(background modification, drug contacts computed for DIF).", []),
    "warfarin": ("1OG5", "SWF",
        "Human CYP2C9 · S-warfarin",
        "The clinically relevant enantiomer (S-warfarin, the more potent one) "
        "inside human CYP2C9.", []),
    "atorvastatin": ("1HWK", "117",
        "Human HMGCR · atorvastatin",
        "Atorvastatin in the catalytic portion of human HMG-CoA reductase "
        "(the statin binding site).", ["ADP"]),
    "simvastatin": ("1HW9", "SIM",
        "Human HMGCR · simvastatin acid",
        "Simvastatin acid (active form) in human HMG-CoA reductase.", []),
    "amlodipine": ("7JPX", "6UB",
        "Cav1.1 channel · amlodipine (cryo-EM)",
        "Rabbit Cav1.1 — the solved L-type channel captured with amlodipine; "
        "human vascular target is the closely related Cav1.2 (CACNA1C).", []),
    "azithromycin": ("8E42", "ZIT",
        "E. coli 50S ribosome · azithromycin (cryo-EM)",
        "Azithromycin lodged in the 23S rRNA peptidyl-transferase centre of the "
        "bacterial 50S subunit — contacts are RNA nucleotides.", []),
    "cetirizine": ("5DQF", "CZE",
        "Serum albumin · cetirizine (transport)",
        "Albumin–cetirizine complex = how the drug travels in blood (PK binding), "
        "not the H1 target — no HRH1–cetirizine structure is solved yet.", []),
    "clopidogrel": ("4PXZ", None,
        "Human P2Y12 receptor · native agonist 2MeSADP",
        "Clopidogrel is a prodrug: its active metabolite covalently locks Cys97 "
        "of P2Y12 and no co-crystal exists. This is the human receptor with its "
        "natural agonist — the binding pocket that gets disabled.", []),
    "metformin": (None, None, "",
        "No solved complex with a human target: metformin's main action "
        "(mitochondrial complex I inhibition) has no small-molecule co-crystal; "
        "AMPK activation is indirect.", []),
    "paracetamol": (None, None, "",
        "Paracetamol has no single dominant crystallographic target — central "
        "COX inhibition plus endocannabinoid/TRPV1 pathways are proposed.", []),
    "omeprazole": (None, None, "",
        "Prodrug: activated in the acid canals of the parietal cell, then "
        "covalently locks Cys813/Cys892 of the gastric H+/K+-ATPase — no "
        "omeprazole–pump co-crystal is deposited.", []),
}

def contacts(pdbid, het_codes, cutoff2=16.0):
    raw = get(f"https://files.rcsb.org/download/{pdbid}.pdb.gz")
    if not raw: return []
    try: txt = gzip.decompress(raw).decode("utf-8", "replace")
    except Exception: txt = raw.decode("utf-8", "replace")
    lig, prot, rna = [], [], []
    for line in txt.splitlines():
        if not (line.startswith("ATOM") or line.startswith("HETATM")):
            continue
        if line[16] not in (" ", "A"):
            continue
        resn = line[17:20].strip()
        try: x, y, z = float(line[30:38]), float(line[38:46]), float(line[46:54])
        except Exception: continue
        if line.startswith("HETATM") and resn in het_codes and line[21] == "A":
            lig.append((x, y, z))
        elif line.startswith("ATOM"):
            if resn in RNA:
                rna.append((resn, line[22:26].strip(), line[21], x, y, z))
            elif len(resn) == 3 and resn.isalpha() and resn[0] in "ACDEFGHIKLMNPQRSTVWY":
                prot.append((resn, line[22:26].strip(), line[21], x, y, z))
    if not lig: return []
    hits = {}
    for resn, resi, ch, x, y, z in prot + rna:
        for lx, ly, lz in lig:
            if (x - lx) ** 2 + (y - ly) ** 2 + (z - lz) ** 2 <= cutoff2:
                key = f"{resn}{resi}"
                hits[key] = hits.get(key, 0) + 1
                break
    top = sorted(hits.items(), key=lambda kv: -kv[1])
    return [k for k, _ in top[:14]]

def entry_meta(pdbid):
    b = get(f"https://data.rcsb.org/rest/v1/core/entry/{pdbid}", timeout=30)
    if not b: return {}
    d = json.loads(b)
    info = d.get("rcsb_entry_info", {})
    res = info.get("resolution_combined", [None])
    return {"id": pdbid,
            "method": (d.get("exptl") or [{}])[0].get("method", "?"),
            "resolution": res[0] if res else None,
            "title": (d.get("struct") or {}).get("title", "")}

def main():
    src = open("js/molecular-data.js").read()
    data = json.loads(re.search(r"window\.MOLECULAR_DATA = (\{.*\});\s*$", src, re.S).group(1))
    for drug, (pdbid, het, label, note, extra) in CURATED.items():
        card = data["drugs"].setdefault(drug, {})
        if not pdbid:
            card["pdb"] = None
            card["pdbNote"] = note
            print(f"{drug:12s} → (no complex) note set")
            continue
        meta = entry_meta(pdbid)
        time.sleep(0.25)
        hets = ([het] if het else []) + [e for e in extra if e]
        cs = contacts(pdbid, set(hets)) if het else []
        card["pdb"] = {"id": pdbid, "ligand": het, "label": label,
                       "method": meta.get("method", "?"),
                       "resolution": meta.get("resolution"),
                       "title": meta.get("title", ""),
                       "contacts": cs,
                       "url": f"https://www.rcsb.org/structure/{pdbid}"}
        card["pdbNote"] = note
        print(f"{drug:12s} → {pdbid}/{het} contacts={cs[:6]}")
    js = ("/* AUTO-GENERATED by scripts/build_molecular.py + patch_molecular_pdb.py — "
          f"{data.get('generated','')} */\n"
          "window.MOLECULAR_DATA = " + json.dumps(data, indent=1) + ";\n")
    open("js/molecular-data.js", "w").write(js)
    print("rewrote js/molecular-data.js", len(js), "bytes")

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""patch2_professors.py — professor-grade corrections for js/molecular-data.js

Fixes verified against primary sources (2026-12):
 1. SPECIES labels (RCSB polymer_entity organism): 3N8Y/1EQG = Ovis aries (sheep),
    1OG5/1HWK/1HW9/4PXZ = Homo sapiens, 7JPX = rabbit, 5DQF = horse, 8E42 = E. coli.
 2. Aspirin card → 1PTH "The Structural Basis of Aspirin Activity" (Loll 1995):
    salicylate contacts (ARG120/TYR355…) + 0AH probe at Ser530; related: 3N8Y
    showing the true acetyl mark (OAS on chain B — previous scan used chain A).
 3. Affinities recomputed per SPECIFIC single-accession target (ChEMBL), with
    n + range shown; ambiguous family targets flagged (previous loop matched the
    both-gene 'Cyclooxygenase' target to PTGS1 and PTGS2 alike).
"""
import gzip, json, re, sys, time, urllib.request, urllib.parse

UA = {"User-Agent": "Dhanvantari-build/1.0"}

def get(url, timeout=40, retries=2):
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            if i == retries:
                print("  !!", url[:90], e, file=sys.stderr); return None
            time.sleep(2)

def getj(url, **kw):
    b = get(url, **kw)
    if b is None: return None
    try: return json.loads(b)
    except Exception: return None

def pdb_text(pdbid):
    raw = get(f"https://files.rcsb.org/download/{pdbid}.pdb.gz")
    if not raw: return ""
    try: return gzip.decompress(raw).decode("utf-8", "replace")
    except Exception: return raw.decode("utf-8", "replace")

def contacts_from(txt, het_codes, chain=None, maxres=14):
    lig, prot = [], []
    for line in txt.splitlines():
        if not (line.startswith("ATOM") or line.startswith("HETATM")):
            continue
        if line[16] not in (" ", "A"):  # altloc
            continue
        resn = line[17:20].strip()
        try: x, y, z = float(line[30:38]), float(line[38:46]), float(line[46:54])
        except Exception: continue
        if line.startswith("HETATM") and resn in het_codes:
            if chain is None or line[21] == chain:
                lig.append((x, y, z))
        elif line.startswith("ATOM"):
            if chain is None or line[21] == chain:
                prot.append((resn, line[22:26].strip(), x, y, z))
    if not lig: return []
    hits = {}
    for resn, resi, x, y, z in prot:
        for lx, ly, lz in lig:
            if (x - lx) ** 2 + (y - ly) ** 2 + (z - lz) ** 2 <= 16.0:
                hits[f"{resn}{resi}"] = hits.get(f"{resn}{resi}", 0) + 1
                break
    return [k for k, _ in sorted(hits.items(), key=lambda kv: -kv[1])[:maxres]]

def organism(pdbid):
    d = getj(f"https://data.rcsb.org/rest/v1/core/polymer_entity/{pdbid}/1", timeout=25)
    o = (d or {}).get("rcsb_entity_source_organism") or []
    names = [x.get("ncbi_scientific_name") for x in o if x.get("ncbi_scientific_name")]
    return names[0] if names else "?"

ORG = {"1PTH": None, "3N8Y": "Ovis aries (sheep)", "1EQG": "Ovis aries (sheep)",
       "1OG5": "Homo sapiens", "1HWK": "Homo sapiens", "1HW9": "Homo sapiens",
       "7JPX": "Oryctolagus cuniculus (rabbit)", "4PXZ": "Homo sapiens",
       "5DQF": "Equus caballus (horse)", "8E42": "Escherichia coli (bacterium)"}

DRUG_CHEMBL = {"aspirin": "CHEMBL25", "ibuprofen": "CHEMBL176", "diclofenac": "CHEMBL139",
    "paracetamol": "CHEMBL112", "warfarin": "CHEMBL545", "clopidogrel": "CHEMBL1771",
    "atorvastatin": "CHEMBL656", "simvastatin": "CHEMBL1064", "amlodipine": "CHEMBL1491",
    "metformin": "CHEMBL1431", "cetirizine": "CHEMBL1000", "omeprazole": "CHEMBL1502",
    "azithromycin": "CHEMBL529"}
GENE_ACC = {"PTGS1": "P23219", "PTGS2": "P35354", "VKORC1": "Q9BQB6", "CYP2C9": "P11712",
    "CYP2C19": "P33261", "P2RY12": "Q9H244", "HMGCR": "P04035", "CACNA1C": "Q13936",
    "PRKAA1": "Q13131", "HRH1": "P35367", "ATP4A": "P20648"}

def affinity(drug, gene):
    """Prefer the SPECIFIC (single-accession) ChEMBL target over family targets."""
    acc = GENE_ACC.get(gene)
    mech = getj(f"https://www.ebi.ac.uk/chembl/api/data/mechanism.json?"
                f"molecule_chembl_id={DRUG_CHEMBL[drug]}&limit=50", timeout=30) or {}
    cands = []
    for m in mech.get("mechanisms", []):
        tid = m.get("target_chembl_id")
        t = getj(f"https://www.ebi.ac.uk/chembl/api/data/target/{tid}.json", timeout=25) or {}
        accs = [c.get("accession") for c in t.get("target_components", [])]
        if acc in accs:
            cands.append((len(accs), tid, m.get("action") or "inhibitor"))
        time.sleep(0.15)
    cands.sort()  # single-accession (specific) first
    best = None
    for n_acc, tid, action in cands:
        vals = []
        for st in ("IC50", "Ki", "Kd"):
            a = getj(f"https://www.ebi.ac.uk/chembl/api/data/activity.json?"
                     f"molecule_chembl_id={DRUG_CHEMBL[drug]}&target_chembl_id={tid}"
                     f"&standard_type={st}&limit=60", timeout=30) or {}
            vals += [float(x["pchembl_value"]) for x in a.get("activities", [])
                     if x.get("pchembl_value")]
            time.sleep(0.15)
        if vals:
            vals.sort()
            best = {"pchembl_median": vals[len(vals) // 2], "n_measurements": len(vals),
                    "pchembl_min": vals[0], "pchembl_max": vals[-1],
                    "target_chembl_id": tid, "action": action,
                    "target_specific": n_acc == 1}
            break
    return best

def main():
    src = open("js/molecular-data.js").read()
    data = json.loads(re.search(r"window\.MOLECULAR_DATA = (\{.*\});\s*$", src, re.S).group(1))

    # ---------- 1. aspirin: the canonical aspirin-activity structure ----------
    t1 = pdb_text("1PTH")
    t3 = pdb_text("3N8Y")
    sal = contacts_from(t1, {"SAL"})
    probe = contacts_from(t1, {"0AH"})
    oas = contacts_from(t3, {"OAS"}, chain="B")
    org1 = ORG["1PTH"] or organism("1PTH")
    meta1 = getj("https://data.rcsb.org/rest/v1/core/entry/1PTH", timeout=25) or {}
    res1 = ((meta1.get("rcsb_entry_info") or {}).get("resolution_combined") or [None])[0]
    method1 = ((meta1.get("exptl") or [{}])[0].get("method", "?"))

    A = data["drugs"]["aspirin"]
    A["pdb"] = {
        "id": "1PTH", "ligand": "SAL", "organism": org1,
        "label": "Ovine COX-1 · the aspirin-activity structure (salicylate + Ser530 probe)",
        "method": method1, "resolution": res1,
        "title": (meta1.get("struct") or {}).get("title", ""),
        "url": "https://www.rcsb.org/structure/1PTH",
        "contactGroups": [
            {"label": "Salicylate contacts (aspirin's leaving group & active metabolite)",
             "residues": sal},
            {"label": "Ser530 probe environment (0AH — marks aspirin's acetylation site)",
             "residues": probe},
        ],
        "related": {
            "id": "3N8Y", "organism": "Ovis aries (sheep)",
            "label": "3N8Y — the acetyl mark itself: O-acetyl-Ser530 (chain B)",
            "url": "https://www.rcsb.org/structure/3N8Y",
            "contactGroups": [
                {"label": "Acetyl-mark environment (OAS530, chain B)", "residues": oas},
            ],
        },
    }
    A["pdbNote"] = (
        "Loll, Picot & Garavito (Nat Struct Biol 1995) solved this 'structural basis of "
        "aspirin activity' complex: salicylate — aspirin's leaving group and active "
        "metabolite — sits in the COX channel with its carboxylate salt-bridged to ARG120 "
        "(contacts computed here from the deposited coordinates), while a covalent probe "
        "marks Ser530, the residue aspirin acetylates. The acetyl mark itself is directly "
        "visible in the related structure 3N8Y (O-acetyl-Ser530, chain B). Crystallised "
        "ovine COX-1 (sheep) — the classic ortholog; the human PTGS1 channel residues are "
        "identical at these positions. Aspirin itself has departed after transferring its "
        "acetyl group, which is why no aspirin molecule appears in either crystal.")
    print(f"aspirin → 1PTH/{org1} SAL={sal[:6]} 0AH={probe[:6]} | related 3N8Y OAS={oas[:6]}")

    # ---------- 2. species labels + grouped contacts for the rest ----------
    for drug in data["drugs"]:
        p = data["drugs"][drug].get("pdb")
        if not p or p.get("id") == "1PTH":
            continue
        org = p.get("organism") or ORG.get(p["id"]) or "unspecified"
        if p["id"] == "3N8Y":   # diclofenac card
            p["label"] = "Ovine COX-1 · diclofenac (in the aspirin-acetylated enzyme)"
            data["drugs"][drug]["pdbNote"] = (
                "Diclofenac occupies the COX-1 channel of an enzyme whose chain B carries "
                "aspirin's O-acetyl-Ser530 mark (the crystallographic background); the "
                "listed contacts are diclofenac's own channel contacts (chain A, computed "
                "within 4 Å). Ovine ortholog of human PTGS1.")
        if p["id"] == "7JPX":
            p["label"] = "Rabbit Cav1.1 channel · amlodipine (cryo-EM)"
        if p["id"] == "5DQF":
            p["label"] = "Horse serum albumin · cetirizine (transport complex)"
        if p["id"] == "1EQG":
            p["label"] = "Ovine COX-1 · ibuprofen"
        p["organism"] = org
        print(f"{drug:12s} → {p['id']} organism={org}")

    # ---------- 3. affinities: specific targets only, with n + range ----------
    for drug, card in data["drugs"].items():
        for g in card.get("genes", []):
            aff = affinity(drug, g["symbol"])
            if aff:
                g["affinity"] = aff
                print(f"affinity {drug}/{g['symbol']}: p={aff['pchembl_median']} "
                      f"n={aff['n_measurements']} ({aff['pchembl_min']}-{aff['pchembl_max']}) "
                      f"tid={aff['target_chembl_id']} specific={aff['target_specific']}")
            else:
                g.pop("affinity", None)

    js = ("/* AUTO-GENERATED by scripts/build_molecular.py + patch_molecular_pdb.py + "
          f"patch2_professors.py — {data.get('generated','')} */\n"
          "window.MOLECULAR_DATA = " + json.dumps(data, indent=1) + ";\n")
    open("js/molecular-data.js", "w").write(js)
    print("rewrote js/molecular-data.js", len(js), "bytes")

if __name__ == "__main__":
    main()

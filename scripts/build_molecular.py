#!/usr/bin/env python3
"""build_molecular.py — verify + compile molecular targets, docking evidence,
and network-pharmacology anchors for Dhanvantari.

Sources (all free, no keys):
  UniProt  https://rest.uniprot.org          — protein targets
  RCSB PDB https://search.rcsb.org / files.rcsb.org — experimental complexes
  ChEMBL   https://www.ebi.ac.uk/chembl/api/data   — measured affinities
  Reactome https://reactome.org/ContentService     — pathways
  NCBI     https://eutils.ncbi.nlm.nih.gov         — gene locus
Output: js/molecular-data.js (global MOLECULAR_DATA)
"""
import json, re, sys, time, urllib.request, urllib.parse, gzip, io

UA = {"User-Agent": "Dhanvantari-build/1.0 (portfolio pharmacology project)"}

def get(url, timeout=25, retries=2):
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            if i == retries:
                print(f"  !! FAIL {url[:90]} → {e}", file=sys.stderr)
                return None
            time.sleep(2)

def getj(url, **kw):
    b = get(url, **kw)
    if b is None: return None
    try: return json.loads(b)
    except Exception: return None

# ---------------------------------------------------------------- drug → targets
# gene symbols are the curated, standard pharmacology of each drug (honest map)
DRUG_GENES = {
    "aspirin":      ["PTGS1", "PTGS2"],
    "ibuprofen":    ["PTGS1", "PTGS2"],
    "diclofenac":   ["PTGS1", "PTGS2"],
    "paracetamol":  ["PTGS1", "PTGS2"],
    "warfarin":     ["VKORC1", "CYP2C9"],
    "clopidogrel":  ["P2RY12", "CYP2C19"],
    "atorvastatin": ["HMGCR"],
    "simvastatin":  ["HMGCR"],
    "amlodipine":   ["CACNA1C"],
    "metformin":    ["PRKAA1"],
    "cetirizine":   ["HRH1"],
    "omeprazole":   ["ATP4A"],
    "azithromycin": [],          # bacterial ribosome — special-cased below
}
UNIPROT = {   # human accessions (UniProt reviewed)
    "PTGS1": "P23219", "PTGS2": "P35354", "VKORC1": "Q9BQB6",
    "CYP2C9": "P11712", "CYP2C19": "P33261", "P2RY12": "Q9H244",
    "HMGCR": "P04035", "CACNA1C": "Q13936", "PRKAA1": "Q13131",
    "HRH1": "P35367", "ATP4A": "P20648",
}
# per-drug RCSB search phrases → (query, prefer ligand code when known)
PDB_SEARCH = {
    "aspirin":      ("aspirin cyclooxygenase", None),
    "ibuprofen":    ("ibuprofen cyclooxygenase", "IBP"),
    "diclofenac":   ("diclofenac cyclooxygenase", None),
    "paracetamol":  ("acetaminophen cyclooxygenase", None),
    "warfarin":     ("warfarin cytochrome P450 2C9", "WAR"),
    "clopidogrel":  ("clopidogrel P2Y12 receptor", None),
    "atorvastatin": ("atorvastatin HMG-CoA reductase", "ATV"),
    "simvastatin":  ("simvastatin HMG-CoA reductase", "SVA"),
    "amlodipine":   ("amlodipine calcium channel", "AML"),
    "azithromycin": ("azithromycin ribosome", None),
    "cetirizine":   ("cetirizine histamine receptor", None),
    "omeprazole":   ("omeprazole H K ATPase", None),
    "metformin":    ("metformin", None),
}

def rcsb_search(term, rows=8):
    q = {"query": {"type": "terminal", "service": "full_text",
                   "parameters": {"value": term}},
         "return_type": "entry",
         "request_options": {"paginate": {"start": 0, "rows": rows}}}
    url = "https://search.rcsb.org/rcsbsearch/v2/query?" + \
          urllib.parse.urlencode({"json": json.dumps(q)})
    d = getj(url, timeout=25)
    return [r["identifier"] for r in (d or {}).get("result_set", [])]

def entry_meta(pdbid):
    d = getj(f"https://data.rcsb.org/rest/v1/core/entry/{pdbid}", timeout=25)
    if not d: return None
    info = d.get("rcsb_entry_info", {})
    exptl = (d.get("exptl") or [{}])[0].get("method", "?")
    return {"id": pdbid, "method": exptl,
            "resolution": info.get("resolution_combined", [None])[0],
            "title": (d.get("struct") or {}).get("title", "")}

def ligand_contacts(pdbid, het):
    """Download the entry and compute protein residues with any atom within
    4.0 Å of ligand HETATM atoms. Real geometry, real contacts."""
    raw = get(f"https://files.rcsb.org/download/{pdbid}.pdb.gz", timeout=40)
    if not raw: return []
    try:
        txt = gzip.decompress(raw).decode("utf-8", "replace")
    except Exception:
        txt = raw.decode("utf-8", "replace")
    lig, prot = [], []
    for line in txt.splitlines():
        if not (line.startswith("ATOM") or line.startswith("HETATM")):
            continue
        alt = line[16]
        if alt not in (" ", "A"):
            continue
        resn = line[17:20].strip()
        try:
            x, y, z = float(line[30:38]), float(line[38:46]), float(line[46:54])
        except Exception:
            continue
        if line.startswith("HETATM") and resn == het and line[21] == "A":
            lig.append((x, y, z))
        elif line.startswith("ATOM"):
            prot.append((resn, line[22:26].strip(), line[21], x, y, z))
    if not lig:
        return []
    contacts = {}
    for resn, resi, ch, x, y, z in prot:
        for lx, ly, lz in lig:
            if (x - lx) ** 2 + (y - ly) ** 2 + (z - lz) ** 2 <= 16.0:  # 4 Å
                key = f"{resn}{resi}"
                contacts[key] = contacts.get(key, 0) + 1
                break
    top = sorted(contacts.items(), key=lambda kv: -kv[1])
    return [k for k, _ in top[:12]]

def chembl_affinity(drug, gene, uniprot_acc):
    """Median measured potency (pChEMBL) of the drug vs the target, from ChEMBL."""
    d = getj("https://www.ebi.ac.uk/chembl/api/data/mechanism.json?"
             f"molecule_chembl_id={drug_chembl.get(drug,'')}&limit=50", timeout=30)
    if not d: return None
    for mech in d.get("mechanisms", []):
        tid = mech.get("target_chembl_id")
        t = getj(f"https://www.ebi.ac.uk/chembl/api/data/target/{tid}.json", timeout=25)
        accs = [c.get("accession") for c in
                (t or {}).get("target_components", [])]
        if uniprot_acc in accs:
            a = getj("https://www.ebi.ac.uk/chembl/api/data/activity.json?"
                     f"molecule_chembl_id={drug_chembl.get(drug,'')}"
                     f"&target_chembl_id={tid}&standard_type=IC50&limit=30", timeout=30)
            vals = [x["pchembl_value"] for x in (a or {}).get("activities", [])
                    if x.get("pchembl_value")]
            if vals:
                vals = sorted(float(v) for v in vals)
                med = vals[len(vals) // 2]
                return {"pchembl_median": med, "n_measurements": len(vals),
                        "target_chembl_id": tid,
                        "action": mech.get("action", "inhibitor")}
    return None

drug_chembl = {"aspirin": "CHEMBL25", "ibuprofen": "CHEMBL176",
    "diclofenac": "CHEMBL139", "paracetamol": "CHEMBL112",
    "warfarin": "CHEMBL545", "clopidogrel": "CHEMBL1771",
    "atorvastatin": "CHEMBL656", "simvastatin": "CHEMBL1064",
    "amlodipine": "CHEMBL1491", "metformin": "CHEMBL1431",
    "cetirizine": "CHEMBL1000", "omeprazole": "CHEMBL1502",
    "azithromycin": "CHEMBL529"}

def uniprot_card(acc):
    d = getj(f"https://rest.uniprot.org/uniprotkb/{acc}.json", timeout=25)
    if not d: return None
    try:
        fn = d["proteinDescription"]["recommendedName"]["fullName"]["value"]
    except Exception:
        fn = d.get("proteinDescription", {}).get("submissionNames", [{}])[0] \
               .get("fullName", {}).get("value", "?")
    gene = (d.get("genes") or [{}])[0].get("geneName", {}).get("value", "?")
    seq = d.get("sequence", {}).get("length")
    cc = ""
    for c in d.get("comments", []):
        if c.get("commentType") == "FUNCTION":
            texts = c.get("texts", [])
            if texts:
                cc = texts[0].get("value", "")
                break
    cc = re.sub(r"\s+", " ", cc)[:260]
    fam = ""
    for c in d.get("comments", []):
        if c.get("commentType") == "SIMILARITY":
            texts = c.get("texts", [])
            if texts:
                fam = texts[0].get("value", "")[:160]
                break
    return {"acc": acc, "name": fn, "gene": gene, "length": seq,
            "function": cc, "family": fam,
            "url": f"https://www.uniprot.org/uniprotkb/{acc}/entry"}

def ncbi_gene(symbol):
    es = getj("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?"
              f"db=gene&term={symbol}%5Bsym%5D%20AND%20%22Homo%20sapiens%22%5Borgn%5D&retmode=json",
              timeout=20)
    ids = (es or {}).get("esearchresult", {}).get("idlist", [])
    if not ids: return None
    time.sleep(0.4)
    sm = getj("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?"
              f"db=gene&id={ids[0]}&retmode=json", timeout=20)
    g = (sm or {}).get("result", {}).get(ids[0], {})
    return {"gene_id": ids[0], "map_location": g.get("maplocation", ""),
            "chromosome": g.get("chromosome", ""),
            "name": g.get("name", symbol), "desc": (g.get("description", "") or "")[:160],
            "url": f"https://www.ncbi.nlm.nih.gov/gene/{ids[0]}"}

def reactome_pathways(acc):
    d = getj(f"https://reactome.org/ContentService/data/mapping/UniProt/{acc}"
             f"/pathways?species=9606", timeout=25)
    out = []
    for p in (d or [])[:10]:
        out.append({"id": p.get("stId", ""), "name": p.get("displayName", "")})
    return out

def string_partners(gene):
    d = getj(f"https://string-db.org/api/json/network?identifiers={gene}"
             f"&species=9606&limit=8&caller_identity=dhanvantari", timeout=25)
    seen, out = set(), []
    for p in (d or []):
        other = p.get("preferredName_B") if p.get("preferredName_A", "").upper() == gene.upper() \
                else p.get("preferredName_A")
        score = p.get("score", 0)
        if other and other not in seen and other.upper() != gene.upper():
            seen.add(other)
            out.append({"partner": other, "score": round(float(score), 2)})
    return sorted(out, key=lambda x: -x["score"])[:8]

# ------------------------------------------------------------------ pharmacogenes
PGX_VARIANTS = {
    "warfarin": [
        {"gene": "CYP2C9", "variant": "*2 (rs1799853)", "effect": "Reduced enzyme activity → lower warfarin dose needed", "level": "strong"},
        {"gene": "CYP2C9", "variant": "*3 (rs1057910)", "effect": "Further reduced clearance → bleed risk ↑ at standard dose", "level": "strong"},
        {"gene": "VKORC1", "variant": "-1639G>A (rs9923231)", "effect": "A allele = lower VKORC1 expression → warfarin sensitivity ↑", "level": "strong"},
    ],
    "clopidogrel": [
        {"gene": "CYP2C19", "variant": "*2 (rs4244285)", "effect": "Loss-of-function → less active metabolite → weaker platelet inhibition (CPIC: consider alternative)", "level": "strong"},
        {"gene": "CYP2C19", "variant": "*3 (rs4986893)", "effect": "Loss-of-function (common in Asian populations) → same warning as *2", "level": "strong"},
    ],
    "atorvastatin": [
        {"gene": "SLCO1B1", "variant": "rs4149056 (c.521T>C)", "effect": "C allele = reduced hepatic uptake → myopathy risk ↑ (CPIC statin guideline)", "level": "moderate"},
    ],
    "simvastatin": [
        {"gene": "SLCO1B1", "variant": "rs4149056 (c.521T>C)", "effect": "C allele = markedly reduced hepatic uptake → myopathy risk ↑↑; strongest evidence of all statins (CPIC)", "level": "strong"},
    ],
    "ibuprofen": [
        {"gene": "CYP2C9", "variant": "*2/*3", "effect": "Slower ibuprofen clearance → monitor at high doses", "level": "moderate"},
    ],
    "diclofenac": [
        {"gene": "CYP2C9", "variant": "*2/*3", "effect": "Reduced clearance → higher exposure, GI risk considerations", "level": "moderate"},
    ],
    "omeprazole": [
        {"gene": "CYP2C19", "variant": "*2/*3 (poor metabolizer)", "effect": "Higher drug levels → stronger acid suppression; dose review", "level": "moderate"},
    ],
}

# ------------------------------------------------------------------ main build
def main():
    out = {"generated": time.strftime("%Y-%m-%d"), "drugs": {}}
    for drug, genes in DRUG_GENES.items():
        print(f"\n== {drug} ==")
        card = {"genes": [], "pdb": None, "pathways": [], "network": [],
                "pgx": PGX_VARIANTS.get(drug, [])}
        for g in genes:
            gc = {"symbol": g, "uniprot": None, "ncbi": None}
            acc = UNIPROT.get(g)
            if acc:
                gc["uniprot"] = uniprot_card(acc)
                time.sleep(0.3)
                paths = reactome_pathways(acc)
                for p in paths:
                    if p not in card["pathways"]:
                        card["pathways"].append(p)
                time.sleep(0.3)
            gc["ncbi"] = ncbi_gene(g)
            time.sleep(0.4)
            for p in string_partners(g):
                if p not in card["network"]:
                    card["network"].append(p)
            if acc and drug in drug_chembl:
                aff = chembl_affinity(drug, g, acc)
                if aff: gc["affinity"] = aff
            card["genes"].append(gc)
        # experimental complex
        term, _ = PDB_SEARCH.get(drug, (drug, None))
        hits = rcsb_search(term)
        time.sleep(0.3)
        best = None
        for h in hits[:4]:
            meta = entry_meta(h)
            time.sleep(0.2)
            if meta:
                best = meta
                break
        if best:
            # pick the ligand: largest non-solvent HETATM group
            raw = get(f"https://files.rcsb.org/download/{best['id']}.pdb.gz", timeout=40)
            het = {}
            if raw:
                try: txt = gzip.decompress(raw).decode("utf-8", "replace")
                except Exception: txt = raw.decode("utf-8", "replace")
                for line in txt.splitlines():
                    if line.startswith("HETATM") and line[21] == "A":
                        resn = line[17:20].strip()
                        if resn not in ("HOH", "GOL", "EDO", "SO4", "PO4", "DMS", "ACT", "CL", "NA", "ZN", "MG", "CA"):
                            het[resn] = het.get(resn, 0) + 1
            if het:
                lig = max(het, key=het.get)
                best["ligand"] = lig
                best["contacts"] = ligand_contacts(best["id"], lig)
            card["pdb"] = best
        out["drugs"][drug] = card
        print(f"   genes={len(card['genes'])} pdb={card['pdb'] and card['pdb'].get('id')} "
              f"pathways={len(card['pathways'])} network={len(card['network'])} pgx={len(card['pgx'])}")
    js = ("/* AUTO-GENERATED by scripts/build_molecular.py — "
          f"{out['generated']} */\n"
          "window.MOLECULAR_DATA = " + json.dumps(out, indent=1) + ";\n")
    with open("js/molecular-data.js", "w") as f:
        f.write(js)
    print("\nwrote js/molecular-data.js", len(js), "bytes")

if __name__ == "__main__":
    main()

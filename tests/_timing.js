// Timing harness: measure getDrugDossier orchestration with SIMULATED latency.
// Every request takes DELAY ms; ChEMBL name lookups miss until the LAST alias
// (worst-case walk). Run before/after pipeline changes to compare honestly.
const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");
const ROOT = "/home/user";
const DELAY = 1200;

const dom = new JSDOM(`<!DOCTYPE html><html><body></body></html>`, { pretendToBeVisual: true, url: "http://localhost/" });
const { window } = dom;
global.window = window; global.document = window.document;
if (!window.matchMedia) window.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {} });
global.requestAnimationFrame = window.requestAnimationFrame.bind(window);

const LABEL = {
  openfda: {
    generic_name: ["ASPIRIN"], brand_name: ["Bayer Aspirin"], substance_name: ["ASPIRIN"],
    manufacturer_name: ["Bayer"], route: ["ORAL"], product_type: ["HUMAN OTC DRUG"],
    pharm_class_epc: ["Nonsteroidal Anti-inflammatory Drug"], pharm_class_moa: ["Cyclooxygenase Inhibitor"],
  },
  indications_and_usage: ["Uses • for the temporary relief of minor aches and pains"],
  description: ["Aspirin (benzoic acid, 2-(acetyloxy)-) is a nonsteroidal anti-inflammatory drug."],
  dosage_and_administration: ["Directions • adults: 2 tablets every 4 hours"],
  pharmacokinetics: ["Absorption Rapidly absorbed from the gastrointestinal tract. Bioavailability 80-100%. Metabolism Liver. Half-life 15-20 minutes. Excretion Urine."],
  warnings: ["Reye's syndrome warning for children."],
};
const MOLECULE = {
  molecule_chembl_id: "CHEMBL25", pref_name: "Aspirin", molecule_type: "Small molecule",
  max_phase: "4", first_approval: "1950",
  molecule_properties: { full_molformula: "C9H8O4", full_mwt: "180.16" },
  molecule_structures: { canonical_smiles: "CC(=O)Oc1ccccc1C(=O)O" },
};
const stub = (url) => new Promise((res) => setTimeout(() => {
  const u = decodeURIComponent(String(url));
  const ok = (obj) => res({ ok: true, status: 200, json: () => Promise.resolve(obj) });
  if (u.includes("pubchem") && u.includes("property"))
    return ok({ PropertyTable: { Properties: [{ CID: 2244, Title: "Aspirin", MolecularWeight: 180.16, MolecularFormula: "C9H8O4", XLogP: 1.2, HBondDonorCount: 1, HBondAcceptorCount: 4, TPSA: 63.6, RotatableBondCount: 3, HeavyAtomCount: 13, Complexity: 212 }] } });
  if (u.includes("pubchem"))
    return ok({ InformationList: { Information: [{ CID: 2244, Synonym: ["Aspirin", "acetylsalicylic acid", "ASA", "2-acetoxybenzoic acid"] }] } });
  if (u.includes("openfda")) return ok({ results: [LABEL] });
  if (u.includes("molecule.json")) return ok({ molecules: [] });                       // exact names all miss
  if (u.includes("molecule/search.json"))
    return /[?&]q=asa(&|$)/i.test(u) ? ok({ molecules: [MOLECULE] }) : ok({ molecules: [] }); // hit on last alias only
  if (u.includes("atc_class.json"))
    return u.includes("acetylsalicylic")
      ? ok({ atc: [{ level1: "N", level1_description: "Nervous system", level2: "N02", level2_description: "Other analgesics and antipyretics", level4: "N02BA", level4_description: "Salicylic acid and derivatives", level5: "N02BA01", who_name: "acetylsalicylic acid" }] })
      : ok({ atc: [] });                                                                // hit on last name only
  if (u.includes("mechanism.json"))
    return ok({ mechanisms: [{ mechanism_of_action: "Cyclooxygenase inhibitor", target_chembl_id: "CHEMBL22", action_type: "inhibitor", references: [] }] });
  if (u.includes("/target/"))
    return ok({ target_chembl_id: "CHEMBL22", pref_name: "Cyclooxygenase", target_type: "SINGLE PROTEIN", organism: "Homo sapiens", target_components: [{ accession: "P23219", component_type: "PROTEIN", component_description: "Prostaglandin G/H synthase 1", target_component_synonyms: [{ synonym: "COX-1" }] }] });
  return ok({});
}, DELAY));
global.fetch = stub; window.fetch = stub;

for (const f of ["js/api.js"]) {
  const code = fs.readFileSync(path.join(ROOT, f), "utf8");
  (0, eval)(code.replace(/const (API) =/g, "window.$1 ="));
  global.API = window.API;
}

(async () => {
  const t0 = Date.now();
  let firstT = null;
  const d = await window.API.getDrugDossier("aspirin", () => {}, {
    onFirst: () => { firstT = Date.now() - t0; },
  });
  const t1 = Date.now();
  console.log("cold first paint:", firstT == null ? "(none)" : (firstT / 1000).toFixed(1) + "s",
    "| full report:", ((t1 - t0) / 1000).toFixed(1) + "s",
    "| chembl:", d && d.chembl ? d.chembl.id : "null",
    "| atc:", d && d.classification && d.classification.atc ? d.classification.atc.length : 0);
  const t2 = Date.now();
  const d2 = await window.API.getDrugDossier("aspirin", () => {});
  const t3 = Date.now();
  console.log("warm (repeat) dossier:", ((t3 - t2) / 1000).toFixed(2) + "s",
    "| ok:", !!(d2 && d2.displayName));
  process.exit(0);
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });

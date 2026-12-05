// Dhanvantari — end-to-end data-layer test
// Run from project root:  node tests/api.test.js [drug ...]
// Checks identity, label coverage, mechanism and provenance of merged fields.

const fs = require("fs");
const path = require("path");
const API = new Function(fs.readFileSync(path.join(__dirname, "..", "js", "api.js"), "utf8") + "\nreturn API;")();

const CLINICAL_KEYS = [
  "description", "indications", "dosage", "dosageForms", "howSupplied", "storage",
  "mechanism", "pharmacodynamics", "pharmacokinetics", "clinicalPharmacology",
  "adverseReactions", "warnings", "boxedWarning", "contraindications", "precautions",
  "overdosage", "drugInteractions", "drugFoodInteractions", "pregnancy",
  "nursingMothers", "pediatricUse", "geriatricUse", "carcinogenesis",
  "clinicalStudies", "nonclinicalToxicology",
];

(async () => {
  const drugs = process.argv.slice(2).length ? process.argv.slice(2) : ["aspirin", "metformin", "paracetamol", "salbutamol", "omeprazole", "amlodipine"];
  let totalCoverage = 0, totalDrugs = 0;

  for (const drug of drugs) {
    console.log(`\n========== ${drug.toUpperCase()} ==========`);
    const d = await API.getDrugDossier(drug, () => {});
    if (!d) { console.log("  !! NO DOSSIER"); continue; }

    console.log("displayName :", d.displayName);
    console.log("formula/MW  :", d.pubchem.MolecularFormula, "/", d.pubchem.MolecularWeight, "| CAS:", (d.pubchem.synonyms.find(s => /^\d{2,7}-\d{2}-\d$/.test(s)) || "—"));
    console.log("chembl      :", d.chembl && d.chembl.id, "| ATC:", (d.chembl && d.chembl.atc || []).join(",") || "—");
    console.log("mechanism   :", d.mechanisms[0] ? `${d.mechanisms[0].action} — ${d.mechanisms[0].description}` : "(label fallback)");
    console.log("target      :", d.targets[0] ? `${d.targets[0].name} (${d.targets[0].type})` : "—");

    // ---- clinical coverage ----
    const c = d.clinical || {};
    const filled = CLINICAL_KEYS.filter(k => c[k]);
    const missing = CLINICAL_KEYS.filter(k => !c[k]);
    const coverage = Math.round((filled.length / CLINICAL_KEYS.length) * 100);
    totalCoverage += coverage; totalDrugs++;
    console.log(`coverage    : ${filled.length}/${CLINICAL_KEYS.length} fields (${coverage}%)`);
    console.log("filled      :", filled.join(", ") || "—");
    console.log("missing     :", missing.join(", ") || "—");

    // ---- provenance of merged fields ----
    const prov = c._prov || {};
    const combos = Object.keys(prov).filter(k => prov[k] === "combo");
    const pures  = Object.keys(prov).filter(k => prov[k] === "pure");
    console.log("cross-merged (pure):", pures.join(", ") || "—");
    console.log("cross-merged (combo):", combos.join(", ") || "—");

    // critical safety fields
    for (const k of ["adverseReactions", "warnings", "drugInteractions"]) {
      console.log(`  ${k}: ${c[k] ? "OK " + String(c[k]).length + " chars" : "MISSING"}`);
    }
  }

  console.log(`\n===== AVG CLINICAL COVERAGE: ${Math.round(totalCoverage / totalDrugs)}% across ${totalDrugs} drugs =====`);
  console.log("DONE");
})();

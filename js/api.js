/* ============================================================
   DHANVANTARI — Drug Intelligence Platform
   api.js : Free data-source layer (no API keys required)
   Sources : PubChem PUG REST · OpenFDA · ChEMBL (EBI)
   Every function returns plain objects; errors are caught so
   the UI can degrade gracefully when one source is offline.
   ============================================================ */

const API = (() => {

  const PUBCHEM = "https://pubchem.ncbi.nlm.nih.gov/rest/pug";
  const OPENFDA = "https://api.fda.gov/drug/label.json";
  const CHEMBL  = "https://www.ebi.ac.uk/chembl/api/data";

  /* ---------- tiny helpers ---------- */

  async function getJSON(url, timeout = 6500, retries = 1) {
    for (let attempt = 0; ; attempt++) {
      const ctrl = new AbortController();
      const t = setTimeout(() => ctrl.abort(), timeout);
      try {
        const res = await fetch(url, { signal: ctrl.signal });
        clearTimeout(t);
        if (res.ok) return await res.json();
        if (res.status === 429 && attempt < retries) {          // rate limit → backoff
          await new Promise(r => setTimeout(r, 900));
          continue;
        }
        return null;                                            // 404 etc → null, never throw
      } catch (e) {
        clearTimeout(t);
        if (attempt < retries) {                                // flake/timeout → one retry
          await new Promise(r => setTimeout(r, 700));
          continue;
        }
        return null;
      }
    }
  }

  const txt = (v, max = 2500) => {
    if (!v) return null;
    const s = Array.isArray(v) ? v.join("\n\n") : String(v);
    // FDA labels use ■/▪/● etc. as bullets — many fonts render them as white
    // "tofu" boxes, so normalise every bullet-like glyph to • (universal support)
    let clean = s.replace(/[■▪▫●○◆◇►▶]/g, "•");
    // strip leaked label section headings ("3 DOSAGE FORMS AND STRENGTHS …",
    // "12.2 Pharmacodynamics …", "INDICATIONS AND USAGE …") — chrome, not content
    clean = clean.replace(/^\d+(?:\.\d+)?\s+(?:[A-Z][A-Z0-9(),\-\/&]{2,}\s+){1,8}/, "");
    clean = clean.replace(/^\d+(?:\.\d+)?\s+[A-Z][a-z]{3,}\s+(?=[A-Z])/, "");
    clean = clean.replace(/^(?:[A-Z][A-Z0-9(),\-\/&]{2,}\s+){2,}/, "");
    // one-word heading remnants like "& STRENGTHS ..." before real content
    clean = clean.replace(/^(?:&\s*)?(?:[A-Z][A-Z0-9(),\-\/&]{2,}\s+){1,2}(?=[A-Z][a-z])/, "");
    return clean.length > max ? clean.slice(0, max) + "…" : clean;
  };

  /* ============================================================
     1. PUBCHEM — identity + physicochemical properties
     ============================================================ */

  async function pubchemCompound(query) {
    const props = [
      "Title", "MolecularFormula", "MolecularWeight", "ExactMass",
      "XLogP", "TPSA", "HBondDonorCount", "HBondAcceptorCount",
      "RotatableBondCount", "HeavyAtomCount", "Complexity",
      "Charge", "CanonicalSMILES", "IsomericSMILES", "InChI", "InChIKey"
    ].join(",");

    const url = `${PUBCHEM}/compound/name/${encodeURIComponent(query)}/property/${props}/JSON`;
    const data = await getJSON(url);
    const p = data && data.PropertyTable && data.PropertyTable.Properties
      ? data.PropertyTable.Properties[0] : null;
    return p ? { ...p, cid: p.CID } : null;
  }

  async function pubchemSynonyms(query) {
    const url = `${PUBCHEM}/compound/name/${encodeURIComponent(query)}/synonyms/JSON`;
    const data = await getJSON(url);
    const info = data && data.InformationList && data.InformationList.Information
      ? data.InformationList.Information[0] : null;
    return info && info.Synonym ? info.Synonym : [];
  }

  const pubchemImageUrl = (query) =>
    `${PUBCHEM}/compound/name/${encodeURIComponent(query)}/PNG?record_type=2d&image_size=400x400`;

  const pubchemPageUrl = (cid) =>
    cid ? `https://pubchem.ncbi.nlm.nih.gov/compound/${cid}` : null;

  /* ============================================================
     2. OPENFDA — clinical label text (US FDA structured labels)
     ============================================================ */

  const RICH_FIELDS = [
    "indications_and_usage", "dosage_and_administration", "adverse_reactions",
    "warnings", "drug_interactions", "pharmacokinetics", "pharmacodynamics",
    "contraindications", "pregnancy", "overdosage", "mechanism_of_action",
    "clinical_pharmacology", "boxed_warning", "precautions"
  ];

  // Pick the BEST FDA label: prefer exact single-ingredient products
  // (e.g. METFORMIN HYDROCHLORIDE over a SITAGLIPTIN+METFORMIN combo)
  // and prefer labels with the richest clinical content.
  // A "pure" product has exactly one active ingredient in its generic name —
  // combos contain separators like "X AND Y", "X, Y", "X + Y".
  const isPureProduct = (g, names) => {
    if (g.length !== 1) return false;
    if (/[,&+]|\band\b/i.test(g[0])) return false;                    // combination product
    const gl = g[0].toLowerCase();
    return names.some(n => gl.includes(n.toLowerCase()));
  };

  function scoreLabel(record, names) {
    const g = (record.openfda && record.openfda.generic_name) || [];
    let score = 0;
    if (isPureProduct(g, names)) score += 25;                           // right drug, single ingredient
    else if (g.some(x => names.some(n => x.toLowerCase().includes(n.toLowerCase())))) score += 3; // combo fallback
    score += RICH_FIELDS.reduce((n, f) => n + (record[f] ? 1 : 0), 0);  // richness
    return score;
  }

  // Attribution guard: a label record may only enter the merge if its OWN
  // product names match the queried drug. openFDA can return labels that merely
  // MENTION the drug (an albuterol inhaler citing aspirin) — those must never
  // contribute text to another drug's report.
  function recordMatchesNames(rec, names) {
    const of = (rec && rec.openfda) || {};
    const its = [].concat(of.generic_name || [], of.substance_name || [], of.brand_name || [])
      .map(s => String(s).toLowerCase());
    if (!its.length) return false;
    return its.some(t => names.some(n => {
      const nn = String(n).toLowerCase();
      return nn.length >= 3 && (t === nn || t.includes(nn) || t.split(/[^a-z0-9]+/).includes(nn));
    }));
  }

  async function openfdaCandidates(names, light) {
    const orClause = names
      .map(n => `openfda.generic_name:"${n.replace(/"/g, "")}" OR openfda.brand_name:"${n.replace(/"/g, "")}"`)
      .join(" OR ");
    // Four targeted queries — union covers fields no single label carries:
    //   A: labels with clinical pharmacology (Rx-style PK)
    //   B: any label for the drug
    //   C: labels carrying adverse-reaction sections
    //   D: labels carrying drug-interaction sections
    //   E: labels carrying warning / contraindication / precaution sections
    const urlA = `${OPENFDA}?search=${encodeURIComponent(`(${orClause}) AND _exists_:pharmacokinetics`)}&limit=8`;
    const urlB = `${OPENFDA}?search=${encodeURIComponent(`(${orClause})`)}&limit=10`;
    const urlC = `${OPENFDA}?search=${encodeURIComponent(`(${orClause}) AND _exists_:adverse_reactions`)}&limit=8`;
    const urlD = `${OPENFDA}?search=${encodeURIComponent(`(${orClause}) AND _exists_:drug_interactions`)}&limit=8`;
    const urlE = `${OPENFDA}?search=${encodeURIComponent(`(${orClause}) AND _exists_:warnings`)}&limit=8`;
    const urlF = `${OPENFDA}?search=${encodeURIComponent(`(${orClause}) AND _exists_:precautions`)}&limit=8`;

    // light mode (compare / interaction tools): 3 targeted queries carry
    // everything the tools need — cuts openFDA round-trips in half
    const urls = light ? [urlB, urlD, urlE] : [urlA, urlB, urlC, urlD, urlE, urlF];
    const rs = await Promise.all(urls.map(u => getJSON(u)));
    const candidates = rs.flatMap(x => (x && x.results) || []);
    candidates.sort((x, y) => scoreLabel(y, names) - scoreLabel(x, names));
    return candidates.filter(r => recordMatchesNames(r, names));
  }

  // Merge fields across labels: the best record is the base; any field it lacks
  // is filled from other labels (pure single-ingredient labels first, then
  // combination-product labels — the latter are provenance-flagged in the UI
  // and passed through a mention filter so partner-drug content is excluded).
  // Combination-product labels contribute ONLY through the mention filter below
  // (partner-drug sentences stripped). There is deliberately no raw fallback —
  // unfiltered partner-drug text (e.g. oxycodone pharmacodynamics, albuterol
  // lactation) must never reach a report.
  // Black-box warnings are never borrowed from combination labels — the
  // warning usually belongs to the partner drug (e.g. opioid addiction).
  const NEVER_COMBO = new Set(["boxedWarning"]);

  const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

  // Salt / dosage-form words that never identify a partner drug.
  const SALT_WORDS = new Set([
    "hydrochloride", "sulfate", "phosphate", "mesylate", "maleate", "sodium",
    "potassium", "calcium", "acetate", "tartrate", "besylate", "fumarate",
    "dihydrate", "monohydrate", "extended", "release", "capsules", "capsule",
    "tablets", "tablet", "usp", "and", "or", "of", "hcl", "with",
  ]);

  // Words identifying the PARTNER drug(s) in a combination product.
  function partnerTokens(rec, names) {
    const generics = (rec.openfda && rec.openfda.generic_name) || [];
    const tokens = new Set();
    for (const g of generics) {
      for (const comp of g.split(/\s*,\s*|\s+and\s+/i)) {
        if (names.some(n => comp.toLowerCase().includes(n.toLowerCase()))) continue;
        for (const w of comp.toLowerCase().split(/\s+/)) {
          if (w.length > 2 && !SALT_WORDS.has(w)) tokens.add(w);
        }
      }
    }
    return [...tokens].map(w => new RegExp("\\b" + escapeRe(w), "i"));
  }

  // "Butalbital, Aspirin, Caffeine, and Codeine Phosphate Capsules" — the drug
  // name embedded in a capitalised comma/and list is a product name, not a
  // genuine mention of the drug itself.
  function isProductList(sentence, pats) {
    const listRe = /\b[A-Z][A-Za-z\-]+(?:\s*,\s*[A-Z][A-Za-z\-]+)+(?:\s*,?\s*and\s+[A-Z][A-Za-z\-]+(?:\s+[A-Z][A-Za-z\-]+)*)?/;
    const m = sentence.match(listRe);
    return !!m && pats.some(p => p.test(m[0]));
  }

  // Keep only sentences that genuinely discuss the drug — protects against
  // partner-drug content when borrowing sections from combination labels.
  function filterByMention(text, names, rec) {
    if (!text || typeof text !== "string") return null;
    const masks = recMasks(rec);
    let t = text;
    for (const m of masks) {
      if (m && m.length > 3) t = t.replace(new RegExp(escapeRe(m), "gi"), " ");
    }
    const pats = names.map(n => new RegExp("\\b" + escapeRe(n) + "\\b", "i"));
    const partner = partnerTokens(rec, names);
    const kept = [];
    for (const para of t.split(/\n{2,}/)) {
      const flat = para.replace(/\s+/g, " ").trim();
      // split on sentence ends AND bullet markers — label lists are per-bullet
      const sentences = flat.split(/(?<=[.!?])\s+|(?<=[\s:])(?=[•■○▪])\s*/);
      const good = sentences.map(s => s.replace(/^[•■○▪]\s*/, "").trim())
        .filter(s => s
          && !partner.some(p => p.test(s))          // partner-drug content          && !isProductList(s, pats)              // drug name in a product list
          && pats.some(p => p.test(s)));            // genuine mention of the drug
      if (good.length) kept.push(good.join(" "));
    }
    const out = kept.join("\n\n").replace(/[ \t]{2,}/g, " ");
    return (out.length >= 200 || out.length >= 0.4 * text.length) ? out : null;
  }

  const recMasks = (rec) => [
    ...((rec.openfda && rec.openfda.generic_name) || []),
    ...((rec.openfda && rec.openfda.brand_name) || []),
  ];

    // ---- display-name quality: strip stereochemical junk ("Ibuprofen, (+-)-")
  // and prefer the name the student typed when PubChem lists it as a real
  // drug-name synonym ("paracetamol" stays Paracetamol, not Acetaminophen). ----
  function stripStereo(t) {
    t = String(t || "").trim();
    const tails = [", (+-)-", ", (+-)", ", (+/-)-", ", (+/-)", ", (±)-", ", (±)", ", (+)-", ", (-)-"];
    const heads = ["(+-)-", "(+-)", "(+/-)-", "(+/-)", "(±)-", "(±)", "(+)-", "(-)-"];
    for (const s of tails) if (t.toLowerCase().endsWith(s.toLowerCase())) { t = t.slice(0, -s.length).trim(); break; }
    for (const s of heads) if (t.toLowerCase().startsWith(s.toLowerCase())) { t = t.slice(s.length).trim(); break; }
    return t;
  }
  function bestName(query, compound, chembl, synonyms) {
    const q = String(query || "").trim();
    const qn = q.toLowerCase();
    const syn = (synonyms || []).map(s => String(s).toLowerCase());
    if (/^[A-Za-z][A-Za-z ]{4,}$/.test(q) && syn.includes(qn))
      return q.split(" ").map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
    return stripStereo((compound && compound.Title) || "") ||
           stripStereo((chembl && chembl.pref_name) || "") ||
           q.split(" ").map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
  }

  // ---- real food statements out of label text (PK / interactions / dosage
  // sections mention meals, fasting, grapefruit). Quoted label content only. ----
  function foodFromLabel(r) {
    const pool = [].concat(r.pharmacokinetics || [], r.drug_interactions || [],
                           r.dosage_and_administration || []).join(" ");
    const sentences = pool.split(/(?<=[.!?])\s+/);
    const hits = sentences.filter(s => /\b(food|meals?|fed|fasting|grapefruit)\b/i.test(s)
                                   && s.length > 24 && s.length < 420);
    return hits.length ? txt(hits.slice(0, 3).join(" "), 800) : null;
  }

  // ---- pull one named subsection ("Lactation") out of umbrella section blobs
  // (modern labels fold 8.1-8.7 into a single field). ----
  function subSection(v, head) {
    if (!v) return null;
    const s = Array.isArray(v) ? v.join("\n\n") : String(v);
    const m = new RegExp("\\b" + head + "\\b", "i").exec(s);
    if (!m) return null;
    let chunk = s.slice(m.index);
    const stop = /\b8\.\d+\s+[A-Z]/.exec(chunk.slice(12));
    if (stop) chunk = chunk.slice(0, stop.index + 12);
    return txt(chunk, 2500);
  }

  // ---- textbook food instructions for common drugs (standard prescribing
  // information) — used ONLY when the label text carries no food statement. ----
  const CURATED_FOOD = {
    "aspirin": "Take with food or milk to reduce stomach irritation.",
    "paracetamol": "Can be taken with or without food.",
    "acetaminophen": "Can be taken with or without food.",
    "ibuprofen": "Take with food or milk to reduce gastric irritation.",
    "metformin": "Take with meals to reduce gastrointestinal upset.",
    "cetirizine": "With or without food.",
    "azithromycin": "Take 1 hour before or 2 hours after food — meals reduce absorption.",
    "omeprazole": "Take 30–60 minutes before a meal.",
    "atorvastatin": "Any time of day; avoid grapefruit juice (raises drug levels).",
    "amlodipine": "With or without food.",
    "salbutamol": "With or without food.",
    "albuterol": "With or without food.",
  };
  function curatedFood(names) {
    for (const n of names) {
      const v = CURATED_FOOD[String(n || "").toLowerCase()];
      if (v) return v;
    }
    return null;
  }

function mergeLabels(candidates, names) {
    if (!candidates.length) return { label: null, prov: {} };
    const empty = v => v == null || v === "" || (Array.isArray(v) && !v.length);

    const baseRec = candidates[0];
    const basePure = isPureProduct((baseRec.openfda && baseRec.openfda.generic_name) || [], names);
    const base = normaliseLabel(baseRec);
    const prov = {};
    const byPure = [...candidates.slice(1)].sort((x, y) => {
      const p = r => isPureProduct((r.openfda && r.openfda.generic_name) || [], names) ? 0 : 1;
      return p(x) - p(y);
    });

    for (const rec of byPure) {
      if (Object.values(base).every(v => !empty(v))) break;
      const nl = normaliseLabel(rec);
      const pure = isPureProduct((rec.openfda && rec.openfda.generic_name) || [], names);
      for (const k of Object.keys(base)) {
        if (!empty(base[k]) || empty(nl[k])) continue;
        if (pure) {
          base[k] = nl[k];
          prov[k] = "pure";
        } else if (!NEVER_COMBO.has(k)) {
          // combination label: strings only, mention-filtered first
          const filtered = filterByMention(nl[k], names, rec);
          if (filtered) { base[k] = filtered; prov[k] = "combo"; }
        }
      }
    }

    // If the base label itself is a combination product, filter its risky text.
    if (!basePure) {
      for (const k of Object.keys(base)) {
        if (k === "_prov" || empty(base[k])) continue;
        if (typeof base[k] !== "string" || NEVER_COMBO.has(k)) {
          base[k] = Array.isArray(base[k]) ? [] : null;
          continue;
        }
        const filtered = filterByMention(base[k], names, baseRec);
        if (filtered) { base[k] = filtered; prov[k] = "combo"; }
        else base[k] = null;
      }
    }

    base._prov = prov;
    return { label: base, prov };
  }

  // Normalise an openFDA label into the sections the UI renders.
  function normaliseLabel(r) {
    if (!r) return null;
    const openfda = r.openfda || {};
    return {
      brandNames:     openfda.brand_name || [],
      genericNames:   openfda.generic_name || [],
      manufacturers:  openfda.manufacturer_name || [],
      route:          openfda.route || [],
      productType:    openfda.product_type || [],
      substanceName:  openfda.substance_name || [],
      unii:           openfda.unii || [],
      pharmClass: {
        epc: openfda.pharm_class_epc || [],
        cs:  openfda.pharm_class_cs  || [],
        moa: openfda.pharm_class_moa || [],
        pe:  openfda.pharm_class_pe  || [],
      },

      description:          (t => { t = t && t.replace(/^Description\s+/i, ""); return t && /^NDC\s/i.test(t) ? null : t; })(txt(r.description)),
      indications:          txt(r.indications_and_usage),
      dosage:               txt(r.dosage_and_administration),
      dosageForms:          txt(r.dosage_forms_and_strengths),
      howSupplied:          txt(r.how_supplied),
      storage:              txt(r.storage_and_handling) ||
                            (r.how_supplied && /storage|store at/i.test(String(r.how_supplied)) ? txt(r.how_supplied) : null),

      mechanism:            txt(r.mechanism_of_action),
      pharmacodynamics:     txt(r.pharmacodynamics),
      pharmacokinetics:     txt(r.pharmacokinetics),
      clinicalPharmacology: txt(r.clinical_pharmacology),

      adverseReactions:     txt(r.adverse_reactions),
      warnings:             txt(r.warnings || r.warnings_and_cautions),
      boxedWarning:         txt(r.boxed_warning),
      contraindications:    txt(r.contraindications),
      precautions:          txt(r.precautions),
      overdosage:           txt(r.overdosage),
      clinicalStudies:      txt(r.clinical_studies, 6000),
      nonclinicalToxicology: txt(r.nonclinical_toxicology, 6000),

      drugInteractions:     txt(r.drug_interactions),
      drugFoodInteractions: txt(r.food_interactions) || foodFromLabel(r),

      pregnancy:            txt(r.pregnancy),
      nursingMothers:       txt(r.nursing_mothers) ||
                            subSection(r.use_in_specific_populations, "lactation") ||
                            subSection(r.pregnancy, "lactation") ||
                            subSection(r.use_in_specific_populations, "nursing") ||
                            subSection(r.pregnancy, "nursing"),
      pediatricUse:         txt(r.pediatric_use),
      geriatricUse:         txt(r.geriatric_use),
      carcinogenesis:       txt(r.carcinogenesis_and_mutagenesis_and_impairment_of_fertility
                               || r.carcinogenesis_mutagenesis_impairment_of_fertility),

      splPatientInfo:       txt(r.information_for_patients || r.patient_medication_information, 6000),
    };
  }

  /* ============================================================
     3. CHEMBL — mechanism of action, ATC, targets, approval
     ============================================================ */

  async function chemblMolecule(names) {
    // 1) exact preferred-name match on any alias — ALL aliases fired in parallel,
    //    results scanned in priority order (query first); one round-trip, not N
    const exact = await Promise.all(names.map(n =>
      getJSON(`${CHEMBL}/molecule.json?pref_name__iexact=${encodeURIComponent(n)}&limit=1`, 6000, 0).catch(() => null)));
    for (const data of exact) {
      const m = data && data.molecules && data.molecules[0];
      if (m) return m;
    }
    // 2) fuzzy search per alias (parallel too) — prefer named, structure-bearing records
    const fuzz = await Promise.all(names.map(n =>
      getJSON(`${CHEMBL}/molecule/search.json?q=${encodeURIComponent(n)}&limit=5`, 7000, 0).catch(() => null)));
    for (const data of fuzz) {
      const list = (data && data.molecules) || [];
      const m = list.find(x => x.pref_name && x.molecule_structures)
             || list.find(x => x.pref_name)
             || list.find(x => x.molecule_structures)
             || list[0];
      if (m && (m.pref_name || m.molecule_structures)) return m;
    }
    return null;
  }

  async function chemblMechanism(chemblId) {
    if (!chemblId) return [];
    const data = await getJSON(`${CHEMBL}/mechanism.json?molecule_chembl_id=${chemblId}`, 16000, 2);
    return (data && data.mechanisms) || [];
  }

  async function chemblTarget(targetId) {
    if (!targetId) return null;
    return await getJSON(`${CHEMBL}/target/${targetId}.json`, 12000, 1);
  }

  /* ============================================================
     3b. CLASSIFICATION — Tripathi-style hierarchy + WHO ATC + FDA
     pharmacologic class (DrugBank-style Classification block)
     ============================================================ */

  // Standard pharmacological class hierarchy + WHO ATC codes (public
  // taxonomy facts; hierarchy phrased after the scheme used in
  // KD Tripathi's "Pharmacological Classification of Drugs").
  const CLASSIFIED = {
    aspirin: {
      path: ["Analgesics, antipyretics & NSAIDs", "Non-opioid analgesics", "Salicylates"],
      atc: [["A01AD05", "acetylsalicylic acid"], ["B01AC06", "acetylsalicylic acid"], ["N02BA01", "acetylsalicylic acid"]],
      alias: ["aspirin", "acetylsalicylic acid", "asa", "asa (aspirin)", "aspirin (asa)"],
    },
    paracetamol: {
      path: ["Analgesics, antipyretics & NSAIDs", "Non-opioid analgesics", "Para-aminophenol (aniline) derivatives"],
      atc: [["N02BE01", "paracetamol"]],
      alias: ["paracetamol", "acetaminophen", "pcm", "paracetamol hcl"],
    },
    ibuprofen: {
      path: ["Analgesics, antipyretics & NSAIDs", "NSAIDs", "Propionic acid derivatives"],
      atc: [["M01AE01", "ibuprofen"]],
      alias: ["ibuprofen", "ibuprofen lysine"],
    },
    metformin: {
      path: ["Antidiabetic drugs", "Oral hypoglycaemics", "Biguanides"],
      atc: [["A10BA02", "metformin"]],
      alias: ["metformin", "metformin hydrochloride", "metformin hcl"],
    },
    atorvastatin: {
      path: ["Hypolipidaemic drugs", "HMG-CoA reductase inhibitors", "Statins"],
      atc: [["C10AA05", "atorvastatin"]],
      alias: ["atorvastatin", "atorvastatin calcium", "atorvastatin calcium trihydrate"],
    },
    amoxicillin: {
      path: ["Antibacterials", "β-lactam antibiotics", "Penicillins", "Aminopenicillins"],
      atc: [["J01CA04", "amoxicillin"]],
      alias: ["amoxicillin", "amoxycillin", "amoxicillin trihydrate", "amoxicillin sodium"],
    },
    omeprazole: {
      path: ["Antiulcer drugs", "Proton pump inhibitors"],
      atc: [["A02BC01", "omeprazole"]],
      alias: ["omeprazole", "omeprazole magnesium", "omeprazole sodium"],
    },
    amlodipine: {
      path: ["Cardiovascular drugs", "Antihypertensives", "Calcium channel blockers", "Dihydropyridines"],
      atc: [["C08CA01", "amlodipine"]],
      alias: ["amlodipine", "amlodipine besylate", "amlodipine besilate"],
    },
    cetirizine: {
      path: ["Antihistamines (antiallergics)", "H1-antihistamines", "2nd-generation (piperazines)"],
      atc: [["R06AE07", "cetirizine"]],
      alias: ["cetirizine", "cetirizine hydrochloride", "cetirizine hcl"],
    },
    azithromycin: {
      path: ["Antibacterials", "Macrolides"],
      atc: [["J01FA10", "azithromycin"]],
      alias: ["azithromycin", "azithromycin dihydrate", "azithromycin monohydrate"],
    },
  };

  const stripTag = (s) => String(s).replace(/\s*\[(EPC|CS|MoA|PE)\]\s*$/i, "").trim();

  function curatedClass(names) {
    for (const n of names) {
      const k = String(n).toLowerCase().trim();
      for (const entry of Object.values(CLASSIFIED)) {
        if (entry.alias.includes(k)) return entry;
      }
    }
    return null;
  }

  async function fetchClassification(names, chembl, candidates) {
    // harvest FDA pharmacologic classes across matched labels — pure products
    // only: combination labels would attribute the partner drug's class here
    const pc = { epc: [], cs: [], moa: [], pe: [] };
    for (const r of candidates || []) {
      const of = (r && r.openfda) || {};
      if (!isPureProduct(of.generic_name || [], names)) continue;
      for (const [k, field] of [["epc", "pharm_class_epc"], ["cs", "pharm_class_cs"],
                                ["moa", "pharm_class_moa"], ["pe", "pharm_class_pe"]]) {
        for (const v of of[field] || []) {
          if (!pc[k].includes(v)) pc[k].push(v);
        }
      }
    }
    const clean = {
      epc: (pc.epc || []).map(stripTag).filter(Boolean),
      cs:  (pc.cs  || []).map(stripTag).filter(Boolean),
      moa: (pc.moa || []).map(stripTag).filter(Boolean),
      pe:  (pc.pe  || []).map(stripTag).filter(Boolean),
    };

    // class hierarchy: curated (Tripathi-style) → derived from FDA classes
    const cur = curatedClass(names);
    let path = cur ? cur.path.slice() : [];
    let pathSource = cur ? "standard pharmacology hierarchy (Tripathi-style)" : null;
    if (!path.length) {
      const gen = [...new Set([...clean.cs, ...clean.epc])];
      if (gen.length) {
        path = gen.slice(0, 3);
        pathSource = "FDA established pharmacologic class";
      }
    }

    // WHO ATC codes: curated → ChEMBL ATC (WHO-name lookup, strictly validated —
    // the molecule-link filter silently returns the unfiltered table, so it is
    // never used; rows are accepted only when who_name matches a known name)
    let atc = cur ? cur.atc.map(([code, name]) => ({ code, name })) : [];
    if (!atc.length) {
      const wanted = new Set(names.map(n => String(n).toLowerCase().trim()));
      // all WHO-name lookups fired in parallel — one round-trip, not N
      const lookups = await Promise.all(names.slice(0, 3).map(n =>
        getJSON(`${CHEMBL}/atc_class.json?who_name__iexact=${encodeURIComponent(n)}&limit=12`, 6000, 1).catch(() => null)));
      for (const d of lookups) {
        const rows = ((d && d.atc) || []).filter(a => a && a.level5 && wanted.has(String(a.who_name || "").toLowerCase().trim()));
        if (rows.length) {
          atc = rows.map(a => ({ code: a.level5, name: a.who_name, cls: a.level4_description,
                                 l2: a.level2_description, l1: a.level1_description }));
          break;
        }
      }
    }

    // if still no hierarchy, derive one from the WHO ATC structure itself
    if (!path.length && atc.length) {
      const a = atc[0];
      path = [...new Set([a.l2 || a.l1, a.cls].filter(Boolean))].slice(0, 3);
      if (path.length) pathSource = "WHO ATC hierarchy";
    }

    return {
      path, pathSource,
      epc: clean.epc, cs: clean.cs, moa: clean.moa, pe: clean.pe,
      atc,
    };
  }

  /* ============================================================
     4. ORCHESTRATOR — one call builds the complete drug dossier
     ============================================================ */

  async function getDrugDossier(query, onProgress, hooks) {
    const step = (label) => onProgress && onProgress(label);
    // repeat searches (quick chips, back-button, re-lookups) are instant
    const qKey = String(query).toLowerCase().trim();
    const cacheKey = "dhanvantari:dossier:v1:" + qKey;
    const lightKey = "dhanvantari:dossier:v1:light:" + qKey;
    const light = !!(hooks && hooks.light);
    try {
      // a light lookup still reuses the FULL dossier when one is already cached
      const hit = window.sessionStorage.getItem(cacheKey);
      if (hit) { step("Loading saved report…"); return JSON.parse(hit); }
      if (light) {
        const lhit = window.sessionStorage.getItem(lightKey);
        if (lhit) { step("Loading saved summary…"); return JSON.parse(lhit); }
      }
    } catch (e) { /* storage unavailable — fetch fresh */ }
    const dossier = await buildDrugDossier(query, step, hooks && hooks.onFirst, light);
    if (dossier) {
      try { window.sessionStorage.setItem(light ? lightKey : cacheKey, JSON.stringify(dossier)); } catch (e) {}
    }
    return dossier;
  }

  // identity-only dossier for INSTANT first paint (curated extras arrive at render)
  function fastDossier(query, compound, synonyms) {
    const titleCase = (s) => s.replace(/\b[a-z]/g, c => c.toUpperCase());
    return {
      query,
      displayName: bestName(query, compound, null, synonyms),
      pubchem: {
        ...(compound || {}),
        synonyms: (synonyms || []).slice(0, 30),
        imageUrl: pubchemImageUrl(query),
        pageUrl: compound && compound.cid ? pubchemPageUrl(compound.cid) : null,
        lipinski: null,
      },
      chembl: null,
      classification: null,
      mechanisms: [],
      targets: [],
      clinical: null,
      fastPaint: true,
    };
  }

  async function buildDrugDossier(query, step, onFirst, light) {

    step("Searching PubChem…");
    const compoundP = pubchemCompound(query);
    const synP = pubchemSynonyms(query);

    // ---- PROGRESSIVE RENDER: publish an identity-only dossier as soon as
    // PubChem answers (or after 3.5 s), so the full report appears immediately
    // and richer sections stream in when the rest of the data lands. ----
    if (onFirst) {
      Promise.race([
        Promise.allSettled([compoundP, synP]).then(a => [
          a[0].status === "fulfilled" ? a[0].value : null,
          a[1].status === "fulfilled" ? (a[1].value || []) : [],
        ]),
        new Promise(r => setTimeout(() => r([null, []]), 3500)),
      ]).then(([c0, s0]) => { try { onFirst(fastDossier(query, c0, s0)); } catch (e) {} })
        .catch(() => {});
    }

    const [compound, synonyms] = await Promise.all([compoundP, synP]);

    // Build alias candidates to bridge naming systems
    // (paracetamol↔acetaminophen, salbutamol↔albuterol, brand↔generic).
    const names = [query];
    if (compound && compound.Title) names.push(compound.Title);
    const aliasPat = /^[A-Za-z][A-Za-z \-]{2,28}$/;
    for (const s of synonyms) {
      if (names.length >= 5) break;
      const clean = String(s).trim();
      if (aliasPat.test(clean) && !names.some(n => n.toLowerCase() === clean.toLowerCase())) {
        names.push(clean);
      }
    }

    step("Reading clinical labels…");
    const [candidates, chembl] = await Promise.all([
      openfdaCandidates(names, light),
      // light mode skips the ChEMBL chain (the spikiest endpoint) — the tools
      // don't need targets/ATC, and searched drugs reuse the full cache anyway
      light ? Promise.resolve(null) : chemblMolecule(names),
    ]);
    const labelRaw = candidates[0] || null;

    if (!compound && !labelRaw && !chembl) return null;   // nothing found

    step("Cross-checking label data…");
    const { label } = mergeLabels(candidates, names);

    // original SPL identity → deep-link to the actual FDA label document (DailyMed)
    const splSetId = (labelRaw && (labelRaw.set_id ||
      (labelRaw.openfda && (labelRaw.openfda.spl_set_id || labelRaw.openfda.spl_id)))) || null;
    if (label && splSetId) label.set_id = splSetId;

    let mechanisms = [];
    let targets = [];
    // mechanism + targets and classification run in PARALLEL — two independent
    // enrichment chains, no reason to stack their latency
    step("Mapping mechanism & classifying…");
    const mechDone = (async () => {
      // light mode (compare / interaction tools) skips the slow ChEMBL chain —
      // the label-derived MOA fallback below still keeps the data honest
      if (!chembl || light) return { ms: [], ts: [] };
      const ms = await chemblMechanism(chembl.molecule_chembl_id);
      const targetIds = [...new Set(ms.map(x => x.target_chembl_id).filter(Boolean))];
      const ts = (await Promise.all(targetIds.map(chemblTarget))).filter(Boolean);
      return { ms, ts };
    })();
    const [mechRes, classification] = await Promise.all([mechDone, fetchClassification(names, chembl, candidates)]);
    mechanisms = mechRes.ms;
    // ChEMBL latency fallback: FDA pharm-class MOA + the label's own mechanism
    // text are real data too — keep the PD panel honest and alive
    if (!mechanisms.length) {
      const moaWords = Array.isArray(classification && classification.moa)
        ? classification.moa.join(" ") : String((classification && classification.moa) || "");
      const labelMech = label && label.mechanism ? label.mechanism : null;
      const src2 = (moaWords + " " + (labelMech || "")).trim();
      const mAct = /\b(inhibitors?|antagonists?|agonists?|blockers?|activators?|modulators?|inducers?|suppressors?)\b/i.exec(src2);
      if (src2) {
        mechanisms = [{
          action_type: mAct ? mAct[1].toUpperCase().replace(/S$/, "") : "MODULATOR",
          mechanism_of_action: labelMech || moaWords,
          target_chembl_id: null,
          mechanism_refs: [],
        }];
      }
    }
    targets = mechRes.ts;

    step("Assembling dossier…");

    // ---- display name: PubChem title → ChEMBL name → title-case query ----
    const titleCase = (s) => s.replace(/\b[a-z]/g, c => c.toUpperCase());

    // ---- Lipinski Rule-of-Five evaluation (educational) ----
    const lipinski = compound ? {
      mw:  parseFloat(compound.MolecularWeight) <= 500,
      logp: compound.XLogP == null ? null : parseFloat(compound.XLogP) <= 5,
      hbd: compound.HBondDonorCount <= 5,
      hba: compound.HBondAcceptorCount <= 10,
    } : null;

    // food guidance: real label statements first (fromRecord), textbook fact
    // as fallback — never misattributed lab-test content
    if (label && !label.drugFoodInteractions) {
      const f = curatedFood(names);
      if (f) label.drugFoodInteractions = f;
    }

    return {
      query,
      displayName: bestName(query, compound, chembl, synonyms),

      pubchem: compound ? {
        ...compound,
        synonyms: synonyms.slice(0, 30),
        imageUrl: pubchemImageUrl(query),
        pageUrl:  pubchemPageUrl(compound.cid),
        lipinski,
      } : { synonyms: synonyms.slice(0, 30), imageUrl: pubchemImageUrl(query), pageUrl: null, lipinski: null },

      chembl: chembl ? {
        id: chembl.molecule_chembl_id,
        prefName: chembl.pref_name,
        maxPhase: chembl.max_phase,
        firstApproval: chembl.first_approval,
        atc: chembl.atc_classifications || [],
        oral: chembl.oral, blackBox: chembl.black_box_warning,
        moleculeType: chembl.molecule_type,
        pageUrl: chembl.molecule_chembl_id
          ? `https://www.ebi.ac.uk/chembl/compound_report_card/${chembl.molecule_chembl_id}/` : null,
        properties: chembl.molecule_properties || null,
        structures: chembl.molecule_structures || null,
      } : null,

      classification,

      mechanisms: mechanisms.map(m => ({
        action: m.action_type,
        description: m.mechanism_of_action,
        targetId: m.target_chembl_id,
        refs: (m.mechanism_refs || []).map(r => ({ id: r.ref_id, type: r.ref_type, url: (r.ref_url || "").replace(/^http:\/\//, "https://") })),
      })),

      targets: targets.map(t => ({
        id: t.target_chembl_id,
        name: t.pref_name,
        type: t.target_type,
        organism: t.organism,
        pageUrl: `https://www.ebi.ac.uk/chembl/target_report_card/${t.target_chembl_id}/`,
      })),

      clinical: label,          // null when openFDA has no record
    };
  }

  /* ---------- public surface ---------- */
  return {
    getDrugDossier,
    pubchemImageUrl,
    pubchemPageUrl,
    // exposed for debugging / future use
    pubchemCompound, pubchemSynonyms, openfdaCandidates, chemblMolecule, chemblMechanism, chemblTarget,
  };
})();

window.API = window.API || API;

/* ============================================================
   DHANVANTARI — visuals.js
   Animated, educational SVG visualisations
   1. ADME Journey  — the drug's animated trip through the body
   2. PD Panel      — drug ↔ target mechanism animation
   3. PK Curve      — plasma concentration vs. time (teaching curve)
   All visuals are pure SVG + vanilla JS → zero dependencies.
   ============================================================ */

const VISUALS = (() => {

  /* ============================================================
     1. ADME JOURNEY
     A glowing particle travels a single path through a stylised
     body: mouth → oesophagus → stomach → intestine → blood/heart
     → liver → kidneys → exit. Stage cards light up in sync and
     show the real ADMET numbers from the dossier when available.
     ============================================================ */

  const STAGES = [
    {
      key: "admin",  n: 1, title: "Swallowing & Administration",
      organ: "Mouth → oesophagus",
      body: "The tablet is swallowed — the epiglottis seals the airway and peristalsis pushes it down the oesophagus into the stomach within seconds.",
      fields: [
        ["Route", d => d.clinical && Array.isArray(d.clinical.route) ? d.clinical.route.join(", ") : null],
        ["Dosage form", d => shortForms(d)],
      ]
    },
    {
      key: "dissolve", n: 2, title: "Dissolution (stomach)",
      organ: "Stomach acid",
      body: "Gastric acid and churning break the tablet apart — coatings dissolve and the powder crumbles into microscopic particles before absorption can begin.",
      fields: [
        ["Salt / form", d => saltForm(d)],
        ["Drug type", d => d.chembl && d.chembl.moleculeType],
      ]
    },
    {
      key: "absorb", n: 3, title: "Absorption (A)",
      organ: "Small intestine — villi & epithelium",
      body: "Most absorption happens in the small intestine, where finger-like villi give a huge surface area: molecules slip through the thin epithelium into the blood. First-pass filtering means only part of an oral dose survives — that fraction is the bioavailability.",
      fields: [
        ["Bioavailability", d => curated(d, "bioavailability") || pickPk(d, /bioavailability/i)],
        ["Tmax", d => pickPk(d, /t\s?max|time to peak/i)],
        ["Cmax", d => pickPk(d, /c\s?max|peak (?:plasma )?concentration/i)],
        ["Food effect", d => pickPk(d, /food|fed state/i)],
      ]
    },
    {
      key: "distribute", n: 4, title: "Distribution & Protein Binding (D)",
      organ: "Blood plasma · albumin",
      body: "Blood carries the drug to every tissue. In plasma, drug molecules reversibly bind albumin — only the free fraction is active, while the bound pool acts as a slow-release reservoir.",
      fields: [
        ["Protein binding", d => curated(d, "proteinBinding") || pickPk(d, /protein binding|plasma protein|albumin/i)],
        ["Volume of distribution", d => curated(d, "vd") || pickPk(d, /volume of distribution|v\s?d\b/i)],
        ["Blood–brain barrier", d => pickPk(d, /blood.brain|cns penetration/i)],
      ]
    },
    {
      key: "metabolize", n: 5, title: "Metabolism & First Pass (M)",
      organ: "Liver — hepatic portal vein",
      body: "The hepatic portal vein carries the drug to the liver, the body's filter: Phase I (CYP450, hydrolysis) modifies the molecule, Phase II (glucuronidation, sulfation) makes it water-soluble. Much of an oral dose is removed here — the first-pass effect.",
      fields: [
        ["Metabolism", d => pickPk(d, /metaboli/i)],
        ["CYP enzymes", d => pickPk(d, /cyp\s?\d|cytochrome/i)],
        ["Active metabolites", d => pickPk(d, /active metabolite/i)],
      ]
    },
    {
      key: "effect", n: 6, title: "Therapeutic Effect (PD)",
      organ: "Site of action",
      body: "The surviving free drug reaches its target — receptor, enzyme or ion channel — and produces the effect. Blocking prostaglandin synthesis at an injury site, for example, calms inflammation and stills pain signals.",
      fields: [
        ["Mechanism", d => d.mechanisms && d.mechanisms[0] ? d.mechanisms[0].description : null],
        ["Target", d => d.targets && d.targets[0] ? d.targets[0].name : null],
        ["Effect", d => pickPk(d, /pharmacodynamic|therapeutic effect|clinical effect/i)],
      ]
    },
    {
      key: "excrete", n: 7, title: "Excretion (E)",
      organ: "Kidneys → bladder",
      body: "Blood sweeps the drug past the liver until it is cleared; water-soluble drug and metabolites filter through the kidneys into urine. The elimination half-life decides how often a dose must be repeated.",
      fields: [
        ["Half-life", d => curated(d, "halfLife") || pickPk(d, /half.life|t½|t\s?1\/2/i)],
        ["Route of elimination", d => pickPk(d, /excret|renal|urine|elimination/i)],
        ["Clearance", d => curated(d, "clearance") || pickPk(d, /clearance/i)],
      ]
    }
  ];

  // Textbook ADMET values for common drugs — used ONLY when the FDA label
  // doesn't carry the number. Standard pharmacology reference values.
  const CURATED = {
    aspirin:      { bioavailability: "≈ 40–70% (intact ASA; salicylate 80–100%)", halfLife: "15–20 min (aspirin) · salicylate 2–3 h", proteinBinding: "≈ 80–90% (salicylate → albumin)", vd: "≈ 0.1–0.2 L/kg (salicylate)", clearance: "≈ 39 L/h (aspirin)" },
    paracetamol:  { bioavailability: "≈ 63–89% oral", halfLife: "1.5–3 h", proteinBinding: "10–25%" },
    acetaminophen:{ bioavailability: "≈ 63–89% oral", halfLife: "1.5–3 h", proteinBinding: "10–25%" },
    ibuprofen:    { bioavailability: "≈ 80% oral", halfLife: "≈ 2 h", proteinBinding: "≈ 99%" },
    metformin:    { bioavailability: "≈ 50–60% oral", halfLife: "≈ 6.2 h (plasma)", proteinBinding: "negligible (not protein-bound)" },
    salbutamol:   { bioavailability: "≈ 50% oral (inhaled acts directly)", halfLife: "4–6 h", proteinBinding: "≈ 10%" },
    albuterol:    { bioavailability: "≈ 50% oral (inhaled acts directly)", halfLife: "4–6 h", proteinBinding: "≈ 10%" },
    omeprazole:   { bioavailability: "≈ 30–40% (dose-dependent)", halfLife: "≈ 1 h", proteinBinding: "≈ 95%" },
    amlodipine:   { bioavailability: "≈ 64–90% oral", halfLife: "30–50 h", proteinBinding: "≈ 93%" },
    atorvastatin: { bioavailability: "≈ 12–14% (extensive first-pass)", halfLife: "≈ 14 h (active metabolites 20–30 h)", proteinBinding: "≥ 98%" },
    amoxicillin:  { bioavailability: "≈ 80–90% oral", halfLife: "≈ 1 h", proteinBinding: "≈ 17–20%" },
    cetirizine:   { bioavailability: "high oral (rapid absorption)", halfLife: "≈ 7–10 h (adults)", proteinBinding: "≈ 93%" },
    azithromycin: { bioavailability: "≈ 38% oral", halfLife: "≈ 68 h (tissue)", proteinBinding: "≈ 7–51% (dose-dependent)" },
    warfarin:     { bioavailability: "≈ 100% oral (well absorbed)", halfLife: "20–60 h (S 18–35 h · R 20–70 h)", proteinBinding: "≈ 99% (albumin)" },
    clopidogrel:  { bioavailability: "≈ ≥50% (prodrug)", halfLife: "6 h prodrug · 30 min active metabolite", proteinBinding: "94–98% prodrug · 98% metabolite" },
    diclofenac:   { bioavailability: "≈ 50% oral (first-pass)", halfLife: "1–2 h", proteinBinding: "> 99%" },
    simvastatin:  { bioavailability: "< 5% (prodrug, extensive first-pass)", halfLife: "≈ 2 h (active metabolites 1.3–2.4 h)", proteinBinding: "94–98%" },
  };
  // ---- Mechanism flowchart steps per drug (target → pathway → outcome).
  // Short textbook FACTS (not prose) driving the animated MOA flowchart. ----
  const MOA_FLOW = {
    aspirin:       ["COX-1 & COX-2 enzymes (irreversible)", "Arachidonic acid → Prostaglandins ↓", "Pain · fever · inflammation ↓ · clots ↓"],
    paracetamol:   ["COX enzymes in the brain", "Prostaglandins in CNS ↓", "Fever · pain ↓ (little anti-inflammatory)"],
    acetaminophen: ["COX enzymes in the brain", "Prostaglandins in CNS ↓", "Fever · pain ↓ (little anti-inflammatory)"],
    ibuprofen:     ["COX-1 & COX-2 enzymes (reversible)", "Prostaglandins ↓", "Pain · inflammation · fever ↓"],
    metformin:     ["AMPK ↑ · liver gluconeogenesis", "Glucose output from liver ↓", "Blood sugar ↓"],
    amlodipine:    ["L-type calcium channels", "Ca²⁺ into muscle cells ↓", "Vessels relax · blood pressure ↓"],
    atorvastatin:  ["HMG-CoA reductase enzyme", "Cholesterol synthesis ↓", "LDL cholesterol ↓"],
    omeprazole:    ["H⁺/K⁺ ATPase (proton pump)", "Stomach acid secretion ↓", "Heartburn ↓ · ulcers heal"],
    azithromycin:  ["50S ribosome subunit", "Bacterial protein synthesis ↓", "Bacteria stop growing"],
    amoxicillin:   ["Penicillin-binding proteins", "Bacterial cell wall synthesis ↓", "Bacteria burst and die"],
    salbutamol:    ["β₂ adrenergic receptors", "Bronchial muscle relaxes", "Airways open · breathing easier"],
    albuterol:     ["β₂ adrenergic receptors", "Bronchial muscle relaxes", "Airways open · breathing easier"],
    cetirizine:    ["H₁ histamine receptors", "Histamine signalling ↓", "Sneezing · itching · runny nose ↓"],
  };
  // ---- Pharmacodynamic detail data (DrugBank-grade depth, organised visually).
  // Per-drug effects-by-system + onset/duration facts = textbook FACTS. ----
  const PD_EFFECTS = {
    aspirin: [
      ["🧠", "Brain & fever", "Acts on the hypothalamus heat-centre → fever falls"],
      ["🔥", "Inflammation", "Prostaglandins at injury sites ↓ → pain and swelling ease"],
      ["🩸", "Platelets", "Blocks TXA₂ in platelets → clots form less easily (low-dose heart protection)"],
      ["🫙", "Stomach", "Also blocks protective prostaglandins → stomach irritation risk"],
    ],
    paracetamol: [
      ["🧠", "Brain & fever", "Works mainly in the CNS → fever and pain signals fall"],
      ["🩹", "Pain centres", "Raises the pain threshold in brain and spinal cord"],
      ["🔥", "Inflammation", "Almost no effect at swollen injury sites"],
      ["🫙", "Stomach", "Gentle on the stomach at normal doses"],
    ],
    acetaminophen: [
      ["🧠", "Brain & fever", "Works mainly in the CNS → fever and pain signals fall"],
      ["🩹", "Pain centres", "Raises the pain threshold in brain and spinal cord"],
      ["🔥", "Inflammation", "Almost no effect at swollen injury sites"],
      ["🫙", "Stomach", "Gentle on the stomach at normal doses"],
    ],
    ibuprofen: [
      ["🧠", "Brain & fever", "Hypothalamus heat-centre → fever falls"],
      ["🔥", "Inflammation", "COX block at injury sites → swelling and pain ease"],
      ["🩸", "Platelets", "Mild, reversible effect on clotting"],
      ["🫙", "Stomach", "Irritates the stomach lining more than paracetamol"],
    ],
    metformin: [
      ["🫁", "Liver", "Glucose production by the liver drops"],
      ["💪", "Muscle", "Muscles take up glucose from the blood more easily"],
      ["🍬", "Blood sugar", "Fasting and after-meal sugar both fall"],
      ["⚖️", "Weight", "Weight-neutral or slight loss — unlike some diabetes drugs"],
    ],
    amlodipine: [
      ["🩸", "Blood vessels", "Arterial walls relax → pressure falls"],
      ["❤️", "Heart", "Afterload drops → the heart works easier"],
      ["🦵", "Swelling", "Ankle swelling can occur (common effect)"],
    ],
    atorvastatin: [
      ["🫁", "Liver", "LDL receptors increase → LDL cleared faster"],
      ["🧈", "Blood lipids", "LDL ↓ · triglycerides ↓ · HDL slightly ↑"],
      ["🛡️", "Vessels", "Plaque stabilisation → lower heart-attack risk"],
    ],
    omeprazole: [
      ["🫙", "Stomach", "Proton pumps shut down → acid output falls"],
      ["🔥", "Oesophagus", "Less acid reflux → heartburn settles"],
      ["🩹", "Ulcers", "Low-acid environment lets ulcers heal"],
    ],
    azithromycin: [
      ["🦠", "Bacteria", "50S ribosome blocked → bacteria cannot make protein"],
      ["⏱️", "Tissue", "Concentrates inside white cells → delivered to infection sites"],
      ["🧫", "Growth", "Bacteriostatic — growth stops, immune system clears the rest"],
    ],
    amoxicillin: [
      ["🧱", "Cell wall", "Wall-building enzymes blocked → weak spots form"],
      ["🦠", "Bacteria", "Burst under osmotic pressure (bactericidal)"],
      ["⏱️", "Speed", "Fast kill on dividing bacteria"],
    ],
    salbutamol: [
      ["🫁", "Airways", "Bronchial smooth muscle relaxes → airways widen"],
      ["💨", "Breathing", "Wheeze and breathlessness ease within minutes"],
      ["❤️", "Heart", "Higher doses can cause tremor and faster pulse"],
    ],
    albuterol: [
      ["🫁", "Airways", "Bronchial smooth muscle relaxes → airways widen"],
      ["💨", "Breathing", "Wheeze and breathlessness ease within minutes"],
      ["❤️", "Heart", "Higher doses can cause tremor and faster pulse"],
    ],
    cetirizine: [
      ["🤧", "Allergy", "H₁ receptors blocked → histamine effect fades"],
      ["🧠", "CNS", "Less sedating than older antihistamines"],
      ["👁️", "Eyes & nose", "Itching, sneezing and runny nose settle"],
    ],
  };
  const PD_FACTS = {
    aspirin:       { onset: "≈ 15–30 min (oral)", duration: "≈ 4–6 h (dose-dependent)" },
    paracetamol:   { onset: "≈ 30–60 min", duration: "≈ 4–6 h" },
    acetaminophen: { onset: "≈ 30–60 min", duration: "≈ 4–6 h" },
    ibuprofen:     { onset: "≈ 30–60 min", duration: "≈ 4–6 h" },
    metformin:     { onset: "days (effect builds)", duration: "≈ 8–12 h (per dose)" },
    amlodipine:    { onset: "≈ 1–2 h (peak over days)", duration: "24 h+ (long-acting)" },
    atorvastatin:  { onset: "days–weeks (lipids)", duration: "24 h (once daily)" },
    omeprazole:    { onset: "≈ 1–2 h (acid falls)", duration: "up to 72 h (pump turnover)" },
    azithromycin:  { onset: "hours", duration: "days (tissue persistence)" },
    amoxicillin:   { onset: "≈ 1–2 h", duration: "≈ 6–8 h" },
    salbutamol:    { onset: "≈ 5–15 min (inhaled)", duration: "≈ 4–6 h" },
    albuterol:     { onset: "≈ 5–15 min (inhaled)", duration: "≈ 4–6 h" },
    cetirizine:    { onset: "≈ 1 h", duration: "≈ 24 h" },
  };
  // honest fallback effect cards from the drug's OWN label text
  function genericEffects(dossier) {
    const t = [
      dossier.clinical && dossier.clinical.pharmacodynamics,
      dossier.mechanisms && dossier.mechanisms[0] && dossier.mechanisms[0].description,
      dossier.clinical && dossier.clinical.mechanism
    ].filter(Boolean).join(" ");
    if (!t) return null;
    const pairs = [
      [/fever|pyrex/i, "🌡️", "Fever"], [/inflamm|swell/i, "🔥", "Inflammation"],
      [/pain|analges/i, "🩹", "Pain"], [/platelet|clot|thromb/i, "🩸", "Clotting"],
      [/stomach|gastr|gastro|acid/i, "🫙", "Stomach"], [/bronch|airway|breath|wheez/i, "🫁", "Airways"],
      [/bacter|ribosom|cell wall|antimicrob/i, "🦠", "Microbes"], [/sugar|glucose|insulin/i, "🍬", "Blood sugar"],
      [/cholesterol|lipid/i, "🧈", "Lipids"], [/heart|blood pressure|vascular|vessel/i, "❤️", "Heart & vessels"],
      [/histamine|allerg/i, "🤧", "Allergy"], [/seizure|epilep|cns|sedat/i, "⚡", "CNS"],
    ];
    const sents = t.split(". ").map(s => s.trim()).filter(s => s.length > 24).slice(0, 3);
    if (!sents.length) return null;
    return sents.map(s => {
      const hit = pairs.find(p => p[0].test(s));
      return hit ? [hit[1], hit[2], clip(s, 110)] : ["🧬", "Clinical effect", clip(s, 110)];
    });
  }
  function curatedEffects(dossier) {
    const k = (dossier.query || dossier.displayName || "").toLowerCase();
    return PD_EFFECTS[k] || PD_EFFECTS[(dossier.displayName || "").toLowerCase()] || null;
  }

  function curated(d, key) {
    const hit = (CURATED[(d.query || "").toLowerCase()] || CURATED[(d.displayName || "").toLowerCase()]);
    return hit && hit[key] ? hit[key] + "  · textbook ref." : null;
  }

  // Keep fact chips compact — journey cards show anchors, not label walls.
  function clip(s, n = 130) {
    const t = String(s).replace(/\s+/g, " ").trim();
    if (t.length <= n) return t;
    const cut = t.slice(0, n);
    const sp = cut.lastIndexOf(" ");
    return (sp > 60 ? cut.slice(0, sp) : cut).trim() + "…";
  }

  // journey chip values: strip label-heading chrome, keep them compact
  function cleanChip(s, n = 110) {
    let t = String(s == null ? "" : s).replace(/\s+/g, " ").trim()
      .replace(/^\d+(?:\.\d+)?\s*[.:)]?\s*/, "")
      .replace(/^(?:&\s*)?(?:and\s+)?(?:DOSAGE FORMS?(?:\s+AND)?\s+STRENGTHS?|STRENGTHS?|DESCRIPTION|CLINICAL PHARMACOLOGY|PHARMACOKINETICS|INDICATIONS(?:\s+AND\s+USAGE)?|HOW SUPPLIED(?:\s*\/?\s*STORAGE)?|WARNINGS(?:\s+AND\s+PRECAUTIONS)?|ADVERSE REACTIONS|DOSAGE(?:\s+AND\s+ADMINISTRATION)?)\s*[:\-–]?\s*/i, "");
    return clip(t, n);
  }
  // stage-1 fact: dosage form + strengths, compact ("Tablets — 500 mg / 850 mg")
  function shortForms(d) {
    const t = (d.clinical && d.clinical.dosageForms) ? String(d.clinical.dosageForms) : "";
    if (!t) return null;
    const forms = [...new Set((t.match(/tablets?|capsules?|syrup|suspension|injection|solution|cream|ointment|gel|patch|inhal(?:er|ers)|drops?|spray|lozenges?|powder|granules?|suppositor(?:y|ies)/gi) || [])
      .map(s => s[0].toUpperCase() + s.slice(1).toLowerCase()))];
    const strengths = [...new Set((t.match(/\b\d+(?:[.,]\d+)?\s?(?:mg|mcg|µg|g|ml|%)(?![a-z])/gi) || []).map(s => s.trim()))].slice(0, 4);
    const core = [forms.join(" · "), strengths.join(" / ")].filter(Boolean).join(" — ");
    return core || cleanChip(t, 80);
  }
  // stage-2 fact: the real salt/form name ("Metformin hydrochloride"), never molecule type
  function saltForm(d) {
    const t = [
      d.clinical && d.clinical.dosageForms,
      d.clinical && d.clinical.description,
      d.pubchem && (d.pubchem.synonyms || []).join("; "),
    ].filter(Boolean).join(" ");
    const m = String(t).match(/\b([A-Za-z][A-Za-z\- ]{2,26}?\s(?:hydrochloride|hydrobromide|sodium|sulfate|mesylate|tartrate|bitartrate|acetate|citrate|phosphate|potassium|calcium|maleate|fumarate|succinate|besylate|pamoate|stearate|diolate|edisylate))\b/i);
    return m ? m[1].replace(/\s+/g, " ").trim() : null;
  }

  // Pull a readable snippet of pharmacokinetics text matching a regex.
  function pickPk(d, re) {
    const sources = [
      d.clinical && d.clinical.pharmacokinetics,
      d.clinical && d.clinical.clinicalPharmacology,
      d.clinical && d.clinical.mechanism
    ].filter(Boolean);
    for (const s of sources) {
      // strip leaked label section headings ("3 DOSAGE FORMS AND STRENGTHS …")
      let clean = String(s).replace(/\s+/g, " ").trim()
        .replace(/^\d+(\.\d+)?\s+[A-Z][A-Z0-9 ,\-\/&()]{4,}\s+/, "")
        .replace(/^Description\s+/i, "");
      if (/^NDC\s/i.test(clean)) continue;                 // package-marketing blurb
      // take the first full sentence that matches — never a mid-word slice
      const sentences = clean.split(/(?<=[.!?])\s+/);
      const hit = sentences.find(x => re.test(x));
      if (!hit) continue;
      const out = hit.trim();
      return out.length > 150 ? out.slice(0, 147).replace(/\s+\S*$/, "") + "…" : out;
    }
    return null;
  }

  // Body + journey path (viewBox 0 0 340 560) — layered animated scene
  const BODY_SVG = `
  <svg id="admeSvg" viewBox="0 0 340 560" class="adme-svg" aria-label="Animated drug journey through the human body">
    <defs>
      <radialGradient id="glow" cx="50%" cy="50%" r="50%">
        <stop offset="0%"  stop-color="#7ef7c4" stop-opacity="1"/>
        <stop offset="55%" stop-color="#2dd4bf" stop-opacity=".5"/>
        <stop offset="100%" stop-color="#2dd4bf" stop-opacity="0"/>
      </radialGradient>
      <filter id="softGlow" x="-45%" y="-45%" width="190%" height="190%">
        <feGaussianBlur stdDeviation="2.4" result="b"/>
        <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
      </filter>
    </defs>

    <!-- ambient twinkling field -->
    <g class="adme-stars">
      <circle class="adme-star" cx="42"  cy="84"  r="1.6" style="animation-delay:-1.2s"/>
      <circle class="adme-star" cx="298" cy="118" r="1.3" style="animation-delay:-2.8s"/>
      <circle class="adme-star" cx="58"  cy="242" r="1.2" style="animation-delay:-0.6s"/>
      <circle class="adme-star" cx="306" cy="300" r="1.7" style="animation-delay:-3.4s"/>
      <circle class="adme-star" cx="38"  cy="404" r="1.3" style="animation-delay:-1.9s"/>
      <circle class="adme-star" cx="302" cy="452" r="1.5" style="animation-delay:-2.3s"/>
      <circle class="adme-star" cx="72"  cy="512" r="1.2" style="animation-delay:-4.1s"/>
      <circle class="adme-star" cx="268" cy="540" r="1.4" style="animation-delay:-0.9s"/>
      <circle class="adme-star" cx="120" cy="36"  r="1.3" style="animation-delay:-3.7s"/>
      <circle class="adme-star" cx="232" cy="26"  r="1.6" style="animation-delay:-1.5s"/>
    </g>

    <!-- bloodstream loop (animated flow) -->
    <path id="bloodPath" class="blood-flow"
      d="M170 263 C206 252 226 286 216 322 C206 358 176 378 152 364
         C130 350 122 312 132 286 C142 262 152 255 170 263 Z"
      fill="none" stroke="#f472b6" stroke-opacity=".22" stroke-width="2.2" stroke-linecap="round"/>

    <!-- floating blood cells -->
    <g class="adme-cells">
      <circle r="3.1" fill="#f87171" opacity=".75">
        <animateMotion dur="8s" repeatCount="indefinite"><mpath href="#bloodPath"/></animateMotion>
      </circle>
      <circle r="2.6" fill="#fb7185" opacity=".6">
        <animateMotion dur="10s" begin="-3s" repeatCount="indefinite"><mpath href="#bloodPath"/></animateMotion>
      </circle>
      <circle r="3.4" fill="#fca5a5" opacity=".55">
        <animateMotion dur="12s" begin="-6s" repeatCount="indefinite"><mpath href="#bloodPath"/></animateMotion>
      </circle>
    </g>

    <!-- albumin carrier proteins in the plasma -->
    <g class="albumin">
      <circle class="alb" cx="144" cy="292" r="7"/>
      <circle class="alb" cx="198" cy="306" r="6.4"/>
      <circle class="alb" cx="172" cy="238" r="7"/>
      <circle class="alb" cx="138" cy="258" r="6"/>
    </g>

    <!-- organ labels over the real anatomy (positions match the photo's organs) -->
    <g class="organ-labels">
      <text x="196" y="252" class="organ-label">heart</text>
      <text x="58"  y="318" class="organ-label">liver</text>
      <text x="238" y="332" class="organ-label">stomach</text>
      <text x="118" y="452" class="organ-label">intestine</text>
      <text x="242" y="382" class="organ-label">kidneys</text>
    </g>

    <!-- journey lane (mouth → stomach → gut → heart → liver → kidneys → out) -->
    <path id="journeyLane"
      d="M170 132 C172 210 188 285 194 330 C198 366 178 396 160 414
         C148 388 156 302 170 263 C162 286 152 297 150 319
         C172 302 210 272 218 235 C234 298 206 428 163 493"
      fill="none" stroke="#2dd4bf" stroke-opacity=".12" stroke-width="9" stroke-linecap="round"/>
    <path id="journeyPath"
      d="M170 132 C172 210 188 285 194 330 C198 366 178 396 160 414
         C148 388 156 302 170 263 C162 286 152 297 150 319
         C172 302 210 272 218 235 C234 298 206 428 163 493"
      fill="none" stroke="#2dd4bf" stroke-opacity=".4" stroke-width="2.6"
      stroke-dasharray="2 9" stroke-linecap="round" class="journey-dash"/>

    <!-- dissolution burst: tablet crumbling into drug particles at the stomach -->
    <g id="dissolveBurst" opacity="0">
      <circle class="mini-drug" cx="188" cy="318" r="3.2"/>
      <circle class="mini-drug" cx="180" cy="330" r="2.6"/>
      <circle class="mini-drug" cx="202" cy="326" r="2.8"/>
      <circle class="mini-drug" cx="186" cy="342" r="2.2"/>
      <circle class="mini-drug" cx="200" cy="340" r="2.5"/>
      <circle class="mini-drug" cx="192" cy="351" r="2"/>
    </g>

    <!-- moving particle (comet) -->
    <g id="admeParticle" opacity="0">
      <circle r="30" fill="url(#glow)"/>
      <circle r="12" fill="none" stroke="#7ef7c4" stroke-opacity=".5" stroke-width="1.5" class="particle-ring"/>
      <circle r="7.5" fill="#7ef7c4" stroke="#ecfeff" stroke-width="1.6"/>
      <circle r="2.6" fill="#ffffff" opacity=".9"/>
    </g>

    <!-- stage markers -->
    <g id="admeMarkers"></g>
  </svg>`;

  // Marker anchor points — measured against the anatomy photo (490×775):
  // mouth 23%, heart 47%, liver 57%, stomach 59%, kidneys 67%, gut 74%, bladder 88%.
  // Coordinates are in the 340×560 viewBox; the photo + SVG share one aspect box
  // (css .adme-visual aspect-ratio), so these fractions hold at every screen size.
  const MARKERS = [
    { x: 170, y: 132, at: 0.02, label: "1", stage: "admin" },
    { x: 194, y: 330, at: 0.25, label: "2", stage: "dissolve" },
    { x: 160, y: 414, at: 0.34, label: "3", stage: "absorb" },
    { x: 170, y: 263, at: 0.62, label: "4", stage: "distribute" },
    { x: 150, y: 319, at: 0.71, label: "5", stage: "metabolize" },
    { x: 218, y: 235, at: 0.80, label: "6", stage: "effect" },
    { x: 163, y: 493, at: 0.97, label: "7", stage: "excrete" },
  ];

  let state = { raf: null, playing: false, progress: 0, dossier: null, activeStage: -1 };

  function renderAdme(container, dossier) {
    state.dossier = dossier;
    state.progress = 0;
    state.activeStage = -1;

    container.innerHTML = `
      <div class="adme-grid">
        <div class="adme-visual">
          <div class="body-photo" style="background-image:url('${(typeof ART_DATA !== "undefined" && ART_DATA["body-map"]) ? ART_DATA["body-map"] : "video/body-map.jpg"}')"></div>
          ${BODY_SVG}
          <div class="adme-controls">
            <button class="btn btn-primary" id="admePlay">▶ Play journey</button>
            <button class="btn btn-ghost" id="admeReset">↺ Reset</button>
            <input type="range" id="admeScrub" min="0" max="1000" value="0" class="adme-scrub" aria-label="Journey progress">
          </div>
        </div>
        <div class="adme-stages">
          ${STAGES.map(s => `
            <div class="adme-stage" id="stage-${s.key}" data-stage="${s.key}">
              <div class="adme-stage-head">
                <span class="adme-badge">${s.n}</span>
                <h4>${s.title}</h4>
                <span class="adme-organ">${s.organ}</span>
              </div>
              <p>${s.body}</p>
              <div class="adme-facts" id="facts-${s.key}"></div>
            </div>`).join("")}
        </div>
      </div>`;

    // fill in real ADMET facts where the dossier has them
    STAGES.forEach(s => {
      const box = container.querySelector(`#facts-${s.key}`);
      if (!box) return;
      const seenVals = new Set();
      const rows = s.fields.map(([label, fn]) => {
        let val = null;
        try { val = fn(dossier); } catch (e) { val = null; }
        if (!val) return "";
        const v = cleanChip(val);
        if (seenVals.has(v)) return "";               // never show the same fact twice on one card
        seenVals.add(v);
        return `<div class="adme-fact"><span>${label}</span><em>${escapeHtml(v)}</em></div>`;
      }).join("");
      box.innerHTML = rows || `<div class="adme-fact muted"><span>Educational model</span><em>Exact ${s.title.toLowerCase()} figures vary by product & dose</em></div>`;
    });

    // draw numbered markers along the path
    const svg = container.querySelector("#admeSvg");
    const path = container.querySelector("#journeyPath");
    const markerG = container.querySelector("#admeMarkers");
    const L = path.getTotalLength();
    MARKERS.forEach(m => {
      markerG.insertAdjacentHTML("beforeend",
        `<g class="adme-marker" data-stage="${m.stage}">
           <circle cx="${m.x}" cy="${m.y}" r="11" class="marker-halo"/>
           <circle cx="${m.x}" cy="${m.y}" r="11" class="marker-ring"/>
           <text x="${m.x}" y="${m.y + 4}" text-anchor="middle" class="marker-text">${m.label}</text>
         </g>`);
    });

    // controls
    const playBtn = container.querySelector("#admePlay");
    const resetBtn = container.querySelector("#admeReset");
    const scrub = container.querySelector("#admeScrub");

    playBtn.addEventListener("click", () => state.playing ? pauseJourney(playBtn) : playJourney(playBtn));
    resetBtn.addEventListener("click", () => {
      pauseJourney(playBtn);
      state.progress = 0;
      scrub.value = 0;
      drawFrame(container, 0);
      setActiveStage(container, -1);
    });
    scrub.addEventListener("input", () => {
      pauseJourney(playBtn);
      const p = scrub.value / 1000;
      state.progress = p;
      drawFrame(container, p);
    });

    // stage card click → jump
    container.querySelectorAll(".adme-stage").forEach((el, i) => {
      el.addEventListener("click", () => {
        pauseJourney(playBtn);
        const m = MARKERS[i];
        state.progress = m.at;
        scrub.value = m.at * 1000;
        drawFrame(container, m.at);
        setActiveStage(container, i, true);   // only an explicit click may move the page
      });
    });

    drawFrame(container, 0);
    // gentle autoplay the first time it renders
    setTimeout(() => playJourney(playBtn), 450);
  }

  function playJourney(btn) {
    state.playing = true;
    if (btn) btn.textContent = "⏸ Pause";
    let last = performance.now();
    const step = (now) => {
      if (!state.playing) return;
      const dt = (now - last) / 1000; last = now;
      state.progress += dt * 0.11;               // ≈9 s full journey
      if (state.progress >= 1) {
        state.progress = 1;
        pauseJourney(btn);
      }
      const container = document.getElementById("admeMount");
      if (!container) return;
      const scrub = container.querySelector("#admeScrub");
      if (scrub) scrub.value = state.progress * 1000;
      drawFrame(container, state.progress);
      state.raf = requestAnimationFrame(step);
    };
    state.raf = requestAnimationFrame(step);
  }

  function pauseJourney(btn) {
    state.playing = false;
    if (state.raf) cancelAnimationFrame(state.raf);
    if (btn) btn.textContent = "▶ Play journey";
  }

  function drawFrame(container, p) {
    const path = container.querySelector("#journeyPath");
    const particle = container.querySelector("#admeParticle");
    if (!path || !particle) return;
    const L = path.getTotalLength();
    const pt = path.getPointAtLength(L * p);
    particle.setAttribute("transform", `translate(${pt.x} ${pt.y})`);
    particle.setAttribute("opacity", p > 0 && p < 1 ? "1" : (p >= 1 ? "1" : "0"));

    // dissolution burst — tablet crumbling into particles near the stomach
    const burst = container.querySelector("#dissolveBurst");
    if (burst) {
      const w = Math.max(0, 1 - Math.abs(p - 0.20) / 0.13);        // triangular visibility window
      burst.setAttribute("opacity", (w * 0.95).toFixed(3));
      const s = 0.55 + 0.75 * Math.min(1, Math.max(0, (p - 0.08) / 0.14));
      burst.setAttribute("transform", `translate(152 234) scale(${s.toFixed(3)}) translate(-152 -234)`);
    }

    // marker highlight
    container.querySelectorAll(".adme-marker").forEach((el) => {
      const s = el.dataset.stage;
      const idx = MARKERS.findIndex(m => m.stage === s);
      el.classList.toggle("lit", p >= MARKERS[idx].at - 0.02);
    });

    // active stage card
    let idx = 0;
    for (let i = 0; i < MARKERS.length; i++) if (p >= MARKERS[i].at - 0.03) idx = i;
    setActiveStage(container, idx);

    // liver glows while the metabolism stage is active
    const svg = container.querySelector("#admeSvg");
    if (svg) svg.classList.toggle("stage-metabolize", idx === 4);
  }

  function setActiveStage(container, idx, byUser) {
    if (state.activeStage === idx) return;
    state.activeStage = idx;
    container.querySelectorAll(".adme-stage").forEach((el, i) => {
      el.classList.toggle("active", i === idx);
      // autoplay/scrub NEVER scrolls the page — only the user's own click may
      if (i === idx && byUser && el.scrollIntoView) el.scrollIntoView({ block: "nearest", behavior: "smooth" });
    });
  }

  /* ============================================================
     2. PHARMACODYNAMICS PANEL
     ============================================================ */

  function renderPd(container, dossier) {
    const mech = (dossier.mechanisms && dossier.mechanisms[0]) || null;
    const target = dossier.targets && dossier.targets[0] ? dossier.targets[0] : null;
    const action = (mech && mech.action) ||
      ((dossier.classification && Array.isArray(dossier.classification.moa))
        ? dossier.classification.moa.join(" ") : "") || "MODULATOR";
    const actionClass = /inhibit|antagon|block|suppress/i.test(action) ? "pd-inhibit"
                      : /agon|activat|stimulat|induc/i.test(action) ? "pd-activate"
                      : "pd-modulate";
    const actionVerb = actionClass === "pd-inhibit" ? "blocks / inhibits"
                     : actionClass === "pd-activate" ? "activates / mimics"
                     : "modulates";
    const actionShort = actionClass === "pd-inhibit" ? "blocks"
                     : actionClass === "pd-activate" ? "turns on"
                     : "tunes";

    // ---- flowchart steps: curated per-drug → extracted from real data ----
    const rawKey = (dossier.query || dossier.displayName || "").toLowerCase();
    const flow = MOA_FLOW[rawKey] || MOA_FLOW[(dossier.displayName || "").toLowerCase()] || null;
    const mechTxt = (mech && mech.description) || (dossier.clinical && dossier.clinical.mechanism) || "";
    const targetStep = flow ? flow[0]
      : target ? clip(String(target.name) + (target.type ? " · " + String(target.type).toLowerCase() : ""), 44)
      : clip(String(mechTxt).match(/\b[A-Za-z0-9α-ω\u00b1\u2013\u2014\-\/ ]{2,30}\s(?:enzyme|receptor|channel|protein|pump|transporter|subunit|pathway)/i)?.[0] || "Molecular target", 44);
    const pathStep = flow ? flow[1] : clip(
      String(mechTxt).match(/(?:by|through|via)\s+(?:inhibiting|blocking|reducing|activating|stimulating|binding|antagonis\w+|agonis\w+)[^.]{6,80}/i)?.[0].replace(/^(?:by|through|via)\s+/i, "")
      || String(mechTxt).split(". ")[1] || "Pathway signal changes", 52);
    const outStep = flow ? flow[2] : clip(
      String((dossier.clinical && dossier.clinical.indications) || "").split(/[;.]/)[0].replace(/^(?:for|indicated for|used for|treatment of|management of)\s+/i, "")
      || String(mechTxt).match(/(?:produces?|causes?|results? in|leads to)\s+[^.]{4,60}/i)?.[0] || "Therapeutic effect", 52);

    // ---- DrugBank-grade detail: effect cards + fact profile ----
    const effCards = curatedEffects(dossier) || genericEffects(dossier);
    const facts = PD_FACTS[rawKey] || PD_FACTS[(dossier.displayName || "").toLowerCase()] || {};
    const onset = facts.onset ? facts.onset + "  · textbook ref." : (pickPk(dossier, /onset/i) || "not in our sources");
    const duration = facts.duration ? facts.duration + "  · textbook ref." : (pickPk(dossier, /duration of action/i) || "not in our sources");
    const targetList = (dossier.targets || []).slice(0, 2).map(t => t.name).filter(Boolean).join(" · ") || targetStep;
    const classFx = (dossier.classification && Array.isArray(dossier.classification.epc))
      ? dossier.classification.epc.slice(0, 4) : [];

    // only literature refs with real absolute URLs become links (ChEMBL refs
    // sometimes carry empty/relative urls — those would be dead clicks)
    const goodRefs = (mech && mech.refs ? mech.refs : [])
      .filter(r => r && /^https?:\/\//i.test(String(r.url || ""))).slice(0, 3);

    // DrugBank-style: the detail panel carries the RICHEST mechanism text available
    const moaCandidates = [
      mech && mech.description,
      dossier.clinical && dossier.clinical.mechanism,
      dossier.clinical && dossier.clinical.clinicalPharmacology
    ].filter(Boolean);
    const bestMoa = moaCandidates.sort((a, b) => String(b).length - String(a).length)[0]
      || "Mechanism data not available in free sources for this entry — see clinical pharmacology below.";

    container.innerHTML = `
      <div class="pd-wrap">
        <div class="pd-animation ${actionClass}">
          <h4 class="moa-title">How ${escapeHtml(dossier.displayName)} works — animated mechanism flowchart</h4>
          <div class="moa-flow ${actionClass}">
            <div class="moa-node moa-drug" style="--d:0s">
              <b class="moa-step">1</b><i>💊</i><strong>${escapeHtml(dossier.displayName)}</strong><span>the drug</span>
            </div>
            <div class="moa-link"><span class="moa-arrow"></span><span class="moa-dot"></span><em>acts on</em></div>
            <div class="moa-node moa-target" style="--d:.12s">
              <b class="moa-step">2</b><i>🎯</i><strong>${escapeHtml(targetStep)}</strong><span>molecular target</span>
            </div>
            <div class="moa-link ${actionClass === "pd-inhibit" ? "moa-blocked" : actionClass === "pd-activate" ? "moa-fire" : ""}">
              <span class="moa-arrow"></span><span class="moa-dot"></span><em>${escapeHtml(actionShort)}${actionClass === "pd-inhibit" ? " ⛔" : actionClass === "pd-activate" ? " ⚡" : ""}</em>
            </div>
            <div class="moa-node moa-path" style="--d:.24s">
              <b class="moa-step">3</b><i>🧪</i><strong>${escapeHtml(pathStep)}</strong><span>pathway change</span>
            </div>
            <div class="moa-link"><span class="moa-arrow"></span><span class="moa-dot"></span><em>leads to</em></div>
            <div class="moa-node moa-out" style="--d:.36s">
              <b class="moa-step">4</b><i>✅</i><strong>${escapeHtml(outStep)}</strong><span>therapeutic effect</span>
            </div>
          </div>
          <div class="moa-legend">
            <span>● moving dots = signal flow</span>
            <span><b>⛔</b> = step blocked</span>
            <span><b>⚡</b> = step switched on</span>
            <span>read steps 1 → 4</span>
          </div>
        </div>

        ${effCards && effCards.length ? `
        <h4 class="pd-sub">What it does to the body</h4>
        <div class="pd-effects">
          ${effCards.map((e, i) => `
            <div class="pd-effect-card" style="--d:${i * 90}ms">
              <i>${e[0]}</i><strong>${escapeHtml(e[1])}</strong><p>${escapeHtml(e[2])}</p>
            </div>`).join("")}
        </div>` : ""}

        <div class="pd-facts">
          <div class="pd-fact"><span>⏱ Onset of action</span><em>${escapeHtml(onset)}</em></div>
          <div class="pd-fact"><span>⌛ Duration of action</span><em>${escapeHtml(duration)}</em></div>
          <div class="pd-fact"><span>🎯 Action type</span><em>${escapeHtml(action)} · ${escapeHtml(actionVerb)}</em></div>
          <div class="pd-fact"><span>🧬 Target(s)</span><em>${escapeHtml(targetList)}</em></div>
          ${classFx.length ? `<div class="pd-fact"><span>💊 Class effects (FDA)</span><em>${classFx.map(escapeHtml).join(" · ")}</em></div>` : ""}
        </div>

        <div class="pd-text">
          <div class="pd-detail">
            <h4>Mechanism of action</h4>
            ${detailBody(bestMoa, 420)}
          </div>
          ${dossier.clinical && dossier.clinical.pharmacodynamics ? `
            <div class="pd-detail">
              <h4>Pharmacodynamics</h4>
              ${detailBody(dossier.clinical.pharmacodynamics, 420)}
            </div>` : ""}
          ${goodRefs.length ? `
            <div class="pd-refs">
              ${goodRefs.map(r =>
                `<a class="src-chip" href="${escapeHtml(r.url)}" target="_blank" rel="noopener">${escapeHtml(r.type)}: ${escapeHtml(r.id)}</a>`
              ).join("")}
            </div>` : ""}
        </div>
      </div>`;
  }

  /* ============================================================
     3. PK TEACHING CURVE
     Generic one-compartment plasma-concentration curve annotated
     with Cmax, Tmax and the half-life window — purely educational.
     ============================================================ */

  const escapeHtml = (s) => String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");

  // short, neat prose for PD cards: 1–2 lines, cut at a sentence boundary
  const prose = (s, n = 220) => {
    let t = String(s == null ? "" : s).replace(/\s+/g, " ").trim()
      .replace(/^(description|indications?|pharmacodynamics|mechanism of action)\s*[:\-–]\s*/i, "");
    if (t.length > n) {
      const cut = t.slice(0, n);
      const dot = Math.max(cut.lastIndexOf(". "), cut.lastIndexOf("! "), cut.lastIndexOf("? "));
      t = dot > 60 ? cut.slice(0, dot + 1) : cut.replace(/[,;:\s]+$/, "") + "…";
    }
    return escapeHtml(t);
  };

  // DrugBank-style detail panel body: fuller text, collapsed behind Show more
  function detailBody(s, n = 420) {
    const full = String(s == null ? "" : s).replace(/\s+/g, " ").trim()
      .replace(/^(description|indications?|pharmacodynamics|mechanism of action)\s*[:\-–]\s*/i, "");
    if (!full) return "";
    if (full.length > n) {
      return `<div class="reveal"><div class="reveal-clip">${escapeHtml(clip(full, 900))}</div>
        <button type="button" class="reveal-btn">Show more ▾</button></div>`;
    }
    return `<p>${escapeHtml(full)}</p>`;
  }

  /* ---- Per-drug PK curve: one-compartment oral model DRIVEN BY THIS DRUG'S
     OWN DATA (curated textbook value → FDA label → honest default). The curve
     is computed, never a static picture — different drugs show different
     shapes, slopes and time scales. ---- */
  function rangeToHours(a, b, unit) {
    const mid = (a + b) / 2;
    const u = String(unit)[0].toLowerCase();
    return u === "h" ? mid : u === "m" ? mid / 60 : mid * 24;   // days
  }
  function parseTHours(txt) {
    if (!txt) return null;
    const range = /(\d+(?:[.,]\d+)?)\s*(?:[–—-]|\bto\b)\s*(\d+(?:[.,]\d+)?)\s*(hours?|hrs?\b|h\b|minutes?|mins?\b|min\b|days?\b|d\b)/gi;
    const single = /(\d+(?:[.,]\d+)?)\s*(hours?|hrs?\b|h\b|minutes?|mins?\b|min\b|days?\b|d\b)/gi;
    let best = null, bestBig = false;
    const consider = (h, big) => {
      if (h == null || !isFinite(h) || h <= 0) return;
      if (best == null || (big && !bestBig)) { best = h; bestBig = big; }
    };
    let m;
    while ((m = range.exec(txt))) consider(rangeToHours(+m[1].replace(",", "."), +m[2].replace(",", "."), m[3]), /^h|^d/i.test(m[3]));
    while ((m = single.exec(txt))) consider(rangeToHours(+m[1].replace(",", "."), +m[1].replace(",", "."), m[2]), /^h|^d/i.test(m[2]));
    return best;
  }
  function fmtH(h) {
    if (h == null || !isFinite(h)) return "—";
    if (h < 1) return Math.round(h * 60) + " min";
    if (h >= 48) return (Math.round(h / 24 * 10) / 10) + " d";
    return (Math.round(h * 10) / 10) + " h";
  }
  // solve ka from the drug's real Tmax:  Tmax = ln(ka/ke)/(ka-ke)
  function solveKa(ke, tmax) {
    if (!(tmax > 0) || !(ke > 0)) return 3 * ke;
    const f = (ka) => Math.log(ka / ke) / (ka - ke) - tmax;
    let lo = ke * 1.0001, hi = ke * 1e4;
    if (f(lo) <= 0) return lo;
    if (f(hi) >= 0) return hi;
    for (let i = 0; i < 40; i++) {
      const mid = (lo + hi) / 2;
      if (f(mid) > 0) lo = mid; else hi = mid;
    }
    return (lo + hi) / 2;
  }
  function renderPkCurve(container, d) {
    d = d || {};
    const hlTxt = curated(d, "halfLife") || pickPk(d, /half.life|t½|t\s?1\/2/i);
    const tmTxt = pickPk(d, /t\s?max|time to peak|peak (?:plasma|serum)/i);
    const hlSrc = curated(d, "halfLife") ? "textbook ref." : (hlTxt ? "FDA label" : null);
    const tHalf = parseTHours(hlTxt) || 3;                 // honest default when no data
    const ke = Math.LN2 / tHalf;
    const tMaxH = parseTHours(tmTxt) || 0.79 * tHalf;      // 0.79·t½ ⇔ ka = 3·ke
    const ka = solveKa(ke, tMaxH);
    const tPeak = Math.log(ka / ke) / (ka - ke);
    const cPeak = Math.exp(-ke * tPeak) - Math.exp(-ka * tPeak) || 1;

    const span = Math.max(4.2 * tHalf, 2.6 * tPeak, 1);
    const unitDays = span > 72;
    const axisUnit = unitDays ? "days" : "hours";
    const toU = (t) => unitDays ? t / 24 : t;

    const pts = [];
    for (let i = 0; i <= 120; i++) {
      const t = (span * i) / 120;
      const c = (Math.exp(-ke * t) - Math.exp(-ka * t)) / cPeak;
      pts.push([t, c]);
    }
    const W = 640, H = 300, padL = 56, padB = 42, padT = 24, padR = 20;
    const x = t => padL + (t / span) * (W - padL - padR);
    const y = c => H - padB - (c / 1.15) * (H - padT - padB);
    const line = pts.map(([t, c], i) => `${i ? "L" : "M"}${x(t).toFixed(1)},${y(c).toFixed(1)}`).join(" ");
    const area = `${line} L${x(span)},${y(0)} L${x(0)},${y(0)} Z`;

    // therapeutic window band (illustrative, relative units)
    const winTop = y(0.85), winBot = y(0.35);

    // axis ticks — real time values for THIS curve
    const ticks = [0, 0.25, 0.5, 0.75, 1].map(f => {
      const t = span * f;
      return `<line x1="${x(t)}" y1="${H - padB}" x2="${x(t)}" y2="${H - padB + 5}" stroke="#475569"/>
        <text x="${x(t)}" y="${H - padB + 17}" text-anchor="middle" class="pk-label" fill="#64748b">${fmtH(toU(t))}</text>`;
    }).join("");

    const name = escapeHtml(d.displayName || "this drug");
    const hlLabel = hlTxt ? clip(String(hlTxt).replace(/\s*·\s*textbook ref\.$/, ""), 42) : "≈ 3 h (no data — default)";
    const note = `Simulated one-compartment curve for ${name} — built from its own data: t½ ${escapeHtml(hlLabel)}${hlSrc ? ` (${hlSrc})` : ""}${tmTxt ? ` · ${/^t\s?max/i.test(String(tmTxt)) ? escapeHtml(clip(String(tmTxt), 44)) : "Tmax " + escapeHtml(clip(String(tmTxt), 40))}` : ""}. Real curves vary by dose, formulation and patient.`;

    container.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" class="pk-svg" aria-label="Plasma concentration versus time curve for ${name}">
        <defs>
          <linearGradient id="pkFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#2dd4bf" stop-opacity=".35"/>
            <stop offset="100%" stop-color="#2dd4bf" stop-opacity="0"/>
          </linearGradient>
        </defs>

        <rect x="${padL}" y="${winTop}" width="${W - padL - padR}" height="${winBot - winTop}"
              fill="#22d3ee" opacity=".07" rx="6"/>
        <text x="${W - padR - 8}" y="${winTop + 16}" text-anchor="end" class="pk-label" fill="#67e8f9">
          Therapeutic window (illustrative)
        </text>

        <!-- axes -->
        <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${H - padB}" stroke="#475569"/>
        <line x1="${padL}" y1="${H - padB}" x2="${W - padR}" y2="${H - padB}" stroke="#475569"/>
        ${ticks}

        <path d="${area}" fill="url(#pkFill)"/>
        <path d="${line}" fill="none" stroke="#2dd4bf" stroke-width="2.8" stroke-linecap="round"
              stroke-dasharray="1400" stroke-dashoffset="1400">
          <animate attributeName="stroke-dashoffset" from="1400" to="0" dur="1.6s" fill="freeze"/>
        </path>

        <!-- Cmax / Tmax annotation — positioned from the drug's real Tmax -->
        <line x1="${x(tPeak)}" y1="${y(1)}" x2="${x(tPeak)}" y2="${H - padB}" stroke="#f472b6" stroke-dasharray="4 4"/>
        <circle cx="${x(tPeak)}" cy="${y(1)}" r="5" fill="#f472b6"/>
        <text x="${x(tPeak) + 8}" y="${y(1) - 8}" class="pk-label" fill="#f9a8d4">Cmax (peak)</text>
        <text x="${x(tPeak)}" y="${H - padB + 31}" text-anchor="middle" class="pk-label" fill="#f9a8d4">Tmax ≈ ${fmtH(toU(tPeak))}</text>

        <!-- half-life window — spans this drug's real t½ -->
        <line x1="${x(tPeak)}" y1="${y(0.5)}" x2="${x(tPeak + tHalf)}" y2="${y(0.5)}"
              stroke="#facc15" stroke-width="1.6"/>
        <text x="${x(tPeak + tHalf) + 6}" y="${y(0.5) + 4}" class="pk-label" fill="#fde047">
          t½ ≈ ${escapeHtml(hlLabel)}
        </text>

        <text x="${(W + padL) / 2}" y="${H - 8}" text-anchor="middle" class="pk-label">Time →  (${axisUnit})</text>
        <text x="16" y="${H / 2}" text-anchor="middle" class="pk-label" transform="rotate(-90 16 ${H / 2})">Plasma concentration →</text>
      </svg>
      <p class="pk-note">${note}</p>`;
  }

  function pkSnapshot(d) {
    return {
      bioavailability: curated(d, "bioavailability") || pickPk(d, /bioavailability/i),
      halfLife: curated(d, "halfLife") || pickPk(d, /half.life|t½|t\s?1\/2/i),
      proteinBinding: curated(d, "proteinBinding") || pickPk(d, /protein.bind/i),
    };
  }
  return { renderAdme, renderPd, renderPkCurve, escapeHtml, textbook: curated, cleanChip, shortForms, saltForm, pkSnapshot };
})();

window.VISUALS = window.VISUALS || VISUALS;

/* ============================================================
   DHANVANTARI — memory.js
   🧠 Memory Lab — turn every drug report into recall-first study:
   · a one-line mnemonic hook
   · 5 keyword memory anchors (DrugBank gives narrative — we give anchors)
   · keyword chips for fast visual scanning
   · tap-to-flip self-test flashcards built from the drug's real data
   Facts come only from the dossier; unknown values say so honestly.
   ============================================================ */

const MEMORY = (() => {

  const esc = (s) => String(s ?? "").replace(/[&<>\"']/g, c =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  /* ------------------------------------------------------------
     CURATED memory layer — hand-written, exam-accurate hooks for
     the most-searched drugs. Every anchor states a true fact.
     ------------------------------------------------------------ */
  const CURATED = {
    aspirin: {
      mnemonic: "ASPIRIN = A SPIRit that LOCKs the COX door — permanently.",
      anchors: [
        ["Irreversible COX block", "Acetylates COX-1/COX-2 so the enzyme can never recover. Platelets cannot make new COX — the antiplatelet effect lasts 7–10 days."],
        ["Dose decides the job", "Low dose → antiplatelet. Medium → pain/fever. High → anti-inflammatory."],
        ["Tinnitus = toxic bell", "Ringing ears, sweating, hyperventilation → salicylate toxicity — the exam triad."],
        ["Reye's syndrome", "Never give to children with viral fever — liver and brain catastrophe."],
        ["GI irritation", "Direct gastric insult plus lost prostaglandin protection → ulcers and bleeding."],
      ],
      chips: ["irreversible COX-1/2", "antiplatelet 7–10 days", "tinnitus toxicity", "Reye's in kids", "GI bleed risk"],
      pk_hook: "Low-dose bioavailability ~40–50% — but the antiplatelet effect outlives the drug in blood.",
      pd_hook: "Anchor the name to the action: A-SPIR-in acetylates the COX — the enzyme never recovers.",
      safety_hook: "Tinnitus before collapse, Reye's in kids — the two safety flags to memorise.",
    },
    paracetamol: {
      mnemonic: "PARA-CET-a-MOL: the MOLecule makes NAPQI — the liver's villain.",
      aliases: ["acetaminophen", "paracetamol", "pcm"],
      anchors: [
        ["Central, not peripheral", "Acts mainly in the CNS. Almost no anti-inflammatory or gut action."],
        ["NAPQI is the villain", "Normal doses: glutathione detoxes NAPQI. Overdose: glutathione runs out → liver necrosis."],
        ["Antidote = NAC", "N-acetylcysteine rebuilds glutathione — give it early in overdose."],
        ["Gentle on the stomach", "No significant GI bleeding, no platelet effect — safe where NSAIDs are not."],
        ["Fever & pain only", "Analgesic + antipyretic. Not an anti-inflammatory — remember that contrast."],
      ],
      chips: ["central action", "NAPQI hepatotoxicity", "NAC antidote", "no anti-inflammatory", "sulfation + glucuronidation"],
      pk_hook: "High oral bioavailability, hepatic metabolism — the NAPQI branch is the one to remember.",
      pd_hook: "Central COX block only — 'cet' for central: no gut, no inflammation relief.",
      safety_hook: "Overdose = liver failure via NAPQI. Antidote NAC — memorise the pair together.",
    },
    ibuprofen: {
      mnemonic: "IBU-PRO-fen — a 'fen' NSAID: REVERSIBLE COX block, unlike aspirin.",
      anchors: [
        ["Reversible NSAID", "Reversibly inhibits COX-1 and COX-2 — the block wears off, unlike aspirin."],
        ["Triad of action", "Analgesic + antipyretic + anti-inflammatory — all three."],
        ["GI & kidney watch", "NSAID ulcers, sodium retention, reduced renal perfusion."],
        ["Overdose = renal failure", "Main dangers: acute kidney injury and CNS depression."],
        ["Prodrug flip", "Inactive R-form converts to the active S-form inside the body."],
      ],
      chips: ["reversible COX-1/2", "analgesic+antipyretic+anti-inflammatory", "GI ulcer risk", "renal perfusion ↓", "R→S activation"],
      pk_hook: "Fast absorption, hepatic metabolism, renal excretion — quick in, quick out.",
      pd_hook: "Reversible COX block — one word to contrast with aspirin: reversible.",
      safety_hook: "Stomach and kidneys — the two organs NSAIDs hurt first.",
    },
    metformin: {
      mnemonic: "MET-for-MIN — the MINimal-risk diabetes drug: no weight gain, no hypos.",
      anchors: [
        ["First-line Type 2", "The go-to oral drug for type 2 diabetes — worldwide."],
        ["Liver switch-off", "Main action: reduces hepatic gluconeogenesis; also raises insulin sensitivity."],
        ["Weight-neutral hero", "No weight gain, and it does not cause hypoglycaemia on its own."],
        ["Lactic acidosis", "Rare but serious — avoid in severe renal impairment."],
        ["Gut + B12", "Diarrhoea early on; long-term use depletes vitamin B12."],
      ],
      chips: ["↓ hepatic gluconeogenesis", "insulin sensitizer", "no hypoglycemia alone", "lactic acidosis risk", "B12 deficiency"],
      pk_hook: "Not metabolised — excreted unchanged by kidneys; very low bioavailability at high doses.",
      pd_hook: "Remember the liver switch: metformin turns down gluconeogenesis first.",
      safety_hook: "Lactic acidosis + B12 — the two long-tail flags. GI upset is early and common.",
    },
    atorvastatin: {
      mnemonic: "STATIN = STOPS the reductase → liver pulls LDL out of the blood.",
      anchors: [
        ["HMG-CoA reductase inhibitor", "Blocks the rate-limiting enzyme of cholesterol synthesis in the liver."],
        ["LDL falls hard", "Potent LDL-C lowering; also ↑ HDL, ↓ triglycerides."],
        ["Night dosing", "Cholesterol synthesis peaks at night — statins work best in the evening."],
        ["Muscle watch", "Myopathy risk rises with fibrates, niacin or high doses."],
        ["Pregnancy = no", "Contraindicated in pregnancy and lactation."],
      ],
      chips: ["HMG-CoA reductase ↓", "LDL ↓↓", "myopathy risk", "hepatotoxicity monitoring", "avoid in pregnancy"],
      pk_hook: "Extensive first-pass metabolism — CYP3A4 is the interaction hotspot.",
      pd_hook: "One chain to memorise: statin → reductase ↓ → liver ↑ LDL receptors → LDL ↓.",
      safety_hook: "Muscle pain = stop-and-check. Liver enzymes and pregnancy status need watching.",
    },
    amoxicillin: {
      mnemonic: "AMOXI-CILLIN — a CILLIN (β-lactam) that kills growing bacteria in TIME doses.",
      anchors: [
        ["β-lactam antibiotic", "Aminopenicillin: binds penicillin-binding proteins → blocks cell-wall building."],
        ["Time-dependent killer", "Effect depends on time above MIC — doses must be spaced evenly."],
        ["β-lactamase defeats it", "Bacteria with β-lactamase destroy it → pair with clavulanate."],
        ["Rash in mono", "A rash is almost guaranteed if given in glandular fever (EBV infection)."],
        ["Diarrhoea & C. diff", "Gut flora takes a hit — watch for C. difficile colitis."],
      ],
      chips: ["β-lactam", "cell-wall synthesis ↓", "time-dependent killing", "β-lactamase risk", "EBV rash"],
      pk_hook: "Well absorbed orally, renal excretion unchanged — dose adjust in kidney impairment.",
      pd_hook: "Anchor: penicillin-binding proteins + cell wall = the only door amoxicillin needs.",
      safety_hook: "EBV rash and C. difficile — the two 'never forget' safety pairings.",
    },
    omeprazole: {
      mnemonic: "OmePRAZOLE — blocks the PROton pump: the final gate of stomach acid.",
      anchors: [
        ["Irreversible PPI", "Blocks H⁺/K⁺ ATPase — the final acid step — until new pumps are made."],
        ["Prodrug needs acid", "Activated only in the acidic canaliculi of the parietal cell."],
        ["Before meals", "Give 30–60 minutes before food — pumps are most active then."],
        ["Long-term watch", "↑ C. difficile risk, ↓ magnesium, ↓ B12, fracture risk."],
        ["CYP2C19 interaction", "Reduces activation of clopidogrel — the classic exam pairing."],
      ],
      chips: ["irreversible H⁺/K⁺ ATPase", "prodrug (acid-activated)", "before meals", "CYP2C19", "↓ Mg, ↓ B12"],
      pk_hook: "Acid-labile drug given enteric-coated; hepatic CYP2C19 metabolism shapes its dose.",
      pd_hook: "Proton pump = the LAST gate of acid. Omeprazole welds it shut (irreversibly).",
      safety_hook: "Clopidogrel interaction + long-term Mg/B12 fall — memorise with the pump block.",
    },
    amlodipine: {
      mnemonic: "AM-LO-DIPINE — a DIPINE (DHP) that opens vessels: amLO = long acting, LOW pressure.",
      anchors: [
        ["Dihydropyridine CCB", "Blocks L-type Ca²⁺ channels in vascular smooth muscle → vessels relax."],
        ["Long half-life hero", "Half-life ~30–50 h → smooth 24-hour control with once-daily dosing."],
        ["Ankle oedema", "Dose-dependent ankle swelling and flushing — from arteriolar dilation."],
        ["Vasoselective", "Acts on vessels far more than heart muscle — no significant bradycardia."],
        ["Chronic, not acute", "Slow onset — for chronic hypertension and stable angina, not emergencies."],
      ],
      chips: ["L-type Ca²⁺ block", "vasodilation", "t½ 30–50 h", "ankle oedema", "once-daily"],
      pk_hook: "Long half-life, hepatic metabolism — the reason one pill covers a full day.",
      pd_hook: "DHP = vessels. Contrast with verapamil = heart. One word separates them.",
      safety_hook: "Ankle oedema is the signature side effect — dose-related, not heart failure.",
    },
    cetirizine: {
      mnemonic: "CETIRIZINE — the quiet H1 blocker: settle the itch WITHOUT the sleep.",
      anchors: [
        ["2nd-gen H1 blocker", "Inverse agonist at H1 receptors — calms allergy with little sedation."],
        ["Less sleepy than classics", "Crosses the blood–brain barrier far less than diphenhydramine."],
        ["Allergy triad", "Allergic rhinitis, urticaria, itch — the everyday uses."],
        ["Renal excretion", "Mostly unchanged in urine — reduce dose in kidney impairment."],
        ["Quick onset", "Works within an hour; once-daily dosing."],
      ],
      chips: ["H1 inverse agonist", "non-sedating (mostly)", "rhinitis & urticaria", "renal elimination", "once-daily"],
      pk_hook: "Renal excretion unchanged — the one number that matters in dose adjustment.",
      pd_hook: "H1 inverse agonist — 'cet' settles histamine without the sedation of old antihistamines.",
      safety_hook: "Sedation still possible — but mild. Kidney impairment is where caution lives.",
    },
    azithromycin: {
      mnemonic: "AZITHRO-MYCIN — a MYCIN (macrolide): parks on 50S, stops the ribosome.",
      anchors: [
        ["50S ribosome blocker", "Binds the 50S subunit → blocks translocation → protein synthesis stops."],
        ["Z-pack magic", "Very long tissue half-life → 3–5 day courses still cure the infection."],
        ["Atypical cover", "Covers atypical pneumonia (Mycoplasma, Chlamydia), STIs, travellers' diarrhoea."],
        ["QT prolongation", "Watch ECG with other QT-prolonging drugs; also GI upset."],
        ["Fewer CYP clashes", "Far fewer CYP3A4 interactions than erythromycin."],
      ],
      chips: ["50S ribosome", "protein synthesis ↓", "long tissue t½", "QT prolongation", "atypical cover"],
      pk_hook: "Tissue half-life ~60 h — that's why short courses work. Single-dose for some STIs.",
      pd_hook: "MYCIN family = 50S parking brake on the ribosome — that one image covers all macrolides.",
      safety_hook: "QT prolongation is the flag — pair it mentally with 'macrolide' forever.",
    },
  };

  const curatedFor = (d) => {
    const keys = [d.displayName, d.query]
      .filter(Boolean).map(s => String(s).toLowerCase().trim());
    for (const k of keys) {
      for (const [id, entry] of Object.entries(CURATED)) {
        if (k === id || (entry.aliases || []).includes(k)) return entry;
      }
    }
    return null;
  };

  /* ------------------------------------------------------------
     Generic anchors from the drug's own data (honest fallbacks)
     ------------------------------------------------------------ */
  const fact = (d, k) => { try { return VISUALS.textbook(d, k); } catch (e) { return null; } };
  const short = (s, n = 90) => {
    if (!s) return null;
    const t = String(s).replace(/\s+/g, " ").trim();
    return t.length > n ? t.slice(0, n - 1).trim() + "…" : t;
  };

  function genericAnchors(d) {
    const name = d.displayName || "This drug";
    const mech = (d.mechanisms && d.mechanisms[0] && d.mechanisms[0].description) || null;
    const target = (d.targets && d.targets[0] && d.targets[0].name) || null;
    const use = (d.clinical && d.clinical.indications) ? short(d.clinical.indications, 80) : null;
    const harm = (d.clinical && d.clinical.adverseReactions) ? short(d.clinical.adverseReactions, 80) : null;
    const bio = fact(d, "bioavailability"), tHalf = fact(d, "halfLife");
    return [
      ["Primary target", target ? `Anchor the name to the target: ${name} acts on ${target}.${mech ? " " + short(mech, 70) : ""}` : (mech ? short(mech, 110) : "Mechanism not documented in our sources — check a standard reference.")],
      ["Absorption", bio ? `Oral bioavailability: ${bio} — picture the fraction that survives first-pass.` : "Bioavailability not documented in our sources."],
      ["Timing", tHalf ? `Elimination half-life: ${tHalf} — link it to the dosing rhythm.` : "Half-life not documented in our sources."],
      ["Main use", use ? `Prescribed for: ${use}` : "Approved uses not documented in our sources."],
      ["Safety flag", harm ? `First side effect to recall: ${harm}` : "Safety data not documented in our sources."],
    ];
  }

  function genericChips(d) {
    const out = [];
    const target = (d.targets && d.targets[0] && d.targets[0].name) || null;
    const mech = (d.mechanisms && d.mechanisms[0] && d.mechanisms[0].description) || null;
    if (target) out.push(short(target, 28));
    if (mech) out.push(short(mech, 26));
    const bio = fact(d, "bioavailability"); if (bio) out.push("F: " + short(bio, 22));
    const tHalf = fact(d, "halfLife"); if (tHalf) out.push("t½ " + short(tHalf, 18));
    return out.slice(0, 5);
  }

  /* ------------------------------------------------------------
     Flashcards — question/answer from the dossier
     ------------------------------------------------------------ */
  function flashcards(d) {
    const name = d.displayName || "This drug";
    const mech = (d.mechanisms && d.mechanisms[0] && d.mechanisms[0].description) || null;
    const target = (d.targets && d.targets[0] && d.targets[0].name) || null;
    const use = (d.clinical && d.clinical.indications) ? short(d.clinical.indications, 120) : null;
    const harm = (d.clinical && d.clinical.adverseReactions) ? short(d.clinical.adverseReactions, 120) : null;
    const miss = "Not documented in our sources — check a standard reference.";
    return [
      [`Which target does ${name} act on?`,
        target ? `${target}${mech ? " — " + short(mech, 90) : ""}` : (mech ? short(mech, 110) : miss)],
      ["Oral bioavailability?", fact(d, "bioavailability") || miss],
      ["Elimination half-life?", fact(d, "halfLife") || miss],
      ["Name one approved clinical use.", use || miss],
      ["One side effect worth remembering?", harm || miss],
      ["How is it handled by the body?", fact(d, "metabolism") ? short(fact(d, "metabolism"), 110)
        : (fact(d, "excretion") ? "Excretion: " + short(fact(d, "excretion"), 90)
        : ((d.clinical && (d.clinical.pharmacokinetics || d.clinical.clinicalPharmacology))
            ? short(d.clinical.pharmacokinetics || d.clinical.clinicalPharmacology, 110) : miss))],
    ];
  }

  /* ------------------------------------------------------------
     Builders
     ------------------------------------------------------------ */
  function chipsHtml(list) {
    return list.map(t => `<span class="mem-chip">${esc(t)}</span>`).join("");
  }

  function build(d) {
    const cur = curatedFor(d);
    const name = d.displayName || d.query || "this drug";
    const anchors = cur ? cur.anchors : genericAnchors(d);
    const chips = cur ? cur.chips : genericChips(d);
    const mnemonic = cur ? cur.mnemonic
      : `${name.toUpperCase()} — lock the target name to the drug name, and the rest follows.`;
    const cards = flashcards(d);

    return `
      <section class="card report-section wide mem-lab" id="memLab">
        <div class="sec-head">
          <span class="sec-num mem-badge">🧠</span>
          <h2>Memory Lab</h2>
          <span class="sec-tag">mnemonics · anchors · self-test</span>
        </div>

        <div class="mem-mnemonic">💡 <b>${esc(mnemonic)}</b></div>
        <div class="mem-chip-row">${chipsHtml(chips)}</div>

        <h3 class="mem-sub">Memory anchors — keyword first, story second</h3>
        <div class="mem-anchor-grid">
          ${anchors.map((a, i) => `
            <div class="mem-anchor" style="--i:${i}">
              <span class="mem-key">${esc(a[0])}</span>
              <p>${esc(a[1])}</p>
            </div>`).join("")}
        </div>

        <h3 class="mem-sub">🃏 Test yourself — tap a card to reveal the answer</h3>
        <div class="flash-grid">
          ${cards.map((c, i) => `
            <div class="flash-card" data-i="${i}" tabindex="0" role="button"
                 aria-label="Flashcard ${i + 1}: tap to flip">
              <div class="flash-inner">
                <div class="flash-front">
                  <span class="flash-tag">Q${i + 1}</span>
                  <span class="flash-q">${esc(c[0])}</span>
                  <span class="flash-hint">tap to reveal</span>
                </div>
                <div class="flash-back">
                  <span class="flash-tag">A${i + 1}</span>
                  <span class="flash-a">${esc(c[1])}</span>
                </div>
              </div>
            </div>`).join("")}
        </div>
      </section>`;
  }

  function sectionStrip(d, kind) {
    const cur = curatedFor(d);
    let text;
    if (cur) {
      text = { pk: cur.pk_hook, pd: cur.pd_hook, safety: cur.safety_hook }[kind] || null;
    } else if (kind === "pd") {
      const target = (d.targets && d.targets[0] && d.targets[0].name) || null;
      text = target ? `Anchor the target to the drug name — ${d.displayName || "it"} acts on ${target}.`
        : "Link the mechanism text above to the drug name — one phrase is enough to recall it.";
    } else if (kind === "safety") {
      const harm = (d.clinical && d.clinical.adverseReactions)
        ? short(d.clinical.adverseReactions, 70) : null;
      text = harm ? `First flag to recall: ${harm}` : "Read the safety blocks below — memorise one flag per drug.";
    } else {
      const bio = fact(d, "bioavailability"), tHalf = fact(d, "halfLife");
      text = (bio || tHalf)
        ? `The two numbers examiners love${bio ? `: bioavailability ${bio}` : ""}${tHalf ? ` · half-life ${tHalf}` : ""}.`
        : "Absorption and half-life — the two numbers worth anchoring to the drug name.";
    }
    return `<div class="mem-quick">🧠 <b>Remember:</b> ${esc(text)}</div>`;
  }

  /* ------------------------------------------------------------ */
  function wire(root) {
    root.querySelectorAll(".flash-card").forEach(card => {
      const flip = () => card.classList.toggle("flipped");
      card.addEventListener("click", flip);
      card.addEventListener("keydown", e => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); flip(); }
      });
    });
  }

  return { build, sectionStrip, wire, CURATED };
})();

window.MEMORY = window.MEMORY || MEMORY;

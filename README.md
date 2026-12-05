# ⚕ Dhanvantari — Drug Intelligence Platform

> **Every drug, from molecule to medicine — visualised and traceable.**
> A free, open, login-free drug-intelligence website: type any drug name and get a complete
> A–Z dossier — identity, molecular structure, physicochemical properties, an **animated ADME
> journey through the human body**, pharmacodynamics, clinical data, and every fact linked
> back to its public source.

Built for **students, researchers and curious patients** — 100% free stack, no API keys, no
paid services, no backend servers to run.

> 🧭 **Design reference: DrugBank** — the report follows DrugBank-style structured drug data
> (identity → properties → pharmacokinetics → pharmacodynamics → clinical → safety → sources),
> deliberately **without the information overload**: every section is scannable, visual-first.

---

## ✨ Features

| # | Feature | Details |
|---|---------|---------|
| 1 | **Universal drug search** | Type any drug (brand or generic, US/UK naming — *paracetamol* and *acetaminophen* both work) |
| 2 | **Drug identity card** | Formula, MW, CAS, PubChem CID, ChEMBL ID, UNII, ATC codes, brands, approval year |
| 3 | **Molecular structure & physicochemical properties** | 2D structure image **plus an interactive rotating 3D ball-and-stick viewer** (real PubChem 3D conformer coordinates — drag to rotate), SMILES/InChI, XLogP, TPSA, HBD/HBA + property meters |
| 4 | **Lipinski Rule-of-Five panel** | Instant drug-likeness verdict with per-rule pass chips |
| 5 | **Animated ADME journey** ⭐ | Two experiences: (a) an interactive body map — flowing bloodstream, beating heart, glowing drug particle with scrubbing & clickable stages; (b) a **fullscreen cinematic journey player** 🎬 with 7 video-style scenes (swallow → dissolution → villi absorption → albumin binding → liver first-pass with a bioavailability gauge → prostaglandin pain-site → excretion), documentary narration captions, chapter navigation and keyboard controls |
| 5b | **Animated ADME film** 🎥 *(standalone asset — not embedded)* | `video/adme-journey.mp4` (2:09) exists as a shareable file (frame-by-frame animation over 3D-medical renders + voice-over + subtitles) but is **not embedded in the site** — it is common to all drugs, so it would mislead inside per-drug reports. Rebuild with `bash scripts/assemble-film.sh`; use for YouTube/WhatsApp/portfolio sharing |
| 6 | **PK teaching curve** | Animated plasma-concentration vs. time curve annotated with Cmax, Tmax and t½ |
| 7 | **Pharmacodynamics animation** ⭐ | Drug → target visual that changes colour per mechanism (inhibitor = red block, agonist = green activation) with real ChEMBL mechanism + PubMed references |
| 8 | **Clinical sections** | Indications, clinical studies, dosage, safety & toxicology (black box / warnings / ADRs / contraindications / overdose / nonclinical tox), interactions, special populations |
| 9 | **Source traceability** ⭐ | Every section links to PubChem / OpenFDA / ChEMBL, and every merged field carries a provenance badge ("cross-merged" / "combination-label") |
| 10 | **Graceful degradation** | Any single source being offline never breaks the page; missing data is labelled honestly |
| 11 | **Memory Lab** 🧠 ⭐ | Recall-first study layer in every report: a one-line mnemonic hook, 5 keyword memory anchors (curated, exam-accurate hooks for the top 10 drugs; honest data-driven fallback for any drug), keyword chips, tap-to-flip self-test flashcards, and "Remember:" quick-strips inside the PK / PD / Safety sections — narrative-free, memory-based learning unlike DrugBank/PubChem text walls |
| 12 | **Pharmacological classification** 🏷 ⭐ | DrugBank-style Classification block for every drug: Tripathi-style class hierarchy (e.g. *Analgesics › NSAIDs › Salicylates*), FDA Established Pharmacologic Class / Chemical class / MoA / Physiologic effect chips, and **WHO ATC codes** (via ChEMBL ATC, strictly name-validated; combination-label classes never attributed to the queried drug) |
| 13 | **Universal ADME journey + light, animated reports** 🎬 | The animated body-map journey works identically for **every** drug: stage-card clicks jump the animation precisely, stages light up in sync, and each stage shows compact one-line fact chips (textbook PK first, FDA label, then honest —) instead of label-text walls. Long text collapses behind animated "Show more" pills; staggered entrance animations, glowing gauges and hover physics keep the report image-first and light — all data still one tap away |
| 14 | **DrugBank-style information architecture** 🧭 | A DrugBank-grade layout without its information overload: sticky 10-section jump rail with scroll-spy, an "at a glance" ribbon (class · bioavailability · half-life · protein binding), DrugBank's canonical pharmacology fields (Absorption, Volume of distribution, Protein binding, Metabolism, Route of elimination, Half-life, Clearance, Affected organisms, Food interactions), short stage narrations and shorter text previews — plus cinematic hero artwork, drifting particles and a shimmering wordmark |
| 15 | **Per-drug PK curve** 📈 | The plasma-concentration graph is a real per-drug simulation (one-compartment oral model driven by each drug's own t½ and Tmax from curated data → FDA label → honest labelled default) — every drug gets its own shape and time-scale, with the drug's name and data sources in the caption |
| 16 | **Animated mechanism flowchart** 🧬 | The Mechanism of Action is no longer plain text: a per-drug animated flowchart — Drug → Target → Pathway change → Therapeutic effect — with flowing signal dots, a red blocked-path barrier for inhibitors and a green signal burst for activators; indications become icon condition chips and the safety section gets a pulsing severity legend |
| 17 | **DrugBank-grade PD depth** 📊 | The Pharmacodynamics section now mirrors DrugBank's data density in a visual style: "What it does to the body" effect cards (per-organ, per-drug), a fact profile (onset · duration · action type · targets · FDA class effects) and detailed Mechanism / Pharmacodynamics panels that show the richest label text and collapse behind Show more |
| 18 | **Clear flowchart layout** 🧭 | The mechanism flowchart is now an unambiguous pipeline: one straight row of numbered step cards (1→4) joined by chunky gradient arrows — inhibitors show the arrow cut at a red wall, activators a green burst — with a reading legend; on narrow screens it becomes a vertical story with down-arrows (see `moa-preview.html`) |
| 19 | **Instant progressive load** ⚡ | The website now opens immediately: the full report scaffold renders from cache/curated data within ~1.2 s (≤3.5 s cap) with a live "filling in details" badge, then enriches as each database answers — measured first paint 13.2 s → 1.2 s worst-path, repeats 0 s |
| 20 | **Original-source links everywhere** 🔗 | No more dead-end "Not available" blocks — every empty field now points to the real original sources (DailyMed FDA label · DrugBank), and Source Traceability lists the actual original documents: the DailyMed SPL (deep-linked by set id when known), the WHO ATC/DDD index entry, OpenFDA, ChEMBL, PubChem and DrugBank |
| 21 | **Stage-correct ADME chips** 🧪 | Journey stage chips now show facts that belong to that stage in compact form — stage 1: Route + dosage form with strengths ("Tablets — 500/850/1000 mg"), stage 2: the real salt name ("Metformin hydrochloride") + drug type — with label-heading leaks like "& STRENGTHS…" stripped everywhere (report text, chips and the film player) |
| 22 | **Scroll stability** 🧘 | The page no longer jerks after a search: the ADME autoplay/scrub never scroll (only an explicit stage click may), each search makes one instant jump to the report, the background enrichment re-render keeps the reader's exact scroll position, and global smooth-scrolling was removed |
| 23 | **Preview-proof anatomy art** 🖼 | All anatomy imagery (body map + 7 film scenes) is embedded as compressed data URIs in `js/art-data.js` (~330 KB, generated by `scripts/embed_art.py`) — the ADME map and movie player now render fully in every preview mode, even where the `video/` folder's image files are not served |
| 24 | **Links that never dead-end** 🔗 | External links open normally in browsers; where a sandboxed preview blocks new tabs, a toast surfaces the copyable URL (with one-click Copy) — source cards also display their URL visibly, empty literature refs are filtered out of link chips, and all external links are validated as absolute http(s) URLs |
| 25 | **Body map aligned to the real organs** 🗺️ | The anatomy photo and the interactive SVG share one aspect-locked box, and every marker + organ label is measured against the photo itself — mouth (top), heart (chest), liver (viewer left), stomach, kidneys, intestines, bladder (bottom) — with regression asserts pinning each organ at every screen size |
| 26 | **One-click links + PD visual upgrade** ✨ | Clicking any source link opens the real website directly (new tab, else the window redirects to it; toast with an "Open website" button is the safety net) — and the Pharmacodynamics panel is now a cinematic aurora scene with glass cards, glowing comet arrows, gradient badges and shimmer effects |
| 27 | **Real-data audit + corrections** 🔬 | 8-drug live audit (72–100% coverage, avg 94%): display names cleaned (Paracetamol, not Acetaminophen; no stereochemical junk), food guidance extracted from real label text (lab-test mislabel removed), storage recovered from combined HOW SUPPLIED/STORAGE sections, Lactation recovered from modern umbrella sections, metformin t½ corrected to ≈6.2 h |
| 28 | **Dosage-forms memory guide** 💊 | Always-on visual guide to every dosage-form family (solid/liquid/semisolid/gaseous — KD Tripathi memory hook) + per-drug "this drug comes as" chips parsed from label text + icon badges on plain headings; ChEMBL latency fallback keeps the PD panel alive with FDA pharm-class data |
| 29 | **Embedded molecule images + offline 3D** ⚗️ | 12 real PubChem structures (white-card composited for the dark theme) + 11 real 3D conformers embedded as data/SDF — the Molecular Structure section renders fully in every preview, even offline; placeholder art on failure |
| 30 | **Expert scientific hero** 🧬 | Two-column hero stage: real embedded molecule art drifting in a molecular-grid field, ECG baseline, gradient headline, and a live "sample dossier" panel — Aspirin structure + real PK facts + animated concentration–time curve with travelling plasma dot + A→D→M→E flow track |
| 31 | **Reference-style centered hero** 🎯 | "MOLECULE → MEDICINE → EVIDENCE" stage per user reference: centered headline, big "Explore a medicine" search card with full-width teal CTA, Try chips, feature trio (Molecular / Pharmacology / Evidence with line icons) and the live sample dossier strip below |
| 32 | **Pharmacogenomics + print export (5/5 push)** 🧬 | New section 10: gene–drug response (real label CYP extraction + curated touchpoints, metabolizer-status guide, memory hook; Sources renumbered 11); ⎙ Print/save-as-PDF clean paper sheet; hero molecule ghosts now glow as line art (white card domination removed) |
| 33 | **Drug-only dosage forms** 💊 | Per user correction: the Dosage section now lists ONLY the forms available for the searched drug (parsed from its label's forms/strengths, how-supplied and dosage text) — the generic form catalogue was removed |
| 34 | **Interaction checker + drug comparison (5/5)** ⚕ | Section 8 gains a multi-drug interaction checker (22 curated textbook pairs with severity levels + live FDA-label evidence extraction + honest no-evidence fallback with label links); Section 5 gains a side-by-side comparison table (class, targets, action, ATC, PK trio, forms, food advice) |
| 35 | **SEO readiness** 🔍 | Canonical URL, Open Graph + Twitter card tags, robots.txt and sitemap.xml added so Google can index and rank the site once deployed |
| 36 | **Polish: direct source links** 🎯 | Per user review: empty fields now show the source links directly ("Sources: DailyMed · DrugBank") without mentioning databases |
| 37 | **Polish: Memory Lab heading** 🧠 | Per user review: heading is now simply "Memory Lab" (drug-name suffix removed) |
| 38 | **Polish: hero cleanup** 🧹 | Per user review: the "Show me a demo (Aspirin)" button removed — the Try chips cover discovery |
| 39 | **Study Shelf — standard textbooks** 📚 | After Source Traceability: curated Pharmacology (KD Tripathi, Goodman & Gilman, Rang & Dale, Lippincott, Katzung) and Pharmaceutics (Aulton, Remington, Martin, Bentley, Lachman & Lieberman) shelves — each with a one-line "best for" note and a find-it link, plus an exam tip |
| 40 | **Loading-phase polish + 3D for every molecule** 🧊 | User review fixes: section-nav wraps cleanly (broken scrollbar gone); 3D fallback is honest (no fake "internet" claims, rotation controls hidden when no model); azithromycin's missing conformer computed with RDKit ETKDG+MMFF and embedded — all curated molecules now have real interactive 3D |
| 41 | **ADME caption readability** 🎬 | User review fix: every in-scene text (callouts, step labels, legends) gets the video-subtitle treatment — dark outline + drop shadow + brighter fill — so words stay clear over any scene art |
| 42 | **3D viewer clarity** 🔬 | User review fix: scene-wide blur glow removed (it fused the model into fuzz); true CPK ball-and-stick sizing (H now tiny); crisp sphere highlights instead of glow; labels only on heteroatoms (N/O/S/P/halogens) with outlined text; CPK colour legend added |
| 43 | **Body-map wording clarity** 🗺 | User review fix: organ labels (LIVER/STOMACH/KIDNEYS/INTESTINE) and stage-number markers get the outlined subtitle treatment — white bold text with dark outline + shadow, larger size |
| 44 | **3D viewer: crisp ball-and-stick** 🔬 | User review pass 2: smaller balls with dark separating edges, brighter thicker bonds, full opacity (no wash-out), tighter highlights, and a H-atoms toggle (auto-hidden on 60+ atom molecules like azithromycin) |
| 45 | **Compare & interaction tools: instant** ⚡ | User review fix: tools use a light lookup — 3 targeted FDA queries instead of 6, no slow ChEMBL chain, full dossier reused from cache when searched before, live progress text. 12–14s waits → 1–2s |
| 46 | **Pre-deployment QA sweep** ✅ | Full cross-check: 2,654 words spell-audited (display text clean; UK-English voice consistent), nav/sections/README structure verified, links live (200s), 131/131 tests, 94% data coverage over 8 drugs, zero errors; 2 medical-accuracy refinements (aspirin–ibuprofen timing per FDA; clopidogrel–omeprazole — staggering doses does not help) |
| 47 | **Molecular layer: protein & genome data** 🧬 | New sections 11–13. Target proteins (UniProt: name, function, length, family) + genes (NCBI: chromosome locus, map location) + measured affinities (ChEMBL pIC50) + CPIC/PharmGKB-grade pharmacogene variants (CYP2C9\*2/\*3, VKORC1 rs9923231, CYP2C19\*2/\*3, SLCO1B1 rs4149056…). Live fallback (ChEMBL targets + source links) for any searched drug. Verified via `scripts/build_molecular.py` |
| 48 | **Binding & docking + network pharmacology** 🎯🕸 | Experimental complexes with **computed binding-site contacts** (4 Å from real coordinates): aspirin → aspirin-acetylated COX-1 (3N8Y, Ser530 mark), ibuprofen → COX-1 (1EQG, ARG120/TYR355), warfarin → CYP2C9·S-warfarin (1OG5), statins → HMGCR (1HWK/1HW9), amlodipine → Cav1.1 cryo-EM (7JPX), azithromycin → 50S ribosome (8E42, A2058/A2059). Every PDB/HET code verified against the RCSB chemical dictionary. Docking explained in 4 visual steps. Network pharmacology: Reactome pathways + STRING partners as an interactive drug–target–pathway graph. Honest notes where no co-crystal exists (paracetamol, metformin, omeprazole, clopidogrel prodrug). 143/143 tests |

---

## 🏗 Architecture (zero dependencies!)

```
dhanvantari/
├── index.html          # App shell — hero, search, footer
├── css/
│   └── styles.css      # Dark responsive theme (no frameworks)
├── js/
│   ├── api.js          # Data layer: PubChem + OpenFDA + ChEMBL, alias resolution,
│   │                   #   multi-label merging, mention filter, provenance tracking
│   ├── mol3d.js        # Interactive 3D ball-and-stick molecule viewer (real 3D coords)
│   ├── visuals.js      # Animated ADME journey over real 3D anatomy body map · PD panel · PK curve (pure SVG + JS)
│   ├── adme-movie.js   # 🎬 Cinematic ADME journey player (7 scenes over real 3D anatomy renders + animation overlay)
│   ├── memory.js       # 🧠 Memory Lab: mnemonics, keyword anchors, flip flashcards
│   └── main.js         # Search orchestration + A–Z section rendering
├── css/
│   ├── styles.css      # Dark responsive theme (no frameworks)
│   └── movie.css       # Cinematic player styles + scene animations
├── tests/
│   ├── api.test.js     # Live data-layer test with coverage metrics
│   └── render.test.js  # Full-UI render smoke test (jsdom + live APIs)
├── video/              # narrated film assets
│   ├── adme-journey.mp4            # standalone narrated film (not embedded in the site)
│   └── scene-1-swallow.jpg … scene-7-excrete.jpg  # 3D-medical scene renders
├── audio/
│   └── scene-1.mp3 … scene-7.mp3   # voice-over narration per scene
├── scripts/
│   ├── assemble-film.sh                # rebuilds the film (wrapper)
│   └── render_film.py                  # frame-by-frame animation renderer
└── tools/
    └── ffmpeg, ffprobe             # static build used by the assembler
```

### Data sources — all free, no API keys

| Source | Provides | License |
|--------|----------|---------|
| [PubChem PUG REST](https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest) (NIH) | Identity, structure images, physicochemical properties, synonyms | Public domain |
| [OpenFDA](https://open.fda.gov/) (US FDA) | Structured drug labels: indications, dosage, safety, interactions, PK/PD text | Public domain |
| [ChEMBL](https://www.ebi.ac.uk/chembl/) (EMBL-EBI) | Mechanism of action, molecular targets, ATC classification, approval data | CC BY-SA 3.0 |

### Smart data handling (in `js/api.js`)

- **Alias resolution** — searches bridge naming systems automatically
  (*paracetamol → acetaminophen*, *salbutamol → albuterol*, brand → generic).
- **Multi-label merging** — six targeted openFDA queries are unioned and merged field-by-field:
  the best *pure single-ingredient* label is the base, and gaps are filled from other labels.
  Average clinical coverage across the test set is **~88 %** of the report fields.
- **Product-identity guard** — a label record may only enter the merge if its *own* product
  names (generic / substance / brand) match the queried drug. Labels that merely *mention*
  the drug (e.g. an albuterol inhaler citing aspirin in its interactions) can never contribute
  a single sentence to another drug's report.
- **Mention filter** — when a field must be borrowed from a *combination-product* label
  (e.g. aspirin+dipyridamole), every sentence is checked: it must genuinely discuss the drug,
  with the product name masked and partner-drug sentences dropped. This is why aspirin never
  shows an opioid's black box, and amlodipine never shows olmesartan's fetal-toxicity warning.
  There is deliberately **no raw-fallback field** — unfiltered partner-drug text can never
  reach a report.
- **Label-text hygiene** — leaked section headings ("3 DOSAGE FORMS AND STRENGTHS…"),
  package-marketing NDC blurbs and mid-word slices are stripped at the normaliser, so every
  fact chip reads as a clean sentence.
- **Provenance badges** — every cross-merged field is badged in the UI ("cross-merged" green /
  "combination-label" amber) so readers always know where the text came from.
- **Speed** — the report paints **progressively**: an identity-first dossier appears within
  ~1.2 s (hard cap 3.5 s) while the remaining sources stream in behind a small "filling in live
  details" badge — never a blank screen or a long spinner. Name-resolution loops (ChEMBL
  aliases, WHO ATC) fire in parallel, mechanism and classification chains run concurrently,
  and completed reports are cached in `sessionStorage` (repeats = 0 s). Full assembly measured
  at ~6 s with 1.2 s-per-request latency (was ~13 s serial).
- **Graceful fallbacks** — mechanism text falls back ChEMBL → FDA label → clinical pharmacology;
  every missing field renders as an honest "not available from free sources" note.

---

## 🚀 Run locally

No build step. Any static server works:

```bash
# Option A — Python
python3 -m http.server 8080
# open http://localhost:8080

# Option B — Node
npx serve .
```

(Or simply open `index.html` in a modern browser — internet access is needed for live data.)

### Run the tests

```bash
node tests/api.test.js                    # data layer: 6 drugs, coverage + provenance report
node tests/api.test.js paracetamol ibuprofen
node tests/render.test.js                 # full UI render smoke test (needs: npm i --no-save jsdom)
```

---

## 🌍 Deploy for FREE (≈ 5 minutes)

All three options below are **completely free** with free HTTPS domains.

### Option 1 — Vercel (recommended) → `your-app.vercel.app`

1. Create a free account at [github.com](https://github.com) and upload this folder as a new repository.
2. Go to [vercel.com](https://vercel.com) → **Sign up with GitHub** (free Hobby plan).
3. **Add New → Project** → import your repository.
4. Framework preset: **Other**. No build command needed. Output dir: *(leave empty / root)*.
5. Click **Deploy** → your site is live at `https://<project>.vercel.app` 🎉

### Option 2 — Netlify → `your-app.netlify.app`

1. Go to [app.netlify.com](https://app.netlify.com) → sign up free (GitHub login).
2. **Add new site → Import an existing project** → pick your repo.
3. Publish directory: `/` → **Deploy** → live at `https://<project>.netlify.app`.

### Option 3 — GitHub Pages → `your-username.github.io/repo`

1. Push this folder to a GitHub repository.
2. Repo **Settings → Pages → Source: Deploy from a branch** → `main` / `/ (root)` → Save.
3. Live in ~1 minute at `https://<username>.github.io/<repo>/`.

> **Custom domain?** Free subdomains (`*.vercel.app`, `*.netlify.app`, `*.github.io`) are included.
> If you later want `dhanvantari.in` (~₹800/yr), all three hosts support it — but it is optional.

---

## 🧪 Example searches to try

`Aspirin` · `Paracetamol` · `Ibuprofen` · `Metformin` · `Salbutamol` · `Omeprazole` ·
`Amlodipine` · `Amoxicillin` · `Atorvastatin` · `Cetirizine`

---

## 📈 Roadmap (next iterations)

- [ ] Curated offline fallback database for the top-100 drugs (works even without internet)
- [x] Pharmacogenomics section (CYP2D6/CYP2C19 metabolizer status guides) — delivered
- [x] Drug-comparison view (same-class drugs side by side) — delivered
- [ ] Telugu/Indian-language UI toggle
- [x] Interaction checker (multi-drug input) — delivered
- [x] Export patient-friendly PDF summary — print/save-as-PDF sheet delivered
- [ ] Video-style narrated ADME playback

---

## ⚕ Disclaimer

Educational & research reference only — **not medical advice**. Data is aggregated live from
public databases (PubChem, OpenFDA, ChEMBL) and may contain errors or lag behind primary
literature. Always verify against official prescribing information and consult a qualified
healthcare professional before any clinical decision.

---

*Built as an academic project demonstrating full-stack product thinking on a zero-budget,
100%-free stack — from data engineering and API orchestration to animated UX and deployment.*

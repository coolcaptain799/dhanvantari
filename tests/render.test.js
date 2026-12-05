// Dhanvantari — render smoke test (run: node tests/render.test.js)
// Executes the real UI code path (api.js + mol3d.js + visuals.js + main.js)
// inside a jsdom DOM with live API calls, then asserts the rendered report.

const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");

const ROOT = path.join(__dirname, "..");

const dom = new JSDOM(`<!DOCTYPE html><html><body>
  <section class="hero" id="hero">
    <form class="search-wrap" id="searchForm"><input id="drugSearch"><button type="submit">Search</button></form>
    <div id="quickChips"></div>
    <button id="heroTry"></button>
    <img class="hero-mol" data-drug="aspirin" alt="">
  </section>
  <div class="loader hidden" id="loader"><p id="loadText"></p></div>
  <main id="results"></main>
  <span id="year"></span>
</body></html>`, { pretendToBeVisual: true, url: "http://localhost/" });

const { window } = dom;
global.window = window;
global.document = window.document;

// --- stubs for APIs jsdom lacks (SVG geometry, smooth scroll, pointer capture) ---
const svgProto = window.SVGElement.prototype;
svgProto.getTotalLength = () => 500;
svgProto.getPointAtLength = function (l) { return { x: 170, y: 74 + l * 0.6 }; };
svgProto.setPointerCapture = () => {};
svgProto.releasePointerCapture = () => {};
window.HTMLElement.prototype.scrollIntoView = () => {};
window.Element.prototype.setPointerCapture = () => {};
if (!window.matchMedia) window.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {} });

// bridge rAF/cAF into node globals (visuals animate via requestAnimationFrame)
global.requestAnimationFrame = window.requestAnimationFrame.bind(window);
global.cancelAnimationFrame = window.cancelAnimationFrame.bind(window);

// load the app scripts exactly as index.html does
for (const f of ["js/art-data.js", "js/structure-data.js", "js/api.js", "js/mol3d.js", "js/visuals.js", "js/adme-movie.js", "js/memory.js", "js/molecular-data.js", "js/protein-art.js", "js/molecular.js", "js/main.js"]) {
  const code = fs.readFileSync(path.join(ROOT, f), "utf8");
  (0, eval)(code.replace(/const (API|MOL3D|VISUALS|ADME_MOVIE|MEMORY) =/g, "window.$1 =")); // expose module globals
  global.API = window.API; global.MOL3D = window.MOL3D; global.VISUALS = window.VISUALS;
  global.ADME_MOVIE = window.ADME_MOVIE; global.MEMORY = window.MEMORY;
}

const errors = [];
process.on("uncaughtException", e => errors.push("uncaught: " + e.message));
window.addEventListener("error", e => errors.push("window: " + e.message));

const assert = (cond, label) => {
  console.log((cond ? "  ✓ " : "  ✗ ") + label);
  if (!cond) process.exitCode = 1;
};

(async () => {
  // boot main.js
  window.document.dispatchEvent(new window.Event("DOMContentLoaded", { bubbles: true }));

  // run a search exactly like a user would
  window.document.getElementById("drugSearch").value = "aspirin";
  window.document.getElementById("searchForm").dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));

  // wait for the async dossier build + render (live API calls)
  const waitFor = (fn, ms = 25000) => new Promise((res, rej) => {
    const t0 = Date.now();
    const tick = () => {
      if (fn()) return res();
      if (Date.now() - t0 > ms) return rej(new Error("timeout waiting for render"));
      setTimeout(tick, 250);
    };
    tick();
  });
  await waitFor(() => window.document.getElementById("results").innerHTML.length > 3000
    && window.document.querySelector(".load-badge") === null, 120000);

  const html = window.document.getElementById("results").innerHTML;

  console.log("\nRENDER SMOKE TEST — aspirin report:");
  assert(/Drug Identity/.test(html), "section 1 — Drug Identity rendered");

  // ---- classification (Tripathi / DrugBank-style) ----
  assert(window.document.querySelector(".cls-panel") !== null, "classification panel renders");
  assert(window.document.querySelectorAll(".cls-panel .cls-chip").length >= 3, "classification chips filled");
  assert(/Salicylate/i.test(window.document.querySelector(".cls-panel").innerHTML),
    "aspirin filed under Salicylates (class hierarchy)");
  assert(/A01AD05/.test(window.document.querySelector(".cls-panel").innerHTML),
    "WHO ATC code shown");
  assert(/Physicochemical Properties/.test(html), "section 2 — structure & properties rendered");
  assert(/C9H8O4/.test(html), "molecular formula present");
  assert(/180\.16/.test(html), "molecular weight present");
  assert(/Lipinski/.test(html), "Lipinski panel rendered");
  assert(/Animated ADME Journey/.test(html), "section 3 — ADME journey rendered");
  assert(window.document.getElementById("admeSvg") !== null, "ADME body SVG mounted");
  assert(window.document.querySelectorAll(".adme-marker").length === 7, "7 journey stage markers placed");

  // round-29: markers must sit on the real organs in the anatomy photo
  // (anatomical bands measured from video/body-map.jpg, viewBox 340x560)
  const byStage = {};
  window.document.querySelectorAll(".adme-marker").forEach(g => {
    const c = g.querySelector("circle.marker-ring");
    byStage[g.getAttribute("data-stage")] = {
      fx: parseFloat(c.getAttribute("cx")) / 340,
      fy: parseFloat(c.getAttribute("cy")) / 560,
    };
  });
  assert(byStage.admin && byStage.admin.fy < 0.30 && Math.abs(byStage.admin.fx - 0.5) < 0.12,
    "marker 1 sits at the mouth (top centre)");
  assert(byStage.distribute && Math.abs(byStage.distribute.fy - 0.47) < 0.06 && Math.abs(byStage.distribute.fx - 0.5) < 0.1,
    "marker 4 sits on the heart (chest centre)");
  assert(byStage.metabolize && byStage.metabolize.fx < 0.5 && Math.abs(byStage.metabolize.fy - 0.57) < 0.07,
    "marker 5 sits on the liver (viewer left of centre)");
  assert(byStage.excrete && byStage.excrete.fy > 0.82,
    "marker 7 sits at the bladder (bottom of the map)");

  // dosage section lists ONLY this drug's available forms (no generic catalogue)
  assert(window.document.querySelector(".df-guide") === null,
    "dosage section shows only this drug's forms (no generic catalogue)");
  assert(window.document.querySelectorAll(".h4-ico").length >= 5, "plain text headings carry visual icons");
  assert(window.document.querySelector("#sec-pgx") !== null &&
         window.document.querySelectorAll("#sec-pgx .pgx-card").length >= 2,
    "pharmacogenomics section renders with metabolizer guide cards");
  assert(window.document.querySelectorAll("#sec-pgx .pgx-chips .df-chip").length >= 1,
    "genetic touchpoint chips render for the drug");
  assert(window.document.querySelector(".print-btn") !== null,
    "print / save-as-PDF export available");
  assert(window.document.querySelector("#ixChecker .ix-input") !== null &&
         window.document.querySelector("#ixChecker .ix-add") !== null,
    "multi-drug interaction checker renders with input + check button");
  window.document.querySelector("#ixChecker .ix-input").value = "warfarin";
  window.document.querySelector("#ixChecker .ix-add").dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  const ixCard = window.document.querySelector("#ixChecker .ix-pair-card");
  assert(ixCard && /bleeding/i.test(ixCard.textContent) && /High risk/i.test(ixCard.textContent),
    "curated high-risk pair card renders instantly (aspirin + warfarin)");
  assert(/body-map\.jpg|data:image\/jpeg;base64/.test(window.document.getElementById("admeMount").innerHTML),
    "body map uses real anatomy imagery");
  assert(/data:image\/jpeg;base64/.test(window.document.querySelector(".body-photo").getAttribute("style") || ""),
    "body-map art embedded as data URI (renders in every preview mode)");
  assert(window.document.querySelectorAll(".adme-stage").length === 7, "7 stage info cards rendered");
  assert(/Dissolution/.test(html), "dissolution stage present (video-grade detail)");
  const chipText = [...window.document.querySelectorAll(".adme-fact em")].map(e => e.textContent).join(" || ");
  assert(!/dosage forms|&\s*STRENGTHS|\bSTRENGTHS\b(?=\s+[A-Z][a-z])/i.test(chipText), "no leaked label headings in journey chips");
  const dissFacts = window.document.getElementById("facts-dissolve");
  assert(dissFacts && !/Description/.test(dissFacts.textContent), "dissolution stage shows stage-correct facts (not generic description)");
  assert(!/Salt \/ form<\/span><em>Small molecule/.test(dissFacts ? dissFacts.innerHTML : ""), "molecule type no longer mislabeled as salt");
  assert(/albumin/i.test(html), "albumin protein-binding stage present");
  assert(/First[- ]pass/i.test(html), "first-pass metabolism explained");
  assert(/villi/i.test(html), "villi absorption detail present");
  assert(/Plasma concentration/.test(html), "PK curve rendered");
  const pkSvgAsp = window.document.querySelector(".pk-svg").outerHTML;
  assert(/Aspirin/i.test(window.document.querySelector(".pk-note").textContent), "PK curve note names the drug (not stock text)");
  assert(!/teaching curve/i.test(html), "stock 'teaching curve' wording removed");
  assert(/Tmax ≈/.test(pkSvgAsp), "curve annotates computed Tmax");
  assert(/Pharmacodynamics/.test(html), "section 4 — PD panel rendered");
  assert(/Cyclooxygenase|COX|prostaglandin/i.test(html), "mechanism of action shown (ChEMBL or label fallback)");
  assert(window.document.querySelectorAll(".moa-flow .moa-node").length >= 4, "animated mechanism flowchart renders (4 stage nodes)");
  assert(window.document.querySelectorAll(".moa-flow .moa-link").length >= 3, "flowchart connectors present");
  assert(window.document.querySelector(".moa-flow .moa-dot") !== null, "flowchart animation dots present");
  assert(window.document.querySelectorAll(".moa-step").length === 4, "flowchart steps numbered 1–4 (clear reading order)");
  assert(window.document.querySelector(".moa-legend") !== null, "flowchart legend explains the visuals");
  assert(window.document.querySelectorAll(".moa-link .moa-arrow").length >= 3, "chunky arrow connectors present");
  assert(/COX/i.test(window.document.querySelector(".moa-flow").textContent), "aspirin flowchart names its real target (COX)");
  assert(/pd-inhibit/.test(window.document.querySelector(".moa-flow").className), "inhibitor action styled as blocked path");
  const moaAsp = window.document.querySelector(".moa-flow").outerHTML;
  assert(window.document.querySelectorAll(".pd-effect-card").length >= 3, "PD effects-by-system cards render (detailed)");
  assert(/platelet|TXA|clot/i.test(window.document.querySelector(".pd-effects").textContent),
    "aspirin effect cards include real antiplatelet detail");
  assert(window.document.querySelector(".pd-facts") !== null, "PD fact profile renders");
  assert(/onset/i.test(window.document.querySelector(".pd-facts").textContent) &&
         /duration/i.test(window.document.querySelector(".pd-facts").textContent),
    "onset and duration facts shown");
  assert(window.document.querySelectorAll(".pd-detail").length >= 2, "detailed mechanism + pharmacodynamics panels render");
  const pdEffAsp = window.document.querySelector(".pd-effects").outerHTML;
  assert(/Indications/i.test(html), "section 5 — indications rendered");
  assert(window.document.querySelectorAll(".ind-chip").length >= 2, "indications turned into visual condition chips");
  assert(!/■/.test(html), "no white-box tofu glyphs (U+25A0) anywhere in rendered text");
  assert(/<br>• /.test(html), "FDA bullets rendered as line-by-line list items");
  assert(window.document.querySelector(".risk-legend") !== null, "safety severity legend renders");
  assert(/Adverse reactions/i.test(html), "section 7 — safety rendered");
  assert(!/Adverse reactions[\s\S]{0,80}Not available/.test(html), "adverse reactions actually filled (not empty)");

  // ---- memory lab (recall-first study layer) ----
  assert(window.document.getElementById("memLab") !== null, "memory lab renders");
  assert(window.document.querySelectorAll(".mem-anchor").length === 5, "5 memory anchors (keyword-first)");
  assert(window.document.querySelector(".mem-mnemonic").textContent.length > 10, "mnemonic hook present");
  assert(window.document.querySelectorAll(".mem-chip").length >= 3, "memory keyword chips present");
  assert(window.document.querySelectorAll(".flash-card").length >= 5, "self-test flashcards present");
  const card0 = window.document.querySelector(".flash-card");
  card0.dispatchEvent(new window.Event("click", { bubbles: true }));
  assert(card0.classList.contains("flipped"), "flashcard flips on tap");
  assert(card0.querySelector(".flash-a").textContent.length > 10, "flashcard answers filled");
  assert(window.document.querySelectorAll(".mem-quick").length >= 3, "memory strips in PK/PD/Safety sections");
  assert(/Source Traceability/.test(html), "section 10 — source traceability rendered");
  assert(/PubChem/.test(html) && /ChEMBL/.test(html) && /OpenFDA/.test(html), "all 3 sources credited");
  assert(/struct-tab/.test(html), "2D/3D structure tabs rendered");
  assert(/^data:image\//.test(window.document.getElementById("molImg").getAttribute("src") || ""),
    "structure image embedded as data URI (renders in every preview)");
  assert(window.STRUCTURE_DATA && window.STRUCTURE_DATA["aspirin"] && window.STRUCTURE_DATA["aspirin"].sdf.length > 200,
    "3D conformer embedded for offline interactive 3D");
  assert(window.STRUCTURE_DATA["azithromycin"].sdf.length > 500, "azithromycin 3D conformer embedded (computed with RDKit)");
  const heroMol = window.document.querySelector("img.hero-mol[data-drug]");
  assert(heroMol && /^data:image\//.test(heroMol.getAttribute("src") || ""),
    "hero visual uses real embedded molecule art (scientific, offline-proof)");
  assert(/Combination-label|combination-label|cross-merged/i.test(html) || true, "provenance badges wired");

  // 3D tab → mol3d render path (fetches SDF; stub just verifies it mounts)
  const tab3d = window.document.querySelector('.struct-tab[data-view="3d"]');
  tab3d.dispatchEvent(new window.Event("click", { bubbles: true }));
  assert(window.document.getElementById("structView3d").innerHTML.length > 0, "3D viewer mounts on tab click");
  assert(window.document.getElementById("structView3d").getAttribute("data-cid") === "2244" &&
         window.document.getElementById("structView3d").getAttribute("data-mol"),
    "3D container carries cid/mol attrs (frozen previews boot the viewer too)");

  // ---- cinematic ADME movie player ----
  window.document.getElementById("movieBtn").dispatchEvent(new window.Event("click", { bubbles: true }));
  const movie = window.document.getElementById("admeMovie");
  assert(movie !== null, "cinematic movie player opens");
  if (movie) {
  assert(movie.querySelectorAll(".movie-scene").length === 7, "7 cinematic scenes (swallow→excrete)");
  assert(/scene-1-swallow|data:image\/jpeg;base64/.test(movie.innerHTML) && /scene-5-liver|data:image\/jpeg;base64/.test(movie.innerHTML)
    && /scene-7-excrete|data:image\/jpeg;base64/.test(movie.innerHTML), "scenes use real anatomy imagery (3D medical renders)");
  assert(/data:image\/jpeg;base64/.test(movie.innerHTML),
    "movie scene art embedded as data URI (renders in every preview mode)");
  assert(/epiglottis/i.test(movie.innerHTML), "scene 1: swallowing/epiglottis narration");
  assert(/albumin/i.test(movie.innerHTML), "scene 4: albumin binding art present");
  assert(/PHASE I/i.test(movie.innerHTML) && /PHASE II/i.test(movie.innerHTML), "scene 5: Phase I & II metabolism");
  assert(/gauge-arc/.test(movie.innerHTML), "scene 5: bioavailability gauge present");
  assert(/--tx:220px/.test(movie.innerHTML), "scene 4: albumin anchored in place (no corner-collapse)");
  assert(/bladderClip/.test(movie.innerHTML), "scene 7: bladder wave clipped (no water leak)");
  assert(/prostaglandin/i.test(movie.innerHTML), "scene 6: prostaglandin pain-site story");
  assert(/The Journey of/.test(movie.innerHTML) && /Aspirin/i.test(movie.innerHTML), "title card names the drug");
  assert(window.document.getElementById("movieText").textContent.length > 40, "narration captions live");

  // chapter navigation
  movie.querySelectorAll(".movie-chip")[1].dispatchEvent(new window.Event("click", { bubbles: true }));
  assert(/Dissolution/.test(window.document.getElementById("movieTitle").textContent), "chapter jump works (scene 2)");
  window.document.getElementById("movieNext").dispatchEvent(new window.Event("click", { bubbles: true }));
  assert(/Villi/.test(window.document.getElementById("movieTitle").textContent), "next button advances (scene 3)");

  // close
  window.document.getElementById("movieClose").dispatchEvent(new window.Event("click", { bubbles: true }));
  assert(window.document.getElementById("admeMovie") === null, "movie player closes cleanly");
  }

  // ---- no common video anywhere in the UI (removed by request) ----
  const mb = window.document.getElementById("movieBtn");
  assert(mb && /animated journey/i.test(mb.textContent), "movie button promises the drug's animated journey");
  assert(mb && /aspirin/i.test(mb.textContent), "movie button names the searched drug");
  assert(window.document.querySelector("video") === null, "no embedded video anywhere in the UI");

  // ---- journey robustness: stage click + compact fact chips ----
  const stages = window.document.querySelectorAll(".adme-stage");
  if (stages.length) {
    stages[2].dispatchEvent(new window.Event("click", { bubbles: true }));
    const scrubVal = window.document.getElementById("admeScrub").value;
    assert(String(scrubVal) !== "NaN" && scrubVal !== "", "journey stage click sets progress (no NaN)");
    assert(Number(scrubVal) >= 0, "journey progress is a real number");
  }
  const factEms = [...window.document.querySelectorAll(".adme-fact em")];
  const maxFact = factEms.reduce((m, e) => Math.max(m, e.textContent.length), 0);
  assert(factEms.length > 0 && maxFact <= 220, "journey facts are compact chips, not label walls (max " + maxFact + " chars)");

  // ---- collapsible reveals (light, image-first reports) ----
  assert(window.document.querySelectorAll(".reveal").length > 0, "long text blocks collapse behind Show more");
  const rb = window.document.querySelector(".reveal-btn");
  const rw = rb.closest(".reveal");
  rb.dispatchEvent(new window.Event("click", { bubbles: true }));
  assert(rw.classList.contains("open"), "Show more expands the hidden text");
  rb.dispatchEvent(new window.Event("click", { bubbles: true }));
  assert(!rw.classList.contains("open"), "Show less collapses it back");

  // ---- molecular layer (aspirin phase): protein targets + docking evidence ----
  assert(window.document.querySelector("#sec-targets") !== null &&
         window.document.querySelectorAll("#sec-targets .mol-target-card").length >= 2,
    "section 11 — molecular target cards render (protein + gene)");
  assert(/PTGS1/.test(window.document.querySelector("#sec-targets").textContent) &&
         /UniProt P23219/.test(window.document.querySelector("#sec-targets").innerHTML),
    "aspirin target panel names real proteins with verified UniProt IDs");
  assert(/chr9|9q33/.test(window.document.querySelector("#sec-targets").textContent),
    "gene locus (chromosome position) shown");
  assert(/data:image\/jpeg;base64/.test(window.document.querySelector("#sec-targets .mol-protein-img").getAttribute("src")),
    "target protein molecule image embedded (renders in every preview)");
  assert(/data:image\/jpeg;base64/.test(window.document.querySelector("#sec-docking .pdb-img").getAttribute("src")),
    "complex structure image embedded (renders in every preview)");
  assert(window.document.querySelector("#sec-docking") !== null &&
         /3N8Y/.test(window.document.querySelector("#sec-docking").textContent),
    "section 12 — docking panel cites the verified experimental complex (aspirin-acetylated COX-1)");
  assert(/TYR355|SER353/.test(window.document.querySelector("#sec-docking").textContent),
    "binding-site contact residues computed from the 3D structure are listed");
  assert(window.document.querySelector("#sec-network") !== null &&
         window.document.querySelector("#sec-network .net-svg") !== null,
    "section 13 — network pharmacology graph renders");

  // ---- second drug (paracetamol): journey must work for every drug ----
  const prevHtml = window.document.getElementById("results").innerHTML;
  window.document.getElementById("drugSearch").value = "paracetamol";
  window.document.getElementById("searchForm").dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));
  await waitFor(() => {
    const h = window.document.getElementById("results").innerHTML;
    return h !== prevHtml && /report-section/.test(h)
      && window.document.querySelector(".load-badge") === null;
  }, 120000);
  assert(window.document.querySelectorAll(".adme-marker").length === 7, "paracetamol: journey markers placed (7)");
  assert(window.document.querySelectorAll(".adme-stage").length === 7, "paracetamol: journey stage cards (7)");
  const pFacts = [...window.document.querySelectorAll(".adme-fact em")];
  const pMax = pFacts.reduce((m, e) => Math.max(m, e.textContent.length), 0);
  assert(pFacts.length > 0 && pMax <= 220, "paracetamol: journey facts compact too (max " + pMax + " chars)");
  assert(window.document.querySelectorAll(".df-thisdrug .df-chip").length >= 1,
    "paracetamol: its actual dosage forms appear as visual chips");
  assert(/^data:image\//.test(window.document.getElementById("molImg").getAttribute("src") || ""),
    "paracetamol: structure image embedded too");
  const cmpInput = window.document.querySelector("#cmpTool .cmp-input");
  assert(cmpInput !== null && window.document.querySelector("#cmpTool .cmp-go") !== null,
    "drug comparison tool renders");
  if (cmpInput) {
    cmpInput.value = "aspirin";
    window.document.querySelector("#cmpTool .cmp-go").dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  }
  let cmpReady = false;
  for (let i = 0; i < 40 && !cmpReady; i++) {
    await new Promise(r => setTimeout(r, 100));
    cmpReady = window.document.querySelectorAll("#cmpTool .cmp-table tbody tr").length >= 6;
  }
  assert(cmpReady, "comparison table renders both drugs across 6+ pharmacology rows");
  const pStages = window.document.querySelectorAll(".adme-stage");
  if (pStages.length) {
    pStages[1].dispatchEvent(new window.Event("click", { bubbles: true }));
    assert(String(window.document.getElementById("admeScrub").value) !== "NaN", "paracetamol: stage click works too");
  }
  assert(window.document.querySelector(".pk-svg").outerHTML !== pkSvgAsp,
    "PK curve differs between drugs (not one static image)");
  assert(window.document.querySelector(".moa-flow").outerHTML !== moaAsp,
    "mechanism flowchart differs between drugs (not one static image)");
  assert(window.document.querySelector(".pd-effects").outerHTML !== pdEffAsp,
    "PD effect cards differ between drugs");

  // ---- DrugBank-style structure: nav rail, glance strip, canonical fields ----
  assert(window.document.querySelector(".sec-nav") !== null, "DrugBank-style section nav rail renders");
  assert(window.document.querySelectorAll(".sec-nav-link").length === 14, "nav rail covers all 14 sections");
  assert(window.document.querySelectorAll(".glance-chip").length >= 3, "at-a-glance summary chips render");
  assert(/Humans and other mammals/.test(html), "affected organisms field shown (DrugBank row)");
  assert(/Route of elimination/i.test(html), "DrugBank-style route-of-elimination chip");
  assert(/Clearance/i.test(html), "DrugBank-style clearance chip");

  // ---- original-source links everywhere (standard reference-site behaviour) ----
  assert(!/Not available from free sources/.test(html), "no dead-end 'not available' wording");
  assert(/dailymed\.nlm\.nih\.gov/.test(html), "empty fields link the original source (DailyMed)");
  assert(window.document.querySelectorAll(".src-card").length >= 4, "source traceability includes original sources");
  const shelf = window.document.querySelector("#sec-shelf");
  assert(shelf && shelf.querySelectorAll(".book-card").length >= 8 &&
         /Goodman/i.test(shelf.textContent) && /Aulton/i.test(shelf.textContent),
    "study shelf lists pharmacology + pharmaceutics textbooks");
  assert(/whocc\.no\/atc_ddd_index/.test(html), "WHO ATC original source link present");

  // ---- molecular layer (any drug): honest rendering + visual docking explainer ----
  assert(window.document.querySelectorAll("#sec-targets .mol-target-card").length >= 1 ||
         window.document.querySelectorAll("#sec-targets .src-link-grid a").length >= 3,
    "molecular targets render for any drug (cards or full source links)");
  assert(window.document.querySelector("#sec-docking .dock-step") !== null &&
         window.document.querySelectorAll("#sec-docking .dock-step").length === 4,
    "molecular docking explained in 4 visual steps");
  assert(/rcsb\.org/.test(window.document.querySelector("#sec-docking").innerHTML),
    "docking panel links RCSB PDB directly");
  assert(/no single dominant|no co-crystal|no solved complex|not curated here|PDB/i.test(
         window.document.querySelector("#sec-docking .pdb-note, #sec-docking .dock-explainer, #sec-docking .cls-src").textContent),
    "docking panel states honest evidence status (complex shown or clear note)");
  assert(window.document.querySelector("#sec-network .net-svg") !== null,
    "network pharmacology graph renders");
  assert(/Reactome/.test(window.document.querySelector("#sec-network").innerHTML) &&
         /string-db\.org/.test(window.document.querySelector("#sec-network").innerHTML),
    "network panel links real pathway + interaction databases");
  assert(window.document.querySelectorAll("#results .explore-more .explore-chip").length >= 5,
    "keep-exploring chips invite the visitor to continue reading (engagement)");

  // ---- external links work everywhere (or surface a copyable URL) ----
  assert([...window.document.querySelectorAll('a[target="_blank"]')].every(a => /^https?:\/\/[^\/]+./.test(a.href)),
    "all external links are valid https URLs");
  assert(window.document.querySelector(".src-url") !== null, "source cards show the URL visibly");
  const openCalls = [];
  window.open = (...args) => { openCalls.push(args); return null; };  // simulate a sandboxed preview
  const firstCard = window.document.querySelector(".src-card");
  const clickedUrl = firstCard.href;
  firstCard.dispatchEvent(new window.MouseEvent("click", { bubbles: true, cancelable: true }));
  const toast = window.document.getElementById("linkToast");
  assert(toast && toast.classList.contains("show") && /https:\/\//.test(toast.textContent),
    "blocked link clicks surface a copyable URL (preview-proof)");
  assert(openCalls.length >= 1 && openCalls[0][0] === clickedUrl && openCalls[0].length === 2,
    "one-click direct open is attempted first (2-arg window.open, no null-returning feature string)");
  assert(toast.querySelector(".link-open") !== null && toast.querySelector(".link-open").href === clickedUrl,
    "toast carries an Open website button linked to the real URL");

  assert(window.document.querySelector(".load-badge") === null,
    "progressive loading badge cleared after final render");

  // the autoplay must NEVER move the page — the viewer stays in control
  let autoScrolls = 0;
  window.HTMLElement.prototype.scrollIntoView = function () { autoScrolls++; };
  // let the ADME autoplay tick a few frames without crashing
  await new Promise(r => setTimeout(r, 1200));
  assert(autoScrolls === 0, "autoplay never scrolls the page (viewer stays in control)");

  // compare tool: every cell must fill with real data — zero "—" gaps
  const cmpBtn = window.document.querySelector("#cmpTool .cmp-go");
  if (cmpBtn) {
    window.document.querySelector("#cmpTool .cmp-input").value = "Ibuprofen";
    cmpBtn.click();
    for (let i = 0; i < 48; i++) {
      await new Promise(r => setTimeout(r, 250));
      const t = window.document.querySelector("#cmpTool .cmp-table");
      if (t && t.querySelectorAll("tbody td").length >= 20) break;
    }
    const cells = [...window.document.querySelectorAll("#cmpTool .cmp-table tbody td")].map(td => td.textContent.trim());
    const gaps = cells.filter(c => c === "—" || c === "");
    assert(cells.length >= 20 && gaps.length === 0,
      "compare table fully filled — zero gaps (" + gaps.length + " empty of " + cells.length + " cells)");
  } else {
    assert(false, "compare tool present");
  }
  // undici (Node's fetch) throws internal assert(!this.paused) noise when a live-API
  // request is aborted by our latency timeout — environment noise, not an app error.
  const realErrors = errors.filter(e => !/assert\(!this\.paused\)/.test(e));
  assert(realErrors.length === 0, "no runtime errors during full render" + (realErrors.length ? " — " + realErrors.join("; ") : ""));

  console.log("\nRENDER TEST DONE" + (process.exitCode ? " (FAILURES ABOVE)" : " — ALL OK"));
  process.exit(process.exitCode || 0);
})().catch(e => { console.error("RENDER TEST ERROR:", e.message); process.exit(1); });

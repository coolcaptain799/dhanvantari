// _crosscheck.js — complete-website cross-check: renders several drugs through
// the real app and audits section order, placeholder leaks, IDs, img alt text
// and every external link. Run: node tests/_crosscheck.js
const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");

const ROOT = path.join(__dirname, "..");
const DRUGS = ["aspirin", "warfarin", "paracetamol", "amoxicillin"];

const dom = new JSDOM(`<!DOCTYPE html><html><body>
  <section class="hero" id="hero">
    <form class="search-wrap" id="searchForm"><input id="drugSearch"><button type="submit">Search</button></form>
    <div id="quickChips"></div><button id="heroTry"></button>
    <img class="hero-mol" data-drug="aspirin" alt="">
  </section>
  <div class="loader hidden" id="loader"><p id="loadText"></p></div>
  <main id="results"></main><span id="year"></span>
</body></html>`, { pretendToBeVisual: true, url: "http://localhost/" });

const { window } = dom;
global.window = window;
global.document = window.document;
const svgProto = window.SVGElement.prototype;
svgProto.getTotalLength = () => 500;
svgProto.getPointAtLength = () => ({ x: 170, y: 74 });
svgProto.setPointerCapture = () => {};
svgProto.releasePointerCapture = () => {};
window.HTMLElement.prototype.scrollIntoView = () => {};
window.Element.prototype.setPointerCapture = () => {};
if (!window.matchMedia) window.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {} });
global.requestAnimationFrame = window.requestAnimationFrame.bind(window);
global.cancelAnimationFrame = window.cancelAnimationFrame.bind(window);

const errors = [];
process.on("uncaughtException", e => errors.push("uncaught: " + e.message));
window.addEventListener("error", e => errors.push("window: " + e.message));

for (const f of ["js/art-data.js", "js/structure-data.js", "js/api.js", "js/mol3d.js",
                 "js/visuals.js", "js/adme-movie.js", "js/memory.js",
                 "js/molecular-data.js", "js/protein-art.js", "js/molecular.js", "js/main.js"]) {
  const code = fs.readFileSync(path.join(ROOT, f), "utf8");
  (0, eval)(code.replace(/const (API|MOL3D|VISUALS|ADME_MOVIE|MEMORY) =/g, "window.$1 ="));
  global.API = window.API; global.MOL3D = window.MOL3D; global.VISUALS = window.VISUALS;
  global.ADME_MOVIE = window.ADME_MOVIE; global.MEMORY = window.MEMORY;
}

const allLinks = new Set();
const problems = [];
const ok = [];
const check = (cond, label) => { (cond ? ok : problems).push(label); console.log((cond ? "  ✓ " : "  ✗ ") + label); };

(async () => {
  window.document.dispatchEvent(new window.Event("DOMContentLoaded", { bubbles: true }));
  for (const drug of DRUGS) {
    console.log("\n══ " + drug.toUpperCase() + " ══");
    window.document.getElementById("drugSearch").value = drug;
    window.document.getElementById("searchForm").dispatchEvent(
      new window.Event("submit", { bubbles: true, cancelable: true }));
    const t0 = Date.now();
    while (Date.now() - t0 < 180000) {
      const r = window.document.getElementById("results");
      if (r.innerHTML.length > 8000 && !window.document.querySelector(".load-badge")) break;
      await new Promise(res => setTimeout(res, 400));
    }
    await new Promise(res => setTimeout(res, 1500));
    const doc = window.document;

    // 1. section order: heads numbered 1..N sequentially and nav matches
    const badges = [...doc.querySelectorAll(".report-section .sec-num")].map(n => n.textContent.trim());
    const numbered = badges.filter(b => /^\d+$/.test(b));
    const specials = badges.filter(b => !/^\d+$/.test(b));
    check(numbered.every((n, i) => Number(n) === i + 1), `numbered sections sequential (1..${numbered.length})`);
    check(specials.length === 2, `exactly 2 unnumbered specials (Memory Lab + Study Shelf): ${specials.join(",")}`);
    const navCount = doc.querySelectorAll(".sec-nav-link").length;
    check(navCount === numbered.length, `nav links (${navCount}) match numbered sections (${numbered.length})`);

    // 2. placeholder leaks in visible text
    const text = doc.getElementById("results").textContent;
    const leaks = ["undefined", "NaN", "[object Object]", "TODO", "TBD", "lorem ipsum", "null null"]
      .filter(p => text.includes(p));
    check(leaks.length === 0, `no placeholder leaks ${leaks.length ? "→ " + leaks.join(",") : ""}`);

    // 3. unique IDs + imgs carry alt + external links https
    const ids = [...doc.querySelectorAll("[id]")].map(e => e.id);
    const dupes = ids.filter((v, i) => ids.indexOf(v) !== i);
    check(dupes.length === 0, `element IDs unique ${dupes.length ? "→ " + dupes.join(",") : ""}`);
    const imgsNoAlt = [...doc.querySelectorAll("#results img")].filter(i => i.getAttribute("alt") === null);
    check(imgsNoAlt.length === 0, `all ${doc.querySelectorAll("#results img").length} report images carry alt text`);
    const links = [...doc.querySelectorAll('#results a[target="_blank"]')].map(a => a.href);
    links.forEach(l => allLinks.add(l));
    check(links.every(l => /^https:\/\//.test(l)), `all ${links.length} external links are https`);

    // 4. molecular sections present in every report
    for (const sid of ["sec-targets", "sec-docking", "sec-network"]) {
      check(doc.getElementById(sid) !== null, `${sid} present`);
    }
  }

  fs.writeFileSync("/tmp/crosscheck-links.txt", [...allLinks].sort().join("\n"));
  console.log("\n══ SUMMARY ══");
  console.log("passed:", ok.length, "| problems:", problems.length, "| unique external links:", allLinks.size);
  console.log("runtime errors:", errors.length ? errors : "none");
  process.exit(problems.length ? 1 : 0);
})();

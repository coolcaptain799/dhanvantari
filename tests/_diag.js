const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");
const ROOT = "/home/user";
const dom = new JSDOM(`<!DOCTYPE html><html><body>
  <section class="hero" id="hero">
    <form id="searchForm"><input id="drugSearch"><button type="submit">Search</button></form>
    <div id="quickChips"></div><button id="heroTry"></button>
  </section>
  <div class="loader hidden" id="loader"><p id="loadText"></p></div>
  <main id="results"></main><span id="year"></span>
</body></html>`, { pretendToBeVisual: true, url: "http://localhost/" });
const { window } = dom;
global.window = window; global.document = window.document;
const svgProto = window.SVGElement.prototype;
svgProto.getTotalLength = () => 500;
svgProto.getPointAtLength = function () { return { x: 170, y: 74 }; };
svgProto.setPointerCapture = () => {}; svgProto.releasePointerCapture = () => {};
window.HTMLElement.prototype.scrollIntoView = () => {};
window.Element.prototype.setPointerCapture = () => {};
if (!window.matchMedia) window.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {} });
global.requestAnimationFrame = window.requestAnimationFrame.bind(window);
global.cancelAnimationFrame = window.cancelAnimationFrame.bind(window);
for (const f of ["js/art-data.js", "js/structure-data.js", "js/api.js", "js/mol3d.js", "js/visuals.js", "js/adme-movie.js", "js/memory.js", "js/main.js"]) {
  const code = fs.readFileSync(path.join(ROOT, f), "utf8");
  (0, eval)(code.replace(/const (API|MOL3D|VISUALS|ADME_MOVIE|MEMORY) =/g, "window.$1 ="));
  global.API = window.API; global.MOL3D = window.MOL3D; global.VISUALS = window.VISUALS;
  global.ADME_MOVIE = window.ADME_MOVIE; global.MEMORY = window.MEMORY;
}
const errors = [];
process.on("uncaughtException", e => errors.push("uncaught: " + e.message));
window.addEventListener("error", e => errors.push("window: " + e.message));

const wait = (fn, ms = 30000) => new Promise((res, rej) => {
  const t0 = Date.now();
  const tick = () => {
    if (fn()) return res();
    if (Date.now() - t0 > ms) return rej(new Error("timeout"));
    setTimeout(tick, 250);
  };
  tick();
});

(async () => {
  window.document.dispatchEvent(new window.Event("DOMContentLoaded", { bubbles: true }));
  const DRUGS = ["cetirizine", "atorvastatin", "amoxicillin"];
  for (const q of DRUGS) {
    errors.length = 0;
    const before = window.document.getElementById("results").innerHTML;
    window.document.getElementById("drugSearch").value = q;
    window.document.getElementById("searchForm").dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));
    try {
      await wait(() => {
        const h = window.document.getElementById("results").innerHTML;
        return h !== before && /report-section/.test(h)
          && window.document.querySelector(".load-badge") === null;
      }, 120000);
    } catch (e) { console.log(`== ${q} == RENDER TIMEOUT/FAIL: ${e.message}`); continue; }
    const html = window.document.getElementById("results").innerHTML;
    const doc = window.document;
    const stageFacts = [...doc.querySelectorAll(".adme-facts")].map(f => f.textContent.trim().length);
    const markers = doc.querySelectorAll(".adme-marker").length;
    let movieOk = "n/a";
    try {
      doc.getElementById("movieBtn").dispatchEvent(new window.Event("click", { bubbles: true }));
      const mv = doc.getElementById("admeMovie");
      movieOk = mv ? (mv.innerHTML.length > 2000 ? "ok(" + mv.querySelectorAll(".movie-scene").length + " scenes)" : "THIN") : "NO-MOVIE";
      const bio = doc.getElementById("mBioNum");
      if (bio) movieOk += " gauge=" + bio.textContent;
      doc.getElementById("movieClose")?.dispatchEvent(new window.Event("click", { bubbles: true }));
    } catch (e) { movieOk = "MOVIE-ERR " + e.message; }
    const mem = doc.querySelectorAll(".mem-anchor").length;
    const cls = doc.querySelectorAll(".cls-chip").length;
    const errStr = errors.filter(e => !/assert\(!this\.paused\)/.test(e)).join(" | ");
    console.log(`== ${q} ==`);
    console.log(`   stage-facts lens: ${stageFacts.join(",")}`);
    console.log(`   markers=${markers} memAnchors=${mem} clsChips=${cls} movie=${movieOk}`);
    console.log(`   errors: ${errStr || "none"}`);
  }
  process.exit(0);
})().catch(e => { console.log("FATAL", e); process.exit(1); });

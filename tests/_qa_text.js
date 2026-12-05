/* QA: capture every word a user can actually SEE (report + movie + tools) */
const { JSDOM } = require("jsdom");
const fs = require("fs");
const path = require("path");
const ROOT = "/home/user";

const dom = new JSDOM(`<!DOCTYPE html><html><body>
  <section class="hero" id="hero">
    <form class="search-wrap" id="searchForm"><input id="drugSearch"><button type="submit">Search</button></form>
    <div id="quickChips"></div><button id="heroTry"></button>
  </section>
  <div class="loader hidden" id="loader"><p id="loadText">Contacting free databases…</p></div>
  <div id="results"></div><span id="year"></span>
</body></html>`, { pretendToBeVisual: true, url: "http://localhost/" });

const { window } = dom;
global.window = window;
global.document = window.document;
const svgProto = window.SVGElement.prototype;
svgProto.getTotalLength = () => 500;
svgProto.getPointAtLength = function () { return { x: 170, y: 74 }; };
svgProto.setPointerCapture = () => {};
svgProto.releasePointerCapture = () => {};
window.HTMLElement.prototype.scrollIntoView = () => {};
window.Element.prototype.setPointerCapture = () => {};
if (!window.matchMedia) window.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {} });
global.requestAnimationFrame = window.requestAnimationFrame.bind(window);
global.cancelAnimationFrame = window.cancelAnimationFrame.bind(window);

for (const f of ["js/art-data.js", "js/structure-data.js", "js/api.js", "js/mol3d.js", "js/visuals.js", "js/adme-movie.js", "js/memory.js", "js/molecular-data.js", "js/protein-art.js", "js/molecular.js", "js/main.js"]) {
  const code = fs.readFileSync(path.join(ROOT, f), "utf8");
  (0, eval)(code.replace(/const (API|MOL3D|VISUALS|ADME_MOVIE|MEMORY) =/g, "window.$1 ="));
  global.API = window.API; global.MOL3D = window.MOL3D; global.VISUALS = window.VISUALS;
  global.ADME_MOVIE = window.ADME_MOVIE; global.MEMORY = window.MEMORY;
}

(async () => {
  window.document.dispatchEvent(new window.Event("DOMContentLoaded", { bubbles: true }));
  window.document.getElementById("drugSearch").value = "aspirin";
  window.document.getElementById("searchForm").dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));

  for (let i = 0; i < 120; i++) {
    await new Promise(r => setTimeout(r, 250));
    if (!window.document.querySelector(".load-badge") && window.document.querySelector("#sec-identity")) break;
  }
  let text = window.document.body.textContent;

  // interaction checker (curated card)
  const ix = window.document.querySelector("#ixChecker .ix-input");
  if (ix) {
    ix.value = "warfarin";
    window.document.querySelector("#ixChecker .ix-add").dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
    text += " " + window.document.querySelector("#ixChecker").textContent;
  }
  // comparison table (aspirin is cached)
  const cmp = window.document.querySelector("#cmpTool .cmp-input");
  if (cmp) {
    cmp.value = "paracetamol";
    window.document.querySelector("#cmpTool .cmp-go").dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
    for (let i = 0; i < 30 && !window.document.querySelector(".cmp-table"); i++) await new Promise(r => setTimeout(r, 250));
  }
  text += " " + (window.document.querySelector("#cmpTool") || {}).textContent;

  // ADME movie (all scenes' captions + labels)
  try {
    window.ADME_MOVIE.open(await window.API.getDrugDossier("aspirin", () => {}));
    await new Promise(r => setTimeout(r, 400));
    text += " " + window.document.body.textContent;
  } catch (e) { console.log("movie capture failed:", e.message); }

  fs.writeFileSync("/tmp/display-text.txt", text.replace(/\s+/g, " "));
  console.log("display text captured:", text.length, "chars");
})();

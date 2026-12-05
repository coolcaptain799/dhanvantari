// Proof-dump: render real drug reports and dump the visible text for proofreading.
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
for (const f of ["js/api.js", "js/mol3d.js", "js/visuals.js", "js/adme-movie.js", "js/memory.js", "js/main.js"]) {
  const code = fs.readFileSync(path.join(ROOT, f), "utf8");
  (0, eval)(code.replace(/const (API|MOL3D|VISUALS|ADME_MOVIE|MEMORY) =/g, "window.$1 ="));
  global.API = window.API; global.MOL3D = window.MOL3D; global.VISUALS = window.VISUALS;
  global.ADME_MOVIE = window.ADME_MOVIE; global.MEMORY = window.MEMORY;
}
const errors = [];
process.on("uncaughtException", e => errors.push("uncaught: " + e.message));
window.addEventListener("error", e => errors.push("window: " + e.message));

const wait = (fn, ms = 90000) => new Promise((res, rej) => {
  const t0 = Date.now();
  const tick = () => {
    if (fn()) return res();
    if (Date.now() - t0 > ms) return rej(new Error("timeout"));
    setTimeout(tick, 250);
  };
  tick();
});

const toText = (html) => html
  .replace(/<br\s*\/?>/gi, "\n")
  .replace(/<\/(p|div|li|h1|h2|h3|h4|section|details|summary|tr)>/gi, "\n")
  .replace(/<[^>]+>/g, " ")
  .replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
  .replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&nbsp;/g, " ")
  .replace(/[ \t]+/g, " ").replace(/\n\s*\n\s*\n+/g, "\n\n");

(async () => {
  window.document.dispatchEvent(new window.Event("DOMContentLoaded", { bubbles: true }));
  for (const q of ["aspirin", "omeprazole", "metformin"]) {
    const before = window.document.getElementById("results").innerHTML;
    window.document.getElementById("drugSearch").value = q;
    window.document.getElementById("searchForm").dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));
    try {
      await wait(() => window.document.getElementById("results").innerHTML !== before
        && /report-section/.test(window.document.getElementById("results").innerHTML));
    } catch (e) { console.log(`== ${q} == RENDER FAIL: ${e.message}`); continue; }
    const html = window.document.getElementById("results").innerHTML;
    fs.writeFileSync(path.join(ROOT, `tests/_proof_${q}.txt`), toText(html), "utf8");
    // movie text (aspirin only)
    if (q === "aspirin") {
      try {
        window.document.getElementById("movieBtn").dispatchEvent(new window.Event("click", { bubbles: true }));
        const mv = window.document.getElementById("admeMovie");
        if (mv) fs.writeFileSync(path.join(ROOT, "tests/_proof_movie.txt"), toText(mv.innerHTML), "utf8");
        window.document.getElementById("movieClose")?.dispatchEvent(new window.Event("click", { bubbles: true }));
      } catch (e) { console.log("movie dump fail:", e.message); }
    }
    console.log(`== ${q} == dumped (${html.length} html chars)`);
  }
  console.log("errors:", errors.filter(e => !/assert\(!this\.paused\)/.test(e)).join(" | ") || "none");
  process.exit(0);
})().catch(e => { console.log("FATAL", e); process.exit(1); });

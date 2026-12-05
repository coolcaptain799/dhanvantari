// render_snapshot.js — render the COMPLETE Dhanvantari website through the REAL
// index.html + real app code (jsdom + live APIs), then freeze it into a
// self-contained HTML file (CSS inlined; images are data-URIs) so the exact
// website can be viewed in offline previews. Run: node scripts/render_snapshot.js [drug]
const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");

const ROOT = path.join(__dirname, "..");
const DRUG = process.argv[2] || "aspirin";

(async () => {
  // load the REAL page markup (scripts not executed — we drive them manually)
  const dom = await JSDOM.fromFile(path.join(ROOT, "index.html"), {
    runScripts: "outside-only", pretendToBeVisual: true, url: "http://localhost/",
  });
  const { window } = dom;
  global.window = window;
  global.document = window.document;
  const svgProto = window.SVGElement.prototype;
  svgProto.getTotalLength = () => 500;
  svgProto.getPointAtLength = (l) => ({ x: 170, y: 74 + l * 0.6 });
  svgProto.setPointerCapture = () => {};
  svgProto.releasePointerCapture = () => {};
  window.HTMLElement.prototype.scrollIntoView = () => {};
  window.Element.prototype.setPointerCapture = () => {};
  if (!window.matchMedia) window.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {} });
  global.requestAnimationFrame = window.requestAnimationFrame.bind(window);
  global.cancelAnimationFrame = window.cancelAnimationFrame.bind(window);

  for (const f of ["js/art-data.js", "js/structure-data.js", "js/api.js", "js/mol3d.js",
                   "js/visuals.js", "js/adme-movie.js", "js/memory.js",
                   "js/molecular-data.js", "js/protein-art.js", "js/molecular.js", "js/main.js"]) {
    const code = fs.readFileSync(path.join(ROOT, f), "utf8");
    (0, eval)(code.replace(/const (API|MOL3D|VISUALS|ADME_MOVIE|MEMORY) =/g, "window.$1 ="));
    global.API = window.API; global.MOL3D = window.MOL3D; global.VISUALS = window.VISUALS;
    global.ADME_MOVIE = window.ADME_MOVIE; global.MEMORY = window.MEMORY;
  }

  window.document.dispatchEvent(new window.Event("DOMContentLoaded", { bubbles: true }));
  window.document.getElementById("drugSearch").value = DRUG;
  window.document.getElementById("searchForm").dispatchEvent(
    new window.Event("submit", { bubbles: true, cancelable: true }));
  const t0 = Date.now();
  while (Date.now() - t0 < 180000) {
    const r = window.document.getElementById("results");
    if (r.innerHTML.length > 8000 && !window.document.querySelector(".load-badge")
        && !window.document.getElementById("loader").className.includes("spin")) break;
    await new Promise(res => setTimeout(res, 400));
  }
  await new Promise(res => setTimeout(res, 2500)); // let late panels settle

  const css = fs.readFileSync(path.join(ROOT, "css/styles.css"), "utf8")
    + fs.readFileSync(path.join(ROOT, "css/movie.css"), "utf8");
  const body = window.document.body.innerHTML;
  const html = `<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Dhanvantari — Complete Website (frozen view: ${DRUG} report)</title>
<style>${css}
.snap-banner{background:var(--teal-soft);border:1px solid rgba(45,212,191,.4);border-radius:14px;
  padding:13px 18px;margin:14px auto;max-width:1150px;font-size:.92rem;line-height:1.6}
.loader.hidden{display:none!important}
</style></head><body>
<div class="snap-banner"><b>🧿 Dhanvantari — complete website, frozen view (exact real interface).</b>
Search: <b>${DRUG}</b> — hero, all 14 report sections, Memory Lab &amp; Study Shelf.
Search boxes are frozen here (offline preview); the <b>live preview panel</b> runs the
real interactive site where any drug works.</div>
${body}
</body></html>`;
  const out = path.join(ROOT, "review-full.html");
  fs.writeFileSync(out, html);
  console.log("wrote", out, (html.length / 1024).toFixed(0) + "KB",
    "| results:", window.document.getElementById("results").innerHTML.length, "chars",
    "| sections:", window.document.querySelectorAll(".report-section").length,
    "| hero children:", window.document.getElementById("hero").children.length);
  process.exit(0);
})();

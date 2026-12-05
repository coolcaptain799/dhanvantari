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

  // inline every script so the frozen file is fully self-contained: the 3D
  // viewer (SVG-based), Memory Lab, folds and nav all run in the viewer
  const SCRIPTS = ["js/art-data.js", "js/structure-data.js", "js/api.js", "js/mol3d.js",
                   "js/visuals.js", "js/adme-movie.js", "js/memory.js",
                   "js/molecular-data.js", "js/protein-art.js", "js/molecular.js", "js/main.js"];
  let bodyHtml = body;
  for (const f of SCRIPTS) {
    const raw = fs.readFileSync(path.join(ROOT, f), "utf8");
    // tags may carry a ?v= cache-buster — match with or without it
    const tag = new RegExp(`<script src="${f.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(\\?v=\\d+)?"></script>`);
    bodyHtml = bodyHtml.replace(tag, () => `<script>\n${raw}\n</script>`);
  }

  const bootstrap = `<script>
(function () {
  var toast = document.createElement("div");
  toast.style.cssText = "position:fixed;bottom:18px;left:50%;transform:translateX(-50%);" +
    "background:rgba(20,184,166,.95);color:#04212b;font-weight:700;padding:10px 18px;" +
    "border-radius:999px;z-index:9999;display:none;font-size:.9rem;max-width:86vw;text-align:center";
  document.body.appendChild(toast);
  function flash(msg) {
    toast.textContent = msg; toast.style.display = "block";
    clearTimeout(flash._t); flash._t = setTimeout(function () { toast.style.display = "none"; }, 2800);
  }

  /* 1. WORKING 3D — mount the rotatable, auto-spinning molecule and show it */
  var v3 = document.getElementById("structView3d");
  var v2 = document.getElementById("structView2d");
  function show3d() {
    if (!v3 || v3.getAttribute("data-mol3d") === "1") return;
    var cid = v3.getAttribute("data-cid");
    var name = v3.getAttribute("data-mol") || "";
    if (window.MOL3D && cid) {
      try { window.MOL3D.render(v3, { cid: cid, name: name }); v3.setAttribute("data-mol3d", "1"); }
      catch (e) { flash("3D unavailable: " + e.message); }
    } else { flash("3D viewer unavailable"); }
  }
  Array.prototype.forEach.call(document.querySelectorAll(".struct-tab"), function (tab) {
    tab.addEventListener("click", function () {
      Array.prototype.forEach.call(document.querySelectorAll(".struct-tab"), function (t) { t.classList.remove("active"); });
      tab.classList.add("active");
      var is3d = tab.getAttribute("data-view") === "3d";
      if (v2) v2.classList.toggle("hidden", is3d);
      if (v3) v3.classList.toggle("hidden", !is3d);
      if (is3d) show3d();
    });
  });
  if (v3) {
    show3d();
    if (v2) v2.classList.add("hidden");
    Array.prototype.forEach.call(document.querySelectorAll(".struct-tab"), function (t) {
      t.classList.toggle("active", t.getAttribute("data-view") === "3d");
    });
  }

  /* 2. frozen-safe search: explain instead of a dead fetch */
  document.addEventListener("submit", function (e) {
    if (e.target && e.target.id === "searchForm") {
      e.preventDefault();
      if (e.stopImmediatePropagation) e.stopImmediatePropagation();
      flash("Frozen preview — live search runs in the interactive preview panel");
    }
  }, true);
  document.addEventListener("click", function (e) {
    var chip = e.target.closest && e.target.closest(".explore-chip");
    if (chip) {
      if (e.stopImmediatePropagation) e.stopImmediatePropagation();
      flash("“" + chip.textContent.trim() + "” builds in the live preview panel");
    }
  }, true);

  /* 3. ADME movie button */
  var mb = document.getElementById("movieBtn");
  if (mb) mb.addEventListener("click", function () {
    flash("Frozen preview — the ADME movie plays in the live preview panel");
  });

  /* 4. section nav smooth scroll */
  var nav = document.querySelector(".sec-nav");
  if (nav) nav.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[data-sec]");
    if (!a) return;
    e.preventDefault();
    var t = document.getElementById(a.getAttribute("data-sec"));
    if (t && t.scrollIntoView) t.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  /* 5. Memory Lab wiring (flashcards + lab) */
  try {
    var results = document.getElementById("results");
    if (results && window.MEMORY && window.MEMORY.wire) window.MEMORY.wire(results);
  } catch (e) {}
})();
<\/script>`;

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
<b>3D is interactive here</b> (click ✦ 3D interactive — it auto-spins). Live search &amp;
the ADME movie run in the <b>live preview panel</b>.</div>
${bodyHtml}
${bootstrap}
</body></html>`;
  const out = path.join(ROOT, "review-full.html");
  fs.writeFileSync(out, html);
  console.log("wrote", out, (html.length / 1024).toFixed(0) + "KB",
    "| results:", window.document.getElementById("results").innerHTML.length, "chars",
    "| sections:", window.document.querySelectorAll(".report-section").length,
    "| hero children:", window.document.getElementById("hero").children.length);
  process.exit(0);
})();

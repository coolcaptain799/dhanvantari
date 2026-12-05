/* ============================================================
   DHANVANTARI — adme-movie.js
   🎬 Cinematic ADME Journey Player
   A fullscreen, scene-by-scene animated story of a drug's
   journey through the body — inspired by classic 3D medical
   animations, built entirely with SVG + CSS + vanilla JS.
   Scenes: swallow → dissolve → villi absorption → albumin
   binding → liver first-pass → site of action → excretion.
   ============================================================ */

const ADME_MOVIE = (() => {

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  /* ------------------------------------------------------------
     SCENE SCRIPTS — narration + drug-aware data notes
     ------------------------------------------------------------ */
  function buildScenes(d) {
    const name = esc(d.displayName || "the drug");
    const fact = (k) => {
      try { return VISUALS.textbook(d, k); } catch (e) { return null; }
    };
    const mech = (d.mechanisms && d.mechanisms[0] && d.mechanisms[0].description) || null;
    const target = (d.targets && d.targets[0] && d.targets[0].name) || null;

    return [
      {
        key: "swallow", title: "1 · The Swallow", dur: 7500,
        caption: `It begins with a swallow. The epiglottis seals the airway, and rhythmic peristaltic waves of muscle carry the dose down the oesophagus — reaching the stomach in just seconds.`,
        note: null,
      },
      {
        key: "dissolve", title: "2 · Dissolution", dur: 7500,
        caption: `Gastric acid churns and dissolves the tablet. Coatings break, the compressed powder crumbles into microscopic ${name} particles — only now is the molecule free to be absorbed.`,
        note: (() => {
          const f = VISUALS.shortForms ? VISUALS.shortForms(d) : null;
          return f ? "Form: " + f
            : (d.chembl && d.chembl.moleculeType ? "Molecule type: " + d.chembl.moleculeType : null);
        })(),
      },
      {
        key: "villi", title: "3 · Absorption through the Villi", dur: 8000,
        caption: `In the small intestine, finger-like villi create a vast absorptive surface rich in blood supply. ${name} molecules slip through the thin epithelial layer and enter the bloodstream.`,
        note: fact("bioavailability") ? `Oral bioavailability: ${fact("bioavailability")}` : "Bioavailability = fraction of an oral dose that reaches the circulation",
      },
      {
        key: "blood", title: "4 · Albumin Binding", dur: 8000,
        caption: `Riding the plasma, much of the drug reversibly binds the carrier protein albumin. Only the free (unbound) fraction is pharmacologically active — the bound pool acts as a slow-release reservoir.`,
        note: fact("proteinBinding") ? `Protein binding: ${fact("proteinBinding")}` : null,
      },
      {
        key: "liver", title: "5 · First-Pass Metabolism", dur: 8500,
        caption: `Blood from the gut carries the drug through the hepatic portal vein into the liver — the body's filter. Phase I modifies the molecule; Phase II adds a polar group, making it water-soluble and ready for excretion.`,
        note: fact("bioavailability") ? `This filtering is what bioavailability measures: ${fact("bioavailability").replace(/\s*·.*$/, "")}` : null,
      },
      {
        key: "action", title: "6 · At the Site of Action", dur: 8500,
        caption: `The surviving free drug reaches its target and does its job. In pain, for example, it blocks prostaglandin production — calming inflammation and silencing the pain signals travelling to the nerves.`,
        note: mech ? `${mech}${target ? " → " + target : ""}` : null,
      },
      {
        key: "excrete", title: "7 · Excretion", dur: 8000,
        caption: `The blood sweeps the drug past the liver again and again until it is cleared. Kidneys filter the drug and its metabolites into urine; the bladder releases them from the body.`,
        note: fact("halfLife") ? `Elimination half-life: ${fact("halfLife")}` : null,
      },
    ];
  }

  /* ------------------------------------------------------------
     SCENE ART — cinematic SVG vignettes (16:9 stage)
     ------------------------------------------------------------ */
  const ART_URL = (name) =>
    (typeof ART_DATA !== "undefined" && ART_DATA[name]) ? ART_DATA[name] : "video/" + name + ".jpg";
  const ART = {
    swallow: `
      <div class="mphoto" style="background-image:url('${ART_URL("scene-1-swallow")}')"></div>
      <svg viewBox="0 0 800 450" class="msvg">
        <rect width="800" height="450" fill="#0b1428" opacity=".16"/>
        <!-- animated dose travelling down the real oesophagus -->
        <g>
          <rect x="-13" y="-8" rx="7" width="26" height="16" fill="#7ef7c4" stroke="#ecfeff" stroke-width="1.6"/>
          <animateMotion dur="3.2s" repeatCount="indefinite" rotate="0"
            path="M408 165 Q432 185 442 215 Q452 295 455 430"/>
        </g>
        <!-- peristalsis waves hugging the oesophagus -->
        <g stroke="#c4b5fd" stroke-width="2.4" fill="none" opacity=".6">
          <path class="peri" d="M420 250 q24 8 48 0"/>
          <path class="peri" d="M424 300 q24 8 46 0" style="animation-delay:.6s"/>
          <path class="peri" d="M428 350 q22 8 42 0" style="animation-delay:1.2s"/>
        </g>
        <text x="470" y="230" class="mcallout">epiglottis seals the airway</text>
        <text x="478" y="332" class="mcallout">peristalsis pushes the dose</text>
      </svg>`,

    dissolve: `
      <div class="mphoto" style="background-image:url('${ART_URL("scene-2-dissolve")}')"></div>
      <svg viewBox="0 0 800 450" class="msvg">
        <rect width="800" height="450" fill="#120b22" opacity=".14"/>
        <!-- acid shimmer -->
        <path class="wave" d="M0 330 q40 -14 80 0 t80 0 t80 0 t80 0 t80 0 t80 0 t80 0 t80 0 t80 0 t80 0 v120 h-800 z"
              fill="#8b5cf6" opacity=".16"/>
        <path class="wave wave2" d="M0 350 q40 -12 80 0 t80 0 t80 0 t80 0 t80 0 t80 0 t80 0 t80 0 t80 0 t80 0 v105 h-800 z"
              fill="#a78bfa" opacity=".10"/>
        <!-- rising acid bubbles -->
        <circle class="bubble" cx="260" cy="330" r="7"/>
        <circle class="bubble" cx="330" cy="345" r="5" style="animation-delay:1s"/>
        <circle class="bubble" cx="470" cy="335" r="8" style="animation-delay:2s"/>
        <circle class="bubble" cx="540" cy="320" r="5.5" style="animation-delay:2.8s"/>
        <!-- dissolving tablet + particle cloud -->
        <rect class="shrinking-pill" x="368" y="196" rx="10" width="56" height="34"
              fill="#7ef7c4" stroke="#ecfeff" stroke-width="2"/>
        <g class="drug-cloud">
          <circle cx="396" cy="214" r="5" fill="#7ef7c4"/>
          <circle cx="364" cy="236" r="4" fill="#5eead4"/>
          <circle cx="428" cy="238" r="4.5" fill="#7ef7c4"/>
          <circle cx="386" cy="258" r="3.5" fill="#99f6e4"/>
          <circle cx="416" cy="268" r="4" fill="#5eead4"/>
          <circle cx="374" cy="282" r="3" fill="#7ef7c4"/>
        </g>
        <text x="88" y="405" class="mcallout big">acid breaks the tablet → microscopic particles</text>
      </svg>`,

    villi: `
      <div class="mphoto" style="background-image:url('${ART_URL("scene-3-villi")}')"></div>
      <svg viewBox="0 0 800 450" class="msvg">
        <rect width="800" height="450" fill="#0c1426" opacity=".12"/>
        <text x="30" y="46" class="mcallout">gut lumen · drug particles arrive</text>
        <!-- drug particles crossing: lumen → epithelium → blood -->
        ${[0, 1, 2].map(i => `
          <g>
            <circle r="7" fill="#7ef7c4" stroke="#ecfeff" stroke-width="1.4"/>
            <animateMotion dur="4s" begin="${i * 1.3}s" repeatCount="indefinite"
              path="M${180 + i * 190} 70 Q${190 + i * 190} 130 ${200 + i * 190} 175 Q${225 + i * 190} 270 ${260 + i * 190} 365"/>
          </g>`).join("")}
        <!-- blood capillary flow band -->
        <path d="M0 365 H800" stroke="#f472b6" stroke-width="3" stroke-dasharray="16 12" class="flow-dash" opacity=".55"/>
        <text x="30" y="425" class="mcallout">villi · epithelium · rich blood supply</text>
      </svg>`,

    blood: `
      <div class="mphoto" style="background-image:url('${ART_URL("scene-4-albumin")}')"></div>
      <svg viewBox="0 0 800 450" class="msvg">
        <rect width="800" height="450" fill="#160b1e" opacity=".14"/>
        <!-- plasma flow streaks -->
        <path d="M0 175 H800" stroke="#f472b6" stroke-width="2.5" stroke-dasharray="18 14" class="flow-dash" opacity=".45"/>
        <path d="M0 285 H800" stroke="#f472b6" stroke-width="2.5" stroke-dasharray="18 14" class="flow-dash2" opacity=".45"/>
        <!-- RBCs flowing -->
        ${[0, 1, 2, 3].map(i => `
          <ellipse rx="17" ry="11" fill="#b91c1c" stroke="#fca5a5" stroke-width="1.6" opacity=".85">
            <animateMotion dur="${6 + i}s" begin="-${i * 1.7}s" repeatCount="indefinite"
              path="M-40 ${165 + i * 40} Q200 ${150 + i * 42} 420 ${175 + i * 38} T840 ${165 + i * 40}"/>
          </ellipse>`).join("")}
        <!-- albumin carriers -->
        <g class="alb-big" style="--tx:220px; --ty:225px" transform="translate(220 225)">
          <circle r="34" fill="#27406b" stroke="#7dd3fc" stroke-width="2.4"/>
          <text y="6" text-anchor="middle" class="mlabel">albumin</text>
          <circle cx="26" cy="-24" r="6" fill="#3f6292" stroke="#7dd3fc" stroke-width="1.4"/>
        </g>
        <g class="alb-big" style="--tx:590px; --ty:265px; animation-delay:-2.6s" transform="translate(590 265)">
          <circle r="30" fill="#27406b" stroke="#7dd3fc" stroke-width="2.4"/>
          <text y="6" text-anchor="middle" class="mlabel">albumin</text>
          <circle cx="-22" cy="-22" r="6" fill="#3f6292" stroke="#7dd3fc" stroke-width="1.4"/>
        </g>
        <!-- free drug (active, glowing) -->
        ${[0, 1, 2].map(i => `
          <circle r="8" fill="#7ef7c4" stroke="#ecfeff" stroke-width="1.6" class="glow-dot">
            <animateMotion dur="${5 + i}s" begin="-${i * 2}s" repeatCount="indefinite"
              path="M-30 ${150 + i * 55} Q220 ${195 + i * 30} 430 ${155 + i * 50} T830 ${150 + i * 55}"/>
          </circle>`).join("")}
        <!-- bound drug (dim reservoir, sitting on the albumin surface) -->
        <circle cx="244" cy="204" r="6.5" fill="#4ade80" opacity=".55"/>
        <circle cx="572" cy="246" r="6.5" fill="#4ade80" opacity=".55"/>
        <text x="34" y="72" class="mcallout big">only the free fraction is active — bound drug is a reservoir</text>
        <text x="34" y="405" class="mcallout">glowing = free drug · dim green on albumin = bound</text>
      </svg>`,

    liver: `
      <div class="mphoto" style="background-image:url('${ART_URL("scene-5-liver")}')"></div>
      <svg viewBox="0 0 800 450" class="msvg">
        <rect width="800" height="450" fill="#170f07" opacity=".16"/>
        <!-- portal vein in · hepatic vein out -->
        <path d="M40 330 Q140 320 220 280" stroke="#f472b6" stroke-width="3" stroke-dasharray="12 10" class="flow-dash" opacity=".8"/>
        <path d="M560 120 Q660 90 770 95" stroke="#60a5fa" stroke-width="3" stroke-dasharray="12 10" class="flow-dash2" opacity=".8"/>
        <!-- incoming drug -->
        <circle r="8" fill="#7ef7c4" stroke="#ecfeff" stroke-width="1.5">
          <animateMotion dur="3.4s" repeatCount="indefinite" path="M40 330 Q140 320 240 275"/>
        </circle>
        <!-- transformation badges -->
        <g transform="translate(230 180)">
          <rect x="-96" y="-30" rx="12" width="192" height="60" fill="#3a2a12" fill-opacity=".88" stroke="#f59e0b" stroke-width="2"/>
          <text y="-4" text-anchor="middle" class="mstep">PHASE I — modify the molecule</text>
          <text y="18" text-anchor="middle" class="msub">hydrolysis / CYP450 oxidation</text>
        </g>
        <g transform="translate(430 250)">
          <rect x="-104" y="-30" rx="12" width="208" height="60" fill="#1d3326" fill-opacity=".88" stroke="#34d399" stroke-width="2"/>
          <text y="-4" text-anchor="middle" class="mstep green">PHASE II — add polar group</text>
          <text y="18" text-anchor="middle" class="msub">glucuronide · water-soluble</text>
        </g>
        <!-- bioavailability gauge -->
        <g transform="translate(655 300)">
          <circle r="58" fill="#0f172a" fill-opacity=".92" stroke="#22304d" stroke-width="10"/>
          <circle class="gauge-arc" r="58" fill="none" stroke="#2dd4bf" stroke-width="10"
                  stroke-linecap="round" transform="rotate(-90)"/>
          <text y="4" text-anchor="middle" class="mgauge-num" id="mBioNum">…</text>
          <text y="44" text-anchor="middle" class="mlabel">oral bioavailability</text>
        </g>
        <!-- fewer particles out -->
        <circle r="7" fill="#5eead4" stroke="#ecfeff" stroke-width="1.4" opacity=".9">
          <animateMotion dur="3s" begin="1.2s" repeatCount="indefinite" path="M500 190 Q560 145 640 115 Q710 95 780 95"/>
        </circle>
        <text x="34" y="420" class="mcallout">first pass: much of the dose is removed before reaching the body</text>
      </svg>`,

    action: `
      <div class="mphoto" style="background-image:url('${ART_URL("scene-6-action")}')"></div>
      <svg viewBox="0 0 800 450" class="msvg">
        <rect width="800" height="450" fill="#14080c" opacity=".18"/>
        <!-- split teaching panels over the anatomy -->
        <g>
          <rect x="30" y="70" width="350" height="310" rx="18" fill="#2a1218" fill-opacity=".82" stroke="#7f1d1d" stroke-width="2.5"/>
          <text x="205" y="104" text-anchor="middle" class="mstep red">WITHOUT TREATMENT</text>
          <!-- damaged tissue -->
          <ellipse cx="150" cy="240" rx="70" ry="52" fill="#4c1d1d" stroke="#b91c1c" stroke-width="2.5" opacity=".9"/>
          <circle class="pain-pulse" cx="150" cy="240" r="40" fill="none" stroke="#ef4444" stroke-width="3"/>
          <!-- prostaglandin dots radiating -->
          ${[[-40, -30], [0, -46], [42, -28], [-52, 12], [52, 14], [-30, 40], [34, 42]].map(([dx, dy], i) =>
            `<circle class="pg-dot" cx="${150 + dx}" cy="${240 + dy}" r="5.5" fill="#fbbf24" style="animation-delay:${i * 0.35}s"/>`).join("")}
          <!-- nerve + pain sparks -->
          <path d="M225 240 Q290 220 330 160" stroke="#e2e8f0" stroke-width="3.2" fill="none"/>
          <path class="sparks" d="M225 240 Q290 220 330 160" stroke="#facc15" stroke-width="4" fill="none"
                stroke-dasharray="10 26"/>
          <text x="205" y="150" text-anchor="middle" class="msub red">prostaglandins → inflammation</text>
          <text x="205" y="345" text-anchor="middle" class="msub red">pain signals race to the nerves</text>
        </g>
        <g>
          <rect x="420" y="70" width="350" height="310" rx="18" fill="#0f2318" fill-opacity=".82" stroke="#14532d" stroke-width="2.5"/>
          <text x="595" y="104" text-anchor="middle" class="mstep green">WITH THE DRUG</text>
          <ellipse cx="520" cy="240" rx="70" ry="52" fill="#1c2f26" stroke="#34d399" stroke-width="2.5" opacity=".9"/>
          <!-- drug blocks production -->
          <g transform="translate(520 240)">
            <circle r="26" fill="#064e3b" stroke="#34d399" stroke-width="2.5"/>
            <path d="M-11 0 L11 0 M0 -11 L0 11" stroke="#34d399" stroke-width="4" stroke-linecap="round" transform="rotate(45)"/>
            <text y="52" text-anchor="middle" class="msub green">prostaglandin synthesis blocked</text>
          </g>
          <!-- calm nerve -->
          <path d="M595 240 Q660 220 700 160" stroke="#e2e8f0" stroke-width="3.2" fill="none" opacity=".5"/>
          <text x="595" y="345" text-anchor="middle" class="msub green">inflammation eases · pain signals stop</text>
          <!-- arriving drug -->
          <circle r="8" fill="#7ef7c4" stroke="#ecfeff" stroke-width="1.5" class="glow-dot">
            <animateMotion dur="3s" repeatCount="indefinite" path="M770 400 Q640 360 545 268"/>
          </circle>
        </g>
      </svg>`,

    excrete: `
      <div class="mphoto" style="background-image:url('${ART_URL("scene-7-excrete")}')"></div>
      <svg viewBox="0 0 800 450" class="msvg">
        <rect width="800" height="450" fill="#0a1220" opacity=".14"/>
        <!-- metabolite droplets travelling through the nephrons -->
        ${[0, 1, 2].map(i => `
          <circle r="6" fill="#5eead4" stroke="#ecfeff" stroke-width="1.2">
            <animateMotion dur="3.6s" begin="${i * 1.1}s" repeatCount="indefinite"
              path="M300 140 Q380 240 450 300 Q500 330 555 355"/>
          </circle>`).join("")}
        <!-- bladder with rising wave -->
        <ellipse cx="560" cy="368" rx="88" ry="62" fill="#123246" fill-opacity=".72" stroke="#38bdf8" stroke-width="3"/>
        <clipPath id="bladderClip"><ellipse cx="560" cy="368" rx="86" ry="60"/></clipPath>
        <g clip-path="url(#bladderClip)">
          <path class="wave" d="M472 372 q22 -10 44 0 t44 0 t44 0 v60 h-132 z" fill="#38bdf8" opacity=".3"/>
        </g>
        <!-- urine tube into the bladder -->
        <path d="M450 300 Q500 330 545 355" stroke="#38bdf8" stroke-width="12" stroke-linecap="round" opacity=".3"/>
        <!-- exit -->
        <path d="M648 368 H770" stroke="#34d399" stroke-width="4" stroke-dasharray="12 10" class="flow-dash2"/>
        <path d="M752 352 L782 368 L752 384" fill="none" stroke="#34d399" stroke-width="4" stroke-linecap="round"/>
        <text x="34" y="418" class="mcallout big">kidneys filter · bladder stores · urine excretes the drug</text>
        <text x="34" y="70" class="mcallout">blood re-circulates past the liver until the dose is cleared</text>
      </svg>`,
  };

  /* ------------------------------------------------------------
     PLAYER STATE + LOGIC
     ------------------------------------------------------------ */
  const st = {
    open: false, idx: 0, playing: false,
    elapsed: 0, last: 0, raf: null, scenes: [], dossier: null,
  };

  function open(d) {
    st.dossier = d;
    st.scenes = buildScenes(d);
    st.idx = 0;
    st.elapsed = 0;
    st.open = true;

    const root = document.createElement("div");
    root.id = "admeMovie";
    root.className = "movie-root";
    root.innerHTML = `
      <div class="movie-backdrop"></div>
      <div class="movie-shell">
        <div class="movie-stage" id="movieStage">
          ${st.scenes.map((s, i) => `
            <div class="movie-scene" id="mscene-${s.key}" data-i="${i}">
              <div class="movie-art">${ART[s.key] || ""}</div>
            </div>`).join("")}
          <div class="movie-flash" id="movieFlash">
            <h2>The Journey of <b>${esc(d.displayName || "a Drug")}</b></h2>
            <p>From tablet to target — watch every step inside the body</p>
            <button class="btn btn-primary" id="movieStart">▶ Play the journey</button>
          </div>
        </div>

        <div class="movie-bar">
          <div class="movie-caption">
            <div class="movie-caption-head">
              <strong id="movieTitle"></strong>
              <span class="movie-note" id="movieNote"></span>
            </div>
            <p id="movieText"></p>
            <div class="movie-progress"><div class="movie-progress-fill" id="movieProg"></div></div>
            <div class="movie-chapters" id="movieChapters">
              ${st.scenes.map((s, i) => `
                <button class="movie-chip" data-i="${i}" title="${esc(s.title)}">
                  <span class="dot"></span><span class="chip-label">${esc(s.title.split("·")[0].trim())}</span>
                </button>`).join("")}
            </div>
          </div>
          <div class="movie-controls">
            <button class="btn btn-ghost sm" id="moviePrev" title="Previous">⏮</button>
            <button class="btn btn-primary sm" id="moviePlay" title="Play/Pause">⏸ Pause</button>
            <button class="btn btn-ghost sm" id="movieNext" title="Next">⏭</button>
            <button class="btn btn-ghost sm" id="movieReplay" title="Restart">↺</button>
            <button class="btn btn-ghost sm" id="movieClose" title="Close">✕ Close</button>
          </div>
        </div>
      </div>`;
    document.body.appendChild(root);

    // set bioavailability gauge (liver scene) — textbook value → FDA label → honest "—"
    let bioText = (() => { try { return VISUALS.textbook(d, "bioavailability"); } catch (e) { return null; } })();
    if (!bioText && d.clinical) {
      const pk = `${d.clinical.pharmacokinetics || ""} ${d.clinical.clinicalPharmacology || ""}`;
      const m = pk.match(/bioavailability[\s\S]{0,80}?(\d+(?:\.\d+)?)\s*%/i);
      if (m) bioText = m[1] + "% (from FDA label)";
    }
    const pctRaw = bioText ? parseFloat((bioText.match(/\d+(\.\d+)?/) || [])[0]) : null;
    const pct = (pctRaw != null && isFinite(pctRaw)) ? pctRaw : null;   // "high oral" text → honest —
    const arc = root.querySelector(".gauge-arc");
    const num = root.querySelector("#mBioNum");
    if (arc) {
      const C = 2 * Math.PI * 58;
      if (pct != null) {
        arc.setAttribute("stroke-dasharray", `${(C * pct / 100).toFixed(1)} ${C.toFixed(1)}`);
        arc.setAttribute("stroke", "#2dd4bf");
      } else {
        arc.setAttribute("stroke-dasharray", `0 ${C.toFixed(1)}`);   // no fake fill
        arc.setAttribute("stroke", "#3d5178");
      }
      arc.setAttribute("stroke-dashoffset", "0");
    }
    if (num) {
      num.textContent = pct != null ? pct + "%" : "—";
      if (pct == null) num.style.fill = "#7c8db0";   // inline style beats the CSS class fill
    }
    // (pct is finite-or-null here — the gauge never prints "NaN%")

    // controls
    root.querySelector("#movieStart").addEventListener("click", () => {
      root.querySelector("#movieFlash").classList.add("hide");
      play();
    });
    root.querySelector("#moviePlay").addEventListener("click", togglePlay);
    root.querySelector("#moviePrev").addEventListener("click", () => goto(st.idx - 1));
    root.querySelector("#movieNext").addEventListener("click", () => goto(st.idx + 1));
    root.querySelector("#movieReplay").addEventListener("click", () => goto(0));
    root.querySelector("#movieClose").addEventListener("click", close);
    root.querySelectorAll(".movie-chip").forEach(ch =>
      ch.addEventListener("click", () => goto(+ch.dataset.i)));

    st.onKey = (e) => {
      if (!st.open) return;
      if (e.key === "Escape") close();
      else if (e.key === " ") { e.preventDefault(); togglePlay(); }
      else if (e.key === "ArrowRight") goto(st.idx + 1);
      else if (e.key === "ArrowLeft") goto(st.idx - 1);
    };
    document.addEventListener("keydown", st.onKey);

    showScene();
  }

  function play() {
    st.playing = true;
    st.last = performance.now();
    const root = document.getElementById("admeMovie");
    if (root) root.classList.remove("paused");
    const pb = document.getElementById("moviePlay");
    if (pb) pb.textContent = "⏸ Pause";
    cancelAnimationFrame(st.raf);
    st.raf = requestAnimationFrame(tick);
  }

  function pause() {
    st.playing = false;
    cancelAnimationFrame(st.raf);
    const root = document.getElementById("admeMovie");
    if (root) root.classList.add("paused");
    const pb = document.getElementById("moviePlay");
    if (pb) pb.textContent = "▶ Play";
  }

  function togglePlay() {
    const flash = document.getElementById("movieFlash");
    if (flash && !flash.classList.contains("hide")) flash.classList.add("hide");
    st.playing ? pause() : play();
  }

  function tick(now) {
    if (!st.playing) return;
    const dt = now - st.last;
    st.last = now;
    st.elapsed += dt;

    const scene = st.scenes[st.idx];
    const root = document.getElementById("admeMovie");
    const prog = root && root.querySelector("#movieProg");
    const done = st.scenes.slice(0, st.idx).reduce((n, s) => n + s.dur, 0);
    const total = st.scenes.reduce((n, s) => n + s.dur, 0);
    if (prog) prog.style.width = Math.min(100, ((done + st.elapsed) / total) * 100) + "%";

    if (st.elapsed >= scene.dur) {
      if (st.idx >= st.scenes.length - 1) {
        pause();
        // gentle end state: freeze on the last frame
        return;
      }
      goto(st.idx + 1);
      return;
    }
    st.raf = requestAnimationFrame(tick);
  }

  function goto(i) {
    // any navigation dismisses the title card so the stage is never hidden
    const flash = document.getElementById("movieFlash");
    if (flash) flash.classList.add("hide");
    if (i < 0) i = 0;
    if (i > st.scenes.length - 1) i = st.scenes.length - 1;
    st.idx = i;
    st.elapsed = 0;
    showScene();
    if (st.playing) { st.last = performance.now(); cancelAnimationFrame(st.raf); st.raf = requestAnimationFrame(tick); }
  }

  function showScene() {
    const root = document.getElementById("admeMovie");
    if (!root) return;
    const scene = st.scenes[st.idx];

    root.querySelectorAll(".movie-scene").forEach((el, i) =>
      el.classList.toggle("active", i === st.idx));
    root.querySelectorAll(".movie-chip").forEach((el, i) =>
      el.classList.toggle("active", i === st.idx));

    const title = root.querySelector("#movieTitle");
    const text = root.querySelector("#movieText");
    const note = root.querySelector("#movieNote");
    if (title) title.textContent = scene.title;
    if (text) text.textContent = scene.caption;
    if (note) {
      note.textContent = scene.note || "";
      note.style.display = scene.note ? "inline-block" : "none";
    }

    // restart scene-local SVG animations for a clean cut
    const art = root.querySelector(`#mscene-${scene.key} .movie-art`);
    if (art) {
      const clone = art.cloneNode(true);
      art.parentNode.replaceChild(clone, art);
    }
  }

  function close() {
    st.open = false;
    st.playing = false;
    cancelAnimationFrame(st.raf);
    document.removeEventListener("keydown", st.onKey);
    const root = document.getElementById("admeMovie");
    if (root) root.remove();
  }

  return { open, close };
})();

window.ADME_MOVIE = window.ADME_MOVIE || ADME_MOVIE;

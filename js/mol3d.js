/* ============================================================
   DHANVANTARI — mol3d.js
   Interactive 3D molecule viewer (ball-and-stick)
   Fetches real 3D conformer coordinates from PubChem (SDF),
   renders a rotatable, auto-spinning SVG projection.
   Zero dependencies — pure math + SVG.
   ============================================================ */

const MOL3D = (() => {

  const CPK = {
    H: "#e2e8f0", C: "#94a3b8", N: "#60a5fa", O: "#f87171",
    S: "#fbbf24", P: "#fb923c", F: "#a3e635", Cl: "#34d399",
    Br: "#f97316", I: "#c084fc", B: "#fda4af", Si: "#a3a3af",
    Na: "#c084fc", K: "#818cf8", Ca: "#60a5fa", Fe: "#f97316",
    Zn: "#94a3b8", Mg: "#34d399", Mn: "#f472b6", Cu: "#fb923c",
  };
  const RADII = {
    H: 3.2, C: 8.6, N: 9, O: 9, S: 11.2, P: 11.2, F: 8.4,
    Cl: 10.4, Br: 11.5, I: 12.8, B: 8, Si: 10.4, default: 8.8,
  };

  const color = el => CPK[el] || "#94a3b8";
  const radius = el => RADII[el] || RADII.default;

  /* ---------- SDF parsing (V2000 molfile) ---------- */
  function parseSdf(text) {
    const lines = text.split(/\r?\n/);
    const counts = lines[3] || "";
    const nAtoms = parseInt(counts.slice(0, 3), 10);
    const nBonds = parseInt(counts.slice(3, 6), 10);
    if (!nAtoms || !nBonds || nAtoms > 400) return null;

    const atoms = [];
    for (let i = 0; i < nAtoms; i++) {
      const l = lines[4 + i] || "";
      atoms.push({
        x: parseFloat(l.slice(0, 10)),
        y: parseFloat(l.slice(10, 20)),
        z: parseFloat(l.slice(20, 30)),
        el: (l.slice(31, 34) || "C").trim() || "C",
      });
    }
    const bonds = [];
    for (let i = 0; i < nBonds; i++) {
      const l = lines[4 + nAtoms + i] || "";
      const a = parseInt(l.slice(0, 3), 10) - 1;
      const b = parseInt(l.slice(3, 6), 10) - 1;
      const order = parseInt(l.slice(6, 9), 10) || 1;
      if (a >= 0 && b >= 0 && a < nAtoms && b < nAtoms) bonds.push({ a, b, order });
    }

    // centre on centroid
    const c = atoms.reduce((m, a) => ({ x: m.x + a.x, y: m.y + a.y, z: m.z + a.z }), { x: 0, y: 0, z: 0 });
    atoms.forEach(a => { a.x -= c.x / nAtoms; a.y -= c.y / nAtoms; a.z -= c.z / nAtoms; });
    return { atoms, bonds };
  }

  /* ---------- fetch 3D record ---------- */
  async function fetch3D(cid, name) {
    // embedded conformer first (js/structure-data.js) — the 3D model works offline
    const emb = window.STRUCTURE_DATA && window.STRUCTURE_DATA[String(name || "").toLowerCase()];
    if (emb && emb.sdf && emb.sdf.length > 200) return parseSdf(emb.sdf);
    const base = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound";
    const url = cid
      ? `${base}/cid/${cid}/SDF?record_type=3d`
      : `${base}/name/${encodeURIComponent(name)}/SDF?record_type=3d`;
    try {
      const res = await fetch(url);
      if (!res.ok) return null;
      return parseSdf(await res.text());
    } catch (e) { return null; }
  }

  /* ---------- renderer ---------- */
  const state = { raf: null, yaw: 0.6, pitch: 0.35, auto: true, dragging: false };

  function render(mount, { cid, name }) {
    mount.innerHTML = `
      <div class="mol3d-wrap">
        <div class="mol3d-stage" id="mol3dStage">
          <div class="mol3d-loading"><div class="loader-dna small"></div><p>Fetching 3D conformer…</p></div>
        </div>
        <div class="mol3d-controls">
          <button class="btn btn-primary sm" id="mol3dSpin">⏸ Stop rotation</button>
          <button class="btn btn-ghost sm" id="mol3dH">⚪ H atoms</button>
          <span class="mol3d-hint">🖱 Drag the molecule to rotate it</span>
          <span class="mol3d-legend"><i class="lg lg-c"></i>C&nbsp; <i class="lg lg-h"></i>H&nbsp; <i class="lg lg-n"></i>N&nbsp; <i class="lg lg-o"></i>O</span>
        </div>
      </div>`;

    const stage = mount.querySelector("#mol3dStage");
    fetch3D(cid, name).then(mol => {
      if (!mol) {
        stage.innerHTML = `<div class="mol3d-fallback">
          <p>3D conformer not available for this molecule.</p>
          <p class="muted">No 3D model exists for this entry in our sources — the 2D structure is the accurate reference.</p></div>`;
        const ctl = mount.querySelector(".mol3d-controls");
        if (ctl) ctl.style.display = "none";
        return;
      }
      state.yaw = 0.6; state.pitch = 0.35; state.auto = true;
      state.showH = mol.atoms.length <= 50;   // big molecules start with H hidden for clarity

      const W = 440, H = 380, cx = W / 2, cy = H / 2;
      stage.innerHTML = `<svg id="mol3dSvg" viewBox="0 0 ${W} ${H}" class="mol3d-svg">
        <defs>
          <filter id="m3glow" x="-40%" y="-40%" width="180%" height="180%">
            <feGaussianBlur stdDeviation="3" result="b"/>
            <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
          </filter>
          <radialGradient id="bgOrb" cx="50%" cy="42%" r="65%">
            <stop offset="0%" stop-color="#1d2b4a"/><stop offset="100%" stop-color="#0c1425"/>
          </radialGradient>
        </defs>
        <rect x="0" y="0" width="${W}" height="${H}" rx="16" fill="url(#bgOrb)"/>
        <g id="mol3dScene"></g>
      </svg>`;

      // build DOM nodes once
      const scene = stage.querySelector("#mol3dScene");
      const bondEls = mol.bonds.map(() => {
        const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
        const l1 = document.createElementNS("http://www.w3.org/2000/svg", "line");
        const l2 = document.createElementNS("http://www.w3.org/2000/svg", "line");
        l1.setAttribute("stroke-linecap", "round"); l2.setAttribute("stroke-linecap", "round");
        g.append(l1, l2); scene.appendChild(g);
        return { l1, l2 };
      });
      const atomEls = mol.atoms.map(a => {
        const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        c.setAttribute("fill", color(a.el));
        const h = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        h.setAttribute("fill", "#ffffff"); h.setAttribute("opacity", "0.30");
        const t = document.createElementNS("http://www.w3.org/2000/svg", "text");
        t.setAttribute("text-anchor", "middle"); t.setAttribute("class", "mol3d-sym");
        t.textContent = a.el;
        scene.append(c, h, t);
        return { c, h, t, atom: a };
      });

      let scale = fitScale(mol.atoms, W, H);

      // interaction
      let px = 0, py = 0;
      stage.addEventListener("pointerdown", e => {
        state.dragging = true; px = e.clientX; py = e.clientY;
        try { stage.setPointerCapture(e.pointerId); } catch (err) {}
      });
      stage.addEventListener("pointermove", e => {
        if (!state.dragging) return;
        state.yaw += (e.clientX - px) * 0.012;
        state.pitch += (e.clientY - py) * 0.010;
        state.pitch = Math.max(-1.4, Math.min(1.4, state.pitch));
        px = e.clientX; py = e.clientY;
      });
      const endDrag = () => { state.dragging = false; };
      stage.addEventListener("pointerup", endDrag);
      stage.addEventListener("pointercancel", endDrag);
      stage.addEventListener("pointerleave", endDrag);

      const spinBtn = mount.querySelector("#mol3dSpin");
      spinBtn.addEventListener("click", () => {
        state.auto = !state.auto;
        spinBtn.textContent = state.auto ? "⏸ Stop rotation" : "▶ Auto-rotate";
      });

      const hBtn = mount.querySelector("#mol3dH");
      const syncH = () => {
        if (hBtn) hBtn.textContent = state.showH ? "⚪ H atoms: shown" : "⚫ H atoms: hidden";
      };
      syncH();
      if (hBtn) hBtn.addEventListener("click", () => {
        state.showH = !state.showH;
        scale = fitScale(state.showH ? mol.atoms : mol.atoms.filter(a => a.el !== "H"), W, H);
        syncH();
        drawFrame(mol, bondEls, atomEls, cx, cy, scale);
      });

      cancelAnimationFrame(state.raf);
      const loop = () => {
        if (state.auto && !state.dragging) state.yaw += 0.006;
        drawFrame(mol, bondEls, atomEls, cx, cy, scale);
        state.raf = requestAnimationFrame(loop);
      };
      drawFrame(mol, bondEls, atomEls, cx, cy, scale);
      state.raf = requestAnimationFrame(loop);
    });
  }

  function fitScale(atoms, W, H) {
    let maxR = 1;
    atoms.forEach(a => {
      const d = Math.sqrt(a.x * a.x + a.y * a.y + a.z * a.z);
      if (d > maxR) maxR = d;
    });
    return Math.min(W, H) * 0.44 / maxR;
  }

  function project(a, yaw, pitch, scale, cx, cy) {
    const cosY = Math.cos(yaw), sinY = Math.sin(yaw);
    const x1 = a.x * cosY + a.z * sinY;
    const z1 = -a.x * sinY + a.z * cosY;
    const cosX = Math.cos(pitch), sinX = Math.sin(pitch);
    const y2 = a.y * cosX - z1 * sinX;
    const z2 = a.y * sinX + z1 * cosX;
    const persp = 320 / (320 + z2 * scale);
    return { x: cx + x1 * scale * persp, y: cy + y2 * scale * persp, z: z2, s: persp };
  }

  function drawFrame(mol, bondEls, atomEls, cx, cy, scale) {
    const P = mol.atoms.map(a => project(a, state.yaw, state.pitch, scale, cx, cy));

    // depth-sorted paint order: far → near (hydrogens hideable for clarity)
    const showH = state.showH !== false;
    const items = [];
    mol.bonds.forEach((b, i) => {
      const hid = !showH && (mol.atoms[b.a].el === "H" || mol.atoms[b.b].el === "H");
      bondEls[i].l1.setAttribute("opacity", hid ? "0" : bondEls[i].l1.getAttribute("opacity") || "1");
      bondEls[i].l2.setAttribute("opacity", hid ? "0" : bondEls[i].l2.getAttribute("opacity") || "1");
      if (!hid) items.push({ z: (P[b.a].z + P[b.b].z) / 2, kind: "bond", i, b });
    });
    mol.atoms.forEach((a, i) => {
      const hid = !showH && a.el === "H";
      if (hid) {
        atomEls[i].c.setAttribute("opacity", "0");
        atomEls[i].h.setAttribute("opacity", "0");
        atomEls[i].t.setAttribute("opacity", "0");
      } else {
        items.push({ z: P[i].z, kind: "atom", i });
      }
    });
    items.sort((m, n) => m.z - n.z);

    for (const it of items) {
      if (it.kind === "bond") {
        const { a, b, order } = it.b;
        const A = P[a], B = P[b];
        const w = (order >= 2 ? 2.6 : 3.6) * ((A.s + B.s) / 2);
        const opacity = Math.min(1, 0.72 + 0.28 * ((A.s + B.s) / 2));
        const set = (l, ox, oy, op) => {
          l.setAttribute("x1", A.x + ox); l.setAttribute("y1", A.y + oy);
          l.setAttribute("x2", B.x + ox); l.setAttribute("y2", B.y + oy);
          l.setAttribute("stroke-width", w);
          l.setAttribute("stroke", "#8fa6c7");
          l.setAttribute("opacity", op);
        };
        const el = bondEls[it.i];
        if (order === 2 || order === 3) {
          const dx = B.x - A.x, dy = B.y - A.y, len = Math.hypot(dx, dy) || 1;
          const ox = -dy / len * 2.6, oy = dx / len * 2.6;
          set(el.l1, ox, oy, opacity); set(el.l2, -ox, -oy, opacity);
        } else {
          set(el.l1, 0, 0, opacity);
          el.l2.setAttribute("opacity", "0");
        }
      } else {
        const A = P[it.i], atom = mol.atoms[it.i], el = atomEls[it.i];
        const r = radius(atom.el) * A.s;
        const op = Math.min(1, 0.82 + 0.18 * A.s);
        el.c.setAttribute("cx", A.x); el.c.setAttribute("cy", A.y); el.c.setAttribute("r", r);
        el.c.setAttribute("opacity", op);
        el.c.setAttribute("stroke", "rgba(2, 6, 23, .6)");
        el.c.setAttribute("stroke-width", "1");
        el.h.setAttribute("cx", A.x - r * 0.3); el.h.setAttribute("cy", A.y - r * 0.34);
        el.h.setAttribute("r", Math.max(0.5, r * 0.3)); el.h.setAttribute("opacity", 0.38 * op);
        el.t.setAttribute("x", A.x); el.t.setAttribute("y", A.y + r * 0.36);
        el.t.setAttribute("font-size", Math.max(6.5, r * 0.95));
        const showLabel = atom.el !== "C" && atom.el !== "H" && r > 6;
        el.t.setAttribute("opacity", showLabel ? 0.95 : 0);
      }
    }
  }

  return { render, parseSdf, fetch3D };
})();

window.MOL3D = window.MOL3D || MOL3D;

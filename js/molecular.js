/* ============================================================
   MOLECULAR — Molecular Targets · Binding & Docking · Network
   Pharmacology.  Data: js/molecular-data.js (generated from
   UniProt / RCSB PDB / ChEMBL / Reactome / STRING / NCBI by
   scripts/build_molecular.py + patch_molecular_pdb.py).
   Unknown drugs fall back to live ChEMBL targets + source links.
   ============================================================ */
window.MOLECULAR = (function () {
  "use strict";
  const DATA = (window.MOLECULAR_DATA && window.MOLECULAR_DATA.drugs) || {};
  const GEN_DATE = (window.MOLECULAR_DATA && window.MOLECULAR_DATA.generated) || "";

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function keyFor(name) {
    const n = String(name || "").toLowerCase().trim();
    if (!n) return null;
    if (DATA[n]) return n;
    const base = n.replace(/\b(hcl|hydrochloride|sodium|tablet|capsule|injection)\b/g, "")
      .replace(/[^a-z ]/g, " ").replace(/\s+/g, " ").trim();
    for (const k of Object.keys(DATA)) {
      if (base === k || base.startsWith(k + " ") || base.includes(" " + k) || k.includes(base)) return k;
    }
    return null;
  }

  function q(name, what) {
    return "https://www.google.com/search?q=" + encodeURIComponent(name + " " + what);
  }

  /* ---------------------------------------------------------- panel 1 */
  function targetsPanel(d) {
    const key = keyFor(d.displayName || d.query || "");
    const card = key ? DATA[key] : null;
    const drug = esc(d.displayName || d.query || "this drug");

    if (card && (card.genes || []).length) {
      const cards = card.genes.map(g => {
        const u = g.uniprot || {}, n = g.ncbi || {}, a = g.affinity;
        const locus = n.map_location ? `<svg class="gene-locus" viewBox="0 0 120 18" aria-hidden="true">
            <rect x="2" y="6" width="116" height="6" rx="3" fill="var(--line)"/>
            <circle cx="${armDot(n.map_location)}" cy="9" r="4.5" fill="var(--accent)"/></svg>
          <span class="gene-locus-t">${esc(n.chromosome ? "chr" + n.chromosome : "")} ${esc(n.map_location)}</span>` : "";
        return `<div class="mol-target-card">
          ${(g.img_pdb && window.PROTEIN_ART && window.PROTEIN_ART[g.img_pdb]) ? `<div class="mol-protein-img-wrap">
            <img class="mol-protein-img" src="${window.PROTEIN_ART[g.img_pdb]}" alt="Target protein structure ${esc(g.img_pdb)}"/>
            <span class="mol-mini">${esc(g.img_note || "")}</span></div>` : ""}
          <div class="mol-tc-head">
            <span class="mol-gene-badge">${esc(g.symbol)}</span>
            <span class="mol-prot-name">${esc(u.name || n.name || g.symbol)}</span>
          </div>
          <div class="mol-tc-body">
            ${u.acc ? `<a class="mol-acc" href="${esc(u.url)}" target="_blank" rel="noopener">UniProt ${esc(u.acc)}</a>` : ""}
            ${u.length ? `<span class="mol-mini">🧬 ${u.length} aa</span>` : ""}
            ${a ? `<span class="mol-mini mol-aff" title="${a.n_measurements} measured value(s) · ${esc(a.breakdown || "")} · ChEMBL ${esc(a.target_chembl_id)}">⚡ pChEMBL ${Number(a.pchembl_median).toFixed(2)} <em>(n=${a.n_measurements}, ${Number(a.pchembl_min).toFixed(2)}–${Number(a.pchembl_max).toFixed(2)}${a.breakdown ? " · " + esc(a.breakdown) : ""})</em>${a.target_specific ? "" : " · family-level target"}</span>` : ""}
          </div>
          ${u.function ? `<p class="mol-tc-fn">${esc(u.function)}</p>` : ""}
          ${locus ? `<div class="mol-locus-row">${locus}
            ${n.url ? `<a class="mol-mini-link" href="${esc(n.url)}" target="_blank" rel="noopener">NCBI Gene ↗</a>` : ""}</div>` : ""}
          ${(card.pgx || []).filter(v => v.gene === g.symbol).map(v =>
            `<div class="mol-pgx-variant" title="${esc(v.effect)}"><b>${esc(v.variant)}</b> — ${esc(v.effect)}
               <span class="pgx-lvl pgx-${esc(v.level)}">${esc(v.level)}</span></div>`).join("")}
        </div>`;
      }).join("");

      const ribo = key === "azithromycin" ? `<div class="mol-target-card mol-ribo">
          ${(card.ribo_img && window.PROTEIN_ART && window.PROTEIN_ART[card.ribo_img]) ? `<div class="mol-protein-img-wrap">
            <img class="mol-protein-img" src="${window.PROTEIN_ART[card.ribo_img]}" alt="Ribosome structure ${esc(card.ribo_img)}"/>
            <span class="mol-mini">${esc(card.ribo_note || "")}</span></div>` : ""}
          <div class="mol-tc-head"><span class="mol-gene-badge">23S rRNA</span>
            <span class="mol-prot-name">Bacterial 50S ribosomal subunit</span></div>
          <p class="mol-tc-fn">Azithromycin's target is RNA, not a human protein: it locks the
            peptidyl-transferase centre of the bacterial ribosome and freezes protein synthesis.
            Human ribosomes differ enough to be spared — that is its antibacterial selectivity.</p>
        </div>` : "";

      return `<div class="mol-grid">${cards}${ribo}</div>
        <div class="cls-src">Proteins: <a href="https://www.uniprot.org" target="_blank" rel="noopener">UniProt</a>
          · Genes: <a href="https://www.ncbi.nlm.nih.gov/gene/" target="_blank" rel="noopener">NCBI Gene</a>
          · Affinities: <a href="https://www.ebi.ac.uk/chembl" target="_blank" rel="noopener">ChEMBL</a>
          (measured IC50 medians) · Variant guidance: CPIC / <a href="https://www.pharmgkb.org" target="_blank" rel="noopener">PharmGKB</a>
          · compiled ${esc(GEN_DATE)}</div>`;
    }

    /* live fallback — real ChEMBL targets + source links (never a dead end) */
    const tgts = (d.targets || []).slice(0, 5);
    const tCards = tgts.map(t => `<div class="mol-target-card">
        <div class="mol-tc-head"><span class="mol-gene-badge">Target</span>
          <span class="mol-prot-name">${esc(t.name)}</span></div>
        <div class="mol-tc-body"><span class="mol-mini">${esc(t.type || "")} · ${esc(t.organism || "")}</span>
          <a class="mol-mini-link" href="${esc(t.pageUrl)}" target="_blank" rel="noopener">ChEMBL ↗</a></div>
      </div>`).join("");
    return `${tgts.length ? `<div class="mol-grid">${tCards}</div>` : ""}
      <div class="src-link-grid">
        <a href="${q(drug, "target protein UniProt")}" target="_blank" rel="noopener"><b>UniProt</b><span>protein targets of ${drug} ↗</span></a>
        <a href="${q(drug, "gene NCBI")}" target="_blank" rel="noopener"><b>NCBI Gene</b><span>genes behind the targets ↗</span></a>
        <a href="${q(drug, "pharmacogenomics PharmGKB")}" target="_blank" rel="noopener"><b>PharmGKB</b><span>gene–drug variants ↗</span></a>
        <a href="${q(drug, "target ChEMBL")}" target="_blank" rel="noopener"><b>ChEMBL</b><span>measured activity data ↗</span></a>
      </div>
      <div class="cls-src">Live targets from <a href="https://www.ebi.ac.uk/chembl" target="_blank" rel="noopener">ChEMBL</a>;
        deep curated protein/gene dossiers cover the core drug set — the links above open the primary databases for ${drug}.</div>`;
  }

  function armDot(loc) {
    const m = /^(\d+|X|Y)([pq])([\d.]+)/.exec(String(loc || ""));
    if (!m) return 60;
    const band = parseFloat(m[3]) || 1;
    const frac = Math.min(0.92, 0.12 + band / 45);
    return Math.round(m[2] === "p" ? 58 - frac * 52 : 62 + frac * 52);
  }

  /* ---------------------------------------------------------- panel 2 */
  function dockingPanel(d) {
    const key = keyFor(d.displayName || d.query || "");
    const card = key ? DATA[key] : null;
    const drug = esc(d.displayName || d.query || "this drug");
    const steps = `
      <div class="dock-steps" aria-label="How molecular docking works">
        ${dockStep(1, "Protein pocket", `<svg viewBox="0 0 64 48"><path d="M8 40 Q8 12 32 10 Q56 12 56 40" fill="none" stroke="var(--accent)" stroke-width="3"/><path d="M22 22 a10 10 0 0 0 20 0" fill="var(--accent-soft)" stroke="var(--accent)" stroke-width="2"/></svg>`)}
        ${dockStep(2, "Ligand prepared", `<svg viewBox="0 0 64 48"><polygon points="20,14 32,8 44,14 44,30 32,36 20,30" fill="none" stroke="var(--accent)" stroke-width="2.5"/><circle cx="32" cy="8" r="3.5" fill="var(--accent)"/><circle cx="44" cy="30" r="3.5" fill="var(--accent)"/></svg>`)}
        ${dockStep(3, "Pose sampling", `<svg viewBox="0 0 64 48">${[12,24,36,48].map(x => [12,24,36].map(y => `<circle cx="${x}" cy="${y}" r="1.8" fill="var(--accent-soft)"/>`).join("")).join("")}<polygon points="22,18 34,12 44,20 40,32 26,32" fill="none" stroke="var(--accent)" stroke-width="2.5" class="dock-anim"/></svg>`)}
        ${dockStep(4, "Scored pose", `<svg viewBox="0 0 64 48"><rect x="10" y="26" width="10" height="14" rx="2" fill="var(--accent-soft)"/><rect x="26" y="16" width="10" height="24" rx="2" fill="var(--accent)"/><rect x="42" y="8" width="10" height="32" rx="2" fill="var(--accent-soft)"/><text x="32" y="46" text-anchor="middle" font-size="8" fill="var(--muted)">kcal/mol</text></svg>`)}
      </div>
      <div class="dock-explainer"><b>Molecular docking</b> = a computer docks the drug into a protein's 3D pocket,
        tests thousands of poses, and scores how tightly each fits (ΔG, kcal/mol — lower is stronger).
        Below we show the <b>experimental ground truth</b>: the drug photographed inside its target by X-ray / cryo-EM.</div>`;

    if (card && card.pdb) {
      const p = card.pdb;
      const groups = (p.contactGroups && p.contactGroups.length) ? p.contactGroups
        : [{ label: "Binding-site contacts (computed from the structure, 4 Å)", residues: p.contacts || [] }];
      const rel = p.related;
      return `<div class="pdb-hero">
          <div class="pdb-hero-main">
            <div class="pdb-title-row">
              <span class="pdb-id">PDB <a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.id)}</a></span>
              <span class="pdb-badge">${esc(p.method)}${p.resolution ? " · " + esc(p.resolution) + " Å" : ""}</span>
              ${p.organism ? `<span class="pdb-badge pdb-org" title="source organism of the crystallised protein">🧬 ${esc(p.organism)}</span>` : ""}
            </div>
            <div class="pdb-label">${esc(p.label)}</div>
            <p class="pdb-note">${esc(card.pdbNote || "")}</p>
            ${groups.map(g => `<div class="res-chip-row"><span class="res-chip-h">${esc(g.label)}:</span>
              ${(g.residues || []).map(r => `<span class="res-chip" title="residue within 4 Å (computed from deposited coordinates)">${esc(r)}</span>`).join("") || "<span class='mol-mini'>—</span>"}</div>`).join("")}
            <a class="mol-mini-link" href="${esc(p.url)}" target="_blank" rel="noopener">Explore the 3D structure at RCSB ↗</a>
            ${rel ? `<div class="pdb-related"><span class="pdb-badge">Related structure</span>
              <a class="mol-mini-link" href="${esc(rel.url)}" target="_blank" rel="noopener">PDB ${esc(rel.id)}</a>
              <span class="mol-mini">${esc(rel.label)}${rel.organism ? " · " + esc(rel.organism) : ""}</span>
              ${(rel.contactGroups || []).map(g => `<div class="res-chip-row"><span class="res-chip-h">${esc(g.label)}:</span>
                ${(g.residues || []).map(r => `<span class="res-chip">${esc(r)}</span>`).join("")}</div>`).join("")}</div>` : ""}
          </div>
          <div class="pdb-hero-side">
            <figure class="pdb-fig">
              <img class="pdb-img" alt="Structure ${esc(p.id)} at RCSB PDB"
                src="${(window.PROTEIN_ART && window.PROTEIN_ART[p.id]) || ("https://cdn.rcsb.org/images/structures/pdb/" + String(p.id).toLowerCase() + "_assembly-1.jpeg")}"
                onerror="this.classList.add('pdb-img-fallback');this.removeAttribute('src')"/>
              <figcaption>PDB ${esc(p.id)}${p.organism ? " · " + esc(p.organism) : ""}</figcaption>
            </figure>
            ${rel ? `<figure class="pdb-fig">
              <img class="pdb-img" alt="Structure ${esc(rel.id)} at RCSB PDB"
                src="${(window.PROTEIN_ART && window.PROTEIN_ART[rel.id]) || ("https://cdn.rcsb.org/images/structures/pdb/" + String(rel.id).toLowerCase() + "_assembly-1.jpeg")}"
                onerror="this.classList.add('pdb-img-fallback');this.removeAttribute('src')"/>
              <figcaption>Related: PDB ${esc(rel.id)} — the acetyl mark</figcaption>
            </figure>` : ""}
          </div>
        </div>
        ${steps}
        <div class="src-link-grid">
          <a href="${q(drug, "molecular docking study")}" target="_blank" rel="noopener"><b>Docking studies</b><span>published docking of ${drug} ↗</span></a>
          <a href="https://www.rcsb.org/search?request=0,1,2,3,4&scorethreshold=0.5&pdbj_or=1&text=${encodeURIComponent(drug)}" target="_blank" rel="noopener"><b>RCSB Search</b><span>more ${drug} complexes ↗</span></a>
          <a href="${q(drug, "binding affinity Ki IC50")}" target="_blank" rel="noopener"><b>Affinity data</b><span>measured Ki / IC50 values ↗</span></a>
        </div>
        <div class="cls-src">Structure & contacts: <a href="https://www.rcsb.org" target="_blank" rel="noopener">RCSB PDB</a>
          (experimental coordinates; contacts computed within 4 Å of ligand ${esc(p.ligand || "")}) ·
          scores shown in docking literature vary by protocol — follow the links for published values.</div>`;
    }
    return `${card && card.pdbNote ? `<div class="pdb-hero"><div class="pdb-hero-main">
        <div class="pdb-label">Binding evidence for ${drug}</div>
        <p class="pdb-note">${esc(card.pdbNote)}</p></div></div>` : ""}
      ${steps}
      <div class="src-link-grid">
        <a href="${q(drug, "molecular docking study")}" target="_blank" rel="noopener"><b>Docking studies</b><span>published docking of ${drug} ↗</span></a>
        <a href="https://www.rcsb.org/search?request=0,1,2,3,4&scorethreshold=0.5&pdbj_or=1&text=${encodeURIComponent(drug)}" target="_blank" rel="noopener"><b>RCSB Search</b><span>${drug} structures ↗</span></a>
        <a href="${q(drug, "target protein structure PDB")}" target="_blank" rel="noopener"><b>Target structures</b><span>protein 3D data ↗</span></a>
      </div>
      <div class="cls-src">No co-crystal of ${drug} with its target is curated here yet — the links open
        <a href="https://www.rcsb.org" target="_blank" rel="noopener">RCSB PDB</a> and the docking literature directly.</div>`;
  }

  function dockStep(n, label, svg) {
    return `<div class="dock-step"><div class="dock-step-ico">${svg}</div>
      <span class="dock-step-n">${n}</span><span class="dock-step-l">${label}</span></div>`;
  }

  /* ---------------------------------------------------------- panel 3 */
  function networkPanel(d) {
    const key = keyFor(d.displayName || d.query || "");
    const card = key ? DATA[key] : null;
    const drug = d.displayName || d.query || "drug";
    const targets = (card && card.genes || []).map(g => g.symbol)
      .concat((card && key === "azithromycin") ? ["23S rRNA"] : []);
    const paths = ((card && card.pathways) || []).slice(0, 6);
    const partners = ((card && card.network) || []).slice(0, 6);
    const liveT = (d.targets || []).slice(0, 6).map(t => t.name);
    const tNodes = targets.length ? targets : liveT;

    const stats = `<div class="net-stats">
        <div class="net-stat"><b>${tNodes.length || "–"}</b><span>targets</span></div>
        <div class="net-stat"><b>${paths.length || "–"}</b><span>pathways</span></div>
        <div class="net-stat"><b>${partners.length || "–"}</b><span>PPI partners</span></div>
        <div class="net-stat"><b>${(card && card.pgx || []).length || "–"}</b><span>gene variants</span></div>
      </div>`;

    /* deterministic radial network — no overlapping edges, every node connected.
       ring1 (targets) sits left/right; ring2 (pathways/partners) is offset by a
       half-step so no two spokes ever share a ray. Outer nodes connect to the
       hub with soft spokes ("reached via the targets" — honest, no invented
       target→pathway mapping). */
    const W = 680, H = 380, cx = W / 2, cy = H / 2;
    const ring1 = tNodes.slice(0, 6), ring2 = paths.map(p => p.name).slice(0, 6)
      .concat(partners.map(p => p.partner).slice(0, 4)).slice(0, 8);
    const start1 = Math.PI, start2 = -Math.PI / 2 + Math.PI / Math.max(ring2.length, 1) / 2;
    const pos = (i, n, r, start) => [cx + r * Math.cos(start + (i / Math.max(n, 1)) * 2 * Math.PI),
      cy + r * Math.sin(start + (i / Math.max(n, 1)) * 2 * Math.PI)];
    const e1 = ring1.map((_, i) => { const [x, y] = pos(i, ring1.length, 100, start1);
      return `<line x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" class="net-edge"/>`; }).join("");
    const e2 = ring2.map((_, i) => { const [x, y] = pos(i, ring2.length, 158, start2);
      return `<line x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" class="net-edge net-edge-soft"/>`; }).join("");
    const n1 = ring1.map((t, i) => { const [x, y] = pos(i, ring1.length, 100, start1);
      return `<g class="net-node"><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="21" class="net-dot net-dot-t"/><text x="${x.toFixed(1)}" y="${(y + 4).toFixed(1)}">${esc(t.length > 10 ? t.slice(0, 9) + "…" : t)}</text>
        <title>${esc(t)}</title></g>`; }).join("");
    const n2 = ring2.map((t, i) => { const [x, y] = pos(i, ring2.length, 158, start2);
      return `<g class="net-node"><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="16" class="net-dot net-dot-p"/><text x="${x.toFixed(1)}" y="${(y + 3.5).toFixed(1)}">${esc(String(t).length > 13 ? String(t).slice(0, 12) + "…" : t)}</text>
        <title>${esc(t)}</title></g>`; }).join("");
    const graph = (ring1.length || ring2.length) ? `<svg class="net-svg" viewBox="0 0 ${W} ${H}" role="img"
        aria-label="Drug–target–pathway network for ${esc(drug)}">
        ${e1}${e2}
        <circle cx="${cx}" cy="${cy}" r="34" class="net-dot net-dot-drug"/>
        <text x="${cx}" y="${cy + 5}" class="net-drug-label">${esc(String(drug).length > 12 ? String(drug).slice(0, 11) + "…" : drug)}</text>
        ${n1}${n2}</svg>
      <div class="net-legend"><span class="lg-drug"></span>drug <span class="lg-t"></span>target (protein/gene)
        <span class="lg-p"></span>pathway / interaction partner · dashed spokes = reached via the targets</div>` : "";

    return `${stats}${graph}
      ${paths.length ? `<div class="net-path-list"><div class="res-chip-h">Reactome pathways containing the targets:</div>
        ${paths.map(p => `<a class="net-path" href="https://reactome.org/content/detail/${esc(p.id)}" target="_blank" rel="noopener">${esc(p.name)} ↗</a>`).join("")}</div>` : ""}
      <div class="src-link-grid">
        <a href="https://string-db.org/network/${encodeURIComponent(tNodes[0] || drug)}" target="_blank" rel="noopener"><b>STRING</b><span>protein interaction network ↗</span></a>
        <a href="https://reactome.org/ContentService/search/query?query=${encodeURIComponent(tNodes[0] || drug)}" target="_blank" rel="noopener"><b>Reactome</b><span>pathway database ↗</span></a>
        <a href="${q(drug, "network pharmacology")}" target="_blank" rel="noopener"><b>Network studies</b><span>published analyses of ${esc(drug)} ↗</span></a>
      </div>
      <div class="cls-src">Network data: <a href="https://string-db.org" target="_blank" rel="noopener">STRING</a> (protein–protein
        interactions) · <a href="https://reactome.org" target="_blank" rel="noopener">Reactome</a> (pathways) ·
        <a href="https://www.ebi.ac.uk/chembl" target="_blank" rel="noopener">ChEMBL</a> (drug–target) · compiled ${esc(GEN_DATE)}</div>`;
  }

  return { targetsPanel, dockingPanel, networkPanel, keyFor };
})();

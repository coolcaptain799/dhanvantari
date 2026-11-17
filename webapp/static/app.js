(() => {
  const form = document.getElementById('search-form');
  const input = document.getElementById('medicine-query');
  const button = document.getElementById('search-button');
  const notice = document.getElementById('notice');
  const results = document.getElementById('results');
  const $ = (id) => document.getElementById(id);

  async function initializeBrowserSession() {
    const loginPanel = $("login-panel");
    const application = $("application-content");
    const loginForm = $("login-form");
    const logoutButton = $("logout-button");
    if (!loginPanel || !application || !loginForm) return;
    try {
      const response = await fetch("/api/auth/session", { headers: { Accept: "application/json" }, cache: "no-store" });
      const session = await response.json();
      const authenticated = response.ok && session.authenticated === true;
      loginPanel.hidden = authenticated;
      application.hidden = !authenticated;
      if (logoutButton) logoutButton.hidden = !session.auth_required;
    } catch (_error) {
      loginPanel.hidden = false;
      application.hidden = true;
      if (logoutButton) logoutButton.hidden = true;
    }
    if (logoutButton) {
      logoutButton.addEventListener("click", async () => {
        logoutButton.disabled = true;
        try {
          const response = await fetch("/api/auth/logout", {
            method: "POST",
            credentials: "same-origin",
            headers: { Accept: "application/json" }
          });
          const payload = await response.json();
          if (!response.ok || payload.authenticated !== false) throw new Error("Sign-out could not be confirmed.");
          application.hidden = true;
          loginPanel.hidden = false;
          $("login-password").value = "";
          $("login-message").textContent = "You have signed out.";
          logoutButton.hidden = true;
        } catch (_error) {
          setNotice("Unable to sign out. Please retry.", true);
        } finally {
          logoutButton.disabled = false;
        }
      });
    }
    loginForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const password = $("login-password").value;
      const button = $("login-button");
      const message = $("login-message");
      button.disabled = true;
      message.textContent = "Signing in…";
      try {
        const response = await fetch("/api/auth/login", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          credentials: "same-origin",
          body: JSON.stringify({ password })
        });
        const payload = await response.json();
        if (!response.ok || payload.authenticated !== true) throw new Error(payload.message || "Sign-in failed.");
        $("login-password").value = "";
        loginPanel.hidden = true;
        application.hidden = false;
        if (logoutButton) logoutButton.hidden = false;
        message.textContent = "";
      } catch (error) {
        message.textContent = error.message || "Unable to sign in.";
      } finally {
        button.disabled = false;
      }
    });
  }

  initializeBrowserSession();

  // A valid browser session can expire while the application remains open.
  // Treat API 401 responses as a session boundary, not as a generic lookup error.
  function showSessionExpired() {
    const loginPanel = $("login-panel");
    const application = $("application-content");
    const logoutButton = $("logout-button");
    if (application) application.hidden = true;
    if (loginPanel) loginPanel.hidden = false;
    if (logoutButton) logoutButton.hidden = true;
    if ($("login-password")) $("login-password").value = "";
    if ($("login-message")) $("login-message").textContent = "Your session has expired. Please sign in again.";
    if (results) {
      results.hidden = true;
      results.replaceChildren();
    }
    if (input) input.value = "";
    for (const id of ["ddi-check-result", "ddi-combination-result"]) {
      const target = $(id);
      if (target) target.replaceChildren();
    }
    setNotice("", false);
  }

  async function readApiJson(response) {
    const payload = await response.json();
    if (response.status === 401) {
      showSessionExpired();
      throw new Error("Your session has expired. Please sign in again.");
    }
    return payload;
  }

  function setNotice(message, isError = true) {
    notice.textContent = message;
    notice.hidden = !message;
    notice.style.background = isError ? '#fff4e5' : '#e8f5ee';
    notice.style.color = isError ? '#744b0c' : '#176b45';
  }

  function addDefinitionRows(target, pairs) {
    target.replaceChildren();
    for (const [label, value] of pairs) {
      const dt = document.createElement('dt');
      const dd = document.createElement('dd');
      dt.textContent = label;
      dd.textContent = value == null || value === '' ? 'Not reported' : String(value);
      target.append(dt, dd);
    }
  }

  function appendTextElement(parent, tagName, text, className) {
    const element = document.createElement(tagName);
    element.textContent = text == null || text === '' ? 'Not reported' : String(text);
    if (className) element.className = className;
    parent.append(element);
    return element;
  }

  function formatNumber(value, digits = 3) {
    if (typeof value !== 'number' || !Number.isFinite(value)) return 'Not reported';
    return String(Number(value.toFixed(digits)));
  }

  // Render structured API values as readable text; never leak JavaScript's
  // default '[object Object]' representation into the scientific profile.
  function formatDisplayValue(value) {
    if (value == null || value === '') return 'Not reported';
    if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') return String(value);
    if (Array.isArray(value)) {
      const parts = value.map(formatDisplayValue).filter((part) => part !== 'Not reported');
      return parts.length ? parts.join('; ') : 'Not reported';
    }
    if (typeof value === 'object') {
      const preferredKeys = ['code', 'atc_code', 'name', 'title', 'description', 'classification', 'ddd', 'value', 'unit', 'route', 'dosage_form'];
      const parts = [];
      for (const key of preferredKeys) {
        if (value[key] != null && value[key] !== '') {
          const label = key.replaceAll('_', ' ');
          const formatted = formatDisplayValue(value[key]);
          if (formatted !== 'Not reported') parts.push(`${label}: ${formatted}`);
        }
      }
      if (!parts.length) {
        for (const [key, item] of Object.entries(value)) {
          if (item == null || item === '' || typeof item === 'object') continue;
          parts.push(`${key.replaceAll('_', ' ')}: ${String(item)}`);
        }
      }
      return parts.join(' · ') || 'Not reported';
    }
    return 'Not reported';
  }

  function formatReference(observation) {
    const parts = [];
    if (observation.reference_raw) parts.push(`Reference: ${observation.reference_raw}`);
    if (observation.source_doi) parts.push(`DOI: ${observation.source_doi}`);
    if (observation.source) parts.push(`Source: ${observation.source}`);
    if (observation.dataset) parts.push(`Dataset: ${observation.dataset}`);
    return parts.join(' · ') || 'Source reference not supplied';
  }

  function renderLogD(record) {
    const properties = record.physicochemical_properties || {};
    const observations = Array.isArray(properties.logd) ? properties.logd : [];
    const interpretation = properties.logd_interpretation || null;

    // Create the panel dynamically so this integration does not require an
    // HTML-template or API-contract change.
    let panel = $('logd-panel');
    if (!panel) {
      panel = document.createElement('section');
      panel.id = 'logd-panel';
      panel.setAttribute('aria-labelledby', 'logd-heading');
      panel.style.cssText = 'margin-top:24px;padding:20px;border:1px solid #d9e2ec;border-radius:14px;background:#fff;';
      const anchor = $('raw-record')?.parentElement || results;
      anchor.append(panel);
    }
    panel.replaceChildren();

    appendTextElement(panel, 'h2', 'Physicochemical intelligence: LogD', '');
    const heading = panel.lastElementChild;
    heading.id = 'logd-heading';
    heading.style.cssText = 'margin:0 0 8px;font-size:1.2rem;';

    appendTextElement(
      panel,
      'p',
      'LogD is a pH-dependent distribution coefficient. Experimental observations are shown separately from calculated descriptors such as XLogP.',
      ''
    ).style.cssText = 'margin:0 0 14px;color:#52606d;line-height:1.5;';

    const xlogp = properties.xlogp;
    const legacyLogp = properties.logp;
    const descriptorRow = document.createElement('div');
    descriptorRow.style.cssText = 'display:flex;flex-wrap:wrap;gap:10px;margin-bottom:16px;';
    const descriptor = document.createElement('div');
    descriptor.style.cssText = 'padding:10px 12px;background:#f1f5f9;border-radius:9px;min-width:150px;';
    appendTextElement(descriptor, 'strong', 'Calculated XLogP', '');
    appendTextElement(descriptor, 'div', xlogp == null ? 'Not reported' : formatNumber(xlogp), '');
    descriptorRow.append(descriptor);

    if (legacyLogp != null && legacyLogp !== xlogp) {
      const legacy = document.createElement('div');
      legacy.style.cssText = 'padding:10px 12px;background:#f8fafc;border-radius:9px;min-width:150px;';
      appendTextElement(legacy, 'strong', 'Legacy LogP field', '');
      appendTextElement(legacy, 'div', formatNumber(legacyLogp), '');
      descriptorRow.append(legacy);
    }
    panel.append(descriptorRow);

    appendTextElement(panel, 'h3', `Experimental LogD observations (${observations.length})`, '');
    panel.lastElementChild.style.cssText = 'margin:12px 0 8px;font-size:1rem;';

    if (!observations.length) {
      appendTextElement(panel, 'p', 'No matching experimental LogD observations were attached to this medicine. This means no observation was available through the current matching pipeline; it does not establish that LogD data do not exist.', '');
    } else {
      const list = document.createElement('div');
      list.style.cssText = 'display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px;';
      observations.forEach((observation, index) => {
        const card = document.createElement('article');
        card.style.cssText = 'padding:12px;border:1px solid #e2e8f0;border-radius:10px;background:#fbfdff;';
        const value = formatNumber(observation.value);
        appendTextElement(card, 'strong', `LogD ${value}`, '');
        appendTextElement(card, 'div', `pH: ${formatNumber(observation.pH, 2)}`, '');
        appendTextElement(card, 'div', `Method: ${observation.method_type || 'Not specified'}`, '');
        appendTextElement(card, 'div', `Chemical-form label: ${observation.source_type || 'Not specified'}`, '');
        appendTextElement(card, 'div', `Evidence: ${observation.evidence_type || 'Not specified'}`, '');
        if (observation.quality_status === 'review_required') {
          const flag = appendTextElement(card, 'div', 'Review required — retain as reported', '');
          flag.style.cssText = 'margin-top:6px;color:#9a5b00;font-weight:600;';
        }
        appendTextElement(card, 'small', formatReference(observation), '');
        card.lastElementChild.style.cssText = 'display:block;margin-top:8px;color:#64748b;overflow-wrap:anywhere;';
        card.setAttribute('aria-label', `LogD observation ${index + 1}`);
        list.append(card);
      });
      panel.append(list);
    }

    appendTextElement(panel, 'h3', 'Interpretation and comparison', '');
    panel.lastElementChild.style.cssText = 'margin:18px 0 8px;font-size:1rem;';

    if (!interpretation || typeof interpretation !== 'object') {
      appendTextElement(panel, 'p', 'No LogD interpretation was returned by the medicine record.', '');
      return;
    }

    const summary = interpretation.summary || {};
    const summaryLine = [
      `Observations: ${summary.observation_count ?? observations.length}`,
      `Comparison groups: ${summary.comparison_group_count ?? 0}`,
      `Conflicting groups: ${summary.conflicting_group_count ?? 0}`,
      `Review-required observations: ${summary.review_required_observation_count ?? 0}`
    ].join(' · ');
    appendTextElement(panel, 'p', summaryLine, '');
    panel.lastElementChild.style.cssText = 'color:#334155;line-height:1.5;';

    if (interpretation.status === 'no_observations' || !Array.isArray(interpretation.groups) || !interpretation.groups.length) {
      appendTextElement(panel, 'p', 'There are currently no observations to compare.', '');
    } else {
      interpretation.groups.forEach((group, index) => {
        const card = document.createElement('article');
        card.style.cssText = 'margin-top:10px;padding:12px;border:1px solid #e2e8f0;border-radius:10px;';
        appendTextElement(card, 'strong', `Comparison group ${index + 1}: ${group.conflict_status === 'conflicting_values' ? 'Conflicting recorded values' : 'No conflict detected'}`, '');
        appendTextElement(card, 'div', `pH ${formatNumber(group.pH, 2)} · Method: ${group.method_type || 'unspecified'} · Form: ${group.source_type || 'unspecified'} · Evidence: ${group.evidence_type || 'unspecified'}`, '');
        appendTextElement(card, 'div', `Recorded distinct LogD values: ${Array.isArray(group.recorded_values) ? group.recorded_values.map((value) => formatNumber(value)).join(', ') : 'Not available'}`, '');
        appendTextElement(card, 'p', group.interpretation_note || '', '');
        card.lastElementChild.style.cssText = 'margin:6px 0 0;color:#52606d;line-height:1.45;';
        panel.append(card);
      });
    }

    if (Array.isArray(interpretation.limitations) && interpretation.limitations.length) {
      appendTextElement(panel, 'h3', 'Interpretation limitations', '');
      panel.lastElementChild.style.cssText = 'margin:16px 0 6px;font-size:1rem;';
      const limitations = document.createElement('ul');
      for (const limitation of interpretation.limitations) {
        appendTextElement(limitations, 'li', limitation, '');
      }
      panel.append(limitations);
    }

    const provenance = document.createElement('p');
    provenance.textContent = `Interpretation schema version: ${interpretation.schema_version || 'Not specified'}. Conflicts are reported, not resolved; no average or preferred value is calculated.`;
    provenance.style.cssText = 'margin:12px 0 0;color:#64748b;font-size:.9rem;line-height:1.45;';
    panel.append(provenance);
  }

  function renderEvidenceRecords(target, intelligence, domainLabels, kind) {
    target.replaceChildren();
    if (!intelligence || typeof intelligence !== 'object') {
      appendTextElement(target, 'p', 'Evidence was not returned by the current profile.', 'muted small');
      return;
    }
    const status = intelligence.status || 'not_assessed';
    const records = Array.isArray(intelligence.records) ? intelligence.records : [];
    appendTextElement(target, 'p', `Retrieval status: ${status} · Records: ${Number(intelligence.record_count || records.length)}`, 'muted small');
    if (!records.length) {
      appendTextElement(target, 'p', kind === 'safety'
        ? 'No safety records were returned from the retrieved labels. This is not a negative safety finding.'
        : 'No matching dosing-label records were returned. This is not a dosing recommendation.', 'muted small');
      return;
    }

    // Normalize equivalent headings (including pregnancy/lactation aliases)
    // and group records under one topic. Exact duplicate text is shown once,
    // while every distinct source/provenance record remains visible.
    const groups = new Map();
    const normalizeTopic = (record) => {
      const raw = String(record.domain || record.section || 'clinical_evidence').toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');
      const aliases = {
        pregnancy_dosing: 'pregnancy', pregnancy_and_lactation: 'pregnancy_lactation',
        lactation_dosing: 'lactation', breast_feeding: 'lactation', breastfeeding: 'lactation',
        dosage: 'dosage_and_administration', dose_and_administration: 'dosage_and_administration',
        warnings: 'warnings_and_precautions', adverse_effects: 'adverse_reactions'
      };
      return aliases[raw] || raw;
    };
    for (const record of records) {
      if (!record || typeof record !== 'object') continue;
      const key = normalizeTopic(record);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(record);
    }

    for (const [topic, topicRecords] of groups) {
      const title = domainLabels[topic] || topic.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
      const section = document.createElement('section');
      section.className = 'evidence-topic';
      appendTextElement(section, 'h4', title, 'evidence-topic-title');
      const seenText = new Map();
      for (const record of topicRecords) {
        const text = String(record.text || 'No source text supplied.').trim();
        const fingerprint = text.toLowerCase().replace(/\s+/g, ' ');
        if (!seenText.has(fingerprint)) seenText.set(fingerprint, { text, records: [] });
        seenText.get(fingerprint).records.push(record);
      }
      for (const item of seenText.values()) {
        const card = document.createElement('article');
        card.className = 'evidence-card';
        appendTextElement(card, 'p', item.text, 'body-copy');
        if (item.records.length > 1) {
          appendTextElement(card, 'small', `Same statement retrieved from ${item.records.length} source records; provenance retained below.`, 'muted small');
        }
        for (const record of item.records) {
          const provenance = record.provenance || {};
          const scope = record.scope || {};
          const provenanceParts = [
            record.source || 'Unknown source',
            record.section ? `Section: ${record.section}` : null,
            provenance.label_set_id ? `Label set: ${provenance.label_set_id}` : null,
            provenance.label_id ? `Label ID: ${provenance.label_id}` : null,
            provenance.label_version ? `Version: ${provenance.label_version}` : null,
            provenance.effective_date ? `Effective: ${provenance.effective_date}` : null,
            scope.route ? `Route: ${Array.isArray(scope.route) ? scope.route.join(', ') : scope.route}` : null,
            scope.product_title ? `Product: ${scope.product_title}` : null
          ].filter(Boolean);
          appendTextElement(card, 'small', provenanceParts.join(' · '), 'muted small evidence-provenance');
          if (kind === 'dosing') {
            const features = record.extracted_features || {};
            const featureParts = [
              Array.isArray(features.dose_quantity_tokens) && features.dose_quantity_tokens.length ? `Dose tokens: ${features.dose_quantity_tokens.join(', ')}` : null,
              Array.isArray(features.routes_mentioned) && features.routes_mentioned.length ? `Routes: ${features.routes_mentioned.join(', ')}` : null,
              features.frequency_language_present ? 'Frequency language present' : null,
              features.duration_language_present ? 'Duration language present' : null,
              features.maximum_dose_language_present ? 'Maximum-dose language present' : null
            ].filter(Boolean);
            if (featureParts.length) appendTextElement(card, 'small', featureParts.join(' · '), 'muted small evidence-provenance');
          }
        }
        section.append(card);
      }
      target.append(section);
    }
  }

  function renderClinicalSafetyAndDosing(record) {
    const safety = record.safety || {};
    const safetyLabels = {
      boxed_warning: 'Boxed warning', contraindications: 'Contraindications', do_not_use: 'Do not use',
      warnings_and_precautions: 'Warnings and precautions', adverse_reactions: 'Adverse reactions',
      pregnancy: 'Pregnancy', pregnancy_lactation: 'Pregnancy and lactation', lactation: 'Lactation', pediatric: 'Pediatric use',
      geriatric: 'Geriatric use', renal: 'Renal impairment', hepatic: 'Hepatic impairment', overdose: 'Overdose'
    };
    const dosingLabels = {
      dosage_and_administration: 'Dosage and administration', dosage_forms_and_strengths: 'Dosage forms and strengths',
      renal_dosing: 'Renal dosing', hepatic_dosing: 'Hepatic dosing', pediatric_dosing: 'Pediatric dosing',
      geriatric_dosing: 'Geriatric dosing', pregnancy_dosing: 'Pregnancy', lactation_dosing: 'Lactation'
    };
    renderEvidenceRecords($('clinical-safety-content'), safety.clinical_safety_intelligence, safetyLabels, 'safety');
    renderEvidenceRecords($('clinical-dosing-content'), safety.clinical_dosing_intelligence, dosingLabels, 'dosing');
  }

  function renderDdiResult(payload) {
    const target = $('ddi-check-result');
    target.replaceChildren();
    if (!payload || typeof payload !== 'object') return;
    const summary = payload.clinical_evidence_reconciliation || {};
    const conclusion = summary.pairwise_conclusion || summary.status || payload.identity_status || payload.status || 'not_assessed';
    appendTextElement(target, 'strong', `Assessment: ${conclusion}`, '');
    appendTextElement(target, 'p', `Identity status: ${payload.identity_status || 'not assessed'} · Structural identity verified: ${payload.structural_identity_verified === true ? 'Yes' : 'No / inconclusive'}`, 'muted small');
    const note = document.createElement('p');
    note.className = 'muted small';
    note.textContent = 'Interpretation is limited to retrieved, identity-attributed evidence. No severity score or patient-specific risk prediction is implied.';
    target.append(note);
    const details = document.createElement('details');
    const summaryNode = document.createElement('summary');
    summaryNode.textContent = 'View complete pairwise evidence and source provenance';
    const pre = document.createElement('pre');
    pre.textContent = JSON.stringify(payload, null, 2);
    details.append(summaryNode, pre);
    target.append(details);
  }

  function installDdiChecker() {
    const form = $('ddi-check-form');
    if (!form) return;

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const perpetrator = $('ddi-perpetrator').value.trim();
      const affected = $('ddi-affected').value.trim();
      if (!perpetrator || !affected) return;
      const button = $('ddi-check-button');
      button.disabled = true;
      button.textContent = 'Checking…';
      $('ddi-check-result').replaceChildren();
      try {
        const response = await fetch('/api/ddi/identity-check', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
          body: JSON.stringify({ perpetrator_drug: perpetrator, affected_drug: affected })
        });
        const payload = await readApiJson(response);
        if (!response.ok || payload.status !== 'success') throw new Error(payload.message || 'Pairwise interaction assessment failed.');
        renderDdiResult(payload);
      } catch (error) {
        appendTextElement($('ddi-check-result'), 'p', error.message || 'Unable to assess this medicine pair.', '');
      } finally {
        button.disabled = false;
        button.textContent = 'Check pair';
      }
    });

    const combinationForm = $("ddi-combination-form");
    if (combinationForm) {
      combinationForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const perpetrator = $("ddi-perpetrator-product").value.trim();
        const affected = $("ddi-affected-product").value.trim();
        if (!perpetrator || !affected) return;
        const button = $("ddi-combination-button");
        const target = $("ddi-combination-result");
        button.disabled = true;
        button.textContent = "Analyzing...";
        target.replaceChildren();
        try {
          const response = await fetch("/api/ddi/combination-check", {
            method: "POST",
            headers: { "Content-Type": "application/json", Accept: "application/json" },
            body: JSON.stringify({ perpetrator_product: perpetrator, affected_product: affected })
          });
          const payload = await readApiJson(response);
          if (!response.ok && response.status !== 422) throw new Error(payload.message || "Combination assessment failed.");
          appendTextElement(target, "strong", "Assessment: " + (payload.status || "unknown"), "");
          appendTextElement(target, "p", "Ingredient pairs: " + Number(payload.pair_count || 0) + " · Evaluated: " + Number(payload.evaluated_pair_count || 0) + " · Complete: " + (payload.analysis_complete === true ? "Yes" : "No"), "muted small");
          if (Array.isArray(payload.unresolved_components) && payload.unresolved_components.length) {
            appendTextElement(target, "p", "Unresolved ingredients: " + payload.unresolved_components.map((item) => item.name || "Unknown").join(", "), "muted small");
          }
          if (Array.isArray(payload.pairs)) {
            for (const pair of payload.pairs) {
              const item = document.createElement("section");
              item.className = "panel";
              appendTextElement(item, "strong", (pair.perpetrator_ingredient || "Unknown") + " × " + (pair.affected_ingredient || "Unknown"), "");
              appendTextElement(item, "p", "Result: " + (pair.status || "not assessed") + " · Evidence records: " + Number(pair.evidence_count || 0), "muted small");
              target.append(item);
            }
          }
          appendTextElement(target, "p", payload.interpretation_limit || "No safety conclusion can be inferred from missing evidence.", "muted small");
          const details = document.createElement("details");
          const summaryNode = document.createElement("summary");
          summaryNode.textContent = "View complete ingredient-pair evidence and provenance";
          const pre = document.createElement("pre");
          pre.textContent = JSON.stringify(payload, null, 2);
          details.append(summaryNode, pre);
          target.append(details);
        } catch (error) {
          appendTextElement(target, "p", error.message || "Unable to analyze this combination.", "");
        } finally {
          button.disabled = false;
          button.textContent = "Analyze ingredients";
        }
      });
    }
  }

  function renderUnifiedProfileSummary(summary) {    const target = $('unified-profile-summary');
    if (!target) return;
    target.replaceChildren();
    const domains = summary && summary.domains && typeof summary.domains === 'object'
      ? summary.domains : {};
    const labels = {
      identity: 'Identity', molecular_chemistry: 'Molecular chemistry',
      physicochemical: 'Physicochemical', physical_properties: 'Physical properties',
      admet: 'ADMET', pharmacokinetics: 'Pharmacokinetics',
      pharmacodynamics: 'Pharmacodynamics', clinical_safety: 'Clinical safety',
      clinical_dosing: 'Clinical dosing', interactions: 'Interactions',
      special_populations: 'Special populations', evidence_provenance: 'Evidence provenance'
    };
    for (const [key, label] of Object.entries(labels)) {
      const domain = domains[key] || {};
      const item = document.createElement('div');
      item.className = 'coverage-item';
      const name = document.createElement('strong');
      name.textContent = label;
      const status = document.createElement('span');
      status.textContent = domain.status === 'available' ? 'Data available' : 'Not reported';
      status.className = domain.status === 'available' ? 'success' : 'muted';
      item.append(name, status);
      target.append(item);
    }
    const note = document.createElement('p');
    note.className = 'muted small coverage-note';
    note.textContent = `Sources returned: ${Number(summary?.source_count || 0)} · Domains with data: ${Number(summary?.available_domain_count || 0)} of ${Number(summary?.domain_count || 0)}. Missing data is not a negative finding.`;
    target.append(note);
  }

  function renderMolecularStructure(record) {
    const host = $('molecule-viewer');
    const status = $('molecule-viewer-status');
    const smiles = $('molecule-smiles');
    if (!host || !status || !smiles) return;
    host.replaceChildren();
    smiles.textContent = '';
    const chemistry = record?.chemistry || {};
    const structure = chemistry.chemical_structure || {};
    const sdf = typeof structure.record === 'string' ? structure.record : '';
    const validSdf = sdf.trim().endsWith('$$$$');
    const dimensionality = structure.dimensionality || chemistry.structure_dimensionality || 'unknown';
    if (!validSdf) {
      status.textContent = 'No verified 3D coordinate record was returned. The molecular descriptor panel below may still contain a verified SMILES identifier.';
      const fallback = document.createElement('div');
      fallback.className = 'empty-state molecule-fallback';
      fallback.textContent = '3D molecular coordinates are not available in this response. Dhanvantari will not invent a molecular shape.';
      host.append(fallback);
      smiles.textContent = chemistry.isomeric_smiles || chemistry.smiles || '';
      return;
    }
    if (!window.$3Dmol || typeof window.$3Dmol.createViewer !== 'function') {
      status.textContent = `Structure data available (${dimensionality.toUpperCase()}), but the interactive viewer library could not be loaded.`;
      const fallback = document.createElement('div');
      fallback.className = 'empty-state molecule-fallback';
      fallback.textContent = 'The structure viewer library did not load. The source structure is retained in the evidence record.';
      host.append(fallback);
      smiles.textContent = chemistry.isomeric_smiles || chemistry.smiles || '';
      return;
    }
    try {
      const viewer = window.$3Dmol.createViewer(host, { backgroundColor: 'white' });
      viewer.addModel(sdf, 'sdf');
      viewer.setStyle({}, { stick: { radius: 0.18 }, sphere: { scale: 0.24 } });
      viewer.zoomTo();
      viewer.render();
      if (typeof viewer.resize === 'function') {
        // Re-measure after layout so the now-visible panel receives a real viewport.
        window.requestAnimationFrame(() => {
          viewer.resize();
          viewer.render();
        });
        window.addEventListener('resize', () => {
          viewer.resize();
          viewer.render();
        }, { passive: true });
      }
      status.textContent = `PubChem structure · ${dimensionality.toUpperCase()} coordinates · ${structure.source || chemistry.structure_source || 'source not stated'}${structure.fallback_used ? ' · 2D fallback' : ''}`;
      smiles.textContent = chemistry.isomeric_smiles || chemistry.smiles || '';
    } catch (_error) {
      status.textContent = 'The structure was retrieved, but the viewer could not render it.';
      smiles.textContent = chemistry.isomeric_smiles || chemistry.smiles || '';
    }
  }


  function findFirstValue(objects, keys) {
    const wanted = new Set(keys);
    const visit = (value, depth = 0) => {
      if (!value || typeof value !== 'object' || depth > 4) return null;
      for (const [key, item] of Object.entries(value)) {
        if (wanted.has(key) && item != null && item !== '' && !(Array.isArray(item) && !item.length)) return item;
      }
      for (const item of Object.values(value)) {
        const found = visit(item, depth + 1);
        if (found != null) return found;
      }
      return null;
    };
    for (const object of objects) {
      const found = visit(object);
      if (found != null) return found;
    }
    return null;
  }

  function addFactTile(target, label, value, context = '') {
    const tile = document.createElement('div');
    tile.className = 'fact-tile';
    appendTextElement(tile, 'span', label, '');
    appendTextElement(tile, 'strong', formatDisplayValue(value), '');
    if (context) appendTextElement(tile, 'small', context, '');
    target.append(tile);
  }

  function renderMolecularFacts(record) {
    const target = $('molecular-facts');
    if (!target) return;
    target.replaceChildren();
    const chemistry = record.chemistry || {};
    const physical = record.physical_properties || {};
    const physchem = record.physicochemical_properties || {};
    const identifiers = chemistry.other_identifiers || {};
    const items = [
      ['IUPAC chemical name', findFirstValue([chemistry, record], ['iupac_name', 'chemical_name', 'IUPACName'])],
      ['Molecular formula', findFirstValue([chemistry, record], ['molecular_formula', 'formula'])],
      ['Molecular weight (g/mol)', findFirstValue([chemistry, record], ['molecular_weight', 'molecular_weight_g_mol', 'molecular_mass'])],
      ['Exact mass (Da)', findFirstValue([chemistry, record], ['exact_mass', 'monoisotopic_mass'])],
      ['PubChem compound ID', findFirstValue([identifiers, chemistry], ['pubchem_cid', 'cid'])],
      ['Canonical SMILES', findFirstValue([chemistry], ['canonical_smiles', 'smiles'])],
      ['Isomeric SMILES', findFirstValue([chemistry], ['isomeric_smiles'])],
      ['InChI', findFirstValue([chemistry], ['inchi'])],
      ['InChI Key', findFirstValue([chemistry], ['inchikey', 'inchi_key'])],
      ['XLogP / LogP', findFirstValue([physchem, chemistry], ['xlogp', 'logp'])],
      ['pKa', findFirstValue([physchem], ['pka', 'pka_values', 'acidic_pka'])],
      ['H-bond donors / acceptors', (() => { const donors = findFirstValue([physchem], ['hydrogen_bond_donors', 'hydrogen_bond_donor_count', 'h_bond_donors']); const acceptors = findFirstValue([physchem], ['hydrogen_bond_acceptors', 'hydrogen_bond_acceptor_count', 'h_bond_acceptors']); return donors == null && acceptors == null ? null : 'Donors: ' + formatDisplayValue(donors) + ' · Acceptors: ' + formatDisplayValue(acceptors); })()],
      ['Rotatable bonds', findFirstValue([physchem], ['rotatable_bond_count', 'rotatable_bonds'])],
      ['Topological polar surface area (Å²)', findFirstValue([physchem], ['tpsa', 'topological_polar_surface_area'])],
      ['Solubility', findFirstValue([physical, physchem], ['solubility', 'water_solubility'])],
      ['Melting point', findFirstValue([physical], ['melting_point', 'melting_point_c'])],
      ['Density', findFirstValue([physical], ['density'])]
    ];
    for (const [label, value] of items) addFactTile(target, label, value);
    if (!target.children.length) target.innerHTML = '<div class="empty-state">No molecular descriptors were returned for this record.</div>';
    $('molecular-facts-note').textContent = 'IUPAC name and chemical identifiers are retrieved from the identity-validated PubChem record when available. Computed descriptors are not experimental measurements. Missing values remain explicitly unreported.';
  }

  function renderPharmacodynamics(record) {
    const target = $('pharmacodynamics-content');
    if (!target) return;
    target.replaceChildren();
    const pharmacology = record.pharmacology || {};
    const pd = pharmacology.pharmacodynamics || {};
    const moa = pharmacology.mechanism_of_action || {};
    const pathways = record.mechanism_pathway || {};
    const summary = findFirstValue([moa, pd], ['mechanism_summary', 'summary', 'therapeutic_effect', 'physiological_effect', 'cellular_effect', 'molecular_process']);
    if (summary) appendTextElement(target, 'p', formatDisplayValue(summary), 'body-copy');

    const mechanismRecords = [];
    for (const source of [pd.chembl, pd.dailymed, pd.moa_source_results, moa.source_results]) {
      if (!source || typeof source !== 'object') continue;
      const list = Array.isArray(source.mechanisms) ? source.mechanisms : [];
      for (const item of list) if (item && !mechanismRecords.some(existing => JSON.stringify(existing) === JSON.stringify(item))) mechanismRecords.push(item);
    }
    for (const mechanism of mechanismRecords.slice(0, 8)) {
      const card = document.createElement('div');
      card.className = 'evidence-card';
      appendTextElement(card, 'strong', formatDisplayValue(mechanism.mechanism_of_action || mechanism.name || mechanism), '');
      if (mechanism.target) appendTextElement(card, 'p', 'Target: ' + formatDisplayValue(mechanism.target.preferred_name || mechanism.target.name || mechanism.target), 'muted small');
      if (mechanism.source || mechanism.evidence_type) appendTextElement(card, 'small', [mechanism.source, mechanism.evidence_type].filter(Boolean).join(' · '), 'muted small');
      target.append(card);
    }

    const targets = [];
    for (const item of [...(Array.isArray(pharmacology.targets) ? pharmacology.targets : []), ...(Array.isArray(pd.targets) ? pd.targets : []), ...(Array.isArray(moa.targets) ? moa.targets : [])]) {
      if (item && !targets.some(existing => JSON.stringify(existing) === JSON.stringify(item))) targets.push(item);
    }
    for (const item of targets.slice(0, 8)) {
      const line = document.createElement('div');
      line.className = 'fact-tile';
      appendTextElement(line, 'span', 'Molecular target', '');
      appendTextElement(line, 'strong', formatDisplayValue(item.preferred_name || item.name || item.target_chembl_id || item), '');
      const context = [item.target_type, item.organism, item.source].filter(Boolean).join(' · ');
      if (context) appendTextElement(line, 'small', context, '');
      target.append(line);
    }

    const nodes = Array.isArray(pathways.nodes) ? pathways.nodes : [];
    const edges = Array.isArray(pathways.edges) ? pathways.edges : [];
    if (nodes.length) {
      appendTextElement(target, 'h4', 'Evidence-linked biological pathway', '');
      const pathway = document.createElement('div');
      pathway.className = 'pathway-evidence-list';
      for (const node of nodes.slice(0, 12)) {
        const label = node.label || node.name || node.id || 'Unlabelled pathway node';
        appendTextElement(pathway, 'div', formatDisplayValue(label) + (node.biological_scale ? ' · ' + node.biological_scale : ''), 'pathway-node');
      }
      for (const edge of edges.slice(0, 12)) {
        const relation = edge.relationship || edge.type || 'linked to';
        appendTextElement(pathway, 'div', formatDisplayValue(edge.source_node || edge.from || '?') + ' → ' + relation + ' → ' + formatDisplayValue(edge.target_node || edge.to || '?'), 'muted small');
      }
      target.append(pathway);
    }
    if (!target.children.length) target.innerHTML = '<div class="empty-state">No explicit pharmacodynamic mechanism, target or evidence-linked pathway was returned. The mechanism is unknown in this profile; it is not inferred from the therapeutic class.</div>';
  }

  const journeySteps = [
    { label:'01 · ADMINISTRATION', title:'A dose is swallowed', copy:'An oral dosage form enters the gastrointestinal tract. The actual route and formulation must be confirmed for this medicine.', domain:'route' },
    { label:'02 · DISINTEGRATION & DISSOLUTION', title:'The dosage form releases drug', copy:'A tablet or capsule may disintegrate and the active ingredient may dissolve in gastrointestinal fluid. This step depends on the formulation.', domain:'dissolution' },
    { label:'03 · ABSORPTION', title:'Drug crosses into the body', copy:'Absorption describes movement from the administration site into systemic circulation. Extent and rate are medicine- and formulation-dependent.', domain:'absorption' },
    { label:'04 · DISTRIBUTION', title:'Drug travels through circulation', copy:'After reaching blood, drug may distribute into tissues. Protein binding and volume of distribution help describe this process.', domain:'distribution' },
    { label:'05 · METABOLISM', title:'The body transforms the drug', copy:'Metabolism can produce active, inactive or toxic metabolites. Enzymes and pathways are displayed only when source evidence identifies them.', domain:'metabolism' },
    { label:'06 · EXCRETION', title:'Drug-related material leaves the body', copy:'Parent drug and/or metabolites may be eliminated through renal, biliary or other routes. The route must be supported by evidence.', domain:'excretion' }
  ];
  let activeJourneyStep = 0;
  let journeyTimer = null;

  function journeyEvidenceFor(record, domain) {
    const pk = record?.pharmacology?.pharmacokinetics || {};
    const identity = record?.identity || {};
    if (domain === 'route') return identity.route || identity.dosage_form || 'Route or dosage form not reported in the resolved identity.';
    if (domain === 'dissolution') return 'No formulation-specific disintegration or dissolution evidence is linked to this profile.';
    const section = pk[domain];
    return section && typeof section === 'object' ? summarizeSection(section) : 'No structured medicine-specific evidence returned for this step.';
  }

  function renderJourneyStep(record, index) {
    activeJourneyStep = Math.max(0, Math.min(journeySteps.length - 1, index));
    const step = journeySteps[activeJourneyStep];
    $('journey-stage').dataset.stage = String(activeJourneyStep);
    $('journey-step-label').textContent = step.label;
    $('journey-step-title').textContent = step.title;
    $('journey-step-copy').textContent = step.copy;
    $('journey-evidence').textContent = journeyEvidenceFor(record, step.domain);
    $('journey-step-count').textContent = 'Step ' + (activeJourneyStep + 1) + ' of ' + journeySteps.length;
    $('journey-progress-fill').style.width = ((activeJourneyStep + 1) / journeySteps.length * 100) + '%';
    const particle = $('journey-particle');
    const journeyCoordinates = [[450,77],[450,132],[438,190],[478,204],[488,151],[420,225]];
    if (particle) {
      particle.setAttribute('cx', String(journeyCoordinates[activeJourneyStep][0]));
      particle.setAttribute('cy', String(journeyCoordinates[activeJourneyStep][1]));
    }
    $('journey-prev').disabled = activeJourneyStep === 0;
    $('journey-next').disabled = activeJourneyStep === journeySteps.length - 1;
  }

  function installJourneyControls(record) {
    const route = String(record?.identity?.route || '').toLowerCase();
    const oral = /oral|mouth|by mouth|po\b/.test(route) || /tablet|capsule|oral solution|suspension/.test(String(record?.identity?.dosage_form || '').toLowerCase());
    $('journey-route-status').textContent = oral ? 'Oral route reported' : 'Illustrative oral route';
    $('journey-route-status').className = 'status-pill' + (oral ? ' success' : '');
    const stop = () => {
      if (journeyTimer) window.clearInterval(journeyTimer);
      journeyTimer = null;
      $('journey-play').textContent = 'Play journey';
    };
    $('journey-prev').onclick = () => { stop(); renderJourneyStep(record, activeJourneyStep - 1); };
    $('journey-next').onclick = () => { stop(); renderJourneyStep(record, activeJourneyStep + 1); };
    $('journey-play').onclick = () => {
      if (journeyTimer) { stop(); return; }
      if (activeJourneyStep === journeySteps.length - 1) renderJourneyStep(record, 0);
      $('journey-play').textContent = 'Pause journey';
      journeyTimer = window.setInterval(() => {
        if (activeJourneyStep >= journeySteps.length - 1) { stop(); return; }
        renderJourneyStep(record, activeJourneyStep + 1);
      }, 2200);
    };
    renderJourneyStep(record, 0);
  }

  function renderPkDashboard(record) {
    const target = $('pk-parameter-grid');
    const timeline = $('pk-timeline');
    const observationsTarget = $('pk-observation-list');
    if (!target || !timeline || !observationsTarget) return;
    target.replaceChildren();
    timeline.replaceChildren();
    observationsTarget.replaceChildren();
    const pk = record?.pharmacology?.pharmacokinetics || {};
    const absorption = pk.absorption || {};
    const distribution = pk.distribution || {};
    const metabolism = pk.metabolism || {};
    const excretion = pk.excretion || {};
    const values = [
      ['Bioavailability', findFirstValue([absorption], ['bioavailability'])],
      ['Time to peak (Tmax)', findFirstValue([absorption], ['time_to_peak_concentration', 'tmax'])],
      ['Protein binding', findFirstValue([distribution], ['plasma_protein_binding', 'protein_binding'])],
      ['Volume of distribution', findFirstValue([distribution], ['volume_of_distribution', 'vd'])],
      ['Metabolizing enzymes', findFirstValue([metabolism], ['metabolizing_enzymes', 'enzymes'])],
      ['Elimination half-life', findFirstValue([excretion, pk], ['elimination_half_life', 'half_life'])]
    ];
    for (const [label, value] of values) addFactTile(target, label, value);
    const markers = values.filter(([, value]) => value != null);
    if (markers.length) {
      markers.slice(0, 3).forEach(([label, value]) => {
        const marker = document.createElement('div');
        marker.className = 'pk-marker';
        appendTextElement(marker, 'strong', label, '');
        appendTextElement(marker, 'span', formatDisplayValue(value), '');
        timeline.append(marker);
      });
    } else {
      timeline.innerHTML = '<div class="empty-state">No quantitative PK time markers were returned.</div>';
    }

    const quantitative = Array.isArray(pk.quantitative_parameters) ? pk.quantitative_parameters : [];
    appendTextElement(observationsTarget, 'h4', 'Source-linked quantitative PK observations', '');
    if (!quantitative.length) {
      appendTextElement(observationsTarget, 'p', 'No structured quantitative PK observations were returned for this medicine. Narrative PK evidence may still be available in the ADME sections.', 'empty-state');
    } else {
      for (const observation of quantitative.slice(0, 30)) {
        const card = document.createElement('article');
        card.className = 'pk-observation-card';
        appendTextElement(card, 'strong', formatDisplayValue(observation.parameter || observation.label || 'PK parameter'), '');
        appendTextElement(card, 'div', formatDisplayValue(observation.value) + (observation.unit ? ' ' + observation.unit : ''), 'pk-observation-value');
        const context = [
          observation.source || 'Source not supplied',
          observation.evidence_type,
          observation.route ? 'Route: ' + observation.route : null,
          observation.formulation ? 'Formulation: ' + observation.formulation : null,
          observation.population ? 'Population: ' + observation.population : null,
          observation.dose ? 'Dose: ' + observation.dose : null
        ].filter(Boolean);
        appendTextElement(card, 'small', context.join(' · '), 'muted small');
        if (observation.source_text || observation.reference_raw || observation.source_doi) {
          const details = document.createElement('details');
          appendTextElement(details, 'summary', 'View source wording and reference', '');
          if (observation.source_text) appendTextElement(details, 'p', observation.source_text, 'body-copy');
          if (observation.reference_raw || observation.source_doi) appendTextElement(details, 'small', [observation.reference_raw, observation.source_doi].filter(Boolean).join(' · '), 'muted small');
          card.append(details);
        }
        observationsTarget.append(card);
      }
    }

    const evidenceByField = pk.evidence && typeof pk.evidence === 'object' ? pk.evidence : {};
    const evidenceRows = [];
    for (const [field, items] of Object.entries(evidenceByField)) {
      const list = Array.isArray(items) ? items : [items];
      for (const item of list) {
        if (item && typeof item === 'object' && (item.value != null || item.text)) {
          evidenceRows.push({ field, ...item });
        }
      }
    }
    appendTextElement(observationsTarget, 'h4', 'Field-level ADME evidence and provenance', '');
    if (!evidenceRows.length) {
      appendTextElement(observationsTarget, 'p', 'No separate field-level ADME evidence records were attached to this profile.', 'empty-state');
    } else {
      for (const evidence of evidenceRows.slice(0, 36)) {
        const card = document.createElement('article');
        card.className = 'pk-evidence-row';
        appendTextElement(card, 'strong', evidence.field.replaceAll('_', ' '), '');
        appendTextElement(card, 'p', formatDisplayValue(evidence.value != null ? evidence.value : evidence.text) + (evidence.unit ? ' ' + evidence.unit : ''), 'body-copy');
        appendTextElement(card, 'small', [evidence.source || 'Source not supplied', evidence.evidence_type, evidence.route ? 'Route: ' + evidence.route : null, evidence.formulation ? 'Formulation: ' + evidence.formulation : null, evidence.population ? 'Population: ' + evidence.population : null].filter(Boolean).join(' · '), 'muted small');
        if (evidence.reference_raw || evidence.source_doi || evidence.source_text) {
          const details = document.createElement('details');
          appendTextElement(details, 'summary', 'Evidence context', '');
          if (evidence.source_text) appendTextElement(details, 'p', evidence.source_text, 'body-copy');
          appendTextElement(details, 'small', [evidence.reference_raw, evidence.source_doi].filter(Boolean).join(' · '), 'muted small');
          card.append(details);
        }
        observationsTarget.append(card);
      }
    }
    $('pk-visual-note').textContent = 'A concentration-time curve is not fabricated; it requires source-linked numeric concentration/time observations. The values above retain their source and context.';
  }

  function collectAdmetFacts(value, prefix = '', depth = 0, output = []) {
    if (value == null || depth > 3 || output.length >= 8) return output;
    if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') {
      const text = String(value).trim();
      if (text && !['not_assessed', 'not_reported', 'not_available', 'unknown', 'no_evidence'].includes(text.toLowerCase())) {
        output.push((prefix ? prefix + ': ' : '') + text);
      }
      return output;
    }
    if (Array.isArray(value)) {
      for (const item of value) {
        if (output.length >= 8) break;
        collectAdmetFacts(item, prefix, depth + 1, output);
      }
      return output;
    }
    if (typeof value === 'object') {
      const ignored = new Set(['status', 'data_status', 'source_priority', 'schema_version', 'interpretation_policy', 'prediction_status', 'retrieval_status']);
      for (const [key, item] of Object.entries(value)) {
        if (ignored.has(key) || item == null || output.length >= 8) continue;
        const label = key.replaceAll('_', ' ');
        collectAdmetFacts(item, prefix ? prefix + ' · ' + label : label, depth + 1, output);
      }
    }
    return output;
  }

  function renderAdmetDetails(record) {
    const target = $('admet-detail-content');
    if (!target) return;
    target.replaceChildren();
    const admet = record.admet || {};
    const labels = [
      ['absorption', 'Absorption'],
      ['distribution', 'Distribution'],
      ['metabolism', 'Metabolism'],
      ['excretion', 'Excretion'],
      ['toxicity', 'Toxicity']
    ];
    const predictionStatus = admet.prediction_status || 'not_assessed';
    for (const [key, label] of labels) {
      const value = admet[key];
      const item = document.createElement('div');
      item.className = 'adme-item';
      const title = document.createElement('strong');
      title.textContent = label;
      const text = document.createElement('span');
      const facts = collectAdmetFacts(value);
      text.textContent = facts.length ? facts.join(' · ') : 'Not assessed / no substantive evidence returned for this domain.';
      item.append(title, text);
      target.append(item);
    }
    appendTextElement(target, 'p', 'Overall ADMET prediction status: ' + formatDisplayValue(predictionStatus), 'muted small');
  }

  function renderScientificExperience(record) {
    renderMolecularFacts(record);
    renderPharmacodynamics(record);
    installJourneyControls(record);
    renderPkDashboard(record);
    renderAdmetDetails(record);
  }

  function showRecord(record, query) {
    const identity = record.identity || {};
    const classification = record.classification || {};
    const pharmacology = record.pharmacology || {};
    const pk = pharmacology.pharmacokinetics || {};
    const evidence = record.evidence || {};

    $('medicine-title').textContent = identity.preferred_name || identity.generic_name || query;
    $('medicine-subtitle').textContent = identity.product_name || `Search: ${query}`;
    $('identity-status').textContent = identity.rxnorm_id ? `RxCUI ${identity.rxnorm_id}` : 'Identity not confirmed';
    addDefinitionRows($('identity-list'), [
      ['Generic name', identity.generic_name], ['Preferred name', identity.preferred_name],
      ['Strength', identity.strength], ['Dosage form', identity.dosage_form], ['Route', identity.route]
    ]);
    addDefinitionRows($('classification-list'), [
      ['Therapeutic class', formatDisplayValue(classification.therapeutic_class)],
      ['ATC code', formatDisplayValue(classification.atc_code)], ['ATC classification', formatDisplayValue(classification.atc_classification)], ['WHO DDD', formatDisplayValue(classification.who_ddd)]
    ]);

    const adme = [
      ['Absorption', pk.absorption], ['Distribution', pk.distribution],
      ['Metabolism', pk.metabolism], ['Excretion', pk.excretion]
    ];
    const admeTarget = $('adme-content');
    admeTarget.replaceChildren();
    for (const [name, section] of adme) {
      const item = document.createElement('div');
      item.className = 'adme-item';
      const title = document.createElement('strong');
      const value = document.createElement('span');
      title.textContent = name;
      value.textContent = summarizeSection(section);
      item.append(title, value);
      admeTarget.append(item);
    }

    const moa = pharmacology.mechanism_of_action || {};
    $('moa-content').textContent = moa.mechanism_summary || moa.therapeutic_effect || 'No mechanism information available.';

    const sourceTarget = $('source-list');
    sourceTarget.replaceChildren();
    const sources = Array.isArray(evidence.sources) ? evidence.sources : [];
    for (const source of sources) {
      const row = document.createElement('div');
      row.className = 'source';
      const name = document.createElement('span');
      const status = document.createElement('b');
      name.textContent = source.source || 'Unknown source';
      status.textContent = source.status || 'unknown';
      status.className = source.status || '';
      row.append(name, status);
      sourceTarget.append(row);
    }
    if (!sources.length) sourceTarget.textContent = 'No source status was returned.';

    renderUnifiedProfileSummary(record.unified_profile_summary);
    // Reveal the result panel before measuring/creating the WebGL viewer.
    // 3Dmol can initialize at zero width/height when its parent is hidden.
    results.hidden = false;
    renderScientificExperience(record);
    renderMolecularStructure(record);
    renderLogD(record);
    renderClinicalSafetyAndDosing(record);

    $('raw-record').textContent = JSON.stringify(record, null, 2);
    setNotice('Lookup completed. Review source status and evidence provenance before interpreting individual findings.', false);
  }

  function summarizeSection(section) {
    if (!section || typeof section !== 'object') return 'Not reported';
    const preferred = ['bioavailability', 'time_to_peak_concentration', 'plasma_protein_binding', 'volume_of_distribution', 'metabolizing_enzymes', 'metabolic_pathways', 'route_of_elimination', 'renal_excretion', 'fecal_excretion', 'other_information'];
    const values = [];
    for (const key of preferred) {
      const value = section[key];
      if (value == null || value === '' || (Array.isArray(value) && value.length === 0)) continue;
      values.push(`${key.replaceAll('_', ' ')}: ${Array.isArray(value) ? value.join('; ') : value}`);
    }
    return values.slice(0, 3).join(' · ') || 'No structured findings reported';
  }

  installDdiChecker();

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const query = input.value.trim();
    if (!query) return;
    button.disabled = true;
    button.textContent = 'Searching…';
    results.hidden = true;
    setNotice('Searching scientific sources and assembling the medicine profile. This may take a little longer when providers respond slowly.', false);
    const controller = new AbortController();
    const searchTimeoutMs = 120000;
    const timeoutId = window.setTimeout(() => controller.abort(), searchTimeoutMs);
    const progressMessages = [
      'Resolving medicine identity and checking scientific sources…',
      'Some providers are responding slowly. Dhanvantari is still waiting for the bounded lookup to finish…',
      'The lookup is taking longer than usual. You can retry shortly if a source is temporarily unavailable.'
    ];
    let progressIndex = 0;
    const progressId = window.setInterval(() => {
      progressIndex = Math.min(progressIndex + 1, progressMessages.length - 1);
      setNotice(progressMessages[progressIndex], false);
    }, 15000);
    try {
      const response = await fetch(`/api/medicine?q=${encodeURIComponent(query)}`, {
        headers: { Accept: 'application/json' },
        signal: controller.signal
      });
      const payload = await readApiJson(response);
      if (!response.ok || payload.status !== 'success') throw new Error(payload.message || 'Medicine lookup failed.');
      showRecord(payload.record, query);
    } catch (error) {
      if (error && error.name === 'AbortError') {
        setNotice('This medicine lookup exceeded 2 minutes. No clinical conclusion was generated. Please retry; if the problem repeats, check provider status and server logs.');
      } else {
        setNotice(error.message || 'Unable to complete the medicine lookup.');
      }
    } finally {
      window.clearTimeout(timeoutId);
      window.clearInterval(progressId);
      button.disabled = false;
      button.innerHTML = 'Explore medicine <span aria-hidden="true">→</span>';
    }
  });
})();
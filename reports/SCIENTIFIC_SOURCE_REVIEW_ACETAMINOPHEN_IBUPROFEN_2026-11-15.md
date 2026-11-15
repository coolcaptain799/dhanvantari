# Scientific source review — acetaminophen and ibuprofen
Date: 2026-11-15
Batch: 5.48
Scope: initial source-level review of authoritative U.S. regulatory labeling and FDA consumer safety material. This is not an independent pharmacist sign-off, not a complete clinical monograph, and not proof that the current stored profiles already contain these facts.

## Evidence handling rules

- A DailyMed label is tied to a specific submitted product/packager, dosage form, strength and set ID. Do not merge product-specific directions into a universal ingredient-level dose.
- Preserve jurisdiction, label audience (OTC vs prescription), formulation, route, strength, label update date and set ID with each extracted claim.
- Separate label-stated facts from class-level or literature-derived pharmacology.
- Missing sections are unknown/not retrieved, never evidence of absence, no risk, or safety.
- Do not create ADMET predictions from physicochemical descriptors alone. A prediction must retain model, version, endpoint, applicability domain, species, route, units and uncertainty.
- Do not mark any domain clinically verified solely because a source was retrieved.

## Acetaminophen (canonical display name: paracetamol; synonym: acetaminophen)

### Directly supported by reviewed sources

1. FDA identifies acetaminophen as a medicine used for temporary pain relief and fever reduction, notes the international name paracetamol, and warns against simultaneous use of multiple acetaminophen-containing products. FDA also states that overdose can cause liver failure and death. Its consumer page states a maximum total amount of 4,000 mg in 24 hours for adults and children aged 12 years and older. This is general FDA consumer guidance, not a substitute for a specific product label or individualized advice.
2. The reviewed DailyMed 500 mg OTC tablet label (Akron Pharma; set ID ab79fd60-8315-4c63-8045-1b0511ac268f; updated 2026-08-24) identifies acetaminophen 500 mg per tablet and pain reliever/fever reducer purpose. The label is product-specific.
3. The same product label should be used as evidence for its own warnings and directions only. Do not transplant its directions to other strengths, dosage forms, combination products, or jurisdictions.

### Not established by this label review

- A complete mechanism-of-action explanation.
- A complete human ADME/ADMET profile with validated quantitative values.
- A universal dose for all formulations, ages, body weights, hepatic conditions or countries.
- Complete pregnancy, lactation, paediatric, geriatric, renal and hepatic recommendations across products.

### Required next evidence

- Obtain and compare the exact current product label(s) represented in the profile, including the matching NDC/set ID and professional label where available.
- Add primary pharmacokinetic/pharmacology sources for absorption, distribution, metabolism (including glucuronidation, sulfation and oxidative/NAPQI pathway), elimination and clinically relevant modifiers. Record population, route, formulation, dose and sampling conditions for every numeric parameter.
- Keep overdose/toxicology statements linked to authoritative toxicology or regulatory sources; do not infer individual risk from a generic ADMET prediction.

## Ibuprofen

### Directly supported by reviewed sources

1. The reviewed DailyMed prescription tablet label (set ID 8ea0e303-3967-4d71-8255-ac42a841ce28) states rapid absorption, peak serum concentrations generally at 1–2 hours, food-related slowing of absorption rate without appreciable reduction in extent, metabolism and urinary elimination, and a serum half-life of 1.8–2 hours. These values belong to the reviewed tablet label and its stated context.
2. The reviewed DailyMed label describes prostaglandin-synthesis inhibition as the probable mechanism in its discussion of primary dysmenorrhea. This is not a complete molecular mechanism statement by itself.
3. The reviewed DailyMed consumer label (set ID b6a6c940-daf6-4e0e-aefb-35cce87a9a55; updated 2026-07-06) includes boxed cardiovascular thrombotic and serious gastrointestinal risk warnings.
4. The same label describes renal effects, with higher-risk contexts including impaired renal function, heart failure, liver dysfunction, concomitant diuretics/ACE inhibitors and older age.
5. Pregnancy text in the reviewed label states that NSAIDs at about 20 weeks or later may cause fetal renal dysfunction/oligohydramnios, and that use should be avoided at about 30 weeks and later because of premature closure risk of the fetal ductus arteriosus. This must be displayed with gestational timing and source context, not flattened into a generic pregnancy yes/no field.
6. The label states that safety/effectiveness in paediatric patients is not established for this prescription tablet product. This must not be generalized to all paediatric ibuprofen formulations.

### Not established by this label review

- A universal ibuprofen dosing regimen across OTC and prescription strengths, dosage forms, age groups and indications.
- A complete lactation assessment or a blanket recommendation for all nursing patients.
- A complete ADMET profile or validated quantitative exposure/toxicity thresholds.
- A complete interaction assessment from the label excerpts reviewed here.

### Required next evidence

- Compare the exact product/strength/formulation in the stored profile with the source label; do not mix prescription and OTC label claims.
- Extract renal, GI, cardiovascular, hepatic, bleeding, hypersensitivity, pregnancy, lactation, paediatric and geriatric evidence as distinct claims with label section references.
- Add interaction evidence with source-specific conditions and directionality; distinguish pharmacodynamic bleeding risk from pharmacokinetic interactions.

## Cross-profile corrections required in Dhanvantari

1. Replace binary special-population fields with a status model that can represent: evidence_available, evidence_limited, not_assessed, not_found_in_retrieved_sources, retrieval_incomplete, and requires_expert_review. Preserve the source and population context.
2. A profile-level status must aggregate all configured sources conservatively. A successful source with an empty section must not hide another failed source.
3. Every numeric PK/ADME claim must retain value, unit, source, source identifier, population/species, route, formulation, dose, study/label context and extraction date where available.
4. Never convert a product label's maximum daily amount into an ingredient-wide recommendation. Never compare values without matching population, species, route and formulation.
5. Keep PubChem PUG-View annotations as source annotations; they are not automatically clinical ADMET assessments.
6. Keep independent clinical/pharmacist review as a separate sign-off gate.

## Source register

| Source | Identifier/context | Supports |
|---|---|---|
| FDA acetaminophen safety page | https://www.fda.gov/drugs/safe-use-over-counter-pain-relievers-and-fever-reducers/acetaminophen | Ingredient naming, general consumer safety, duplicate-ingredient and overdose warnings |
| DailyMed acetaminophen tablet | Set ID ab79fd60-8315-4c63-8045-1b0511ac268f; https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?audience=professional&setid=ab79fd60-8315-4c63-8045-1b0511ac268f | Specific 500 mg OTC product label |
| DailyMed ibuprofen tablet | Set ID 8ea0e303-3967-4d71-8255-ac42a841ce28; https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=8ea0e303-3967-4d71-8255-ac42a841ce28 | Specific prescription tablet pharmacokinetic label |
| DailyMed ibuprofen tablet | Set ID b6a6c940-daf6-4e0e-aefb-35cce87a9a55; https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?audience=consumer&setid=b6a6c940-daf6-4e0e-aefb-35cce87a9a55 | Specific product warnings, pregnancy and population context |

## Review outcome

- Acetaminophen: authoritative safety/label evidence located; full scientific and ADMET validation remains incomplete.
- Ibuprofen: authoritative label evidence located for PK and important safety domains; full scientific and ADMET validation remains incomplete.
- Catalogue-wide clinical correctness: not established.
- Independent clinical review: not performed.
- Release claim: medicine-information/evidence-traceability demonstration only; not clinically validated.

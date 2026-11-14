# Dhanvantari Drug Profile Schema v2.0

## Product direction

Dhanvantari is organized around a generic active ingredient as the primary scientific profile. Brands are not the primary navigation or identity. Formulations and combination products may be represented as related product records, with ingredient relationships preserved explicitly.

## Added structured domains

- `physical_properties`: appearance, physical state, melting/boiling point, density, solubility, polymorphism, stability and evidence.
- `physicochemical_properties`: pKa, LogP/LogD, hydrogen-bond donors/acceptors, topological polar surface area, rotatable bonds, permeability and evidence.
- `admet`: ADME-specific experimental/predicted endpoints plus a separately structured toxicology domain.
- `mechanism_pathway`: evidence-linked nodes and edges across molecular, cellular, tissue, organ and whole-body scales.
- `educational.visualization_assets`: future visualization asset slots and explicit implementation status.

## Evidence rules

1. Missing values remain `null`, empty collections, or `not_assessed`; they are never converted to zero or a negative finding.
2. Experimental measurements, label-derived statements, literature findings and computational predictions must retain separate provenance and evidence types.
3. Predicted ADMET values must not be presented as experimental measurements.
4. Mechanism animations may render only relationships supported by linked evidence. A visual pathway must not imply an unverified biological step.
5. Student and public explanations are two renderings of the same evidence-backed facts, not independent sources of truth.

## Compatibility

Schema v2.0 is additive. Existing identity, chemistry, classification, clinical, pharmacology, interaction, safety, evidence and educational keys are preserved. This milestone changes the record contract only; it does not claim that all new scientific endpoints are already populated, that 3D animation is implemented, or that PostgreSQL persistence is complete.

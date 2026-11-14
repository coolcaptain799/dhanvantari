class DrugRecord:
    """
    Standard medicine record used by our application.

    Physicochemical descriptor values retain source and method metadata.
    Computed descriptors (for example PubChem XLogP) are kept distinct
    from experimental measurements and generic LogP values.
    """

    def __init__(self):

        # Versioned scientific profile contract.
        self.schema_version = "2.0"
        self.profile_type = "active_ingredient"

        # Identity
        self.identity = {
            "generic_name": None,
            "preferred_name": None,
            "brand_names": [],
            "synonyms": [],
            "product_name": None,
            "strength": None,
            "dosage_form": None,
            "route": None,
            "rxnorm_id": None,
            "ingredients": [],
            "other_identifiers": {},
            "identity_type": None,
            "resolution_scope": None,
            "ingredient_rxnorm_id": None,
            "product_rxnorm_id": None
        }

        # Physical properties
        self.physical_properties = {
            "appearance": None,
            "physical_state": None,
            "melting_point": None,
            "boiling_point": None,
            "density": None,
            "solubility": [],
            "polymorphism": [],
            "stability": [],
            "evidence": [],
            "data_status": "not_assessed"
        }

        # Physicochemical properties
        self.physicochemical_properties = {
            "pka": [],
            # Keep generic/experimental LogP separate from computed XLogP.
            "logp": None,
            "xlogp": None,
            "logd": [],
            # Derived interpretation is separate from source observations.
            "logd_interpretation": None,
            # Legacy fields retained for compatibility.
            "hydrogen_bond_donors": None,
            "hydrogen_bond_acceptors": None,
            # Explicit descriptor field names.
            "hydrogen_bond_donor_count": None,
            "hydrogen_bond_acceptor_count": None,
            "topological_polar_surface_area": None,
            "rotatable_bond_count": None,
            "permeability": [],
            "evidence": [],
            # Per-property provenance: source, source field and method type.
            "descriptor_metadata": {},
            "data_status": "not_assessed"
        }

        # Chemistry
        self.chemistry = {
            "molecular_formula": None,
            "molecular_weight": None,
            "chemical_name": None,
            "smiles": None,
            "isomeric_smiles": None,
            "structure_status": "not_assessed",
            "structure_source": None,
            "structure_format": None,
            "structure_dimensionality": None,
            "inchi": None,
            "inchikey": None,
            "chemical_structure": None,
            "other_identifiers": {}
        }

        # Classification
        self.classification = {
            "therapeutic_class": [],
            "pharmacological_class": [],
            "chemical_class": [],
            "atc_code": None,
            "atc_classification": None,
            "who_ddd": None
        }

        # ADMET
        self.admet = {
            "absorption": {
                "permeability": [],
                "transporters": [],
                "evidence": []
            },
            "distribution": {
                "blood_brain_barrier": None,
                "tissue_accumulation": [],
                "evidence": []
            },
            "metabolism": {
                "metabolites": [],
                "enzymes": [],
                "metabolic_stability": [],
                "evidence": []
            },
            "excretion": {
                "routes": [],
                "transporters": [],
                "evidence": []
            },
            "toxicity": {
                "hepatotoxicity": [],
                "nephrotoxicity": [],
                "cardiotoxicity": [],
                "neurotoxicity": [],
                "genotoxicity": [],
                "carcinogenicity": [],
                "reproductive_developmental_toxicity": [],
                "other_toxicity": [],
                "evidence": [],
                "data_status": "not_assessed"
            },
            "prediction_status": "not_assessed",
            "interpretation_policy": {
                "predictions_are_not_experimental_measurements": True,
                "missing_values_are_not_negative_findings": True
            }
        }

        # Clinical information
        self.clinical_information = {
            "indications": [],
            "uses": [],
            "dosage": [],
            "dosage_forms": [],
            "routes": [],
            "administration_instructions": [],
            "contraindications": [],
            "warnings": [],
            "precautions": [],
            "adverse_reactions": []
        }

        # Pharmacology
        self.pharmacology = {
            "mechanism_of_action": {
                "mechanism_summary": None,
                "site_of_action": None,
                "molecular_process": None,
                "cellular_effect": None,
                "physiological_effect": None,
                "therapeutic_effect": None,
                "evidence": []
            },
            "targets": [],
            "pharmacokinetics": {
                "absorption": {
                    "rate_of_absorption": None,
                    "extent_of_absorption": None,
                    "bioavailability": None,
                    "time_to_peak_concentration": None,
                    "other_information": []
                },
                "distribution": {
                    "plasma_protein_binding": None,
                    "volume_of_distribution": None,
                    "tissue_distribution": None,
                    "other_information": []
                },
                "metabolism": {
                    "metabolic_pathways": [],
                    "metabolizing_enzymes": [],
                    "metabolites": [],
                    "other_information": []
                },
                "excretion": {
                    "route_of_elimination": [],
                    "renal_excretion": None,
                    "fecal_excretion": None,
                    "fraction_excreted_unchanged": None,
                    "other_information": []
                }
            },
            "pharmacodynamics": {
                "schema_version": "1.0",
                "status": "not_assessed",
                "chembl": None,
                "dailymed": None,
                "moa_source_results": {},
                "bioactivity_records": [],
                "quantitative_activities": [],
                "quantitative_activity_count": 0,
                "evidence": [],
                "data_coverage": {
                    "mechanism_evidence": "not_assessed",
                    "quantitative_activity_evidence": "not_assessed",
                    "clinical_pd_narrative": "not_assessed",
                    "exposure_response": "not_implemented"
                },
                "interpretation_policy": {
                    "experimental_activity_is_not_clinical_efficacy": True,
                    "assay_context_must_be_preserved": True,
                    "missing_values_are_not_negative_findings": True
                }
            }
        }

        # Mechanism pathway
        self.mechanism_pathway = {
            "status": "not_assessed",
            "nodes": [],
            "edges": [],
            "biological_scales": [
                "molecular",
                "cellular",
                "tissue",
                "organ",
                "whole_body"
            ],
            "evidence": [],
            "visualization_policy": "render_only_evidence_supported_relationships"
        }

        # Interactions
        self.interactions = {
            "drug_drug": [],
            "drug_food": [],
            "drug_disease": [],
            "drug_other": []
        }

        # Special populations
        self.special_populations = {
            "pregnancy": None,
            "lactation": None,
            "pediatric": None,
            "geriatric": None,
            "renal": None,
            "hepatic": None
        }

        # Safety
        self.safety = {
            "overdose": None,
            "toxicity": None,
            "important_warnings": [],
            "clinical_safety_intelligence": {
                "schema_version": "1.0",
                "status": "not_assessed",
                "records": [],
                "record_count": 0,
                "coverage_by_domain": {},
                "source_status": {},
            },
            "clinical_dosing_intelligence": {
                "schema_version": "1.0",
                "status": "not_assessed",
                "records": [],
                "record_count": 0,
                "coverage_by_domain": {},
                "source_status": {},
            },
            "clinical_dose_rule_validation": {
                "schema_version": "1.0",
                "status": "not_assessed",
                "validated_rule_count": 0,
                "calculation_status": "not_calculated",
                "persistence": "not_persisted",
            },
            "storage": None,
            "inactive_ingredients": [],
            "medication_safety_information": []
        }

        # Evidence and provenance
        self.evidence = {
            "sources": [],
            "conflicts": [],
            "confidence": None
        }

        # Educational layer
        self.educational = {
            "patient_explanation": None,
            "basic_explanation": None,
            "student_explanation": None,
            "advanced_explanation": None,
            "key_learning_points": [],
            "mechanism_visualization": {},
            "student_learning_objectives": [],
            "public_learning_objectives": [],
            "terminology": [],
            "visualization_assets": {
                "molecular_structure": None,
                "target_interaction": None,
                "adme_journey": None,
                "organ_effects": None,
                "animation_status": "not_implemented"
            }
        }

    def to_dict(self):
        """Convert the medicine record into a normal Python dictionary."""
        return {
            "schema_version": self.schema_version,
            "profile_type": self.profile_type,
            "identity": self.identity,
            "physical_properties": self.physical_properties,
            "physicochemical_properties": self.physicochemical_properties,
            "chemistry": self.chemistry,
            "classification": self.classification,
            "clinical_information": self.clinical_information,
            "pharmacology": self.pharmacology,
            "admet": self.admet,
            "mechanism_pathway": self.mechanism_pathway,
            "interactions": self.interactions,
            "special_populations": self.special_populations,
            "safety": self.safety,
            "evidence": self.evidence,
            "educational": self.educational
        }
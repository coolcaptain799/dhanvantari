"""Component-wise clinical DDI analysis for verified combination products."""
from __future__ import annotations

from itertools import product
from typing import Any, Callable


def _product_ingredients(product_identity: Any) -> tuple[list[dict], str | None]:
    if not isinstance(product_identity, dict):
        return [], "product_identity_unavailable"
    if product_identity.get("status") != "success":
        return [], "product_identity_unresolved"

    product_resolution = product_identity.get("product_resolution")
    source = product_resolution if isinstance(product_resolution, dict) else product_identity
    ingredient_status = (
        product_identity.get("ingredient_resolution_status")
        or source.get("ingredient_resolution_status")
    )
    ingredients = product_identity.get("ingredients")
    if ingredients is None:
        ingredients = source.get("ingredients")
    if ingredient_status != "success" or not isinstance(ingredients, list) or not ingredients:
        return [], "ingredient_list_incomplete"

    validated: list[dict] = []
    seen: set[str] = set()
    for ingredient in ingredients:
        if not isinstance(ingredient, dict):
            return [], "ingredient_list_malformed"
        rxnorm_id = ingredient.get("rxnorm_id")
        name = ingredient.get("name")
        tty = str(ingredient.get("tty") or "").upper()
        if (
            not isinstance(rxnorm_id, (str, int))
            or not str(rxnorm_id).strip()
            or not isinstance(name, str)
            or not name.strip()
            or tty not in {"IN", "PIN"}
        ):
            return [], "ingredient_list_malformed"
        key = str(rxnorm_id).strip()
        if key in seen:
            return [], "ingredient_list_ambiguous"
        seen.add(key)
        validated.append({"rxnorm_id": key, "name": name.strip(), "tty": tty})
    return validated, None


def _resolve_components(
    ingredients: list[dict],
    resolver: Callable[[str], dict],
) -> tuple[list[dict], list[dict]]:
    resolved: list[dict] = []
    unresolved: list[dict] = []
    for ingredient in ingredients:
        try:
            identity = resolver(ingredient["name"])
        except Exception:
            identity = None
        rxnorm = identity.get("rxnorm") if isinstance(identity, dict) else None
        resolved_id = (
            str(rxnorm.get("rxnorm_id")).strip()
            if isinstance(rxnorm, dict) and rxnorm.get("rxnorm_id") is not None
            else None
        )
        eligible = (
            isinstance(identity, dict)
            and identity.get("status") == "resolved"
            and identity.get("ddi_identity_eligible") is True
            and (resolved_id is None or resolved_id == ingredient["rxnorm_id"])
        )
        component = {
            **ingredient,
            "identity": identity if isinstance(identity, dict) else {
                "status": "unresolved",
                "ddi_identity_eligible": False,
            },
        }
        if eligible:
            resolved.append(component)
        else:
            component["resolution_status"] = (
                "rxnorm_identity_mismatch"
                if resolved_id is not None and resolved_id != ingredient["rxnorm_id"]
                else "unresolved"
            )
            unresolved.append(component)
    return resolved, unresolved


def analyze_combination_ddi(
    perpetrator_product: dict,
    affected_product: dict,
    *,
    identity_resolver: Callable[[str], dict] | None = None,
    pair_evaluator: Callable[[dict, str, str], dict] | None = None,
) -> dict:
    """Resolve every component and evaluate every ingredient pair both ways."""
    if identity_resolver is None:
        from engine.ddi_identity import resolve_ddi_identity
        identity_resolver = resolve_ddi_identity
    if pair_evaluator is None:
        from engine.clinical_ddi_recommendation_pipeline import (
            retrieve_pair_openfda_recommendations,
        )
        pair_evaluator = retrieve_pair_openfda_recommendations

    p_ingredients, p_error = _product_ingredients(perpetrator_product)
    a_ingredients, a_error = _product_ingredients(affected_product)
    if p_error or a_error:
        return {
            "status": "identity_incomplete",
            "analysis_complete": False,
            "pair_count": 0,
            "evaluated_pair_count": 0,
            "pairs": [],
            "unresolved_components": [],
            "errors": {"perpetrator": p_error, "affected": a_error},
            "interpretation_limit": (
                "No interaction conclusion was generated because one or both "
                "products lack a complete, verified RxNorm active-ingredient list."
            ),
        }

    p_resolved, p_unresolved = _resolve_components(p_ingredients, identity_resolver)
    a_resolved, a_unresolved = _resolve_components(a_ingredients, identity_resolver)
    unresolved = (
        [{"side": "perpetrator", **item} for item in p_unresolved]
        + [{"side": "affected", **item} for item in a_unresolved]
    )
    if unresolved:
        return {
            "status": "identity_incomplete",
            "analysis_complete": False,
            "pair_count": len(p_ingredients) * len(a_ingredients),
            "evaluated_pair_count": 0,
            "pairs": [],
            "unresolved_components": unresolved,
            "errors": {"perpetrator": None, "affected": None},
            "interpretation_limit": (
                "At least one active ingredient could not be independently "
                "verified. No ingredient-pair recommendations were generated."
            ),
        }

    pairs = []
    for p_component, a_component in product(p_resolved, a_resolved):
        base = {
            "perpetrator_ingredient": p_component["name"],
            "affected_ingredient": a_component["name"],
            "perpetrator_rxnorm_id": p_component["rxnorm_id"],
            "affected_rxnorm_id": a_component["rxnorm_id"],
        }
        if p_component["rxnorm_id"] == a_component["rxnorm_id"]:
            pairs.append({
                **base,
                "status": "same_ingredient",
                "directional_results": [],
                "evidence_count": 0,
                "interpretation_limit": "The same RxNorm ingredient occurs on both sides; no self-interaction lookup was performed.",
            })
            continue

        directional_results = []
        for left, right in (
            (p_component, a_component),
            (a_component, p_component),
        ):
            identity_pair = {"perpetrator": left["identity"], "affected": right["identity"]}
            try:
                result = pair_evaluator(identity_pair, left["name"], right["name"])
            except Exception:
                result = {"status": "source_error", "evidence_count": 0}
            if not isinstance(result, dict):
                result = {"status": "retrieval_incomplete", "evidence_count": 0}
            directional_results.append({
                "perpetrator_ingredient": left["name"],
                "affected_ingredient": right["name"],
                "result": result,
            })

        evidence_count = sum(
            int(item["result"].get("evidence_count", 0) or 0)
            for item in directional_results
        )
        statuses = [item["result"].get("status") for item in directional_results]
        if evidence_count:
            pair_status = "recommendations_found"
        elif any(status in {
            "source_error", "retrieval_incomplete", "identity_unavailable",
            "blocked_by_identity_gate", "no_validated_label"
        } for status in statuses):
            pair_status = "retrieval_incomplete"
        else:
            pair_status = "no_recommendations_identified"
        pairs.append({
            **base,
            "status": pair_status,
            "directional_results": directional_results,
            "evidence_count": evidence_count,
        })

    evaluated = sum(1 for item in pairs if item["status"] != "same_ingredient")
    incomplete = any(item["status"] == "retrieval_incomplete" for item in pairs)
    found = any(item["status"] == "recommendations_found" for item in pairs)
    status = (
        "retrieval_incomplete" if incomplete
        else "recommendations_found" if found
        else "no_recommendations_identified"
    )
    return {
        "status": status,
        "analysis_complete": not incomplete,
        "pair_count": len(pairs),
        "evaluated_pair_count": evaluated,
        "pairs": pairs,
        "unresolved_components": [],
        "interpretation_limit": (
            "Each cross-product ingredient pair was evaluated independently in "
            "both directions using single-ingredient openFDA label retrieval. "
            "No recommendations identified is not proof that the combination is safe."
        ),
    }


__all__ = ["analyze_combination_ddi"]

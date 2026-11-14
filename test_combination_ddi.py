import unittest

from engine.combination_ddi import analyze_combination_ddi


def _product(names, ids=None):
    ids = ids or [str(100 + i) for i in range(len(names))]
    return {
        "status": "success",
        "ingredient_resolution_status": "success",
        "ingredients": [
            {"rxnorm_id": rxid, "name": name, "tty": "IN"}
            for name, rxid in zip(names, ids)
        ],
    }


def _resolver(name):
    return {
        "status": "resolved",
        "ddi_identity_eligible": True,
        "rxnorm": {"status": "success", "rxnorm_id": {
            "ingredient-a": "101",
            "ingredient-b": "102",
            "ingredient-c": "201",
            "ingredient-d": "202",
            "ingredient-e": "301",
        }.get(name)},
        "molecular_identity": {"status": "matched"},
    }


class CombinationDDIOrchestrationTests(unittest.TestCase):
    def test_two_by_two_products_generate_four_pairs_and_eight_directions(self):
        calls = []

        def evaluate(identity_pair, perpetrator, affected):
            calls.append((perpetrator, affected))
            return {"status": "no_recommendations_identified", "evidence_count": 0}

        result = analyze_combination_ddi(
            _product(["ingredient-a", "ingredient-b"], ["101", "102"]),
            _product(["ingredient-c", "ingredient-d"], ["201", "202"]),
            identity_resolver=_resolver,
            pair_evaluator=evaluate,
        )

        self.assertEqual(result["status"], "no_recommendations_identified")
        self.assertTrue(result["analysis_complete"])
        self.assertEqual(result["pair_count"], 4)
        self.assertEqual(result["evaluated_pair_count"], 4)
        self.assertEqual(len(calls), 8)
        self.assertEqual(
            set(calls),
            {
                ("ingredient-a", "ingredient-c"), ("ingredient-c", "ingredient-a"),
                ("ingredient-a", "ingredient-d"), ("ingredient-d", "ingredient-a"),
                ("ingredient-b", "ingredient-c"), ("ingredient-c", "ingredient-b"),
                ("ingredient-b", "ingredient-d"), ("ingredient-d", "ingredient-b"),
            },
        )

    def test_any_unresolved_component_blocks_all_pair_recommendations(self):
        def resolver(name):
            if name == "ingredient-b":
                return {"status": "unresolved", "ddi_identity_eligible": False}
            return _resolver(name)

        calls = []
        result = analyze_combination_ddi(
            _product(["ingredient-a", "ingredient-b"], ["101", "102"]),
            _product(["ingredient-c"], ["201"]),
            identity_resolver=resolver,
            pair_evaluator=lambda *args: calls.append(args) or {"status": "recommendations_found"},
        )

        self.assertEqual(result["status"], "identity_incomplete")
        self.assertFalse(result["analysis_complete"])
        self.assertEqual(result["pair_count"], 2)
        self.assertEqual(result["evaluated_pair_count"], 0)
        self.assertEqual(calls, [])
        self.assertEqual(result["unresolved_components"][0]["name"], "ingredient-b")

    def test_incomplete_rxnorm_ingredient_list_fails_closed(self):
        product = _product(["ingredient-a"], ["101"])
        product["ingredient_resolution_status"] = "incomplete"
        calls = []
        result = analyze_combination_ddi(
            product,
            _product(["ingredient-c"], ["201"]),
            identity_resolver=_resolver,
            pair_evaluator=lambda *args: calls.append(args),
        )
        self.assertEqual(result["status"], "identity_incomplete")
        self.assertEqual(result["pair_count"], 0)
        self.assertEqual(calls, [])

    def test_rxnorm_identity_mismatch_blocks_component(self):
        def wrong_resolver(name):
            result = _resolver(name)
            result["rxnorm"]["rxnorm_id"] = "999"
            return result

        result = analyze_combination_ddi(
            _product(["ingredient-a"], ["101"]),
            _product(["ingredient-c"], ["201"]),
            identity_resolver=wrong_resolver,
            pair_evaluator=lambda *args: {"status": "recommendations_found", "evidence_count": 1},
        )
        self.assertEqual(result["status"], "identity_incomplete")
        self.assertEqual(
            result["unresolved_components"][0]["resolution_status"],
            "rxnorm_identity_mismatch",
        )

    def test_directional_retrieval_failure_is_not_reported_as_no_interaction(self):
        calls = {"count": 0}

        def evaluate(identity_pair, perpetrator, affected):
            calls["count"] += 1
            if calls["count"] == 1:
                return {"status": "no_recommendations_identified", "evidence_count": 0}
            return {"status": "source_error", "evidence_count": 0}

        result = analyze_combination_ddi(
            _product(["ingredient-a"], ["101"]),
            _product(["ingredient-c"], ["201"]),
            identity_resolver=_resolver,
            pair_evaluator=evaluate,
        )
        self.assertEqual(result["status"], "retrieval_incomplete")
        self.assertFalse(result["analysis_complete"])
        self.assertEqual(result["pair_count"], 1)
        self.assertEqual(len(result["pairs"][0]["directional_results"]), 2)


    def test_missing_component_rxnorm_id_blocks_analysis(self):
        def missing_id_resolver(name):
            result = _resolver(name)
            result["rxnorm"].pop("rxnorm_id", None)
            return result

        result = analyze_combination_ddi(
            _product(["ingredient-a"], ["101"]),
            _product(["ingredient-c"], ["201"]),
            identity_resolver=missing_id_resolver,
            pair_evaluator=lambda *args: {"status": "recommendations_found", "evidence_count": 1},
        )
        self.assertEqual(result["status"], "identity_incomplete")
        self.assertEqual(
            result["unresolved_components"][0]["resolution_status"],
            "rxnorm_identity_mismatch",
        )

    def test_evidence_in_one_direction_does_not_hide_other_direction_failure(self):
        calls = {"count": 0}

        def evaluate(identity_pair, perpetrator, affected):
            calls["count"] += 1
            if calls["count"] == 1:
                return {"status": "recommendations_found", "evidence_count": 1}
            return {"status": "source_error", "evidence_count": 0}

        result = analyze_combination_ddi(
            _product(["ingredient-a"], ["101"]),
            _product(["ingredient-c"], ["201"]),
            identity_resolver=_resolver,
            pair_evaluator=evaluate,
        )
        self.assertEqual(result["status"], "retrieval_incomplete")
        self.assertFalse(result["analysis_complete"])
        self.assertEqual(result["pairs"][0]["evidence_count"], 1)

    def test_same_ingredient_on_both_sides_skips_self_interaction(self):
        calls = []
        result = analyze_combination_ddi(
            _product(["ingredient-a"], ["101"]),
            _product(["ingredient-a"], ["101"]),
            identity_resolver=_resolver,
            pair_evaluator=lambda *args: calls.append(args),
        )
        self.assertEqual(result["status"], "no_recommendations_identified")
        self.assertEqual(result["pair_count"], 1)
        self.assertEqual(result["evaluated_pair_count"], 0)
        self.assertEqual(result["pairs"][0]["status"], "same_ingredient")
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()

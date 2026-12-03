"""Ordinary public-contract tests for the synthetic resource allocator."""

from dataclasses import FrozenInstanceError, asdict
from hashlib import sha256
import json
import unittest

from mojum_compat.neural_lod import (
    CLASSIFICATION,
    MAX_BUDGET_UNITS,
    MAX_COST_UNITS,
    MAX_ID_CHARS,
    MAX_IMPORTANCE_MILLI,
    MAX_POPULATIONS,
    SCHEMA,
    NeuralLODError,
    plan_lod,
    verify_plan,
)


def descriptor(identifier="resource-a", importance=800, costs=(10, 20, 40)):
    return {
        "population_id": identifier,
        "importance_milli": importance,
        "coarse_cost_units": costs[0],
        "medium_cost_units": costs[1],
        "fine_cost_units": costs[2],
    }


def allocate(rows, budget):
    return plan_lod(rows, budget, classification=CLASSIFICATION, consent=True)


class SyntheticLODContractTests(unittest.TestCase):
    def assert_selection(self, plan, expected):
        self.assertEqual(
            [(item.population_id, item.level, item.cost_units) for item in plan.populations],
            expected,
        )
        self.assertTrue(verify_plan(plan))

    def test_exact_coarse_baseline(self):
        rows = [descriptor("resource-b", 500, (8, 14, 30)), descriptor()]
        plan = allocate(rows, 18)
        self.assert_selection(plan, [
            ("resource-a", "coarse", 10), ("resource-b", "coarse", 8),
        ])
        self.assertEqual(plan.schema, SCHEMA)
        self.assertEqual(plan.classification, CLASSIFICATION)
        self.assertEqual(plan.baseline_cost_units, 18)
        self.assertEqual(plan.used_cost_units, 18)
        self.assertEqual(plan.remaining_cost_units, 0)
        self.assertEqual(plan.upgrades, 0)

    def test_upgrade_uses_incremental_ratio(self):
        rows = [descriptor(), descriptor("resource-b", 500, (8, 14, 30))]
        plan = allocate(rows, 28)
        # B gains 500/6, which is higher than A's 800/10.
        self.assert_selection(plan, [
            ("resource-a", "coarse", 10), ("resource-b", "medium", 14),
        ])
        self.assertEqual(plan.remaining_cost_units, 4)
        self.assertEqual(plan.upgrades, 1)

    def test_tied_ratios_resolve_by_sorted_identifier(self):
        rows = [descriptor("resource-b", 30, (5, 11, 25)),
                descriptor("resource-a", 20, (3, 7, 20))]
        plan = allocate(rows, 14)
        self.assert_selection(plan, [
            ("resource-a", "medium", 7), ("resource-b", "coarse", 5),
        ])
        self.assertEqual(plan.remaining_cost_units, 2)

    def test_unaffordable_upgrade_does_not_block_affordable_one(self):
        rows = [descriptor("resource-a", 100, (1, 10, 20)),
                descriptor("resource-b", 6, (1, 4, 8))]
        self.assert_selection(allocate(rows, 5), [
            ("resource-a", "coarse", 1), ("resource-b", "medium", 4),
        ])

    def test_two_successive_upgrades(self):
        rows = [descriptor("resource-a", 10, (2, 3, 4)),
                descriptor("resource-b", 2, (1, 3, 5))]
        plan = allocate(rows, 5)
        self.assert_selection(plan, [
            ("resource-a", "fine", 4), ("resource-b", "coarse", 1),
        ])
        self.assertEqual(plan.upgrades, 2)
        self.assertEqual(plan.used_cost_units, 5)

    def test_zero_importance_keeps_baseline(self):
        plan = allocate([descriptor(importance=0)], 100)
        self.assert_selection(plan, [("resource-a", "coarse", 10)])
        self.assertEqual(plan.remaining_cost_units, 90)
        self.assertEqual(plan.upgrades, 0)

    def test_accounting_after_all_available_upgrades(self):
        rows = [descriptor("resource-a", 3, (2, 4, 7)),
                descriptor("resource-b", 5, (3, 6, 9))]
        plan = allocate(rows, 20)
        self.assert_selection(plan, [
            ("resource-a", "fine", 7), ("resource-b", "fine", 9),
        ])
        self.assertEqual(plan.budget_units, 20)
        self.assertEqual(plan.baseline_cost_units, 5)
        self.assertEqual(plan.used_cost_units, 16)
        self.assertEqual(plan.remaining_cost_units, 4)
        self.assertEqual(plan.upgrades, 4)

    def test_permutation_and_receipt_checksum(self):
        rows = [descriptor("resource-b", 500, (8, 14, 30)), descriptor()]
        plan = allocate(rows, 36)
        self.assertEqual(plan, allocate(list(reversed(rows)), 36))
        self.assert_selection(plan, [
            ("resource-a", "medium", 20), ("resource-b", "medium", 14),
        ])
        payload = asdict(plan)
        reported_digest = payload.pop("sha256")
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        self.assertEqual(reported_digest, sha256(encoded.encode("ascii")).hexdigest())

    def test_receipt_is_immutable_and_separate_from_inputs(self):
        rows = [descriptor()]
        plan = allocate(rows, 10)
        rows[0]["population_id"] = "resource-b"
        rows[0]["importance_milli"] = 0
        rows.clear()
        self.assert_selection(plan, [("resource-a", "coarse", 10)])
        self.assertEqual(plan.populations[0].importance_milli, 800)
        with self.assertRaises(FrozenInstanceError):
            plan.budget_units = 20
        with self.assertRaises(FrozenInstanceError):
            plan.populations[0].level = "medium"

    def test_documented_maximum_values_are_supported(self):
        rows = [descriptor(f"resource-{i:03d}", 0, (1, 2, 3))
                for i in range(MAX_POPULATIONS)]
        plan = allocate(rows, MAX_BUDGET_UNITS)
        self.assertEqual(len(plan.populations), MAX_POPULATIONS)
        self.assertEqual(plan.used_cost_units, MAX_POPULATIONS)
        self.assertTrue(verify_plan(plan))
        identifier = "r" * MAX_ID_CHARS
        plan = allocate([descriptor(identifier, MAX_IMPORTANCE_MILLI,
                                    (1, MAX_COST_UNITS - 1, MAX_COST_UNITS))],
                        MAX_BUDGET_UNITS)
        self.assert_selection(plan, [(identifier, "fine", MAX_COST_UNITS)])

    def test_unfunded_baseline_is_rejected(self):
        with self.assertRaises(NeuralLODError):
            allocate([descriptor(), descriptor("resource-b")], 19)

    def test_invalid_budget_values(self):
        for value in (0, -1, MAX_BUDGET_UNITS + 1, 10.0, False, "10", None):
            with self.subTest(value=value), self.assertRaises(NeuralLODError):
                allocate([descriptor()], value)

    def test_invalid_collection_values(self):
        for rows in ([], (descriptor(),), [None], ["resource"],
                     [descriptor(f"r{i}") for i in range(MAX_POPULATIONS + 1)]):
            with self.subTest(rows_type=type(rows), row_count=len(rows)), self.assertRaises(NeuralLODError):
                allocate(rows, MAX_BUDGET_UNITS)

    def test_invalid_descriptor_fields(self):
        missing = descriptor()
        del missing["importance_milli"]
        extra = descriptor()
        extra["label"] = "resource"
        for row in (missing, extra, {}):
            with self.subTest(row=row), self.assertRaises(NeuralLODError):
                allocate([row], 40)

    def test_invalid_identifiers_and_duplicates(self):
        for identifier in ("", "resource name", "_resource", "é", "r" * (MAX_ID_CHARS + 1), 7):
            with self.subTest(identifier=identifier), self.assertRaises(NeuralLODError):
                allocate([descriptor(identifier)], 40)
        with self.assertRaises(NeuralLODError):
            allocate([descriptor(), descriptor()], 40)

    def test_invalid_importance_values(self):
        for importance in (-1, MAX_IMPORTANCE_MILLI + 1, True, 0.5, "100"):
            with self.subTest(importance=importance), self.assertRaises(NeuralLODError):
                allocate([descriptor(importance=importance)], 40)

    def test_invalid_cost_values(self):
        for costs in ((0, 2, 3), (2, 2, 3), (4, 3, 5), (1, 2, MAX_COST_UNITS + 1),
                      (True, 2, 3), (1.0, 2, 3), (1, "2", 3)):
            with self.subTest(costs=costs), self.assertRaises(NeuralLODError):
                allocate([descriptor(costs=costs)], 40)

    def test_explicit_synthetic_classification_and_consent(self):
        for classification, consent in (("OTHER", True), (None, True),
                                        (CLASSIFICATION, False), (CLASSIFICATION, 1),
                                        (CLASSIFICATION, None)):
            with self.subTest(classification=classification, consent=consent), self.assertRaises(NeuralLODError):
                plan_lod([descriptor()], 40, classification=classification, consent=consent)

    def test_verify_requires_a_receipt(self):
        for value in (None, {}, []):
            with self.subTest(value=value), self.assertRaises(NeuralLODError):
                verify_plan(value)


if __name__ == "__main__":
    unittest.main()

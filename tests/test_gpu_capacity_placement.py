"""Frozen capped-placement arithmetic, without probing or execution."""
import itertools
import unittest

from mojum_compat.gpu_capacity_placement import InventoryError, exact_placement


def oracle(usable, cap, width):
    """Enumerate disjoint combinations, independent of production mask recursion."""
    candidates = [
        group for size in range(1, width + 1)
        for group in itertools.combinations(range(len(usable)), size)
        if sum(usable[i] for i in group) >= 4096
    ]
    layouts = [()]
    for size in range(1, min(cap, len(usable)) + 1):
        for layout in itertools.combinations(candidates, size):
            flat = tuple(itertools.chain.from_iterable(layout))
            if len(flat) == len(set(flat)):
                layouts.append(tuple(sorted(layout)))
    return min(layouts, key=lambda groups: (
        -len(groups), sum(map(len, groups)),
        sum(sum(usable[i] for i in g) - 4096 for g in groups), groups,
    ))


def placement(free, **overrides):
    options = dict(model_mib=4096, reserve_mib=256, max_gpus=4, max_replicas=32)
    return exact_placement(free, **(options | overrides))


class GpuCapacityPlacementTests(unittest.TestCase):
    def test_exact_oracle_1296_synthetic_layouts(self):
        for usable in itertools.product((0, 2048, 4096), repeat=4):
            free = {i: amount + 256 for i, amount in enumerate(usable)}
            for width in range(1, 5):
                for cap in range(1, 5):
                    with self.subTest(usable=usable, width=width, cap=cap):
                        self.assertEqual(placement(free, max_gpus=width, max_replicas=cap),
                                         oracle(usable, cap, width))

    def test_cap_optimizes_instead_of_truncating(self):
        free = {0: 2304, 1: 2304, 2: 4352}
        self.assertEqual(placement(free, max_replicas=1), ((2,),))
        self.assertEqual(placement(free, max_replicas=2), ((0, 1), (2,)))

    def test_sparse_indices_stable_under_reordering_with_slack_and_tie(self):
        free = {240: 8448, 17: 4352, 3: 4352}
        for order in itertools.permutations(free):
            self.assertEqual(placement({i: free[i] for i in order}, max_replicas=1),
                             ((3,),))
        self.assertEqual(free, {240: 8448, 17: 4352, 3: 4352})

    def test_bounded_and_no_capacity(self):
        for cap in (1, 6, 12, 32):
            self.assertEqual(placement(dict.fromkeys(range(12), 4352), max_replicas=cap),
                             tuple((i,) for i in range(min(cap, 12))))
        self.assertEqual(placement({}), ())
        self.assertEqual(placement({0: 0, 1: 4351}), ())

    def test_invalid_inputs_are_not_arithmetic_candidates(self):
        for inventory in ([], {True: 4352}, {256: 4352}, {0: True}, {0: -1},
                          {0: 1 << 21}, dict.fromkeys(range(13), 4352)):
            with self.subTest(inventory=inventory), self.assertRaises(InventoryError):
                placement(inventory)
        for options in ({"max_replicas": 0}, {"max_replicas": 33},
                        {"max_replicas": True}, {"max_gpus": 5},
                        {"model_mib": 4096.0}, {"reserve_mib": 255}):
            with self.subTest(options=options), self.assertRaises(InventoryError):
                placement({0: 4352}, **options)


if __name__ == "__main__":
    unittest.main()

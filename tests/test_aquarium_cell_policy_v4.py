"""Standalone policy and clock cases extracted from the V1 epoch suite."""
from copy import deepcopy
import unittest

from mojum_compat.cell_policy_v4 import (
    CellExplorerV4, CellV4Error, MAX_CELLS, SCHEMA as V4_SCHEMA,
)
from mojum_compat.epoch_sense_v2 import (
    EPOCH_TICKS, EpochProprioception, EpochSenseError,
    MAX_ABSOLUTE_TICKS, SCHEMA as EPOCH_SCHEMA,
)
from mojum_compat.local_cell_sense import Proprioception, STEP_METERS


class EpochSenseV4Tests(unittest.TestCase):
    def sense(self, tick):
        return EpochProprioception(
            tick, tick // EPOCH_TICKS, tick % EPOCH_TICKS,
            "a" * 64, .16, .16, bool(tick % 2),
        )

    def test_absolute_tick_boundary_and_old_contract_remain_distinct(self):
        for tick, epoch, offset in (
            (0, 0, 0), (EPOCH_TICKS - 1, 0, EPOCH_TICKS - 1),
            (EPOCH_TICKS, 1, 0), (EPOCH_TICKS + 1, 1, 1),
        ):
            with self.subTest(tick=tick):
                cue = self.sense(tick)
                self.assertEqual((cue.epoch_index, cue.epoch_tick), (epoch, offset))
                self.assertEqual(cue.tick, tick)
                self.assertEqual(cue.public()["schema"], EPOCH_SCHEMA)
        for values in (
            (EPOCH_TICKS, 0, 0),
            (EPOCH_TICKS, 1, 1),
            (0, True, 0),
            (0, 0, False),
            (-1, 0, 0),
            (MAX_ABSOLUTE_TICKS, 10, 9),
        ):
            with self.subTest(values=values), self.assertRaises(EpochSenseError):
                EpochProprioception(*values, "a" * 64, .16, .16, False)
        with self.assertRaises(EpochSenseError):
            EpochProprioception(0, 0, 0, "a" * 64, 10 ** 1000, .16, False)
        with self.assertRaises(ValueError):
            Proprioception(EPOCH_TICKS, "a" * 64, .16, .16, False)

    def test_v4_snapshot_rejects_schema_and_epoch_forgery(self):
        model = CellExplorerV4()
        cue = self.sense(0)
        model.observe(cue, model.decide(cue), False)
        good = model.snapshot()
        self.assertEqual(CellExplorerV4.from_snapshot(good).snapshot(), good)
        for field, replacement in (
            ("schema", "mojum.developmental.local-cell/3"),
            ("last_epoch_index", True),
            ("last_epoch_index", 1),
            ("updates", True),
        ):
            with self.subTest(field=field, replacement=replacement):
                bad = deepcopy(good)
                bad[field] = replacement
                with self.assertRaises(CellV4Error):
                    CellExplorerV4.from_snapshot(bad)

    def test_v4_snapshot_rejects_impossible_tick_and_eviction_history(self):
        model = CellExplorerV4()
        for tick in range(2):
            cue = self.sense(tick)
            model.observe(cue, model.decide(cue), False)
        self.assertEqual(
            CellExplorerV4.from_snapshot(model.snapshot()).snapshot(),
            model.snapshot(),
        )
        common = {
            "schema": V4_SCHEMA, "cell_size_m": .04,
            "last_epoch_index": 0, "evictions": 0,
            "forgotten_observations": 0,
        }
        # One observation per absolute tick: live cells cannot share a
        # last-seen tick and the newest stamp must be the current tick.
        forged = {
            "two_cells_on_one_tick": {
                **common, "last_tick": 1, "updates": 2,
                "records": {
                    "4:4": {"rest": [1, 0]}, "5:4": {"rest": [1, 0]},
                },
                "last_seen_at": {"4:4": 1, "5:4": 1},
            },
            "newest_stamp_before_last_tick": {
                **common, "last_tick": 2, "updates": 3,
                "records": {"4:4": {"rest": [3, 0]}},
                "last_seen_at": {"4:4": 1},
            },
            "eviction_before_table_full": {
                **common, "last_tick": 1, "updates": 2,
                "evictions": 1, "forgotten_observations": 1,
                "records": {"5:4": {"rest": [1, 0]}},
                "last_seen_at": {"5:4": 1},
            },
            "learned_but_no_retained_cell": {
                **common, "last_tick": 0, "updates": 1,
                "evictions": 1, "forgotten_observations": 1,
                "records": {}, "last_seen_at": {},
            },
            # A cell stamped absolute tick 0 can only have been observed at
            # tick 0, even though the snapshot's newest tick is plausible.
            "cell_measured_more_often_than_ticks": {
                **common, "last_tick": 99, "updates": 100,
                "records": {
                    "0:0": {"rest": [5, 0]},
                    "2500:0": {"rest": [95, 0]},
                },
                "last_seen_at": {"0:0": 0, "2500:0": 99},
            },
        }
        for name, snapshot in forged.items():
            with self.subTest(name=name), self.assertRaises(CellV4Error):
                CellExplorerV4.from_snapshot(snapshot)

    def test_evicted_history_cannot_retain_a_partial_table(self):
        # Eviction only runs when a new cell arrives at a full table, and the
        # table never shrinks afterwards. A forged snapshot can keep every
        # counter consistent, drop most retained cells, and still claim an
        # eviction; that history is unreachable through ``observe``.
        model = CellExplorerV4()
        for index in range(MAX_CELLS + 1):
            x = STEP_METERS * (index % 100)
            y = STEP_METERS * (index // 100)
            cue = EpochProprioception(
                index, index // EPOCH_TICKS, index % EPOCH_TICKS,
                "a" * 64, x, y, False,
            )
            model.observe(cue, model.decide(cue), False)
        self.assertEqual(model.evictions, 1)
        self.assertEqual(len(model.records), MAX_CELLS)
        good = model.snapshot()
        self.assertEqual(CellExplorerV4.from_snapshot(good).snapshot(), good)

        forged = deepcopy(good)
        keep = {
            key for key, _ in sorted(
                forged["last_seen_at"].items(), key=lambda item: item[1]
            )[-5:]
        }
        dropped = 0
        for key in set(forged["records"]) - keep:
            dropped += sum(
                counts[0] for counts in forged["records"].pop(key).values()
            )
            del forged["last_seen_at"][key]
        forged["forgotten_observations"] += dropped
        # Counters still sum to ``updates``, stamps stay unique with the
        # newest at the current tick, and one eviction is permitted at this
        # update count. Only the full-retained-table rule can reject it.
        self.assertEqual(
            sum(counts[0] for row in forged["records"].values()
                for counts in row.values())
            + forged["forgotten_observations"],
            forged["updates"],
        )
        with self.assertRaisesRegex(CellV4Error, "eviction"):
            CellExplorerV4.from_snapshot(forged)

    def test_blocked_rest_is_rejected_before_policy_mutation(self):
        model = CellExplorerV4()
        cue = self.sense(0)
        intent = model.decide(cue)
        self.assertEqual(intent["action"], "rest")
        before = model.snapshot()
        with self.assertRaisesRegex(CellV4Error, "blocked rest"):
            model.observe(cue, intent, True)
        self.assertEqual(model.snapshot(), before)


if __name__ == "__main__":
    unittest.main()

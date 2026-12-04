"""Installed V2 habitat acceptance for a durable v4 epoch transition.

The named case is extracted from the frozen V1 epoch suite. It always runs
in the installed-habitat workflow; no source-checkout or skip flag is needed.
"""
from importlib.resources import files
import gc
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import warnings

from mojum_aquarium.aquarium import Aquarium, AquariumError, V4_MODE
from mojum_aquarium.aquarium_wire import inspect_journal
from mojum_compat.epoch_sense_v2 import EPOCH_TICKS, SCHEMA as EPOCH_SCHEMA


DATA = files("mojum_aquarium").joinpath("data")
SEED = json.loads(DATA.joinpath("genesis_seed.json").read_text(encoding="utf-8"))
GRAPH = json.loads(DATA.joinpath("first_loop.json").read_text(encoding="utf-8"))


class EpochJournalV4Tests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.db = Path(scratch.name) / "v4-private.sqlite3"

    def open(self):
        return Aquarium(
            self.db, SEED, GRAPH, motor_mode=V4_MODE, neural_mode="disabled",
        )

    def test_real_sqlite_crosses_epoch_and_replays_after_durable_marker(self):
        with self.open() as aquarium:
            for _ in range(EPOCH_TICKS):
                aquarium.step()
            self.assertEqual((aquarium.tick, aquarium.epoch_index), (EPOCH_TICKS, 0))
            self.assertEqual(aquarium.store.count(), EPOCH_TICKS + 1)
            before = aquarium.checkpoint()
            for args in ({"dx": 0.0}, {"dy": 0.0}, {"dx": "invalid"},
                         {"dx": None}, {"dy": None}, {"dx": None, "dy": None}):
                with self.subTest(args=args):
                    with self.assertRaisesRegex(
                        AquariumError, "rejects external dx/dy"
                    ):
                        aquarium.step(**args)
                    self.assertEqual(aquarium.checkpoint(), before)
                    self.assertEqual(aquarium.store.count(), EPOCH_TICKS + 1)
            with patch.object(
                aquarium, "_calculate_frame", side_effect=RuntimeError("boundary frame")
            ):
                with self.assertRaisesRegex(RuntimeError, "boundary frame"):
                    aquarium.step()
            self.assertEqual((aquarium.tick, aquarium.epoch_index), (EPOCH_TICKS, 1))
            self.assertEqual(aquarium.store.count(), EPOCH_TICKS + 2)
            marker = next(
                row["event"] for row in aquarium.store.iter_events(include_nonpublic=True)
                if row["seq"] == EPOCH_TICKS + 2
            )
            self.assertEqual(marker["topic"], "aquarium.epoch")
            self.assertEqual(marker["event_id"], "epoch-00000001")
            self.assertEqual(marker["payload"]["absolute_tick"], EPOCH_TICKS)
            self.assertEqual(marker["observed_at_ns"], EPOCH_TICKS * aquarium.dt_ns)
            after_marker = aquarium.checkpoint()
            self.assertNotEqual(before["journal_head"], after_marker["journal_head"])

        with self.open() as resumed:
            self.assertEqual(resumed.checkpoint(), after_marker)
            first = resumed.step()
            self.assertEqual(first["tick"], EPOCH_TICKS)
            observation = first["developmental"]["observation"]
            self.assertEqual(observation["schema"], EPOCH_SCHEMA)
            self.assertEqual(observation["absolute_tick"], EPOCH_TICKS)
            self.assertEqual(observation["epoch_index"], 1)
            self.assertEqual(observation["epoch_tick"], 0)
            for _ in range(50):
                resumed.step()
            expected = resumed.checkpoint()
            self.assertEqual((resumed.tick, resumed.epoch_index), (10_050, 1))
            self.assertEqual(resumed.store.count(), 10_052)
            self.assertEqual(expected["epoch_tick"], 51)

        with self.open() as cold:
            self.assertEqual(cold.checkpoint(), expected)
            self.assertEqual(cold.store.verify_chain()["head"], expected["journal_head"])
            wire = inspect_journal(self.db, external_expected_head=expected["journal_head"])
            self.assertEqual(wire["format"], V4_MODE)
            self.assertEqual(wire["frames"], 10_050)
            self.assertEqual(wire["events"], 10_052)
            self.assertEqual(wire["epoch_schema"], EPOCH_SCHEMA)
            self.assertEqual(wire["epoch_ticks"], EPOCH_TICKS)


def main():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ResourceWarning)
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(EpochJournalV4Tests)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        gc.collect()
    leaks = [warning for warning in caught
             if issubclass(warning.category, ResourceWarning)
             and "unclosed database" in str(warning.message)]
    print(f"AQUARIUM_EPOCH_AUDIT tests={result.testsRun} "
          f"skipped={len(result.skipped)} unclosed_databases={len(leaks)}")
    for warning in leaks:
        print(warnings.formatwarning(warning.message, warning.category,
                                     warning.filename, warning.lineno))
    return int(result.testsRun != 1 or bool(result.skipped)
               or not result.wasSuccessful() or bool(leaks))


if __name__ == "__main__":
    raise SystemExit(main())

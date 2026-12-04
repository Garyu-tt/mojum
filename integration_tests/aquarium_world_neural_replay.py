"""Compare installed V2 components with the pinned V1 Aquarium restart fixture."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mojum_compat.neural import PulsePredictor
from mojum_compat.noosphere import LocalNoosphere
from mojum_compat.world_room import Room, advance, initial_state


class AquariumReplayTests(unittest.TestCase):
    def test_shadow_restart(self):
        legacy = Path(__file__).resolve().parents[1] / "legacy" / "src"
        room = Room(4, 4, ((2, 1, .1, 2),))
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "habitat.sqlite"
            for length, total in ((120, 120), (30, 150)):
                result = subprocess.run(
                    [sys.executable, "-P", "-m", "mojum.aquarium", "--db", str(db),
                     "--ticks", str(length), "--neural-mode", "shadow"],
                    env={**os.environ, "PYTHONPATH": str(legacy)},
                    cwd=directory, check=True, capture_output=True, timeout=90,
                )
                checkpoint = json.loads(result.stdout)
                self.assertEqual(checkpoint["tick"], total)
                predictor = PulsePredictor()
                world = initial_state(room, 1.0, 2.0)
                with LocalNoosphere(db, checkpoint["agent_id"], read_only=True) as journal:
                    journal.verify_chain(external_expected_head=checkpoint["journal_head"])
                    for row in journal.iter_events(topic="aquarium.frame", include_nonpublic=True):
                        frame = row["event"]["payload"]
                        self.assertEqual(frame["tick"], world.tick)
                        world, observation = advance(
                            room, world, tick=world.tick + 1, expected_revision=world.revision,
                            **frame["movement_request"],
                        )
                        self.assertEqual(observation, frame["world"])
                        self.assertEqual(predictor.observe(frame["interoception"]),
                                         frame["learning_observer"])
                self.assertEqual(world.tick, total)
                self.assertEqual(world.revision, checkpoint["world_revision"])
                self.assertEqual(predictor.snapshot(), checkpoint["neural_state"])


if __name__ == "__main__":
    unittest.main()

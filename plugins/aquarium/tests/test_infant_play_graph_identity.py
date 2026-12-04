"""Standalone play sessions execute the graph recorded by their journal."""
from importlib.resources import files
import json
from pathlib import Path
import tempfile
import unittest

from mojum_aquarium.infant_play import InfantPlay
from mojum_aquarium.sensory_curiosity_lab import SensoryPlay


class PlayGraphIdentityTests(unittest.TestCase):
    def test_editing_inspected_graph_preserves_frames_and_cold_restart(self):
        resource = files("mojum_aquarium").joinpath("data", "first_loop.json")
        for play in (InfantPlay, SensoryPlay):
            with self.subTest(play=play.__name__), tempfile.TemporaryDirectory() as folder:
                graph = json.loads(resource.read_text(encoding="utf-8"))
                path = Path(folder) / "live.sqlite"
                control_path = Path(folder) / "control.sqlite"
                with play(path, graph, dt_ns=500_000_000) as live, play(
                    control_path, graph, dt_ns=500_000_000
                ) as control:
                    inspected = live.graph
                    seed = next(n for n in inspected["nodes"] if n["kind"] == "genesis.seed")
                    seed["config"]["bpm"] = 120
                    for _ in range(4):
                        self.assertEqual(live.step(), control.step())
                    self.assertEqual(live.graph, graph)
                    expected = control.checkpoint()
                    self.assertEqual(live.checkpoint(), expected)
                with play(path, graph, dt_ns=500_000_000) as reopened:
                    self.assertEqual(reopened.checkpoint(), expected)


if __name__ == "__main__":
    unittest.main()

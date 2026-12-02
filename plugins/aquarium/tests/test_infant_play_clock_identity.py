"""Standalone play runners keep the virtual clock recorded at bootstrap."""

import json
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from mojum_aquarium.infant_play import InfantPlay
from mojum_aquarium.sensory_curiosity_lab import SensoryPlay


class PlayClockTests(unittest.TestCase):
    def test_bootstrap_clock_survives_public_access_and_cold_replay(self):
        graph = json.loads(files("mojum_aquarium").joinpath(
            "data", "first_loop.json").read_text(encoding="utf-8"))
        dt_ns = 7_000_000
        for runner in (InfantPlay, SensoryPlay):
            with self.subTest(runner=runner.__name__), TemporaryDirectory() as directory:
                path = Path(directory) / "live.db"
                control_path = Path(directory) / "control.db"
                with runner(control_path, graph, dt_ns=dt_ns) as control:
                    with runner(path, graph, dt_ns=dt_ns) as live:
                        self.assertEqual(live.step(), control.step())
                        with self.assertRaises(AttributeError):
                            live.dt_ns = dt_ns * 2
                        self.assertEqual(live.dt_ns, dt_ns)
                        self.assertEqual(live.step(), control.step())
                    with runner(path, graph, dt_ns=dt_ns) as resumed:
                        self.assertEqual(resumed.checkpoint(), control.checkpoint())
                        self.assertEqual(resumed.step(), control.step())

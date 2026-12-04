"""Public standalone bootstrap inspection cannot change journal identity."""

import json
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from mojum_aquarium.infant_play import InfantPlay
from mojum_aquarium.sensory_curiosity_lab import SensoryPlay


class PlayManifestTests(unittest.TestCase):
    def test_detached_bootstrap_view_preserves_checkpoint_and_reopen(self):
        graph = json.loads(files("mojum_aquarium").joinpath(
            "data", "first_loop.json").read_text(encoding="utf-8"))
        for runner, nested in ((InfantPlay, "room"), (SensoryPlay, "scene")):
            with self.subTest(runner=runner.__name__), TemporaryDirectory() as directory:
                db = Path(directory) / "fixture.sqlite"
                with runner(db, graph, dt_ns=7_000_000) as play:
                    play.step()
                    manifest = play.manifest
                    before = play.checkpoint()
                    view = play.manifest
                    view["goal"] = "inspection"
                    view[nested]["inspection"] = True
                    self.assertEqual(play.manifest, manifest)
                    self.assertEqual(play.checkpoint(), before)
                    play.step()
                    after = play.checkpoint()
                with runner(db, graph, dt_ns=7_000_000) as replay:
                    self.assertEqual(replay.manifest, manifest)
                    self.assertEqual(replay.checkpoint(), after)


if __name__ == "__main__":
    unittest.main()

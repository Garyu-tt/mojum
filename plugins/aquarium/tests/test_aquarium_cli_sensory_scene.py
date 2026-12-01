"""Installed Aquarium CLI/API compatibility for explicit synthetic toy scenes.

The frozen V1 foreground-host/export interoperability cases require providers
not yet migrated to V2. This suite preserves the standalone CLI/API cases.
"""

from contextlib import closing
from importlib.resources import files
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from mojum_aquarium.aquarium import Aquarium, load_cli_room
from mojum_aquarium.sensory_play import ToyScene


DATA = files("mojum_aquarium").joinpath("data")
SEED = json.loads(DATA.joinpath("genesis_seed.json").read_text("utf-8"))
GRAPH = json.loads(DATA.joinpath("first_loop.json").read_text("utf-8"))


class AquariumCliSensorySceneTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def run_module(self, module, *args):
        return subprocess.run(
            [sys.executable, "-I", "-m", "mojum_aquarium." + module, *map(str, args)],
            cwd=self.root, capture_output=True, timeout=20,
        )

    def success(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        return json.loads(result.stdout)

    def inventory(self):
        return {path.name: (path.read_bytes(), path.stat().st_mode,
                            path.stat().st_mtime_ns)
                for path in self.root.iterdir() if path.is_file()}

    def quiescent(self, path):
        # Byte/mtime assertions concern closed standalone files. SQLite's
        # live-WAL coordination semantics are not a filesystem snapshot claim.
        with closing(sqlite3.connect(path)) as connection:
            self.assertEqual(connection.execute("PRAGMA journal_mode=DELETE").fetchone(),
                             ("delete",))

    def reject_unchanged(self, path, *args, diagnostic=None):
        before = self.inventory()
        result = self.run_module("aquarium", "--db", path, *args)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertNotIn(b"Traceback", result.stderr)
        if diagnostic is not None:
            self.assertIn(diagnostic.encode("ascii"), result.stderr)
        self.assertEqual(self.inventory(), before)

    def profile(self, label, width, sensory, neural="disabled", brain="placeholder"):
        room_file = self.root / (label + ".json")
        room_file.write_text(json.dumps({
            "schema": "mojum.world.point-room-draft/1", "width": width, "height": 4,
            "obstacles": [[2, 1, 0.1, 2]], "start": [1, 2],
        }), encoding="utf-8")
        temporal = "range_guided" if sensory == "toy_probe" else "none"
        flags = ("--room-file", room_file, "--motor-mode", "developmental_fixture",
                 "--sensory-mode", sensory, "--neural-mode", neural,
                 "--temporal-mode", temporal, "--brain-mode", brain)
        room, start = load_cli_room(room_file, "developmental_fixture")
        options = dict(room=room, start=start, motor_mode="developmental_fixture",
                       sensory_mode=sensory, neural_mode=neural, brain_mode=brain,
                       temporal_mode=temporal,
                       sensory_scene=ToyScene(width=room.width, height=room.height, toys=()))
        return flags, options

    def test_new_authored_empty_scene_can_resume_in_api(self):
        for width, sensory in ((4, "toy_probe"), (5, "toy_probe_v2")):
            with self.subTest(width=width, sensory=sensory):
                flags, options = self.profile(f"birth-{width}", width, sensory)
                db = self.root / f"birth-{width}.sqlite3"
                born = self.success(self.run_module(
                    "aquarium", "--db", db, *flags, "--sensory-scene", "empty", "--ticks", 2))
                self.assertEqual((born["tick"], born["stored_events"]), (2, 3))
                with Aquarium(db, SEED, GRAPH, read_only=True, **options) as aquarium:
                    self.assertEqual(aquarium.checkpoint()["journal_head"], born["journal_head"])
                    self.assertEqual(aquarium.sensory_bridge.scene.toys, ())
                with Aquarium(db, SEED, GRAPH, external_expected_head=born["journal_head"],
                              **options) as aquarium:
                    self.assertEqual(aquarium.tick, 2)
                    aquarium.step()
                    self.assertEqual((aquarium.tick, aquarium.stored_events), (3, 4))

    def test_default_selector_keeps_legacy_journal_hashes(self):
        profiles = (("scripted", "none"), ("developmental_fixture", "toy_probe"),
                    ("developmental_fixture", "toy_probe_v2"), ("local_cell_v4", "none"),
                    ("local_cell_v4", "toy_probe_v2"))
        for index, (motor, sensory) in enumerate(profiles):
            with self.subTest(motor=motor, sensory=sensory):
                flags = ("--motor-mode", motor, "--sensory-mode", sensory,
                         "--neural-mode", "disabled", "--ticks", 2)
                legacy = self.root / f"legacy-{index}.sqlite3"
                explicit = self.root / f"default-{index}.sqlite3"
                for _ in range(2):
                    omitted = self.success(self.run_module("aquarium", "--db", legacy, *flags))
                    selected = self.success(self.run_module(
                        "aquarium", "--db", explicit, *flags, "--sensory-scene", "default"))
                    self.assertEqual(selected, omitted)

    def test_invalid_selectors_do_not_adopt_or_mutate_sources(self):
        for kind in ("missing", "empty", "foreign", "valid"):
            with self.subTest(kind=kind):
                db = self.root / (kind + ".sqlite3")
                if kind == "empty":
                    db.touch()
                elif kind == "foreign":
                    with closing(sqlite3.connect(db)) as connection:
                        connection.execute("CREATE TABLE user_notes (note TEXT)")
                        connection.commit()
                elif kind == "valid":
                    with Aquarium(db, SEED, GRAPH, neural_mode="disabled") as aquarium:
                        aquarium.step()
                    self.quiescent(db)
                self.reject_unchanged(db, "--ticks", 0, "--sensory-scene", "empty",
                                      diagnostic="empty requires toy_probe or toy_probe_v2")
                self.reject_unchanged(db, "--ticks", 1, "--sensory-scene", "infer",
                                      diagnostic="invalid choice")

    def test_wrong_scene_and_anchor_preserve_existing_history(self):
        for width in (4, 5):
            flags, options = self.profile(f"refusal-{width}", width, "toy_probe_v2")
            db = self.root / f"refusal-{width}.sqlite3"
            with Aquarium(db, SEED, GRAPH, **options) as aquarium:
                aquarium.step()
            self.quiescent(db)
            for ticks in (0, 1):
                with self.subTest(width=width, ticks=ticks):
                    for selector in ((), ("--sensory-scene", "default")):
                        self.reject_unchanged(db, *flags, *selector, "--ticks", ticks)
                    self.reject_unchanged(db, *flags, "--sensory-scene", "empty", "--ticks", ticks,
                                          "--expected-head", "0" * 64)
        default = self.root / "actual-default.sqlite3"
        with Aquarium(default, SEED, GRAPH, neural_mode="disabled",
                      motor_mode="developmental_fixture", sensory_mode="toy_probe") as aquarium:
            aquarium.step()
        self.quiescent(default)
        self.reject_unchanged(default, "--neural-mode", "disabled",
                              "--motor-mode", "developmental_fixture", "--sensory-mode", "toy_probe",
                              "--sensory-scene", "empty", "--ticks", 1, diagnostic="mode mismatch")

    def test_empty_builtin_v4_scene_keeps_its_canonical_profile(self):
        db = self.root / "v4-empty.sqlite3"
        reference = self.root / "v4-reference.sqlite3"
        with Aquarium(reference, SEED, GRAPH, neural_mode="disabled", motor_mode="local_cell_v4",
                      sensory_mode="toy_probe_v2", sensory_scene=ToyScene(toys=())) as aquarium:
            aquarium.step()
            aquarium.step()
            expected = aquarium.checkpoint()
        result = self.success(self.run_module(
            "aquarium", "--db", db, "--motor-mode", "local_cell_v4", "--sensory-mode", "toy_probe_v2",
            "--sensory-scene", "empty", "--neural-mode", "disabled", "--ticks", 2))
        self.assertEqual({key: result[key] for key in expected}, expected)
        self.assertEqual(result["stored_events"], 3)
        self.quiescent(db)
        flags, _ = self.profile("unsupported-v4-room", 4, "toy_probe_v2")
        self.reject_unchanged(db, *flags, "--motor-mode", "local_cell_v4", "--sensory-scene", "empty",
                              "--ticks", 0, diagnostic="incompatible with fixed-geometry local-cell modes")


if __name__ == "__main__":
    unittest.main()

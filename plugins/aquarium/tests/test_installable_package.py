"""Archived installation contracts adapted to the V2 split wheelhouse."""
import hashlib
from importlib import metadata
from importlib.resources import files
import json
import os
from pathlib import Path
import subprocess
import sysconfig
import tempfile
import unittest

from mojum.genesis import validate_seed
from mojum_aquarium.aquarium import PORTS
from mojum_core.graph import validate


DATA = files("mojum_aquarium").joinpath("data")
# Canonical JSON digests of the frozen V1 example fixtures at 074b14c.
# Compare JSON content so that platform newline conversion is immaterial.
V1_FIXTURE_DIGESTS = {
    "first_loop.json": "2eaabb70c47895a9dc72e020c0412025ee4eb8b79e9b1f048133857a6b5e65d2",
    "genesis_seed.json": "ed27521e4bbffa9b8d2fdf4bca8ec06096c9a0b621e9af88fa37248547773088",
    "school_catalog_r01.json": "56501c494e4cd22ba8e83575df872324837693ee4529a2a57c4df8ef4130317f",
}


class InstallableAquariumTests(unittest.TestCase):
    def test_package_resources_are_valid_and_match_frozen_fixtures(self):
        packaged = {}
        for name, expected in V1_FIXTURE_DIGESTS.items():
            with self.subTest(name=name):
                fixture = json.loads(DATA.joinpath(name).read_text(encoding="utf-8"))
                wire = json.dumps(fixture, sort_keys=True, ensure_ascii=False,
                                  separators=(",", ":"), allow_nan=False).encode("utf-8")
                self.assertEqual(hashlib.sha256(wire).hexdigest(), expected)
                packaged[name] = fixture
        validate(packaged["first_loop.json"], ports=PORTS)
        validate_seed(packaged["genesis_seed.json"])
        core_graph = files("mojum_compat").joinpath("data", "first_loop.json")
        self.assertEqual(json.loads(core_graph.read_text(encoding="utf-8")),
                         packaged["first_loop.json"])

        # The frozen observers are standalone HTML artifacts. Normalize
        # platform checkout line endings when comparing the installed content.
        for name, digest in (
                ("infant_observer.html", "16e514bfeb4e6e7f07116d0a94fa98428ce864da091a4b9533b7cc1e2845d53c"),
                ("sensory_observer.html", "94874d8d9e093b4e7605163d2b476eee660021e9b87db1d8a65ec12064038758")):
            with self.subTest(name=name):
                observer = DATA.joinpath(name).read_text(encoding="utf-8")
                self.assertEqual(hashlib.sha256(observer.encode("utf-8")).hexdigest(), digest)

    def test_packaged_vrm_projector_matches_core_bytes(self):
        core_projector = files("mojum_compat").joinpath("data", "vrm_pose_projector.mjs")
        aquarium_projector = DATA.joinpath("vrm_pose_projector.mjs")
        self.assertEqual(aquarium_projector.read_bytes(), core_projector.read_bytes())

    def test_package_metadata_and_console_scripts_are_declared(self):
        contracts = (
            ("mojum-core", "2.0.0a0", set(), {
                "mojum-fixture": "mojum_compat.fixture_cli:main",
            }, {"mojum_compat/data/first_loop.json"}),
            ("mojum-aquarium", "2.0.0a0",
             {"mojum-core==2.0.0a0", "mojum-genesis-ledger==0.1.0"}, {
                 "mojum-aquarium": "mojum_aquarium.aquarium:main",
                 "mojum-aquarium-inspect": "mojum_aquarium.aquarium_wire:main",
                 "mojum-aquarium-wire": "mojum_aquarium.aquarium_wire:main",
                 "mojum-aquarium-mobility": "mojum_aquarium.motor_mobility:main",
                 "mojum-motor-mobility": "mojum_aquarium.motor_mobility:main",
                 "mojum-motor-play-v2": "mojum_aquarium.motor_play_v2_eval:main",
                 "mojum-rigid-cloth-benchmark": "mojum_aquarium.rigid_cloth_benchmark:main",
                 "mojum-school": "mojum_aquarium.school:main",
                 "mojum-school-verify": "mojum_aquarium.school_verify:main",
             }, {"mojum_aquarium/data/first_loop.json",
                 "mojum_aquarium/data/genesis_seed.json",
                 "mojum_aquarium/data/aquarium_trace_viewer.html",
                 "mojum_aquarium/data/room_designer.html",
                 "mojum_aquarium/data/infant_observer.html",
                 "mojum_aquarium/data/sensory_observer.html",
                 "mojum_aquarium/data/school_catalog_r01.json"}),
            ("mojum-genesis-ledger", "0.1.0", set(), {}, set()),
        )
        for name, version, requirements, scripts, resources in contracts:
            with self.subTest(distribution=name):
                dist = metadata.distribution(name)
                self.assertEqual(dist.metadata["Name"], name)
                self.assertEqual(dist.version, version)
                self.assertEqual(dist.metadata["Requires-Python"], ">=3.11")
                self.assertEqual(set(dist.requires or ()), requirements)
                entry_points = {entry.name: entry.value for entry in dist.entry_points
                                if entry.group == "console_scripts"}
                for script, target in scripts.items():
                    self.assertEqual(entry_points[script], target)
                self.assertLessEqual(resources, {path.as_posix() for path in dist.files})

    def run_aquarium(self, directory, journal, ticks, *options, encoding="utf-8"):
        launcher = Path(sysconfig.get_path("scripts")) / (
            "mojum-aquarium.exe" if os.name == "nt" else "mojum-aquarium")
        environment = {key: value for key, value in os.environ.items()
                       if not key.upper().startswith("PYTHON")}
        environment["PYTHONNOUSERSITE"] = "1"
        environment["PYTHONIOENCODING"] = encoding + ":strict"
        return subprocess.run(
            [str(launcher), "--db", str(journal), "--neural-mode", "disabled",
             "--ticks", str(ticks), *map(str, options)],
            cwd=directory, env=environment, capture_output=True,
            encoding=encoding, timeout=60,
        )

    def receipt(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_cli_defaults_start_and_resume_outside_repository(self):
        with tempfile.TemporaryDirectory() as folder:
            journal = Path(folder) / "dante-fixture.sqlite3"
            first = self.receipt(self.run_aquarium(folder, journal, 2))
            second = self.receipt(self.run_aquarium(folder, journal, 1))
            self.assertEqual((first["tick"], first["stored_events"]), (2, 3))
            self.assertEqual((second["tick"], second["stored_events"]), (3, 4))
            self.assertEqual(first["status"], "SYNTHETIC_PLACEHOLDER_NOT_NEURAL_OR_MUJOCO")
            self.assertTrue(journal.is_file())
            self.assertEqual(self.receipt(self.run_aquarium(folder, journal, 0)), second)

    def test_cli_uses_selected_genome_identity_on_start_and_resume(self):
        seed = json.loads(DATA.joinpath("genesis_seed.json").read_text(encoding="utf-8"))
        seed["genome_id"] = "portable-fixture-\u661f"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            genome = root / "custom-seed.json"
            genome.write_text(json.dumps(seed), encoding="utf-8")
            journal = root / "custom.sqlite3"

            def run(ticks, *options):
                return self.run_aquarium(folder, journal, ticks, *options, encoding="cp1251")

            first = self.receipt(run(2, "--genome", genome))
            resumed = self.receipt(run(1, "--genome", genome))
            self.assertEqual(first["agent_id"], seed["genome_id"])
            self.assertEqual((first["tick"], first["stored_events"]), (2, 3))
            self.assertEqual(resumed["agent_id"], first["agent_id"])
            self.assertEqual((resumed["tick"], resumed["stored_events"]), (3, 4))

            default_genome = run(1)
            self.assertNotEqual(default_genome.returncode, 0)
            self.assertEqual(default_genome.stdout, "")
            self.assertIn("database schema or agent owner does not match", default_genome.stderr)
            self.assertEqual(self.receipt(run(0, "--genome", genome)), resumed)


if __name__ == "__main__":
    unittest.main()

"""Installed fixture runner reports an unsupported executor config as input error."""
import json
from pathlib import Path
from importlib.resources import files
import subprocess
import sys
import tempfile
import unittest


GRAPH = files("mojum_compat").joinpath("data", "first_loop.json")


class FixtureCliRuntimeTests(unittest.TestCase):
    def test_packaged_default_and_replay_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            command = [sys.executable, "-I", "-m", "mojum_compat.fixture_cli"]
            report = subprocess.run(
                [*command, "--ticks", "2"], cwd=directory,
                capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(report.returncode, 0, report.stderr)
            self.assertEqual(json.loads(report.stdout)["tick"], 2)
            rejected = subprocess.run(
                [*command, "--ticks", "10001"], cwd=directory,
                capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(rejected.returncode, 2, rejected.stderr)
            self.assertEqual(rejected.stdout, "")
            self.assertIn("ticks must be 1..10000", rejected.stderr)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_invalid_executor_configuration_is_a_usage_error(self):
        cases = (
            ("genesis.seed", "bpm", 12, "Genome bpm must be an integer in [30,180]"),
            ("world.room", "light", "unknown", "Invalid world.room light fixture"),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "custom graph.json"
            for kind, field, value, diagnostic in cases:
                with self.subTest(kind=kind):
                    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
                    node = next(node for node in graph["nodes"] if node["kind"] == kind)
                    node["config"][field] = value
                    path.write_text(json.dumps(graph), encoding="utf-8")
                    result = subprocess.run(
                        [sys.executable, "-I", "-m", "mojum_compat.fixture_cli", str(path), "--ticks", "1"],
                        cwd=directory, capture_output=True, text=True, timeout=20,
                    )
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertIn(diagnostic, result.stderr)
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()

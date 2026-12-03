"""Installed fixture runner reports an unsupported executor config as input error."""
import contextlib
import io
import json
import os
from pathlib import Path
from importlib.resources import files
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from mojum_compat import fixture_cli


GRAPH = files("mojum_compat").joinpath("data", "first_loop.json")


class FixtureCliRuntimeTests(unittest.TestCase):
    def cli(self, directory, *arguments):
        command = [sys.executable]
        environment = os.environ.copy()
        if sys.flags.isolated:
            command.append("-I")
        else:
            environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        return subprocess.run(
            [*command, "-m", "mojum_compat.fixture_cli", *arguments],
            cwd=directory, env=environment, capture_output=True, text=True, timeout=20,
        )

    def test_packaged_default_and_replay_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            report = self.cli(directory, "--ticks", "2")
            self.assertEqual(report.returncode, 0, report.stderr)
            self.assertEqual(json.loads(report.stdout)["tick"], 2)
            rejected = self.cli(directory, "--ticks", "10001")
            self.assertEqual(rejected.returncode, 2, rejected.stderr)
            self.assertEqual(rejected.stdout, "")
            self.assertIn("ticks must be 1..10000", rejected.stderr)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_packaged_zip_fixture_runs_without_a_writable_temp_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            expected = self.cli(directory, "--ticks", "2")
            self.assertEqual(expected.returncode, 0, expected.stderr)
            archive = Path(directory) / "core.zip"
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
                bundle.writestr("mojum_compat/data/first_loop.json", GRAPH.read_bytes())
            with zipfile.ZipFile(archive) as bundle:
                package = zipfile.Path(bundle, "mojum_compat/")
                output = io.StringIO()
                with patch.object(fixture_cli, "files", return_value=package), \
                        patch("tempfile.mkstemp", side_effect=PermissionError), \
                        contextlib.redirect_stdout(output):
                    fixture_cli.main(["--ticks", "2"])
            self.assertEqual(json.loads(output.getvalue()), json.loads(expected.stdout))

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
                    result = self.cli(directory, str(path), "--ticks", "1")
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertIn(diagnostic, result.stderr)
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()

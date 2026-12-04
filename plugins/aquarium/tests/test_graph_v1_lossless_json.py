"""Executable graph-v1 must reject non-JSON nested data before hashing or SQLite."""

import copy
import json
import math
import subprocess
import sys
import tempfile
import unittest
from importlib.resources import files
from pathlib import Path

from mojum_core.graph import GraphError, load_graph, validate
from mojum_compat.legacy_sim import LegacySimulation as Simulation, PORTS, digest


FIXTURE = json.loads(files("mojum_aquarium").joinpath("data", "first_loop.json").read_text(encoding="utf-8"))


class GraphV1LosslessWireTests(unittest.TestCase):
    def test_nested_noncanonical_values_fail_closed_as_graph_error(self):
        cases = {
            "unpaired_surrogate_purpose": ("notes", "purpose", "\ud800"),
            "unpaired_surrogate_config": ("config", "extra", "\udfff"),
            "nan": ("config", "extra", math.nan),
            "infinity": ("config", "extra", math.inf),
            "tuple_coerces_to_list": ("notes", "extra", (1, 2)),
            "set_is_not_json": ("notes", "extra", {1, 2}),
            "integer_dict_key_coerces_to_string": ("notes", "extra", {1: "value"}),
            "mixed_keys_not_sortable": ("notes", "extra", {"1": "a", 1: "b"}),
        }
        for name, (field, key, value) in cases.items():
            with self.subTest(case=name):
                graph = copy.deepcopy(FIXTURE)
                graph["nodes"][0][field][key] = value
                with self.assertRaisesRegex(GraphError, "lossless UTF-8 JSON"):
                    validate(graph, ports=PORTS)
                with self.assertRaises(GraphError):
                    Simulation(graph)

    def test_nested_cycles_fail_closed_without_recursion_error(self):
        graph = copy.deepcopy(FIXTURE)
        loop = {}
        loop["self"] = loop
        graph["nodes"][0]["notes"]["loop"] = loop
        with self.assertRaisesRegex(GraphError, "lossless UTF-8 JSON"):
            validate(graph, ports=PORTS)

    def test_valid_nested_unicode_remains_executable_and_stable(self):
        graph = copy.deepcopy(FIXTURE)
        graph["nodes"][0]["notes"]["localization"] = {
            "ru": "аквариум", "emoji": ["🐠", "🎨"], "nest": {"ok": True}
        }
        expected = digest(graph)
        nodes, _, order = validate(graph, ports=PORTS)
        self.assertEqual(len(nodes), len(order))
        sim = Simulation(graph)
        self.assertEqual(sim.snapshot()["state"]["graph_sha256"], expected)
        self.assertEqual(len(sim.step()), len(FIXTURE["nodes"]))
        self.assertEqual(graph["nodes"][0]["notes"]["localization"]["ru"], "аквариум")

    def test_loader_rejects_nonfinite_json_numbers(self):
        raw = json.dumps(FIXTURE)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "invalid.json"
            for token in ("NaN", "Infinity", "-Infinity", "1e999", "-1e999"):
                with self.subTest(token=token):
                    path.write_text(raw.replace('"bpm": 60', f'"bpm": {token}'), encoding="utf-8")
                    with self.assertRaisesRegex(GraphError, "graph JSON numeric constant|finite float"):
                        load_graph(path)

    def test_both_clis_reject_duplicate_members_before_execution(self):
        wire = json.dumps(FIXTURE)
        cases = {
            "schema": wire.replace('"schema":', '"schema": "mechanicus.universal-graph/2", "schema":', 1),
            "bpm": wire.replace('"bpm":', '"bpm": 120, "bpm":', 1),
        }
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            graph = root / "duplicate.json"
            journal = root / "should-not-exist.sqlite3"
            for key, ambiguous_json in cases.items():
                self.assertNotEqual(wire, ambiguous_json)
                graph.write_text(ambiguous_json, encoding="utf-8")
                for module in ("mojum_aquarium.aquarium", "mojum_aquarium.portable_host"):
                    with self.subTest(key=key, module=module):
                        result = subprocess.run(
                            [sys.executable, "-I", "-m", module, "--graph", str(graph),
                             "--db", str(journal), "--ticks", "1"],
                            cwd=root, capture_output=True, text=True, timeout=20,
                        )
                        self.assertEqual(result.returncode, 2, result.stderr)
                        self.assertIn(f"Duplicate graph JSON key: {key!r}", result.stderr)
                        self.assertNotIn("Traceback", result.stderr)
                        self.assertEqual(result.stdout, "")
                        self.assertFalse(journal.exists())
                        self.assertEqual(set(root.iterdir()), {graph})

    def test_int_over_parser_limit_does_not_create_private_journal(self):
        raw = json.dumps(FIXTURE).replace('"bpm": 60', '"bpm": ' + "1" * 641)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "invalid.json"
            db = root / "should-not-exist.sqlite3"
            path.write_text(raw, encoding="utf-8")
            process = subprocess.run(
                [sys.executable, "-I", "-X", "int_max_str_digits=640", "-m", "mojum_aquarium.aquarium",
                 "--graph", str(path), "--db", str(db), "--ticks", "1"],
                cwd=root, capture_output=True, text=True, check=False,
            )
            self.assertEqual(process.returncode, 2, process.stderr)
            self.assertIn("Malformed graph JSON", process.stderr)
            self.assertNotIn("Traceback", process.stderr)
            self.assertFalse(db.exists())

    def test_ascii_escaped_surrogate_cli_does_not_create_private_journal(self):
        # JSON can spell a lone surrogate with ASCII escapes, but the decoded
        # Python string cannot be losslessly encoded in the canonical UTF-8 wire.
        graph = copy.deepcopy(FIXTURE)
        graph["nodes"][0]["notes"]["purpose"] = "\ud800"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "invalid.json"
            db = root / "should-not-exist.sqlite3"
            path.write_text(json.dumps(graph, ensure_ascii=True), encoding="utf-8")
            process = subprocess.run(
                [sys.executable, "-I", "-m", "mojum_aquarium.aquarium",
                 "--graph", str(path), "--db", str(db), "--ticks", "1"],
                cwd=root, capture_output=True, text=True, check=False,
            )
            self.assertEqual(process.returncode, 2, process.stderr)
            self.assertIn("lossless UTF-8 JSON", process.stderr)
            self.assertFalse(db.exists())
            self.assertEqual(process.stdout, "")


if __name__ == "__main__":
    unittest.main()

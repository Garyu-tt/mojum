"""An Aquarium must admit its executable graph before touching its journal."""

from contextlib import closing
import copy
import json
from importlib.resources import files
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from mojum_aquarium.aquarium import Aquarium, AquariumError
from mojum.genesis import ACQUISITION_SCHEMA
from mojum_core.graph import GraphError, validate
from mojum_compat.legacy_sim import PORTS, digest


DATA = files("mojum_aquarium").joinpath("data")
SEED = json.loads(DATA.joinpath("genesis_seed.json").read_text(encoding="utf-8"))
GRAPH = json.loads(DATA.joinpath("first_loop.json").read_text(encoding="utf-8"))


class AquariumGraphExecutionAdmissionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def graph_with_light(self, light):
        graph = copy.deepcopy(GRAPH)
        next(node for node in graph["nodes"]
             if node["kind"] == "world.room")["config"]["light"] = light
        # The failure belongs to execution, not graph topology/JSON admission.
        validate(graph, ports=PORTS)
        return graph

    def prepare(self, kind, directory):
        directory.mkdir()
        path = directory / "journal.sqlite3"
        if kind == "empty":
            path.touch()
        elif kind == "unrelated":
            with closing(sqlite3.connect(path)) as connection:
                with connection:
                    connection.execute("CREATE TABLE user_notes (note TEXT)")
                    connection.execute("INSERT INTO user_notes VALUES ('keep this')")
        elif kind == "valid":
            with Aquarium(path, SEED, GRAPH) as aquarium:
                aquarium.step()
        return path

    def files(self, directory):
        return {path.name: (path.read_bytes(), path.stat().st_mode,
                            path.stat().st_mtime_ns)
                for path in directory.iterdir()}

    def test_api_rejects_unexecutable_graph_before_any_journal_change(self):
        graph = self.graph_with_light("not-a-light")
        for kind in ("absent", "empty", "unrelated", "valid"):
            with self.subTest(kind=kind):
                directory = self.root / kind
                path = self.prepare(kind, directory)
                before = self.files(directory)
                with self.assertRaisesRegex(AquariumError, "graph cannot execute"):
                    with Aquarium(path, SEED, graph):
                        pass
                self.assertEqual(self.files(directory), before)

    def test_other_json_light_values_cannot_initialize_a_journal(self):
        for index, light in enumerate((None, True, 1, [], {})):
            with self.subTest(light=light):
                path = self.root / f"invalid-{index}.sqlite3"
                with self.assertRaisesRegex(AquariumError, "graph cannot execute"):
                    with Aquarium(path, SEED, self.graph_with_light(light)):
                        pass
                self.assertFalse(path.exists())

    def test_cli_zero_and_positive_ticks_fail_cleanly_without_writes(self):
        graph_file = self.root / "invalid-graph.json"
        graph_file.write_text(json.dumps(self.graph_with_light("not-a-light")),
                              encoding="utf-8")
        for kind in ("absent", "empty", "unrelated", "valid"):
            for ticks in (0, 1):
                with self.subTest(kind=kind, ticks=ticks):
                    directory = self.root / f"{kind}-{ticks}"
                    path = self.prepare(kind, directory)
                    before = self.files(directory)
                    result = subprocess.run(
                        [sys.executable, "-I", "-m", "mojum_aquarium.aquarium", "--db", str(path),
                         "--graph", str(graph_file), "--ticks", str(ticks)],
                        capture_output=True, text=True, encoding="utf-8", timeout=10,
                        cwd=self.root,
                    )
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("graph cannot execute", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertEqual(self.files(directory), before)

    def test_valid_lights_and_virtual_intervals_start_at_the_first_real_tick(self):
        for light in ("dark", "dim", "bright", "default"):
            graph = self.graph_with_light("dim" if light == "default" else light)
            if light == "default":
                next(node for node in graph["nodes"]
                     if node["kind"] == "world.room")["config"].pop("light")
            for dt_ns in (1_000, 10_000_000, 1_000_000_000):
                with self.subTest(light=light, dt_ns=dt_ns):
                    path = self.root / f"{light}-{dt_ns}.sqlite3"
                    with Aquarium(path, SEED, graph, dt_ns=dt_ns) as aquarium:
                        self.assertEqual(aquarium.tick, 0)
                        self.assertEqual(aquarium.world.tick, 0)
                        self.assertEqual(aquarium.stored_events, 1)
                        frame = aquarium.step()
                        self.assertEqual(frame["tick"], 0)
                        self.assertEqual(frame["time_ns"], 0)
                        self.assertEqual(frame["brain"]["world_light"],
                                         "dim" if light == "default" else light)
                        expected = aquarium.checkpoint()
                    with Aquarium(path, SEED, graph, dt_ns=dt_ns) as reopened:
                        self.assertEqual(reopened.checkpoint(), expected)
                        self.assertEqual(reopened.step()["time_ns"], dt_ns)

    def test_genesis_binding_keeps_raw_bpm_override_and_future_acquisitions(self):
        graph = copy.deepcopy(GRAPH)
        next(node for node in graph["nodes"]
             if node["kind"] == "genesis.seed")["config"]["bpm"] = "overridden"
        original = copy.deepcopy(graph)
        path = self.root / "bound.sqlite3"
        with Aquarium(path, SEED, graph) as aquarium:
            self.assertEqual(aquarium.stored_events, 1)
            self.assertEqual(aquarium.tick, 0)
            self.assertEqual(aquarium.step()["phenotype"]["parameters"]["heartbeat_bpm"], 60)
            aquarium.acquire({
                "schema": ACQUISITION_SCHEMA, "event_id": "future-bpm",
                "genome_id": SEED["genome_id"], "gene": "heartbeat_bpm", "delta": 30,
                "valid_from_tick": 2, "observed_at_ns": 0, "recorded_at_ns": 10_000_000,
                "source": "synthetic-execution-test", "evidence": "fixture only",
            })
            self.assertEqual(aquarium.step()["phenotype"]["parameters"]["heartbeat_bpm"], 60)
            self.assertEqual(aquarium.step()["phenotype"]["parameters"]["heartbeat_bpm"], 90)
            expected = aquarium.checkpoint()
        self.assertEqual(graph, original)
        with Aquarium(path, SEED, graph) as reopened:
            self.assertEqual(reopened.checkpoint(), expected)
            self.assertEqual(reopened.step()["phenotype"]["parameters"]["heartbeat_bpm"], 90)

    def test_graph_reader_and_caller_cannot_change_pinned_execution(self):
        original = self.graph_with_light("dark")
        original["revision"] = "custom-pinned-light"
        caller = copy.deepcopy(original)
        path = self.root / "pinned.sqlite3"
        control_path = self.root / "control.sqlite3"
        with Aquarium(control_path, SEED, original) as control, \
                Aquarium(path, SEED, caller) as aquarium:
            self.assertEqual(aquarium.graph_sha256, digest(original))
            self.assertEqual(aquarium.step(), control.step())
            # Neither the original caller-owned input nor the exposed graph
            # can change the configuration used by subsequent frames.
            next(node for node in caller["nodes"]
                 if node["kind"] == "world.room")["config"]["light"] = "dim"
            inspected = aquarium.graph
            next(node for node in inspected["nodes"]
                 if node["kind"] == "world.room")["config"]["light"] = "bright"
            inspected["revision"] = "uncommitted-light-change"
            self.assertNotEqual(digest(caller), digest(original))
            self.assertNotEqual(digest(inspected), digest(original))
            frame = aquarium.step()
            self.assertEqual(frame["brain"]["world_light"], "dark")
            self.assertEqual(frame, control.step())
            self.assertEqual(aquarium.graph, original)
            self.assertEqual(aquarium.graph_sha256, digest(original))
            with self.assertRaises(AttributeError):
                aquarium.graph = inspected
            expected = aquarium.checkpoint()
            self.assertEqual(expected, control.checkpoint())
            continuation = control.step()
            continued = control.checkpoint()
        with Aquarium(path, SEED, original,
                      external_expected_head=expected["journal_head"]) as reopened:
            self.assertEqual(reopened.checkpoint(), expected)
            self.assertEqual(reopened.step(), continuation)
            self.assertEqual(reopened.checkpoint(), continued)

    def test_configuration_views_preserve_manifest_identity_and_cold_continuation(self):
        for motor_mode in ("scripted", "local_cell_v3"):
            with self.subTest(motor_mode=motor_mode):
                options = {"motor_mode": motor_mode}
                caller_seed = copy.deepcopy(SEED)
                path = self.root / f"config-{motor_mode}.sqlite3"
                control_path = self.root / f"control-{motor_mode}.sqlite3"
                with Aquarium(control_path, SEED, GRAPH, **options) as control, \
                        Aquarium(path, caller_seed, GRAPH, **options) as aquarium:
                    self.assertEqual(aquarium.step(), control.step())
                    original_manifest = copy.deepcopy(control.manifest)
                    original_kinds = dict(control.kind_ids)
                    before = aquarium.checkpoint()
                    inspected = aquarium.manifest
                    inspected["room"]["start"][0] = 3.0
                    inspected["developmental_schema"] = "changed-by-reader"
                    aquarium.seed["inherited"]["heartbeat_bpm"] = 90
                    caller_seed["inherited"]["heartbeat_bpm"] = 120
                    aquarium.kind_ids["sensory.interoception"] = "unknown-node"
                    self.assertEqual(aquarium.manifest, original_manifest)
                    self.assertEqual(aquarium.seed, SEED)
                    self.assertEqual(aquarium.kind_ids, original_kinds)
                    self.assertEqual(aquarium.graph_sha256, digest(GRAPH))
                    self.assertEqual(aquarium.checkpoint(), before)
                    for field, value in (("manifest", inspected), ("seed", caller_seed),
                                         ("kind_ids", {}), ("graph_sha256", "0" * 64)):
                        with self.subTest(field=field), self.assertRaises(AttributeError):
                            setattr(aquarium, field, value)
                    self.assertEqual(aquarium.step(), control.step())
                    expected = aquarium.checkpoint()
                    self.assertEqual(expected, control.checkpoint())
                    next_frame = control.step()
                    next_checkpoint = control.checkpoint()
                with Aquarium(path, SEED, GRAPH, **options,
                              external_expected_head=expected["journal_head"]) as reopened:
                    self.assertEqual(reopened.checkpoint(), expected)
                    self.assertEqual(reopened.step(), next_frame)
                    self.assertEqual(reopened.checkpoint(), next_checkpoint)

    def test_non_native_graph_is_rejected_before_copy_or_journal_creation(self):
        class NonNativeGraph(dict):
            def __deepcopy__(self, memo):
                raise AssertionError("non-native graph must not be copied")

        graph = NonNativeGraph(GRAPH)
        path = self.root / "not-native.sqlite3"
        with self.assertRaisesRegex(GraphError, "native root object"):
            Aquarium(path, SEED, graph)
        self.assertFalse(path.exists())

    def test_published_mode_journal_heads_and_cold_replay_remain_unchanged(self):
        # Real three-frame journals captured on accepted main 61c48dcf before
        # this admission change. Disabled neural mode avoids interpreter-specific
        # shadow summation while attesting the complete bootstrap/frame wire.
        cases = (
            ({}, "a43a5a6ce85d96c8e613970c634d29a9beb4c2381baa4836dd765ac3137d8400"),
            ({"motor_mode": "developmental_fixture"},
             "1f64c34b4815a454b5dcc8648658798e86d3e197e137a6715025d816881cf062"),
            ({"motor_mode": "developmental_fixture", "brain_mode": "developmental_controller",
              "sensory_mode": "toy_probe", "temporal_mode": "range_guided"},
             "adf44d54fd99fed031ee7e71fa2cbe5f9e0bcdb9013d2f4ecfa97f0bf0688fe9"),
            ({"motor_mode": "local_cell_v2b"},
             "da2918887d8ce9256ea386a1b2f3f10bd32119e6b120b5004a642e957ff32e33"),
            ({"motor_mode": "local_cell_v3"},
             "fe8489f2d730ce5b926fdb04b1eaf70f8a3d513284ae6a58c9e117852d935dd4"),
            ({"motor_mode": "local_cell_v3_escape"},
             "70b022e7a4ec16d879b86d98544f2a62ea8201e8a57b4b2986847bc5e6aabeb6"),
            ({"motor_mode": "local_cell_v4", "sensory_mode": "toy_probe_v2"},
             "15d88a550e104640253ed20be64f32d2e739d918fa407f197397775df3597ae7"),
        )
        for index, (options, expected_head) in enumerate(cases):
            with self.subTest(options=options):
                path = self.root / f"profile-{index}.sqlite3"
                with Aquarium(path, SEED, GRAPH, neural_mode="disabled", **options) as aquarium:
                    for _ in range(3):
                        aquarium.step()
                    expected = aquarium.checkpoint()
                    self.assertEqual(expected["journal_head"], expected_head)
                    self.assertEqual(aquarium.stored_events, 4)
                with Aquarium(path, SEED, GRAPH, neural_mode="disabled", **options) as reopened:
                    self.assertEqual(reopened.checkpoint(), expected)
                    self.assertEqual(reopened.step()["tick"], 3)
                    continued = reopened.checkpoint()
                with Aquarium(path, SEED, GRAPH, neural_mode="disabled", read_only=True,
                              **options) as readonly:
                    self.assertEqual(readonly.checkpoint(), continued)


if __name__ == "__main__":
    unittest.main()

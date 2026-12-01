"""Cold rollback of real, pinned GENESIS artifacts on a common ledger."""
import json
import unittest

from build_genesis_demo import ROLLBACK_LOCK
from mojum_core.graph import GraphError
from mojum_core.loader import load_registry
from run_genesis_graph import GRAPH, LOCK, plugin_bundle




class GenesisRollback(unittest.TestCase):
    def test_reload_previous_lock_after_upgrade(self):
        graph = json.loads(GRAPH.read_bytes())
        previous_lock = json.loads(ROLLBACK_LOCK.read_bytes())
        previous, = previous_lock["plugins"]
        current_lock = json.loads(LOCK.read_bytes())
        current, = current_lock["plugins"]
        old_bytes = {previous["id"]: plugin_bundle(previous["revision"])}
        new_bytes = {current["id"]: plugin_bundle(current["revision"])}

        before = load_registry(previous_lock, old_bytes)
        original = before.executor(graph)
        expected = [original.step() for _ in range(5)]
        self.assertEqual([s["outputs"]["g"]["phenotype"]["parameters"]["heartbeat_bpm"]
                          for s in expected], [60, 60, 67, 67, 67])

        upgraded = load_registry(current_lock, new_bytes)
        self.assertEqual(upgraded.inventory()[0]["revision"], current["revision"])
        active = upgraded.executor(graph)
        self.assertEqual(active.step(), expected[0])
        with self.assertRaisesRegex(GraphError, "digest mismatch"):
            load_registry(previous_lock, new_bytes)

        restored = load_registry(previous_lock, old_bytes)
        self.assertEqual(restored.inventory()[0]["revision"], previous["revision"])
        replay = restored.executor(graph)
        self.assertEqual([replay.step() for _ in expected], expected)
        self.assertEqual([active.step() for _ in expected[1:]], expected[1:])

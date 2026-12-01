"""Cold rollback of real, pinned GENESIS artifacts on a common ledger."""
import json
import unittest

from mojum_core.graph import GraphError
from mojum_core.loader import load_registry
from run_genesis_graph import GRAPH, LOCK, plugin_bundle


PREVIOUS = {
    "id": "genesis-ledger", "version": "0.1.0",
    "revision": "5b1ba837969eb8bbafd9714ed46701d23bfec130",
    "manifest_sha256": "079a717419c69637978b5212d79188e1bf8c235a8f7b3500f00810e65bc090a5",
    "source_sha256": "fe0d896faf25fbda216bddae239035bd0c5f38b4a09b641cdb79b2e9aab54b38",
}


class GenesisRollback(unittest.TestCase):
    def test_reload_previous_lock_after_upgrade(self):
        graph = json.loads(GRAPH.read_bytes())
        previous_lock = {"schema": "mojum.release-lock/1", "plugins": [PREVIOUS]}
        current_lock = json.loads(LOCK.read_bytes())
        current, = current_lock["plugins"]
        old_bytes = {PREVIOUS["id"]: plugin_bundle(PREVIOUS["revision"])}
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
        self.assertEqual(restored.inventory()[0]["revision"], PREVIOUS["revision"])
        replay = restored.executor(graph)
        self.assertEqual([replay.step() for _ in expected], expected)
        self.assertEqual([active.step() for _ in expected[1:]], expected[1:])

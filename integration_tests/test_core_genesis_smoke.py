"""Exercise the real SDK bundle against the candidate Core."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

from mojum_core.graph import GraphError
from mojum_core.loader import load_registry

ROOT = Path(__file__).resolve().parents[1]
GRAPH = ROOT / "integration_tests/fixtures/genesis_smoke_graph.json"
GENESIS = "2c01544f3271e38a47eac0ca1fcb4ababd285f3b"


def blob(path):
    return subprocess.check_output(["git", "show", f"{GENESIS}:{path}"], cwd=ROOT)


def registry(manifest, source):
    entry = {
        "id": "genesis-ledger", "version": "0.1.0", "revision": GENESIS,
        "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
        "source_sha256": hashlib.sha256(source).hexdigest(),
    }
    lock = {"schema": "mojum.release-lock/1", "plugins": [entry]}
    return load_registry(lock, {"genesis-ledger": (manifest, source)})


class GenesisSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = blob("sdk_manifest.json")
        cls.source = blob("src/mojum/genesis.py") + b"\n\n" + blob("sdk_adapter.py")

    def executor(self):
        return registry(self.manifest, self.source).executor(json.loads(GRAPH.read_bytes()))

    def test_project_and_repeat(self):
        first, second = self.executor(), self.executor()
        ledger = json.loads(GRAPH.read_bytes())["nodes"][0]["config"]["ledger"]
        for tick, bpm in enumerate((60, 60, 67, 67)):
            result = first.step()
            self.assertEqual(result, second.step())
            self.assertEqual(result["effects"], [])
            projection = result["outputs"]["g"]
            self.assertEqual(projection["ledger"], ledger)
            phenotype = projection["phenotype"]
            self.assertEqual(phenotype["at_tick"], tick)
            self.assertEqual(phenotype["parameters"]["heartbeat_bpm"], bpm)

    def test_reject_incompatible_descriptor(self):
        descriptor = json.loads(self.manifest)
        descriptor["api_major"] = 2
        with self.assertRaisesRegex(GraphError, "Incompatible or unpinned plugin manifest"):
            registry(json.dumps(descriptor).encode(), self.source)

    def test_resume_from_checkpoint(self):
        original = self.executor()
        restored = self.executor()
        if not hasattr(original, "snapshot") and not hasattr(restored, "restore"):
            self.skipTest("Core 4b11bcf Executor has no public snapshot/restore API")
        original.step()
        original.step()
        restored.restore(json.loads(json.dumps(original.snapshot())))
        self.assertEqual(restored.tick, original.tick)
        for _ in range(2):
            self.assertEqual(restored.step(), original.step())

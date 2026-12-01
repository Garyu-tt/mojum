"""Run the pinned four-tick migration example and print one JSON record per tick."""
import json
import subprocess
from pathlib import Path

from mojum_core.loader import load_registry


ROOT = Path(__file__).resolve().parents[1]


LOCK = ROOT / "examples/genesis_demo.lock.json"
GRAPH = ROOT / "integration_tests/fixtures/genesis_smoke_graph.json"


def plugin_bundle(revision):
    def blob(path):
        return subprocess.check_output(
            ["git", "cat-file", "blob", f"{revision}:{path}"], cwd=ROOT
        )

    try:
        manifest = blob("sdk_manifest.json")
        source = blob("src/mojum/genesis.py") + b"\n\n" + blob("sdk_adapter.py")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Cannot read pinned GENESIS bundle. Run: git fetch origin {revision}") from exc

    return manifest, source


def run(lock, bundle, graph, *, ticks=4):
    plugin, = lock["plugins"]
    registry = load_registry(lock, {plugin["id"]: bundle})
    executor = registry.executor(graph)
    for _ in range(ticks):
        result = executor.step()
        phenotype = result["outputs"]["g"]["phenotype"]
        print(json.dumps({
            "tick": phenotype["at_tick"],
            "heartbeat_bpm": phenotype["parameters"]["heartbeat_bpm"],
            "applied_events": phenotype["applied_acquisition_ids"],
        }))


def main():
    lock = json.loads(LOCK.read_bytes())
    bundle = plugin_bundle(lock["plugins"][0]["revision"])
    run(lock, bundle, json.loads(GRAPH.read_bytes()))


if __name__ == "__main__":
    main()

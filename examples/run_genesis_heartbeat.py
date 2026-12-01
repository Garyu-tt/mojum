"""Run the GENESIS projection and the migrated heartbeat handler in one graph."""
import json
import subprocess

from mojum_compat.legacy_sim import heartbeat
from mojum_core.loader import load_registry
from run_genesis_graph import GRAPH, LOCK, ROOT, plugin_bundle


def project_pulse(inputs, config, tick, time_ns):
    phenotype = inputs["phenotype"]
    return heartbeat({"genome": phenotype["parameters"]}, config, tick, time_ns)


def heartbeat_registry():
    lock = json.loads(LOCK.read_bytes())
    plugin, = lock["plugins"]
    registry = load_registry(lock, {plugin["id"]: plugin_bundle(plugin["revision"])})
    manifest = {
        "schema": "mojum.plugin/1", "id": "demo-body", "version": "0.1.0", "api_major": 1,
        "nodes": {"demo-body.heartbeat": {
            "inputs": {"phenotype": "mojum.genesis.phenotype/1"},
            "outputs": {"pulse": "heartbeat/1"},
        }},
    }
    # This example's adapter and the migrated heartbeat ship in the Core checkout.
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    registry.register(manifest, {"demo-body.heartbeat": project_pulse}, revision=revision)
    return registry


def heartbeat_graph():
    graph = json.loads(GRAPH.read_bytes())
    graph["id"] = "genesis-heartbeat"
    graph["nodes"].append({
        "id": "body", "kind": "demo-body.heartbeat", "config": {},
        "notes": {"purpose": "Drive the migrated heartbeat with the projected phenotype"},
    })
    graph["edges"].append({
        "from": {"node": "g", "port": "phenotype"},
        "to": {"node": "body", "port": "phenotype"},
    })
    return graph


if __name__ == "__main__":
    executor = heartbeat_registry().executor(heartbeat_graph(), dt_ns=250_000_000)
    for _ in range(5):
        outputs = executor.step()["outputs"]
        phenotype = outputs["g"]["phenotype"]
        print(json.dumps({
            "tick": phenotype["at_tick"],
            "heartbeat_bpm": phenotype["parameters"]["heartbeat_bpm"],
            "applied_events": phenotype["applied_acquisition_ids"],
            **outputs["body"]["pulse"],
        }))

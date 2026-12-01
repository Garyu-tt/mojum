"""Run the GENESIS projection and a rate-aware heartbeat in one graph."""
import json
import subprocess

from mojum_core.loader import load_registry
from run_genesis_graph import GRAPH, LOCK, ROOT, plugin_bundle


def project_pulse(inputs, config, tick, time_ns):
    phenotype = inputs["phenotype"]
    # At tick k an acquisition starts affecting the interval [k, k+1).
    # Subtract the time before each active delta from the current-rate total.
    dt_ns = time_ns // tick if tick else 0
    elapsed = phenotype["parameters"]["heartbeat_bpm"] * time_ns
    for event in inputs["ledger"]["events"]:
        start = event["valid_from_tick"]
        if event["gene"] == "heartbeat_bpm" and start <= tick:
            elapsed -= event["delta"] * start * dt_ns

    minute_ns = 60_000_000_000
    beat, remainder = divmod(elapsed, minute_ns)
    return {"pulse": {
        "beat_index": beat, "phase_milli": 1000 * remainder // minute_ns,
        "pulse": 8 * remainder < minute_ns, "synthetic": True,
    }}, []


def heartbeat_registry():
    lock = json.loads(LOCK.read_bytes())
    plugin, = lock["plugins"]
    registry = load_registry(lock, {plugin["id"]: plugin_bundle(plugin["revision"])})
    register_heartbeat(registry, checkout_revision())
    return registry


def checkout_revision():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def register_heartbeat(registry, revision):
    manifest = {
        "schema": "mojum.plugin/1", "id": "demo-body", "version": "0.1.0", "api_major": 1,
        "nodes": {"demo-body.heartbeat": {
            "inputs": {"phenotype": "mojum.genesis.phenotype/1", "ledger": "mojum.genesis.ledger/1"},
            "outputs": {"pulse": "heartbeat/1"},
        }},
    }
    registry.register(manifest, {"demo-body.heartbeat": project_pulse}, revision=revision)


def heartbeat_graph(graph=None):
    if graph is None:
        graph = json.loads(GRAPH.read_bytes())
    else:
        graph = {**graph, "nodes": list(graph["nodes"]), "edges": list(graph["edges"])}
    graph["id"] = "genesis-heartbeat"
    graph["nodes"].append({
        "id": "body", "kind": "demo-body.heartbeat", "config": {},
        "notes": {"purpose": "Integrate the projected heart rate over simulated time"},
    })
    for port in ("phenotype", "ledger"):
        graph["edges"].append({
            "from": {"node": "g", "port": port},
            "to": {"node": "body", "port": port},
        })
    return graph


HEARTBEAT_TICKS = 5


def trace_steps(executor, start, stop, *, direct_resume):
    # Only the archive host opts in: its pinned fixture handlers derive the
    # entire response from the ledger, graph and tick. The executor is private
    # to this trace. Reuse Core's stateless evaluator for the verified suffix.
    if direct_resume and start:
        for tick in range(start, stop):
            yield executor._evaluate(tick)
        return
    for tick in range(stop):
        result = executor.step()
        if tick >= start:
            yield result


def run_heartbeat(registry, graph, *, start=0, stop=HEARTBEAT_TICKS, output=None, direct_resume=False):
    executor = registry.executor(graph, dt_ns=250_000_000)
    for result in trace_steps(executor, start, stop, direct_resume=direct_resume):
        outputs = result["outputs"]
        phenotype = outputs["g"]["phenotype"]
        print(json.dumps({
            "tick": phenotype["at_tick"],
            "heartbeat_bpm": phenotype["parameters"]["heartbeat_bpm"],
            "applied_events": phenotype["applied_acquisition_ids"],
            **outputs["body"]["pulse"],
        }), file=output)


if __name__ == "__main__":
    run_heartbeat(heartbeat_registry(), heartbeat_graph())

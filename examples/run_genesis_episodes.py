"""Compose the real GENESIS heartbeat with the four downstream first-loop fixtures."""
import json

from mojum_compat.legacy_sim import HANDLERS, PORTS
from run_genesis_heartbeat import HEARTBEAT_TICKS, heartbeat_graph, trace_steps


def run_episodes(registry, graph, revision, *, start=0, stop=HEARTBEAT_TICKS, output=None, direct_resume=False):
    graph = heartbeat_graph(graph)
    graph["id"] = "genesis-first-loop"
    for node_id, kind, config in (
        ("sense", "sensory.interoception", {}),
        ("room", "world.room", {"light": "dim"}),
        ("brain", "brain.placeholder", {}),
        ("episode", "memory.episode", {}),
    ):
        inputs, outputs = PORTS[kind]
        registry.register({
            "schema": "mojum.plugin/1", "id": kind.split(".")[0],
            "version": "0.1.0", "api_major": 1,
            "nodes": {kind: {"inputs": inputs, "outputs": outputs}},
        }, {kind: HANDLERS[kind]}, revision=revision)
        graph["nodes"].append({
            "id": node_id, "kind": kind, "config": config,
            "notes": {"purpose": f"Run the existing {kind} migration fixture"},
        })
    for source, target, port in (
        ("body", "sense", "pulse"),
        ("sense", "brain", "sensory"),
        ("room", "brain", "world"),
        ("sense", "episode", "sensory"),
        ("brain", "episode", "observation"),
    ):
        graph["edges"].append({
            "from": {"node": source, "port": port},
            "to": {"node": target, "port": port},
        })

    executor = registry.executor(graph, dt_ns=250_000_000)
    for result in trace_steps(executor, start, stop, direct_resume=direct_resume):
        episode, = result["effects"]
        print(json.dumps(episode), file=output)

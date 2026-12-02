"""Demonstration runner: by default writes output only to stdout."""

import argparse
import json
from importlib.resources import as_file, files
from pathlib import Path
from mojum_core.graph import GraphError, load_graph
from .legacy_sim import LegacySimulation, MAX_REPLAY_TICKS


def main(argv=None):
    parser = argparse.ArgumentParser(description="Mojum R0.1 CPU-only graph fixture")
    parser.add_argument(
        "graph", nargs="?", type=Path, default=files("mojum_compat").joinpath("data", "first_loop.json"),
        help="graph JSON path (defaults to the packaged first-loop fixture)",
    )
    parser.add_argument("--ticks", type=int, default=120)
    parser.add_argument("--dt-ms", type=int, default=10)
    args = parser.parse_args(argv)
    if not 1 <= args.ticks <= MAX_REPLAY_TICKS or not 1 <= args.dt_ms <= 1000:
        parser.error(f"ticks must be 1..{MAX_REPLAY_TICKS}, dt-ms must be 1..1000")
    try:
        _run_fixture(args)
    except GraphError as exc:
        parser.error(str(exc))


def _run_fixture(args):
    with as_file(args.graph) as graph_path:
        graph = load_graph(graph_path)
    runtime = LegacySimulation(graph, args.dt_ms * 1_000_000)
    last = None
    for _ in range(args.ticks):
        last = runtime.step()
    snapshot = runtime.snapshot()
    episodes = snapshot["state"]["episodes"]
    result = {
        "status": "R0.1_SYNTHETIC_FIXTURE",
        "tick": runtime.tick,
        "graph_sha256": snapshot["state"]["graph_sha256"],
        "last_frame": last,
        "last_episode": episodes[-1] if episodes else None,
        "snapshot_sha256": snapshot["sha256"],
    }
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

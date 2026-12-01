import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile
from mojum_core.graph import load_graph
from mojum_core.loader import load_registry
from run_genesis_episodes import run_episodes
from run_genesis_graph import run
from run_genesis_heartbeat import HEARTBEAT_TICKS, heartbeat_graph, register_heartbeat, run_heartbeat

parser = argparse.ArgumentParser(description="Run the offline GENESIS example")
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--episodes", action="store_true", help="emit five synthetic first-loop episodes")
mode.add_argument("--heartbeat", action="store_true", help="run the two-node heartbeat graph")
parser.add_argument("--ledger", type=Path, help="use a GENESIS ledger snapshot from a JSON file")
parser.add_argument("--stop-at", type=int, choices=range(HEARTBEAT_TICKS + 1),
                    help="pause before this tick and save a replay cursor")
cursor = parser.add_mutually_exclusive_group()
cursor.add_argument("--save", type=Path, help="write the cursor to a new file")
cursor.add_argument("--resume", type=Path, help="continue from a saved cursor")
args = parser.parse_args()
if (args.stop_at is None) != (args.save is None):
    parser.error("--stop-at and --save must be used together")
if (args.save or args.resume) and not (args.heartbeat or args.episodes):
    parser.error("replay cursors require --heartbeat or --episodes")


def cursor_bytes(mode, archive_hash, tick):
    record = f"mojum.{mode}-replay/1 {archive_hash} {tick}".encode("ascii")
    return record + b" " + hashlib.sha256(record).hexdigest().encode("ascii") + b"\n"


def main():
    with zipfile.ZipFile(sys.argv[0]) as app:
        lock = json.loads(app.read("genesis_demo.lock.json"))
        graph = json.loads(app.read("graph.json"))
        bundle = app.read("manifest.json"), app.read("provider.py.txt")
        revision = app.read("core-revision.txt").decode("ascii")
    ledger_revision = None
    if args.ledger is not None:
        ledger = load_graph(args.ledger)
        graph["nodes"][0]["config"]["ledger"] = ledger
        # Validate through the pinned provider, including when pausing before tick 0.
        plugin, = lock["plugins"]
        probe = load_registry(lock, {plugin["id"]: bundle})
        projection = probe.executor(graph).step()["outputs"]["g"]["phenotype"]
        ledger_revision = projection["ledger_revision"]

    trace_mode = "episodes" if args.episodes else "heartbeat"
    start = 0
    if args.save or args.resume:
        with open(sys.argv[0], "rb") as archive:
            archive_hash = hashlib.file_digest(archive, "sha256").hexdigest()
        if ledger_revision is not None:
            archive_hash = f"{archive_hash}/{ledger_revision}"
    if args.resume:
        try:
            with args.resume.open("rb") as stream:
                data = stream.read(256)
        except OSError as exc:
            parser.error(str(exc))
        for tick in range(HEARTBEAT_TICKS + 1):
            if data == cursor_bytes(trace_mode, archive_hash, tick):
                start = tick
                break
        else:
            parser.error(f"invalid {trace_mode} cursor for this archive and ledger")

    if args.heartbeat or args.episodes:
        plugin, = lock["plugins"]
        registry = load_registry(lock, {plugin["id"]: bundle})
        register_heartbeat(registry, revision)
        stop = HEARTBEAT_TICKS if args.stop_at is None else args.stop_at
        # Buffer the bounded pause trace until the cursor has been successfully closed.
        output = io.StringIO() if args.save else sys.stdout
        if args.episodes:
            run_episodes(registry, graph, revision, start=start, stop=stop, output=output)
        else:
            run_heartbeat(registry, heartbeat_graph(graph), start=start, stop=stop, output=output)
        if args.save:
            try:
                with args.save.open("xb") as stream:
                    stream.write(cursor_bytes(trace_mode, archive_hash, stop))
            except OSError as exc:
                parser.error(str(exc))
            sys.stdout.write(output.getvalue())
    else:
        run(lock, bundle, graph)


try:
    main()
except ValueError as exc:
    parser.error(str(exc))

import argparse
import hashlib
from contextlib import nullcontext
import shutil
import tempfile
import json
from pathlib import Path
import sys
import zipfile
from mojum_compat.legacy_sim import MAX_REPLAY_TICKS
from mojum_core.graph import load_graph
from mojum_core.loader import load_registry
from run_genesis_episodes import run_episodes
from run_genesis_graph import run
from run_genesis_heartbeat import HEARTBEAT_TICKS, heartbeat_graph, register_heartbeat, run_heartbeat

parser = argparse.ArgumentParser(description="Run the offline GENESIS example")
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--episodes", action="store_true", help="emit synthetic first-loop episodes")
mode.add_argument("--heartbeat", action="store_true", help="run the two-node heartbeat graph")
parser.add_argument("--ledger", type=Path, help="use a GENESIS ledger snapshot from a JSON file")
duration = parser.add_mutually_exclusive_group()
duration.add_argument("--ticks", type=int, metavar="N", help="run up to tick N (exclusive)")
duration.add_argument("--stop-at", type=int, metavar="N",
                    help="pause before this tick and save a replay cursor")
cursor = parser.add_mutually_exclusive_group()
cursor.add_argument("--save", type=Path, help="write the cursor to a new file")
cursor.add_argument("--resume", type=Path, help="continue from a saved cursor")
args = parser.parse_args()
if (args.stop_at is None) != (args.save is None):
    parser.error("--stop-at and --save must be used together")
if (args.save or args.resume) and not (args.heartbeat or args.episodes):
    parser.error("replay cursors require --heartbeat or --episodes")

end = args.stop_at if args.stop_at is not None else args.ticks
if end is None:
    end = HEARTBEAT_TICKS if args.episodes or args.heartbeat else 4
if not 0 <= end <= MAX_REPLAY_TICKS:
    parser.error(f"tick boundary must be between 0 and {MAX_REPLAY_TICKS}")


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
        fields = data.split(b" ")
        if len(fields) != 4 or not fields[2].isdigit():
            parser.error("invalid cursor format")
        start = int(fields[2])
        if start > MAX_REPLAY_TICKS or data != cursor_bytes(trace_mode, archive_hash, start):
            parser.error(f"invalid {trace_mode} cursor for this archive and ledger")
        if start > end:
            parser.error("requested end tick precedes cursor; increase --ticks")


    if args.heartbeat or args.episodes:
        plugin, = lock["plugins"]
        registry = load_registry(lock, {plugin["id"]: bundle})
        register_heartbeat(registry, revision)
        # A paused trace becomes visible only after its cursor has been saved.
        destination = (tempfile.SpooledTemporaryFile(max_size=256 * 1024, mode="w+",
                                                     encoding="utf-8")
                       if args.save else nullcontext(sys.stdout))
        with destination as output:
            if args.episodes:
                run_episodes(registry, graph, revision, start=start, stop=end, output=output,
                             direct_resume=True)
            else:
                run_heartbeat(registry, heartbeat_graph(graph), start=start, stop=end, output=output,
                             direct_resume=True)
            if args.save:
                with args.save.open("xb") as stream:
                    stream.write(cursor_bytes(trace_mode, archive_hash, end))
                output.seek(0)
                shutil.copyfileobj(output, sys.stdout)
    else:
        run(lock, bundle, graph, ticks=end)


try:
    main()
except (ValueError, OSError) as exc:
    parser.error(str(exc))

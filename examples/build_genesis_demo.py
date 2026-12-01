"""Build the runnable migration example as a deterministic Python zip application."""
import argparse
import io
import json
import zipfile
from pathlib import Path

from run_genesis_graph import GRAPH, LOCK, ROOT, plugin_bundle
from run_genesis_heartbeat import checkout_revision


ENTRY_POINT = """import argparse
import json
import sys
import zipfile
from mojum_core.loader import load_registry
from run_genesis_graph import run
from run_genesis_heartbeat import heartbeat_graph, register_heartbeat, run_heartbeat

parser = argparse.ArgumentParser(description="Run the offline GENESIS example")
parser.add_argument("--heartbeat", action="store_true", help="run the two-node heartbeat graph")
args = parser.parse_args()

with zipfile.ZipFile(sys.argv[0]) as app:
    lock = json.loads(app.read("genesis_demo.lock.json"))
    graph = json.loads(app.read("graph.json"))
    bundle = app.read("manifest.json"), app.read("provider.py.txt")
    revision = app.read("core-revision.txt").decode("ascii")
if args.heartbeat:
    plugin, = lock["plugins"]
    registry = load_registry(lock, {plugin["id"]: bundle})
    register_heartbeat(registry, revision)
    run_heartbeat(registry, heartbeat_graph(graph))
else:
    run(lock, bundle, graph)
"""


def build():
    lock = LOCK.read_bytes()
    plugin, = json.loads(lock)["plugins"]
    manifest, source = plugin_bundle(plugin["revision"])
    files = {
        "__main__.py": ENTRY_POINT.encode(),
        "run_genesis_graph.py": (ROOT / "examples/run_genesis_graph.py").read_bytes(),
        "run_genesis_heartbeat.py": (ROOT / "examples/run_genesis_heartbeat.py").read_bytes(),
        "core-revision.txt": checkout_revision().encode("ascii"),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
        "graph.json": GRAPH.read_bytes(),
        "genesis_demo.lock.json": lock,
        "manifest.json": manifest,
        "provider.py.txt": source,
    }
    for module in (ROOT / "src/mojum_core").glob("*.py"):
        files["mojum_core/" + module.name] = module.read_bytes()

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)
    return buffer.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    payload = build()
    with args.output.open("xb") as output:
        output.write(payload)

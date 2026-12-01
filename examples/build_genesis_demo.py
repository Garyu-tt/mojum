"""Build the runnable migration example as a deterministic Python zip application."""
import argparse
import io
import json
import zipfile
from pathlib import Path

from run_genesis_graph import GRAPH, LOCK, ROOT, plugin_bundle
from run_genesis_heartbeat import checkout_revision



ROLLBACK_LOCK = LOCK.with_name("genesis_rollback.lock.json")


def build(lock_path=LOCK):
    lock = lock_path.read_bytes()
    plugin, = json.loads(lock)["plugins"]
    manifest, source = plugin_bundle(plugin["revision"])
    files = {
        "__main__.py": (ROOT / "examples/genesis_archive_main.py").read_bytes(),
        "run_genesis_graph.py": (ROOT / "examples/run_genesis_graph.py").read_bytes(),
        "run_genesis_heartbeat.py": (ROOT / "examples/run_genesis_heartbeat.py").read_bytes(),
        "run_genesis_episodes.py": (ROOT / "examples/run_genesis_episodes.py").read_bytes(),
        "core-revision.txt": checkout_revision().encode("ascii"),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
        "graph.json": GRAPH.read_bytes(),
        "genesis_demo.lock.json": lock,
        "manifest.json": manifest,
        "provider.py.txt": source,
    }
    for module in (ROOT / "src/mojum_core").glob("*.py"):
        files["mojum_core/" + module.name] = module.read_bytes()

    for name in ("__init__.py", "legacy_sim.py"):
        files["mojum_compat/" + name] = (ROOT / "src/mojum_compat" / name).read_bytes()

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
    parser.add_argument("--rollback", action="store_true", help="bundle the pinned previous provider")
    args = parser.parse_args()
    payload = build(ROLLBACK_LOCK if args.rollback else LOCK)
    with args.output.open("xb") as output:
        output.write(payload)

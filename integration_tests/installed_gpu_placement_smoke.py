"""Exercise the installed portable GPU planner without probing any devices."""

from contextlib import redirect_stderr, redirect_stdout
from importlib.metadata import distribution
import io
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from mojum_compat import gpu_legion_plan as gpu


def check_advisory(report):
    assert report["source"] == "synthetic"
    assert report["placement_strategy"] == "exact_max_replicas"
    assert report["estimated_replicas"] == 2 and report["live_replicas"] == 0
    assert [entry["gpu_indices"] for entry in report["replicas"]] == [[0, 1, 2], [3, 4, 5]]
    assert report["unused_gpu_indices"] == [6]
    for key in ("hardware_verified", "observed_local_inventory", "deploy_performed", "ready_for_merge"):
        assert report[key] is False, key


def main():
    entry, = [item for item in distribution("mojum-core").entry_points
              if item.group == "console_scripts" and item.name == "mojum-gpu-placement"]
    installed_main = entry.load()
    assert installed_main is gpu.main
    inventory = {"source": "synthetic", "gpus": [
        {"index": i, "name": "synthetic GPU", "total_mib": 6144, "free_mib": 6144,
         "compute_cap": "6.1"}
        for i in range(7)
    ]}
    with patch.object(gpu, "probe_nvidia_smi", side_effect=AssertionError("device probing is forbidden")):
        check_advisory(gpu.plan(inventory, gpu.validate_inventory(inventory), max_replicas=2))
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            path = Path(temp) / "inventory.json"
            original = json.dumps(inventory).encode("ascii")
            path.write_bytes(original)
            out, err = io.StringIO(), io.StringIO()
            args = ["--inventory", str(path), "--max-replicas", "2", "--require-replicas", "2"]
            with redirect_stdout(out), redirect_stderr(err):
                status = installed_main(args)
            assert path.read_bytes() == original
    if os.name == "nt":
        assert status == 2 and not out.getvalue()
        failure = json.loads(err.getvalue())
        assert failure["error"] == "secure local inventory file reads unavailable"
        assert failure["estimated_replicas"] == 0 and failure["deploy_performed"] is False
        mode = "unsupported"
    elif os.name == "posix":
        assert status == 0 and not err.getvalue(), err.getvalue()
        check_advisory(json.loads(out.getvalue()))
        mode = "checked"
    else:
        raise RuntimeError(f"unverified GPU inventory file semantics on {os.name}")
    print(f"INSTALLED_GPU_PLACEMENT_ADVISORY_OK os={os.name} replicas=2 file_input={mode}")


if __name__ == "__main__":
    main()

"""Exercise the installed local CPU capacity command on synthetic cgroup data."""

from contextlib import redirect_stderr, redirect_stdout
from importlib.metadata import distribution
import io
import json
from pathlib import Path
import socket
import subprocess
import tempfile
from unittest.mock import patch
import urllib.request

from mojum_compat import cpu_legion_capacity as capacity


def write_metrics(directory, cpu, memory_max, memory_current):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "cpu.max").write_text(cpu, encoding="ascii")
    (directory / "memory.max").write_text(str(memory_max), encoding="ascii")
    (directory / "memory.current").write_text(str(memory_current), encoding="ascii")


def main():
    entry, = [item for item in distribution("mojum-core").entry_points
              if item.group == "console_scripts" and item.name == "mojum-local-capacity"]
    installed_main = entry.load()
    assert installed_main is capacity.main

    with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
        fixture = Path(temp)
        cgroup_root = fixture / "sys" / "fs" / "cgroup"
        service = cgroup_root / "service.slice"
        current = service / "worker"
        meminfo = fixture / "meminfo"
        proc_cgroup = fixture / "proc-self-cgroup"
        meminfo.write_text(
            "MemTotal: 32768000 kB\nMemAvailable: 16384000 kB\n",
            encoding="ascii",
        )
        proc_cgroup.write_text("0::/service.slice/worker\n", encoding="ascii")
        write_metrics(cgroup_root, "max 100000", "max", 0)
        write_metrics(service, "400000 100000", 12 * 1024**3, 3 * 1024**3)
        write_metrics(current, "250000 100000", 8 * 1024**3, 6 * 1024**3)

        real_discover = capacity.discover

        def discover_fixture():
            return real_discover(
                meminfo=meminfo,
                proc_cgroup=proc_cgroup,
                cgroup_root=cgroup_root,
                affinity_cores=8,
            )

        original = {path.relative_to(fixture): path.read_bytes()
                    for path in fixture.rglob("*") if path.is_file()}
        stdout, stderr = io.StringIO(), io.StringIO()
        args = [
            "--target", "300",
            "--worker-mib", "512",
            "--worker-millicores", "700",
            "--reserve-mib", "1024",
            "--reserve-millicores", "1000",
        ]
        forbidden = AssertionError("capacity advisory attempted external activity")
        with (
            patch.object(capacity, "discover", side_effect=discover_fixture),
            patch.object(subprocess, "Popen", side_effect=forbidden),
            patch.object(socket, "create_connection", side_effect=forbidden),
            patch.object(urllib.request, "urlopen", side_effect=forbidden),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            status = installed_main(args)
        assert status == 0 and not stderr.getvalue(), stderr.getvalue()
        report = json.loads(stdout.getvalue())
        assert report["schema"] == capacity.SCHEMA
        assert report["status"] == "advisory_only_no_workers_started"
        assert report["safe_budget_slots"] == 2
        assert report["ceilings"] == {"cpu": 2, "memory": 2}
        assert report["resource_snapshot"] == {
            "affinity_cores": 8,
            "available_memory_mib": 2048,
            "cgroup_scopes_checked": 3,
            "cpu_millicores": 2500,
        }
        assert {path.relative_to(fixture): path.read_bytes()
                for path in fixture.rglob("*") if path.is_file()} == original

        (current / "memory.current").write_text("invalid", encoding="ascii")
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(capacity, "discover", side_effect=discover_fixture), \
                redirect_stdout(stdout), redirect_stderr(stderr):
            status = installed_main(args)
        assert status == 2 and not stdout.getvalue()
        failure = json.loads(stderr.getvalue())
        assert failure["schema"] == capacity.SCHEMA
        assert failure["status"] == "unavailable"
        assert "invalid memory.current metric" in failure["error"]
        assert (current / "memory.current").read_text(encoding="ascii") == "invalid"

    print("INSTALLED_LOCAL_CPU_CAPACITY_OK slots=2 scopes=3 fail_closed=checked")


if __name__ == "__main__":
    main()

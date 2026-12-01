"""Exercise the installed launcher and its SQLite state outside the checkout."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import venv


def run(*command, cwd):
    return subprocess.run(
        [str(arg) for arg in command], cwd=cwd, check=True, timeout=240,
    )


def checkpoint(launcher, workspace, journal, ticks, *options):
    env = {key: value for key, value in os.environ.items()
           if key.upper() not in {"PYTHONHOME", "PYTHONPATH"}}
    result = subprocess.run(
        [str(launcher), "--db", str(journal), "--ticks", str(ticks), *options],
        cwd=workspace, capture_output=True, text=True,
        encoding="utf-8", env=env, timeout=60,
    )
    if result.returncode:
        raise RuntimeError(
            f"Installed Aquarium exited {result.returncode}: {result.stderr.strip()}"
        )
    return json.loads(result.stdout)


def build_wheelhouse(checkout, work):
    wheels = work / "wheels"
    wheels.mkdir()
    run(sys.executable, "-I", "-m", "pip", "wheel", "--no-deps",
        "--wheel-dir", wheels, checkout, checkout / "genesis-provider",
        checkout / "plugins" / "aquarium", cwd=work)
    manifest = wheels / "requirements.txt"
    manifest.write_text("".join(
        f"./{wheel.name} --hash=sha256:{hashlib.sha256(wheel.read_bytes()).hexdigest()}\n"
        for wheel in sorted(wheels.glob("*.whl"))
    ), encoding="ascii")
    return wheels


def validate_wheelhouse(wheels):
    packages = sorted(p.name for p in wheels.glob("*.whl") if p.is_file())
    expected = ("mojum_aquarium-", "mojum_core-", "mojum_genesis_ledger-")
    if len(packages) != len(expected) or not all(
            any(name.startswith(prefix) for name in packages) for prefix in expected):
        raise RuntimeError(f"Expected the three V2 wheels, found {packages}")
    manifest = wheels / "requirements.txt"
    names = []
    for line in manifest.read_text(encoding="ascii").splitlines():
        entry = re.fullmatch(r"\./([A-Za-z0-9_.+-]+\.whl) --hash=sha256:[0-9a-f]{64}", line)
        if not entry:
            raise RuntimeError("Wheelhouse manifest must use local wheel names and SHA-256 hashes")
        names.append(entry.group(1))
    if sorted(names) != packages:
        raise RuntimeError("Wheelhouse manifest does not name exactly the three supplied wheels")
    return manifest


def check_backup_trace(python, launcher, work, journal, saved):
    """Export, verify, inspect and resume the installed launcher's own journal."""
    def invoke(module, *options, reject=False):
        result = subprocess.run(
            [str(python), "-I", "-m", module, *map(str, options)],
            cwd=work, capture_output=True, timeout=60,
        )
        if reject:
            if result.returncode != 2 or result.stdout:
                raise RuntimeError(f"{module} did not reject the existing output")
            return None
        if result.returncode:
            raise RuntimeError(f"{module} failed: {result.stderr!r}")
        return json.loads(result.stdout)

    copy_module = "mojum_aquarium.aquarium_cold_copy"
    trace_module = "mojum_aquarium.aquarium_trace_export"
    backup = work / "backup # % \u0436.sqlite3"
    head = saved["journal_head"]
    original_bytes = journal.read_bytes()
    export = ("export", "--db", journal, "--output", backup)
    receipt = invoke(copy_module, *export)
    backup_bytes = backup.read_bytes()
    digest = hashlib.sha256(backup_bytes).hexdigest()
    if ((receipt["journal_head"], receipt["tick"], receipt["event_count"], receipt["db_sha256"])
            != (head, 5, 6, digest)):
        raise RuntimeError("Cold-copy receipt does not identify the committed launcher journal")
    verified = invoke(copy_module, "verify", "--db", backup, "--expected-head", head,
                      "--expected-sha256", digest, "--expected-tick", "5")
    if ((verified["journal_head"], verified["tick"], verified["event_count"],
         verified["db_sha256_before_replay"]) != (head, 5, 6, digest)):
        raise RuntimeError("Cold verification did not match the independently held checkpoint")
    invoke(copy_module, *export, reject=True)
    if backup.read_bytes() != backup_bytes:
        raise RuntimeError("Cold verification or repeated export modified the published backup")

    traces = []
    for source, output in ((journal, work / "source trace.jsonl"),
                           (backup, work / "copy trace \u0436.jsonl")):
        options = ("--db", source, "--output", output, "--allow-private-export",
                   "--expected-head", head, "--start-tick", "1", "--frame-limit", "3")
        trace = invoke(trace_module, *options)
        payload = output.read_bytes()
        lines = payload.splitlines(keepends=True)
        footer = json.loads(lines[-1])
        frames = b"".join(lines[:-1])
        if ((trace["journal_head"], trace["frames"], trace["first_tick"], trace["next_tick"],
             trace["has_more"], trace["trace_sha256"])
                != (head, 3, 1, 4, True, hashlib.sha256(payload).hexdigest())
                or [json.loads(line)["tick"] for line in lines[:-1]] != [1, 2, 3]
                or footer["journal_head"] != head
                or footer["trace_integrity"] != {
                    "schema": "mojum.aquarium.trace-frames-sha256/1",
                    "sha256": hashlib.sha256(frames).hexdigest(),
                    "byte_length": len(frames), "frame_count": 3,
                }):
            raise RuntimeError("Private trace segment does not match the verified journal")
        invoke(trace_module, *options, reject=True)
        if output.read_bytes() != payload:
            raise RuntimeError("Repeated trace export modified the published segment")
        traces.append(payload)
    if traces[0] != traces[1] or journal.read_bytes() != original_bytes or backup.read_bytes() != backup_bytes:
        raise RuntimeError("Source and copied history diverged or export modified their bytes")
    if checkpoint(launcher, work, backup, 0, "--expected-head", head) != saved:
        raise RuntimeError("Copied journal did not cold-reopen at the saved checkpoint")
    continued = checkpoint(launcher, work, backup, 2, "--expected-head", head)
    if continued != checkpoint(launcher, work, work / "backup control.sqlite3", 7):
        raise RuntimeError("Continued backup did not match uninterrupted history")
    if checkpoint(launcher, work, journal, 0, "--expected-head", head) != saved:
        raise RuntimeError("Continuing the copy changed the original history")
    print(f"INSTALLED_AQUARIUM_BACKUP_TRACE_OK os={os.name} ticks=7 frames=3")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheelhouse", type=Path, help="Use an existing hashed artifact without rebuilding")
    options = parser.parse_args()
    checkout = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="mojum-ci-") as folder:
        work = Path(folder)
        wheels = (options.wheelhouse.resolve() if options.wheelhouse is not None
                  else build_wheelhouse(checkout, work))
        manifest = validate_wheelhouse(wheels)
        input_kind = "artifact" if options.wheelhouse is not None else "local-build"
        print(f"INSTALLED_AQUARIUM_WHEELHOUSE source={input_kind} os={os.name} wheels=3", flush=True)

        habitat = work / "habitat"
        venv.EnvBuilder(with_pip=True).create(habitat)
        scripts = habitat / ("Scripts" if os.name == "nt" else "bin")
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        launcher = scripts / ("mojum-aquarium.exe" if os.name == "nt" else "mojum-aquarium")
        run(python, "-I", "-m", "pip", "install", "--no-index",
            "--require-hashes", "-r", manifest, cwd=wheels)
        run(python, "-I", "-m", "pip", "check", cwd=work)

        journal = work / "cold restart \u0436.sqlite3"
        first = checkpoint(launcher, work, journal, 2)
        if not journal.is_file() or (first["tick"], first["stored_events"]) != (2, 3):
            raise RuntimeError("The installed launcher did not write the expected first checkpoint")
        resumed = checkpoint(launcher, work, journal, 3, "--expected-head", first["journal_head"])
        direct = checkpoint(launcher, work, work / "continuity control.sqlite3", 5)
        if (resumed["tick"], resumed["stored_events"]) != (5, 6) or resumed != direct:
            raise RuntimeError("Cold restart did not match a fresh uninterrupted five-tick run")
        if checkpoint(launcher, work, journal, 0, "--expected-head", resumed["journal_head"]) != resumed:
            raise RuntimeError("Zero-tick reopen changed the expected checkpoint")
        print(f"INSTALLED_AQUARIUM_RESTART_OK os={os.name} ticks=5 events=6")

        # Exercise the installed transfer's platform-specific publication
        # path with short synthetic v2B journals, without external fixtures.
        transfer_tests = checkout / "plugins" / "aquarium" / "tests" / "test_v2a_v2b_migration.py"
        run(python, "-I", transfer_tests, "-v",
            "TransferDestinationSidecarTests.test_clean_destination_still_reopens_at_the_reported_head",
            "TransferDestinationSidecarTests.test_frame_budget_rejects_before_opening_the_source_for_replay",
            cwd=work)
        print(f"INSTALLED_AQUARIUM_TRANSFER_OK os={os.name} cases=2")
        check_backup_trace(python, launcher, work, journal, resumed)


if __name__ == "__main__":
    main()

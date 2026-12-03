"""Exercise the installed launcher and its SQLite state outside the checkout."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import venv


def run(*command, cwd):
    return subprocess.run(
        [str(arg) for arg in command], cwd=cwd, check=True, timeout=240,
    )


def launcher_result(launcher, workspace, journal, ticks, *options):
    env = {key: value for key, value in os.environ.items()
           if key.upper() not in {"PYTHONHOME", "PYTHONPATH"}}
    return subprocess.run(
        [str(launcher), "--db", str(journal), "--ticks", str(ticks), *options],
        cwd=workspace, capture_output=True, text=True,
        encoding="utf-8", env=env, timeout=60,
    )


def checkpoint(launcher, workspace, journal, ticks, *options):
    result = launcher_result(launcher, workspace, journal, ticks, *options)
    if result.returncode:
        raise RuntimeError(
            f"Installed {launcher.name} exited {result.returncode}: {result.stderr.strip()}"
        )
    return json.loads(result.stdout)


def installed_command_result(launcher, work, *options, stdout_encoding=None):
    excluded = {"PYTHONHOME", "PYTHONPATH"}
    if stdout_encoding is not None:
        excluded.add("PYTHONIOENCODING")
    env = {key: value for key, value in os.environ.items() if key.upper() not in excluded}
    if stdout_encoding is not None:
        env["PYTHONIOENCODING"] = stdout_encoding
    return subprocess.run(
        [str(launcher), *map(str, options)], cwd=work, capture_output=True,
        encoding="utf-8", env=env, timeout=60,
    )


def check_fixture_unicode_stdout(launcher, work, source):
    """Run the same Unicode graph with three strict stdout encodings."""
    node_id = "room-星🦋"
    graph = json.loads(source.read_text(encoding="utf-8"))
    next(node for node in graph["nodes"] if node["id"] == "room")["id"] = node_id
    for edge in graph["edges"]:
        for endpoint in (edge["from"], edge["to"]):
            if endpoint["node"] == "room":
                endpoint["node"] = node_id

    with tempfile.TemporaryDirectory(prefix="fixture stdout ", dir=work) as folder:
        scratch = Path(folder)
        fixture = scratch / "graph 星 %#.json"
        original = json.dumps(graph, ensure_ascii=False).encode("utf-8")
        fixture.write_bytes(original)
        reports = []
        for codec in ("utf-8", "ascii", "cp1251"):
            result = installed_command_result(launcher, scratch, fixture, "--ticks", "2",
                                              stdout_encoding=f"{codec}:strict")
            if result.returncode or result.stderr:
                raise RuntimeError(f"Installed fixture failed with {codec}: {result.stderr!r}")
            report = json.loads(result.stdout)
            if (report["tick"] != 2 or report["last_episode"] is None
                    or node_id not in report["last_frame"] or "room" in report["last_frame"]):
                raise RuntimeError(f"Installed fixture lost the Unicode graph node with {codec}")
            reports.append(report)
        if reports[1:] != [reports[0], reports[0]]:
            raise RuntimeError("Installed fixture receipt changed with stdout encoding")
        if sorted(scratch.iterdir()) != [fixture] or fixture.read_bytes() != original:
            raise RuntimeError("Installed stdout-only fixture wrote to its input directory")
    print(f"INSTALLED_CORE_FIXTURE_UNICODE_STDOUT_OK os={os.name} encodings=3")


def check_vrm_pose_projector(exporter, work):
    """Export the frozen projector through the installed cross-platform console."""
    target = work / "vrm pose projector ж.mjs"
    created = installed_command_result(exporter, work, "--output", target)
    if created.returncode or created.stderr:
        raise RuntimeError(f"Installed VRM projector export failed: {created.stderr!r}")
    receipt = json.loads(created.stdout)
    payload = target.read_bytes()
    expected = {
        "schema": "mojum.vrm-pose-projector-export/1",
        "output": str(target),
        "bytes": len(payload),
        "sha256": "8019e818d7db0d873a373f5641b3c060ab17734ecb35da6c304322b96c59c99d",
        "baseline_revision": "074b14c152c8c5e3291e6e56595255386a751af9",
        "visual_only": True,
        "network_performed": False,
        "simulation_mutated": False,
    }
    if receipt != expected or hashlib.sha256(payload).hexdigest() != expected["sha256"]:
        raise RuntimeError("Installed VRM projector export disagreed with its frozen receipt")
    repeated = installed_command_result(exporter, work, "--output", target)
    if repeated.returncode != 2 or repeated.stdout or not repeated.stderr or target.read_bytes() != payload:
        raise RuntimeError("Installed VRM projector export replaced an existing destination")
    print(f"INSTALLED_CORE_VRM_POSE_PROJECTOR_OK os={os.name} bytes={len(payload)}")


def check_infant_play(launcher, work):
    """Check cold continuation through the real installed fixture entry point."""
    journal = work / "infant restart \u0436.sqlite3"

    def read_session(path, ticks, *options):
        result = launcher_result(launcher, work, path, ticks, *options)
        if result.returncode or result.stderr:
            raise RuntimeError(f"Installed infant-play failed: {result.stderr!r}")
        records = [json.loads(line) for line in result.stdout.splitlines()]
        expected_lines = ticks + 1 if "--watch" in options else 1
        if len(records) != expected_lines or set(records[-1]) != {"checkpoint", "events"}:
            raise RuntimeError("Installed infant-play returned an unexpected JSONL boundary")
        return records[:-1], records[-1]

    first, initial = read_session(journal, 2, "--watch")
    if not journal.is_file() or (initial["checkpoint"]["tick"], initial["events"]) != (2, 3):
        raise RuntimeError("Installed infant-play did not create its first checkpoint")
    second, resumed = read_session(journal, 3, "--watch")
    direct_trace, direct = read_session(work / "infant continuity control.sqlite3", 5, "--watch")
    if (first + second != direct_trace or [frame["tick"] for frame in direct_trace] != list(range(5))
            or any(frame["schema"] != "mojum.observation.trace/1" for frame in direct_trace)
            or (resumed["checkpoint"]["tick"], resumed["events"]) != (5, 6)
            or resumed != direct
            or read_session(journal, 0) != ([], resumed)
            or read_session(work / "infant quiet control.sqlite3", 5) != ([], resumed)):
        raise RuntimeError("Installed infant-play resume or default output disagrees with direct replay")
    print(f"INSTALLED_AQUARIUM_INFANT_PLAY_OK os={os.name} ticks=5 events=6")


def check_school_fixtures(python, producer, verifier, work):
    """Compare installed producer and module fixtures, then verify the console output cold."""
    catalog = work / "school catalog \u0436.json"
    run(python, "-I", "-c",
        "from importlib.resources import files; from pathlib import Path; import sys; "
        "Path(sys.argv[1]).write_bytes(files('mojum_aquarium').joinpath("
        "'data', 'school_catalog_r01.json').read_bytes())", catalog, cwd=work)
    catalog_bytes = catalog.read_bytes()

    for section, mode, suffix, start_tick in (
            ("visual_arts", "revision", "ppm", 80),
            ("music", "frozen_control", "json", 120)):
        target = work / f"school {section} \u0436"
        control = work / f"school {section} module \u0436"
        options = ("--catalog", catalog, "--section", section, "--mode", mode,
                   "--start-tick", start_tick)
        created = installed_command_result(producer, work, *options, "--out", target)
        if (created.returncode or created.stderr or json.loads(created.stdout) != {
                "status": "SYNTHETIC_FIXTURE_ONLY", "visibility": "PRIVATE",
                "mode": mode, "phase_count": 5,
        }):
            raise RuntimeError(f"Installed school producer failed: {created.stderr!r}")
        before = {path.name: path.read_bytes() for path in target.iterdir()}
        baseline, revised = f"baseline.{suffix}", f"revised.{suffix}"
        if (set(before) != {"events.json", baseline, revised}
                or (before[baseline] == before[revised]) != (mode == "frozen_control")):
            raise RuntimeError("Installed school output did not match the scripted fixture mode")
        module = installed_command_result(python, work, "-I", "-m", "mojum_aquarium.school",
                                          *options, "--out", control)
        if (module.returncode or module.stderr or module.stdout != created.stdout
                or {path.name: path.read_bytes() for path in control.iterdir()} != before):
            raise RuntimeError("Installed school producer disagreed with the isolated module")

        checked = installed_command_result(verifier, work, "--catalog", catalog, "--fixture", target)
        if (checked.returncode or checked.stderr or json.loads(checked.stdout) != {
                "schema": "mojum.school-fixture-verification/1",
                "status": "MATCHES_SCRIPTED_REPLAY", "section_id": section,
                "mode": mode, "start_tick": start_tick, "file_count": 3,
                "verified_bytes": sum(map(len, before.values())), "privacy": "PRIVATE",
                "physical_actuation": False, "trust": "local_integrity_only_not_authenticated",
        } or {path.name: path.read_bytes() for path in target.iterdir()} != before):
            raise RuntimeError(f"Installed school verification disagreed: {checked.stderr!r}")
        repeated = installed_command_result(producer, work, *options, "--out", target)
        if (repeated.returncode != 2 or repeated.stdout
                or "school output already exists" not in repeated.stderr
                or {path.name: path.read_bytes() for path in target.iterdir()} != before
                or catalog.read_bytes() != catalog_bytes):
            raise RuntimeError("Installed school fixtures changed on repeated use")
    print(f"INSTALLED_AQUARIUM_SCHOOL_FIXTURES_OK os={os.name} cases=2 files=6")
    print(f"INSTALLED_AQUARIUM_SCHOOL_PRODUCER_OK os={os.name} cases=2 module_parity=yes")


def check_mobility_audit(audit, legacy_audit, aquarium, work):
    """Measure a committed synthetic developmental run without modifying it."""
    journal = work / "mobility \u0436.sqlite3"
    saved = checkpoint(aquarium, work, journal, 5, "--motor-mode", "developmental_fixture")
    before = journal.read_bytes()
    commands = ("--db", journal, "--expected-head", saved["journal_head"])
    result = installed_command_result(audit, work, *commands)
    if result.returncode or result.stderr:
        raise RuntimeError(f"Installed mobility audit failed: {result.stderr!r}")
    report = json.loads(result.stdout)
    if (report["schema"] != "mojum.aquarium.mobility-audit/1"
            or report["journal_head"] != saved["journal_head"]
            or (report["frames"], report["events"]) != (5, 6)
            or report["rest_actions"] + report["move_actions"] != 5
            or report["blocked_attempts"] + report["successful_moves"] != report["move_actions"]
            or report["integrity"] != "chain-and-independent-head-checked"
            or journal.read_bytes() != before):
        raise RuntimeError("Installed mobility report disagrees with committed history")
    legacy = installed_command_result(legacy_audit, work, *commands)
    if (legacy.returncode or legacy.stderr or legacy.stdout != result.stdout
            or journal.read_bytes() != before):
        raise RuntimeError("Historical mobility CLI differs from the current audit")
    rejected = installed_command_result(audit, work, "--db", journal, "--expected-head", "0" * 64)
    if rejected.returncode != 2 or rejected.stdout or journal.read_bytes() != before:
        raise RuntimeError("Installed mobility audit accepted an incorrect journal anchor")
    # WAL allows readers during an exclusive transaction. Use a disposable
    # rollback-mode copy so this transaction actually blocks the reader.
    lock_journal = work / "mobility lock.sqlite3"
    lock_journal.write_bytes(before)
    with closing(sqlite3.connect(lock_journal)) as setup:
        if setup.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
            raise RuntimeError("Could not prepare the mobility lock fixture")
    lock_before = lock_journal.read_bytes()
    lock_commands = ("--db", lock_journal, "--expected-head", saved["journal_head"])
    with closing(sqlite3.connect(lock_journal)) as locker:
        locker.execute("BEGIN EXCLUSIVE")
        blocked = installed_command_result(audit, work, *lock_commands)
    if (blocked.returncode != 1 or blocked.stdout or "Traceback" in blocked.stderr
            or "SQLite journal: database is busy or locked" not in blocked.stderr):
        raise RuntimeError(f"Installed mobility audit did not report the SQLite lock: {blocked!r}")
    retried = installed_command_result(audit, work, *lock_commands)
    if (retried.returncode or retried.stderr or retried.stdout != result.stdout
            or lock_journal.read_bytes() != lock_before or journal.read_bytes() != before):
        raise RuntimeError("Installed mobility audit did not recover without changing the report or journal")
    print(f"INSTALLED_AQUARIUM_MOBILITY_LOCK_OK os={os.name} frames=5 events=6")
    print(f"INSTALLED_AQUARIUM_MOBILITY_OK os={os.name} frames=5 events=6")


def check_journal_inspection(inspector, legacy_inspector, work, journal, head):
    """The installed read-only launcher identifies the recoverable journal."""
    original = journal.read_bytes()
    listing = installed_command_result(inspector, work, "--list-policies")
    if listing.returncode or listing.stderr:
        raise RuntimeError(f"Installed inspector could not list policies: {listing.stderr}")
    catalog = json.loads(listing.stdout)
    ids = {item["inspection_id"] for item in catalog["identities"]}
    if (catalog["schema"] != "mojum.aquarium.policy-identities/1"
            or not {"motor_play_v1", "scripted_v1"} <= ids):
        raise RuntimeError("Installed inspector did not list the supported journal policies")
    legacy_listing = installed_command_result(legacy_inspector, work, "--list-policies")
    if (legacy_listing.returncode or legacy_listing.stderr
            or legacy_listing.stdout != listing.stdout):
        raise RuntimeError("Historical inspector CLI returned a different policy list")

    for anchor, integrity in (((), "chain-checked-not-authenticated"),
                              (("--expected-head", head), "chain-and-independent-head-checked")):
        result = installed_command_result(inspector, work, "--db", journal, *anchor)
        if result.returncode or result.stderr:
            raise RuntimeError(f"Installed inspector failed after the host lock: {result.stderr}")
        report = json.loads(result.stdout)
        if report != {
                "schema": "mojum.aquarium.wire-inspection/1", "format": "motor_play_v1",
                "state_schema": "mojum.developmental.motor-play/1",
                "temporal_schema": "mojum.temporal.motor-play-range/1",
                "frames": 2, "events": 3, "journal_head": head, "integrity": integrity,
        }:
            raise RuntimeError("Installed inspector returned incorrect recovery metadata")
        legacy = installed_command_result(legacy_inspector, work, "--db", journal, *anchor)
        if legacy.returncode or legacy.stderr or legacy.stdout != result.stdout:
            raise RuntimeError("Historical inspector CLI returned different recovery metadata")
    if journal.read_bytes() != original:
        raise RuntimeError("Journal inspection modified the committed SQLite file")
    print(f"INSTALLED_AQUARIUM_INSPECT_OK os={os.name} tick=2 events=3")
    return report["journal_head"]


def check_paced_host(host, aquarium, inspector, legacy_inspector, work):
    """Check the installed host launcher and Aquarium's shared journal format."""
    journal = work / "paced restart \u0436.sqlite3"
    control = work / "paced control.sqlite3"
    host_options = ("--interval-ms", "20", "--dt-ns", "25000000")
    replay_options = ("--motor-mode", "developmental_fixture",
                      "--sensory-mode", "toy_probe", "--temporal-mode", "range_guided",
                      "--dt-ns", "25000000")

    first = checkpoint(host, work, journal, 2, *host_options)
    anchor = ("--expected-head", first["journal_head"])
    before_lock = checkpoint(aquarium, work, journal, 0, *replay_options, *anchor)
    with closing(sqlite3.connect(journal)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        blocked = launcher_result(host, work, journal, 1, *host_options, *anchor)
    if (blocked.returncode != 1 or blocked.stdout or "Traceback" in blocked.stderr
            or "cannot access --db SQLite journal: database is locked" not in blocked.stderr):
        raise RuntimeError(f"Installed host did not report the SQLite lock: {blocked!r}")
    if before_lock != checkpoint(aquarium, work, journal, 0, *replay_options, *anchor):
        raise RuntimeError("A failed paced continuation changed the committed checkpoint")
    print(f"INSTALLED_PACED_HOST_LOCK_OK os={os.name} tick=2 events=3")

    inspected_head = check_journal_inspection(
        inspector, legacy_inspector, work, journal, first["journal_head"],
    )
    resumed = checkpoint(host, work, journal, 3, *host_options, "--expected-head", inspected_head)
    direct = checkpoint(host, work, control, 5, *host_options)
    for status, start, end in ((first, 0, 2), (resumed, 2, 5), (direct, 0, 5)):
        if ((status["start_tick"], status["end_tick"], status["committed_ticks"],
             status["journal_events"], status["virtual_dt_ns"],
             status["wall_interval_ms"], status["stop_reason"], status["schema"])
                != (start, end, end - start, end + 1, 25_000_000, 20, "completed",
                    "mojum.portable-host.run/2")):
            raise RuntimeError("The installed host did not report the expected paced session")
    if (resumed["journal_head"] != direct["journal_head"]
            or first["journal_head"] == resumed["journal_head"]):
        raise RuntimeError("Anchored host continuation diverged from the uninterrupted run")

    # Read the complete committed state with the other installed entry point.
    saved = checkpoint(aquarium, work, journal, 0, *replay_options,
                       "--expected-head", resumed["journal_head"])
    if (saved["tick"], saved["stored_events"], saved["sim_time_ns"]) != (5, 6, 125_000_000):
        raise RuntimeError("The installed host did not preserve the custom virtual clock")
    if saved != checkpoint(aquarium, work, control, 0, *replay_options,
                           "--expected-head", direct["journal_head"]):
        raise RuntimeError("Aquarium cold checkpoint differs after paced host continuation")

    stale = launcher_result(host, work, journal, 1, *host_options,
                            "--expected-head", first["journal_head"])
    if stale.returncode != 2 or stale.stdout:
        raise RuntimeError("The installed host did not reject the stale anchor")
    rejected_inspection = installed_command_result(inspector, work, "--db", journal, *anchor)
    if (rejected_inspection.returncode != 2 or rejected_inspection.stdout
            or "independent external anchor" not in rejected_inspection.stderr):
        raise RuntimeError("Installed inspector accepted a stale anchor")
    if saved != checkpoint(aquarium, work, journal, 0, *replay_options,
                           "--expected-head", resumed["journal_head"]):
        raise RuntimeError("Rejected paced continuation changed committed history")
    print(f"INSTALLED_PACED_HOST_OK os={os.name} ticks=5 events=6 stale_anchor_rejected=1")


def check_motor_play_evaluator(python, evaluator, work):
    """Compare the historical CLI with the isolated in-memory module evaluation."""
    directory = work / "motor play \u0436"
    directory.mkdir()
    options = ("--fixture", "canonical", "--ticks", "13")
    module = installed_command_result(
        python, directory, "-I", "-m", "mojum_aquarium.motor_play_v2_eval", *options,
    )
    result = installed_command_result(evaluator, directory, *options)
    if (module.returncode or module.stderr or result.returncode or result.stderr
            or result.stdout != module.stdout or any(directory.iterdir())):
        raise RuntimeError("Historical motor-play CLI disagrees with the isolated module")
    report = json.loads(result.stdout)
    if (report["schema"] != "mojum.eval.motor-play-v2/1" or len(report["results"]) != 1
            or report["results"][0]["fixture"] != "canonical"
            or report["results"][0]["ticks"] != 13
            or report["results"][0]["physical_contact"] is not False):
        raise RuntimeError("Historical motor-play CLI returned an incorrect fixture report")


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


def check_room_observations(python, work, checkout):
    """Run the recovered read-only point-room observation contracts."""
    tests = checkout / "plugins" / "aquarium" / "tests"
    for module in ("test_world_range_sensor.py", "test_world_echoes.py"):
        run(python, "-I", tests / module, "-v", cwd=work)
    print(f"INSTALLED_AQUARIUM_ROOM_OBSERVATIONS_OK os={os.name} suites=2")


def check_lifecycle(python, launcher, work):
    """Use the public lifecycle CLIs against one installed synthetic journal."""
    journal = work / "lifecycle \u0436.sqlite3"
    clock = ("--dt-ns", "20000000")
    base = checkpoint(launcher, work, journal, 2, *clock)
    name = "\u041c\u0438\u0440\u0430 \u661f"

    def lifecycle(module, action, head, *options, reject=False):
        result = subprocess.run(
            [str(python), "-I", "-m", f"mojum_aquarium.aquarium_{module}", action,
             "--db", str(journal), *clock, "--expected-head", head, *options],
            cwd=work, capture_output=True, timeout=60,
        )
        if reject:
            if result.returncode != 2 or result.stdout:
                raise RuntimeError(f"{module} accepted a stale journal head")
            return None
        if result.returncode:
            raise RuntimeError(f"Installed {module} {action} failed: {result.stderr!r}")
        return json.loads(result.stdout)

    named = lifecycle("identity", "assign", base["journal_head"],
                      "--display-name", name, "--actor-id", "local-fixture")
    advanced = lifecycle("development", "advance", named["journal_head"],
                         "--months", "6", "--reason", "synthetic lifecycle fixture")
    acquired = lifecycle("genesis", "acquire", advanced["journal_head"],
                         "--event-id", "lifecycle-fixture", "--gene", "heartbeat_bpm",
                         "--delta", "15", "--source", "fixture", "--evidence", "synthetic",
                         "--valid-from-tick", "3")
    head = acquired["journal_head"]
    if (len({base["journal_head"], named["journal_head"], advanced["journal_head"], head}) != 4
            or [(item["tick"], item["stored_events"]) for item in (named, advanced, acquired)]
            != [(2, 4), (2, 5), (2, 6)]
            or named["display_name"] != name
            or advanced["development_months"] != base["development_months"] + 6
            or (acquired["previous_journal_head"], acquired["sim_time_ns"],
                acquired["acquisitions"], acquired["effective_acquisitions"],
                acquired["pending_acquisitions"]) != (advanced["journal_head"], 40_000_000, 1, 0, 1)):
        raise RuntimeError("Installed lifecycle operations did not append one anchored event each")

    before = journal.read_bytes()
    for module in ("identity", "development", "genesis"):
        status = lifecycle(module, "status", head)
        if (status["journal_head"], status["tick"], status["stored_events"]) != (head, 2, 6):
            raise RuntimeError(f"{module} status disagrees with the committed lifecycle head")
    lifecycle("development", "advance", named["journal_head"], "--months", "1", reject=True)
    if journal.read_bytes() != before:
        raise RuntimeError("Lifecycle status or stale-head refusal modified committed history")

    continued = checkpoint(launcher, work, journal, 2, *clock, "--expected-head", head)
    new_head = continued["journal_head"]
    if ((continued["tick"], continued["stored_events"], continued["sim_time_ns"],
         continued["display_name"], continued["development_months"], continued["genome_revision"])
            != (4, 8, 80_000_000, name, advanced["development_months"], acquired["genome_revision"])):
        raise RuntimeError("Cold continuation lost lifecycle state or the virtual clock")
    if checkpoint(launcher, work, journal, 0, *clock, "--expected-head", new_head) != continued:
        raise RuntimeError("Lifecycle checkpoint changed on cold reopen")
    status = lifecycle("genesis", "status", new_head)
    if (status["effective_acquisitions"], status["pending_acquisitions"]) != (1, 0):
        raise RuntimeError("Scheduled fixture acquisition did not become effective")
    trace = work / "lifecycle trace.jsonl"
    result = subprocess.check_output(
        [str(python), "-I", "-m", "mojum_aquarium.aquarium_trace_export", "--db", str(journal),
         "--output", str(trace), *clock, "--expected-head", new_head, "--allow-private-export"],
        cwd=work, timeout=60,
    )
    frames = [json.loads(line) for line in trace.read_bytes().splitlines()]
    if (json.loads(result)["journal_head"] != new_head or frames[-1]["stored_events"] != 8
            or [frame["phenotype"]["parameters"]["heartbeat_bpm"] for frame in frames[:-1]]
            != [60, 60, 60, 75]):
        raise RuntimeError("Lifecycle trace did not preserve the acquisition's effective tick")
    print(f"INSTALLED_AQUARIUM_LIFECYCLE_OK os={os.name} ticks=4 events=8")


def check_backup_trace(backup_launcher, trace_launcher, launcher, work, journal, saved):
    """Export, verify, inspect and resume the installed launcher's own journal."""
    def invoke(command, *options, reject=False):
        result = installed_command_result(command, work, *options)
        if reject:
            if result.returncode != 2 or result.stdout:
                raise RuntimeError(f"{command.name} did not reject the existing output")
            return None
        if result.returncode:
            raise RuntimeError(f"{command.name} failed: {result.stderr!r}")
        return json.loads(result.stdout)

    backup = work / "backup # % \u0436.sqlite3"
    head = saved["journal_head"]
    original_bytes = journal.read_bytes()
    export = ("export", "--db", journal, "--output", backup)
    receipt = invoke(backup_launcher, *export)
    backup_bytes = backup.read_bytes()
    digest = hashlib.sha256(backup_bytes).hexdigest()
    if ((receipt["journal_head"], receipt["tick"], receipt["event_count"], receipt["db_sha256"])
            != (head, 5, 6, digest)):
        raise RuntimeError("Cold-copy receipt does not identify the committed launcher journal")
    verified = invoke(backup_launcher, "verify", "--db", backup, "--expected-head", head,
                      "--expected-sha256", digest, "--expected-tick", "5")
    if ((verified["journal_head"], verified["tick"], verified["event_count"],
         verified["db_sha256_before_replay"]) != (head, 5, 6, digest)):
        raise RuntimeError("Cold verification did not match the independently held checkpoint")
    invoke(backup_launcher, *export, reject=True)
    if backup.read_bytes() != backup_bytes:
        raise RuntimeError("Cold verification or repeated export modified the published backup")

    traces = []
    for source, output in ((journal, work / "source trace.jsonl"),
                           (backup, work / "copy trace \u0436.jsonl")):
        options = ("--db", source, "--output", output, "--allow-private-export",
                   "--expected-head", head, "--start-tick", "1", "--frame-limit", "3")
        trace = invoke(trace_launcher, *options)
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
        invoke(trace_launcher, *options, reject=True)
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


def check_room_geometry(python, work, checkout):
    """Run the recovered geometry contracts against the installed package."""
    tests = checkout / "plugins" / "aquarium" / "tests"
    for module in ("test_room_wall_clearance.py", "test_obstacle_geometry_audit.py"):
        run(python, "-I", tests / module, "-v", cwd=work)
    print(f"INSTALLED_AQUARIUM_ROOM_GEOMETRY_OK os={os.name} suites=2")


def check_rigid_cloth_benchmark(launcher, work):
    """Summarize two synthetic observations through the installed console script."""
    document = {
        "schema": "mojum.rigid-cloth-benchmark/1",
        "provenance": "PUBLIC_SYNTHETIC",
        "consent": True,
        "rig": {"asset_id": "fixture-rig", "revision": "r1", "dof": 1,
                "vertices": 3, "constraints": 1},
        "engine": {"name": "pbd-xpbd", "version": "fixture/1", "threads": 1,
                   "platform": "synthetic"},
        "runs": [
            {"cpu_ms": 2.0, "rss_mib": 8.0, "ik_residual": None,
             "limit_violations": 0, "contact_penetration_mm": 0.1},
            {"cpu_ms": 4.0, "rss_mib": 12.0, "ik_residual": 0.25,
             "limit_violations": 1, "contact_penetration_mm": 0.2},
        ],
    }
    source = work / "rigid cloth observations \u0436.json"
    source.write_text(json.dumps(document), encoding="utf-8")
    original = source.read_bytes()
    expected = {
        "schema": document["schema"], "provenance": document["provenance"],
        "engine": document["engine"], "rig": document["rig"], "sample_count": 2,
        "cpu_ms": {"median": 3.0, "p95": 4.0, "max": 4.0},
        "rss_mib": {"median": 10.0, "max": 12.0},
        "ik_residual": {"sample_count": 1, "max": 0.25},
        "limit_violations": 1, "contact_penetration_mm_max": 0.2,
        "measurement_status": "externally_measured_input_not_verified_by_this_tool",
    }
    canonical = json.dumps(expected, sort_keys=True, separators=(",", ":"), allow_nan=False)
    expected["sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    result = installed_command_result(launcher, work, source)
    if result.returncode or result.stderr or json.loads(result.stdout) != expected:
        raise RuntimeError(f"Installed rigid-cloth benchmark report disagreed: {result!r}")
    output = work / "rigid cloth summary.json"
    written = installed_command_result(launcher, work, source, "--output", output)
    if (written.returncode or written.stderr or written.stdout
            or json.loads(output.read_text(encoding="utf-8")) != expected
            or source.read_bytes() != original):
        raise RuntimeError(f"Installed rigid-cloth benchmark output disagreed: {written!r}")
    print(f"INSTALLED_AQUARIUM_RIGID_CLOTH_BENCHMARK_OK os={os.name} samples=2")


def check_offline_assets(designer, viewer, work, checkout, *, from_artifact):
    """Verify both published HTML tools through their installed CLI entry."""
    data = Path("plugins/aquarium/src/mojum_aquarium/data")
    cases = (
        ("trace_viewer", viewer, "aquarium_trace_viewer.html", "mojum.trace-viewer.export/1"),
        ("room_designer", designer, "room_designer.html", "mojum.room-designer.export/1"),
    )
    for module, executable, filename, schema in cases:
        output = work / f"{module} # % \u0436.html"
        result = installed_command_result(executable, work, "--output", output)
        if result.returncode:
            raise RuntimeError(f"{module} export failed: {result.stderr!r}")
        exported = output.read_bytes()
        receipt = {"schema": schema, "bytes": len(exported),
                   "sha256": hashlib.sha256(exported).hexdigest()}
        # The Linux producer uses the committed blob; a local Windows
        # build uses its checkout bytes, which Git may have converted to CRLF.
        asset_path = data / filename
        if from_artifact:
            expected = subprocess.check_output(
                ["git", "cat-file", "blob", f"HEAD:{asset_path.as_posix()}"],
                cwd=checkout, timeout=60,
            )
        else:
            expected = (checkout / asset_path).read_bytes()
        if exported != expected or json.loads(result.stdout) != receipt:
            raise RuntimeError(f"{module} export did not match the shipped HTML and receipt")
        repeat = installed_command_result(executable, work, "--output", output)
        if (repeat.returncode != 2 or repeat.stdout or "already exists" not in repeat.stderr
                or output.read_bytes() != exported):
            raise RuntimeError(f"{module} did not preserve the already exported HTML")
    print(f"INSTALLED_AQUARIUM_OFFLINE_HTML_OK os={os.name} assets={len(cases)}")


def check_authored_room(checker, host, aquarium, work):
    """Validate a room draft, then keep its identity through a cold host restart."""
    draft = work / "authored room # % \u0436.json"
    original = ('{"schema":"mojum.world.point-room-draft/1",'
                '"width":5,"height":4,"obstacles":[[2,1,0.1,2]],"start":[1,2]}')
    draft.write_text(original, encoding="utf-8")
    original_bytes = draft.read_bytes()
    result = installed_command_result(checker, work, draft, "--format", "json")
    if result.returncode or result.stderr:
        raise RuntimeError(f"Installed room validator failed: {result.stderr!r}")
    report = json.loads(result.stdout)
    summary = report["summary"]
    if (report["schema"] != "mojum.room-spec-report/1" or not report["valid"] or report["errors"]
            or draft.read_bytes() != original_bytes
            or (summary["width"], summary["height"], summary["obstacle_count"],
             summary["start"], summary["number_tokens_preserved"]) != ("5", "4", 1, ["1", "2"], True)):
        raise RuntimeError("Installed room validator did not preserve the authored draft")

    invalid = work / "invalid room # % \u0436.json"
    invalid.write_text(original.replace('"width":5', '"width":0'), encoding="utf-8")
    invalid_bytes = invalid.read_bytes()
    entries = set(work.iterdir())
    rejected = installed_command_result(checker, work, invalid, "--format", "json")
    if rejected.returncode != 1 or rejected.stderr:
        raise RuntimeError(f"Installed room validator did not reject an invalid draft: {rejected!r}")
    report = json.loads(rejected.stdout)
    if (report["schema"] != "mojum.room-spec-report/1" or report["valid"]
            or report["summary"] is not None or "width must be greater than zero" not in report["errors"]
            or invalid.read_bytes() != invalid_bytes or draft.read_bytes() != original_bytes
            or set(work.iterdir()) != entries):
        raise RuntimeError("Installed room validator changed an invalid draft or its structured report")

    journal = work / "authored journal \u0436.sqlite3"
    control = work / "authored direct.sqlite3"
    common = ("--room-file", str(draft), "--neural-mode", "disabled")
    host_options = (*common, "--interval-ms", "20")
    first = checkpoint(host, work, journal, 1, *host_options)
    resumed = checkpoint(host, work, journal, 2, *host_options,
                         "--expected-head", first["journal_head"])
    direct = checkpoint(host, work, control, 3, *host_options)
    head = resumed["journal_head"]
    if ((first["start_tick"], first["end_tick"], first["journal_events"],
         resumed["start_tick"], resumed["end_tick"], resumed["journal_events"])
            != (0, 1, 2, 1, 3, 4) or head != direct["journal_head"]):
        raise RuntimeError("Authored room did not resume as the same journal")
    replay = (*common, "--motor-mode", "developmental_fixture",
              "--sensory-mode", "toy_probe", "--sensory-scene", "empty",
              "--temporal-mode", "range_guided")
    saved = checkpoint(aquarium, work, journal, 0, *replay, "--expected-head", head)
    if saved != checkpoint(aquarium, work, control, 0, *replay, "--expected-head", head):
        raise RuntimeError("Authored-room cold checkpoint diverged from uninterrupted control")

    changed = work / "different room \u0436.json"
    changed.write_text(original.replace('"width":5', '"width":6'), encoding="utf-8")
    refused = launcher_result(host, work, journal, 1, "--room-file", str(changed),
                              "--neural-mode", "disabled", "--interval-ms", "20",
                              "--expected-head", head)
    if refused.returncode != 2 or refused.stdout:
        raise RuntimeError("Installed host did not reject a changed room")
    if saved != checkpoint(aquarium, work, journal, 0, *replay, "--expected-head", head):
        raise RuntimeError("Changed-room rejection modified the committed journal")
    print(f"INSTALLED_AQUARIUM_AUTHORED_ROOM_OK os={os.name} ticks=3 events=4")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheelhouse", type=Path, help="Use an existing hashed artifact without rebuilding")
    parser.add_argument("--real-viewer", action="store_true",
                        help="Exercise the installed viewer in desktop Chrome")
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
        inspector = scripts / ("mojum-aquarium-inspect.exe" if os.name == "nt" else "mojum-aquarium-inspect")
        executable_suffix = ".exe" if os.name == "nt" else ""
        legacy_inspector = scripts / ("mojum-aquarium-wire" + executable_suffix)
        legacy_mobility = scripts / ("mojum-motor-mobility" + executable_suffix)
        motor_play_evaluator = scripts / ("mojum-motor-play-v2" + executable_suffix)
        backup_launcher = scripts / ("mojum-aquarium-backup" + executable_suffix)
        trace_launcher = scripts / ("mojum-aquarium-trace-export" + executable_suffix)
        viewer = scripts / ("mojum-aquarium-viewer" + executable_suffix)
        designer = scripts / ("mojum-room-designer" + executable_suffix)
        checker = scripts / ("mojum-room-check" + executable_suffix)
        mobility = scripts / ("mojum-aquarium-mobility" + executable_suffix)
        rigid_cloth_benchmark = scripts / ("mojum-rigid-cloth-benchmark" + executable_suffix)
        school = scripts / ("mojum-school" + executable_suffix)
        school_verify = scripts / ("mojum-school-verify" + executable_suffix)
        vrm_pose_projector = scripts / ("mojum-vrm-projector-export" + executable_suffix)
        host = scripts / ("mojum-host.exe" if os.name == "nt" else "mojum-host")
        run(python, "-I", "-m", "pip", "install", "--no-index",
            "--require-hashes", "-r", manifest, cwd=wheels)
        run(python, "-I", "-m", "pip", "check", cwd=work)
        console_smoke = checkout / "integration_tests" / "installed_console_entrypoints_smoke.py"
        run(python, "-I", console_smoke, checkout / "pyproject.toml", cwd=work)
        run(python, "-I", console_smoke, checkout / "plugins/aquarium/pyproject.toml", cwd=work)
        run(python, "-I", checkout / "integration_tests/installed_product_scope_smoke.py", cwd=work)
        run(python, "-I", checkout / "integration_tests/installed_gpu_placement_smoke.py", cwd=work)
        run(python, "-I", checkout / "integration_tests/installed_local_cpu_capacity_smoke.py", cwd=work)
        run(python, "-I", checkout / "integration_tests/installed_gpu_canary_smoke.py", cwd=work)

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
        infant_play = scripts / ("mojum-infant-play" + executable_suffix)
        check_infant_play(infant_play, work)
        check_school_fixtures(python, school, school_verify, work)
        check_vrm_pose_projector(vrm_pose_projector, work)
        # Reuse the standalone sensory journal's positive cold-replay contracts
        # against the same installed wheels, including the exact-size graph.
        run(python, "-I", checkout / "plugins/aquarium/tests/test_sensory_curiosity_lab.py", "-v",
            "SensoryCuriosityTests.test_installed_cli_split_trace_matches_uninterrupted_and_summary_only",
            cwd=work)
        run(python, "-I", checkout / "plugins/aquarium/tests/test_sensory_graph_input.py", "-v",
            "SensoryGraphInputTests.test_packaged_and_exact_byte_limit_custom_graphs_cold_resume",
            cwd=work)
        print(f"INSTALLED_AQUARIUM_SENSORY_RESUME_OK os={os.name} cases=2")
        check_paced_host(host, launcher, inspector, legacy_inspector, work)
        thermal_test = checkout / "plugins" / "aquarium" / "tests" / "test_world_thermal.py"
        run(python, "-I", thermal_test, "-v", cwd=work)
        print(f"INSTALLED_AQUARIUM_AMBIENT_THERMAL_OK os={os.name}")

        # Check that both installed startup paths leave ordinary SQLite files alone.
        preflight_tests = checkout / "plugins" / "aquarium" / "tests" / "test_aquarium_cli_preflight.py"
        run(python, "-I", preflight_tests, "-v",
            "AquariumCliPreflightTests.test_startup_clis_refuse_unrelated_sqlite_and_allow_blank_or_owned_store",
            cwd=work)
        print(f"INSTALLED_AQUARIUM_DB_ADMISSION_OK os={os.name} startup_clis=2")

        package_tests = checkout / "plugins" / "aquarium" / "tests" / "test_installable_package.py"
        run(python, "-I", package_tests, "-v", cwd=work)
        print(f"INSTALLED_AQUARIUM_PACKAGE_CONTRACT_OK os={os.name} cases=4")

        # Exercise the actual installed Core archive alias on legacy consoles.
        run(python, "-I", "-m", "unittest", "discover", "-s", checkout / "tests",
            "-p", "test_physical_segment_archive.py", "-k", "SegmentArchiveCLIStdoutTests",
            "-v", cwd=work)
        print(f"INSTALLED_NOOSPHERE_ARCHIVE_CLI_OK os={os.name} cases=3")

        run(python, "-I", checkout / "integration_tests/installed_offline_optional_smoke.py", cwd=work)

        graph_cli = scripts / ("mojum-graph-audit" + executable_suffix)
        graph_fixture = checkout / "plugins" / "aquarium" / "src" / "mojum_aquarium" / "data" / "first_loop.json"
        upgraded, restored = work / "graph.audit-v2.json", work / "graph.restored-v1.json"
        for operation, source, output in (
            ("audit", graph_fixture, ()),
            ("upgrade", graph_fixture, ("--output", upgraded)),
            ("downgrade", upgraded, ("--output", restored)),
        ):
            receipt = installed_command_result(graph_cli, work, operation, "--input", source, *output)
            if (receipt.returncode or receipt.stderr
                    or json.loads(receipt.stdout)["execution"] != "NOT_PERFORMED"):
                raise RuntimeError(f"Installed graph audit {operation} failed: {receipt.stderr!r}")
        if json.loads(restored.read_bytes()) != json.loads(graph_fixture.read_bytes()):
            raise RuntimeError("Installed graph audit did not round-trip the original fixture")
        saved_graph = upgraded.read_bytes()
        duplicate = installed_command_result(graph_cli, work, "upgrade", "--input", graph_fixture,
                                             "--output", upgraded)
        if duplicate.returncode != 2 or duplicate.stdout or upgraded.read_bytes() != saved_graph:
            raise RuntimeError("Installed graph audit replaced an existing export")
        print(f"INSTALLED_CORE_GRAPH_AUDIT_CLI_OK os={os.name}")
        run(python, "-I", checkout / "integration_tests/installed_noosphere_demo_smoke.py", cwd=work)
        run(python, "-I", checkout / "integration_tests/installed_sqlite_schema_fingerprint_smoke.py", cwd=work)

        fixture_cli = scripts / ("mojum-fixture" + executable_suffix)
        fixture = installed_command_result(fixture_cli, work, "--ticks", "2")
        if fixture.returncode or fixture.stderr:
            raise RuntimeError(f"Installed fixture CLI failed: {fixture.stderr!r}")
        report = json.loads(fixture.stdout)
        if report["tick"] != 2 or report["last_episode"] is None:
            raise RuntimeError("Installed fixture CLI did not report two ticks and an episode")
        print(f"INSTALLED_CORE_LEGACY_FIXTURE_OK os={os.name} ticks=2")
        check_fixture_unicode_stdout(fixture_cli, work,
                                     checkout / "src/mojum_compat/data/first_loop.json")

        run(python, "-I", checkout / "tests" / "test_gpu_legion_artifact_check.py", "-v",
            "ArtifactCheckTests.test_missing_descriptor_flags_fail_closed_without_open",
            "ArtifactCheckTests.test_installed_console_receipt_and_source_unchanged", cwd=work)
        print(f"INSTALLED_CORE_GGUF_ARTIFACT_CHECK_OK os={os.name} cases=2")
        if os.name == "nt":
            print("INSTALLED_CORE_GGUF_WINDOWS_UNICODE_FILE_OK verified=yes source_unchanged=yes")

        # Exercise the accepted bootstrap invariants on both installed paths.
        tests = checkout / "plugins" / "aquarium" / "tests"
        run(python, "-I", tests / "test_aquarium.py", "-v",
            "AquariumIntegrationTests.test_admitted_clock_cannot_change_mid_journal",
            "AquariumIntegrationTests.test_admitted_runtime_selectors_cannot_change_mid_journal",
            cwd=work)
        graph_tests = tests / "test_aquarium_graph_execution_admission.py"
        run(python, "-I", graph_tests, "-v",
            "AquariumGraphExecutionAdmissionTests.test_graph_reader_and_caller_cannot_change_pinned_execution",
            "AquariumGraphExecutionAdmissionTests.test_configuration_views_preserve_manifest_identity_and_cold_continuation",
            cwd=work)
        print(f"INSTALLED_AQUARIUM_PINNED_BOOTSTRAP_OK os={os.name} cases=4")

        # Run the recovered offline timing contracts against installed wheels.
        for module in ("test_development_clock.py", "test_body_observation_liveness.py"):
            run(python, "-I", tests / module, "-v", cwd=work)
        print(f"INSTALLED_AQUARIUM_SYNTHETIC_TIMING_OK os={os.name} suites=2")

        # Run the recovered offline joint-sample audits against installed wheels.
        for module in ("test_joint_limits.py", "test_joint_continuity.py"):
            run(python, "-I", tests / module, "-v", cwd=work)
        print(f"INSTALLED_AQUARIUM_SYNTHETIC_JOINT_AUDITS_OK os={os.name} suites=2")
        run(python, "-I", tests / "test_physics_observation.py", "-v", cwd=work)
        print(f"INSTALLED_AQUARIUM_PASSIVE_PHYSICS_OK os={os.name}")

        # Exercise the installed transfer's platform-specific publication
        # path with short synthetic v2B journals, without external fixtures.
        transfer_tests = checkout / "plugins" / "aquarium" / "tests" / "test_v2a_v2b_migration.py"
        run(python, "-I", transfer_tests, "-v",
            "TransferDestinationSidecarTests.test_clean_destination_still_reopens_at_the_reported_head",
            "TransferDestinationSidecarTests.test_frame_budget_rejects_before_opening_the_source_for_replay",
            cwd=work)
        print(f"INSTALLED_AQUARIUM_TRANSFER_OK os={os.name} cases=2")
        check_room_observations(python, work, checkout)
        for module in ("test_frozen_heldout_sensory.py", "test_temporal_range_benchmark.py"):
            run(python, "-I", tests / module, "-v", cwd=work)
        print(f"INSTALLED_AQUARIUM_SENSORY_BENCHMARKS_OK os={os.name} suites=2")
        check_lifecycle(python, launcher, work)
        # Run the recovered point-object state/replay contract on installed wheels.
        run(python, "-I", tests / "test_world_objects.py", "-v", cwd=work)
        print(f"INSTALLED_AQUARIUM_WORLD_OBJECTS_OK os={os.name}")
        check_backup_trace(backup_launcher, trace_launcher, launcher, work, journal, resumed)
        run(python, "-I", tests / "test_audio_energy.py", "-v", cwd=work)
        print(f"INSTALLED_AQUARIUM_AUDIO_ENERGY_OK os={os.name}")
        check_room_geometry(python, work, checkout)
        for module in ("test_character_assets.py", "test_vrm_asset_policy.py",
                       "test_vrm_pose_interpolation.py", "test_vrm_pose_endpoint_precision.py"):
            run(python, "-I", tests / module, "-v", cwd=work)
        print(f"INSTALLED_AQUARIUM_VISUAL_CONTRACTS_OK os={os.name} suites=4")
        check_offline_assets(designer, viewer, work, checkout, from_artifact=options.wheelhouse is not None)
        check_authored_room(checker, host, launcher, work)
        for module in ("test_cloth_contact_telemetry.py", "test_cloth_damage.py",
                       "test_cloth_schedule.py", "test_cloth_self_intersection.py",
                       "test_cloth_snapshot.py"):
            run(python, "-I", tests / module, "-v", cwd=work)
        print(f"INSTALLED_AQUARIUM_CLOTH_CONTRACTS_OK os={os.name} suites=5")
        check_rigid_cloth_benchmark(rigid_cloth_benchmark, work)
        check_mobility_audit(mobility, legacy_mobility, launcher, work)
        check_motor_play_evaluator(python, motor_play_evaluator, work)
        print(f"INSTALLED_AQUARIUM_LEGACY_CLI_ALIASES_OK os={os.name} cases=3")
        for name in ("test_world_surface.py", "test_world_temperature.py"):
            run(python, "-I", tests / name, "-v", cwd=work)
        print(f"INSTALLED_AQUARIUM_SURFACE_TEMPERATURE_OK os={os.name} suites=2")

        if options.real_viewer:
            browser_smoke = checkout / "plugins/aquarium/tests/smoke_real_chromium_viewer.py"
            run(python, "-I", browser_smoke, "--desktop-only", cwd=work)
            print(f"INSTALLED_AQUARIUM_REAL_VIEWER_OK os={os.name} mode=desktop")


if __name__ == "__main__":
    main()

"""Exercise an external ledger through the archive's offline CLI."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


def check(archive, sample, directory, resume_python):
    def run(*args, valid=True, python=sys.executable):
        result = subprocess.run([python, "-IS", archive, *args], cwd=directory,
                                env={"PATH": ""}, capture_output=True, timeout=10)
        if valid:
            result.check_returncode()
        elif result.returncode == 0 or result.stdout:
            raise AssertionError("invalid input accepted or trace emitted")
        return result.stdout

    ledger = directory / "ledger.json"
    ledger.write_bytes(sample.read_bytes())
    other = directory / "other-valid-ledger.json"
    with zipfile.ZipFile(archive) as app:
        graph = json.loads(app.read("graph.json"))
    other.write_text(json.dumps(graph["nodes"][0]["config"]["ledger"]))
    opts = ("--ledger", ledger)
    rows = [json.loads(line) for line in run(*opts).splitlines()]
    assert [r["heartbeat_bpm"] for r in rows] == [60, 60, 48, 48]
    for mode in ("--heartbeat", "--episodes"):
        full = run(mode, *opts)
        rows = [json.loads(line) for line in full.splitlines()]
        pulses = [r["sensory"]["heartbeat"] if mode == "--episodes" else r for r in rows]
        assert [p["phase_milli"] for p in pulses] == [0, 250, 500, 700, 900]
        cursor = directory / mode
        prefix = run(mode, *opts, "--stop-at", "2", "--save", cursor)
        run(mode, "--resume", cursor, valid=False)
        run(mode, "--ledger", other, "--resume", cursor, valid=False)
        ledger.write_text(json.dumps(json.loads(ledger.read_bytes()), sort_keys=True))
        suffix = run(mode, *opts, "--resume", cursor, python=resume_python)
        assert prefix + suffix == full

    late = json.loads(sample.read_bytes())
    late["events"][0]["valid_from_tick"] = 12
    payload = {"events": late["events"], "seed": late["seed"]}
    wire = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    late["revision"] = hashlib.sha256(wire).hexdigest()
    ledger.write_text(json.dumps(late))
    projected = [json.loads(line) for line in run(*opts, "--ticks", "20").splitlines()]
    assert [row["heartbeat_bpm"] for row in projected] == [60] * 12 + [48] * 8
    for mode in ("--episodes", "--heartbeat"):
        cursor = directory / f"late-{mode}"
        prefix = run(mode, *opts, "--stop-at", "12", "--save", cursor)
        run(mode, *opts, "--resume", cursor, "--ticks", "11", valid=False)
        suffix = run(mode, *opts, "--resume", cursor, "--ticks", "20", python=resume_python)
        assert len(prefix.splitlines()) == 12 and len(suffix.splitlines()) == 8
        assert prefix + suffix == run(mode, *opts, "--ticks", "20")
        assert run(mode, *opts, "--resume", cursor, "--ticks", "12") == b""
    for boundary in ("-1", "10001"):
        run("--episodes", "--ticks", boundary, valid=False)

    bad = json.loads(ledger.read_bytes())
    bad["events"][0]["delta"] += 1
    ledger.write_text(json.dumps(bad))
    cursor = directory / "invalid.cursor"
    run("--episodes", *opts, "--stop-at", "0", "--save", cursor, valid=False)
    assert not cursor.exists()
    ledger.write_text('{"seed":{},"seed":{}}')
    run(*opts, valid=False)


if __name__ == "__main__":
    resume_python = str(Path(sys.argv[3]).resolve()) if len(sys.argv) > 3 else sys.executable
    with tempfile.TemporaryDirectory() as temp:
        check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(temp), resume_python)
    if len(sys.argv) > 3:
        print("EXTERNAL_LEDGER_CROSS_PYTHON_REPLAY_OK modes=2 splits=2")

"""Verify the packaged GENESIS-to-episode trace outside the checkout."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def check(archive):
    with tempfile.TemporaryDirectory() as cwd:
        output = subprocess.check_output(
            [sys.executable, "-IS", archive, "--episodes"],
            cwd=cwd, env={"PATH": ""}, timeout=10,
        )
    rows = [json.loads(line) for line in output.splitlines()]
    expected = []
    # Integrate 60 bpm before tick 2 and 67 bpm thereafter at 250 ms per step.
    beat_units = 0
    for tick in range(5):
        beat, remainder = divmod(beat_units, 240)
        time_ns = tick * 250_000_000
        expected.append({
            "tick": tick, "observed_at_ns": time_ns,
            "provenance": "in-memory-fixture-not-Noosphere",
            "sensory": {
                "kind": "interoception", "observed_at_ns": time_ns,
                "heartbeat": {"beat_index": beat, "phase_milli": 1000 * remainder // 240,
                              "pulse": remainder < 30, "synthetic": True},
            },
            "brain_observation": {"status": "UNIMPLEMENTED", "action": None,
                                  "world_light": "dim", "sensory_kind": "interoception"},
        })
        beat_units += 60 if tick < 2 else 67
    if rows != expected:
        raise AssertionError(f"Unexpected first-loop episodes: {rows!r}")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())

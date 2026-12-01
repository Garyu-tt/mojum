"""Check fresh-process replay against the portable demo supplied on the CLI."""
import subprocess
import sys
import tempfile
from pathlib import Path


def check(archive, directory):
    def run(app, *options, success=True):
        result = subprocess.run(
            [sys.executable, "-IS", app, "--heartbeat", *options],
            cwd=directory, env={"PATH": ""}, capture_output=True, timeout=10,
        )
        if success:
            result.check_returncode()
        elif result.returncode == 0 or result.stdout:
            raise AssertionError("invalid cursor accepted or trace emitted")
        return result.stdout

    rows = run(archive).splitlines(keepends=True)
    if len(rows) != 5:
        raise AssertionError("expected five heartbeat records")
    for tick in range(6):
        cursor = directory / f"split-{tick}"
        prefix = run(archive, "--stop-at", str(tick), "--save", cursor)
        suffix = run(archive, "--resume", cursor)
        if prefix != b"".join(rows[:tick]) or suffix != b"".join(rows[tick:]):
            raise AssertionError(f"trace diverged at split {tick}")

    changed = directory / "changed.pyz"
    changed.write_bytes(archive.read_bytes() + b"\n")
    run(changed, "--resume", cursor, success=False)
    cursor.write_bytes(cursor.read_bytes().replace(b" 5 ", b" 3 "))
    run(archive, "--resume", cursor, success=False)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        check(Path(sys.argv[1]).resolve(), Path(temp))

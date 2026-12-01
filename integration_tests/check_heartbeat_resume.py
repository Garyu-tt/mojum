"""Check fresh-process replay against the portable demo supplied on the CLI."""
import subprocess
import sys
import tempfile
from pathlib import Path


def check(archive, directory, resume_python, mode, other_mode):
    def run(app, *options, success=True, python=sys.executable, trace=mode):
        result = subprocess.run(
            [python, "-IS", app, trace, *options],
            cwd=directory, env={"PATH": ""}, capture_output=True, timeout=10,
        )
        if success:
            result.check_returncode()
        elif result.returncode == 0 or result.stdout:
            raise AssertionError(f"expected failure with empty stdout for {options!r}")
        return result.stdout

    rows = run(archive).splitlines(keepends=True)
    if len(rows) != 5:
        raise AssertionError("expected five trace records")
    for tick in range(6):
        cursor = directory / f"{mode}-split-{tick}"
        prefix = run(archive, "--stop-at", str(tick), "--save", cursor)
        suffix = run(archive, "--resume", cursor, python=resume_python)
        if prefix != b"".join(rows[:tick]) or suffix != b"".join(rows[tick:]):
            raise AssertionError(f"trace diverged at split {tick}")

    first = directory / f"{mode}-split-1"
    second = directory / f"{mode}-next"
    # Retrying a completed segment must preserve both cursors and emit nothing.
    middle = run(archive, "--resume", first, "--stop-at", "3", "--save", second,
                 python=resume_python)
    if middle != b"".join(rows[1:3]) or run(archive, "--resume", second) != b"".join(rows[3:]):
        raise AssertionError("chained cursor did not preserve the trace")
    before = first.read_bytes(), second.read_bytes()
    for destination in (first, second):
        run(archive, "--resume", first, "--stop-at", "3", "--save", destination, success=False)
    if before != (first.read_bytes(), second.read_bytes()):
        raise AssertionError("failed continuation modified a cursor")

    rejected = directory / f"{mode}-rejected"
    run(archive, "--resume", second, "--stop-at", "1", "--save", rejected, success=False)
    run(archive, "--resume", second, "--stop-at", "4", "--save", rejected,
        trace=other_mode, success=False)
    if rejected.exists():
        raise AssertionError("invalid continuation published a cursor")
    run(archive, "--resume", cursor, trace=other_mode, success=False)
    saved = cursor.read_bytes()
    run(archive, "--stop-at", "2", "--save", cursor, success=False)
    if cursor.read_bytes() != saved:
        raise AssertionError("failed save changed an existing cursor")
    run(archive, "--stop-at", "2", "--save", directory / "missing" / "cursor", success=False)

    changed = directory / "changed.pyz"
    changed.write_bytes(archive.read_bytes() + b"\n")
    run(changed, "--resume", cursor, success=False)
    cursor.write_bytes(cursor.read_bytes().replace(b" 5 ", b" 3 "))
    run(archive, "--resume", cursor, success=False)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        archive = Path(sys.argv[1]).resolve()
        resume_python = sys.argv[2] if len(sys.argv) > 2 else sys.executable
        check(archive, Path(temp), resume_python, "--heartbeat", "--episodes")
        check(archive, Path(temp), resume_python, "--episodes", "--heartbeat")

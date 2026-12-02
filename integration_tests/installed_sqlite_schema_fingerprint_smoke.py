"""Exercise the installed metadata-only schema fingerprint on a local fixture."""

from contextlib import closing
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import sysconfig
import tempfile


def main():
    entries = {entry.name: entry.value for entry in distribution("mojum-core").entry_points
               if entry.group == "console_scripts"}
    assert entries["mojum-sqlite-schema-fingerprint"] == "mojum_compat.sqlite_schema_fingerprint:main"
    suffix = ".exe" if os.name == "nt" else ""
    launcher = Path(sysconfig.get_path("scripts")) / ("mojum-sqlite-schema-fingerprint" + suffix)
    module = [sys.executable, "-I", "-m", "mojum_compat.sqlite_schema_fingerprint"]
    env = {key: value for key, value in os.environ.items()
           if key.upper() not in {"PYTHONPATH", "PYTHONHOME"}}
    env.update(PYTHONNOUSERSITE="1", PYTHONUTF8="1")

    with tempfile.TemporaryDirectory(prefix="schema %# снимок ") as folder:
        work = Path(folder)
        path = work / "private %# схема.sqlite3"
        with closing(sqlite3.connect(path)) as db:
            assert db.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
            with db:
                db.execute("CREATE TABLE fixture_private(value TEXT)")
                db.execute("INSERT INTO fixture_private VALUES ('synthetic-private-first')")

        def invoke(command, source):
            return subprocess.run([*command, str(source)], cwd=work, env=env,
                                  capture_output=True, encoding="utf-8", timeout=60)

        def inspect(expected_entries):
            before = path.read_bytes()
            assert set(work.iterdir()) == {path}
            outputs = []
            for command in ([str(launcher)], module):
                result = invoke(command, path)
                assert result.returncode == 0 and not result.stderr, result
                report = json.loads(result.stdout)
                assert set(report) == {"schema", "entries", "sha256"}
                assert report["schema"] == "mojum.sqlite.schema-fingerprint/1"
                assert report["entries"] == expected_entries
                assert re.fullmatch(r"[0-9a-f]{64}", report["sha256"])
                assert path.read_bytes() == before and set(work.iterdir()) == {path}
                outputs.append(result.stdout)
            assert outputs[0] == outputs[1]
            return outputs[0]

        first = inspect(1)
        with closing(sqlite3.connect(path)) as db:
            with db:
                db.execute("UPDATE fixture_private SET value = 'synthetic-private-second'")
        assert inspect(1) == first
        with closing(sqlite3.connect(path)) as db:
            with db:
                db.execute("CREATE INDEX fixture_index ON fixture_private(value)")
        indexed = inspect(2)
        assert json.loads(indexed)["sha256"] != json.loads(first)["sha256"]

        missing = work / "missing %# схема.sqlite3"
        before = path.read_bytes()
        for command in ([str(launcher)], module):
            rejected = invoke(command, missing)
            assert rejected.returncode == 2 and not rejected.stdout, rejected
            assert rejected.stderr.strip() == "schema audit rejected: database is unavailable"
            assert not missing.exists()
            assert path.read_bytes() == before and set(work.iterdir()) == {path}

    print(f"INSTALLED_CORE_SQLITE_SCHEMA_FINGERPRINT_OK os={os.name} snapshots=3 source_unchanged=yes")


if __name__ == "__main__":
    main()

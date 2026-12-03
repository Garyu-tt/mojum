"""Aquarium CLI rejects invalid input and reports recoverable journal errors."""

from contextlib import closing, redirect_stdout
from importlib.resources import files
from io import StringIO
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from mojum_aquarium.cli_seed import MAX_SEED_BYTES, load_seed_file


class AquariumCliPreflightTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "new.sqlite3"

    def run_cli(self, ticks, *options):
        return subprocess.run(
            [sys.executable, "-I", "-m", "mojum_aquarium.aquarium", "--db", str(self.db),
             "--ticks", str(ticks), *options],
            cwd=self.db.parent,
            capture_output=True, text=True, timeout=30,
        )

    def test_invalid_movement_does_not_create_journal(self):
        for flag, value in (("--dx", "nan"), ("--dy", "inf"),
                            ("--dx", "1001"), ("--dy", "-1001")):
            with self.subTest(flag=flag, value=value):
                result = self.run_cli(1, flag, value)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("movement", result.stderr)
                self.assertFalse(self.db.exists())

    def test_over_budget_diagonal_rejected_before_bootstrap(self):
        for ticks in (0, 1):
            with self.subTest(ticks=ticks):
                result = self.run_cli(ticks, "--dx", "600", "--dy", "-801")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("movement", result.stderr)
                self.assertEqual(list(self.db.parent.iterdir()), [])

    def test_limit_diagonal_commits_and_rejected_vector_preserves_checkpoint(self):
        accepted = self.run_cli(1, "--dx", "600", "--dy", "-800")
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        checkpoint = json.loads(accepted.stdout)
        self.assertEqual((checkpoint["tick"], checkpoint["stored_events"]), (1, 2))

        rejected = self.run_cli(2, "--dx", "600", "--dy", "-801")
        self.assertEqual(rejected.returncode, 2, rejected.stderr)
        reopened = self.run_cli(0)
        self.assertEqual(reopened.returncode, 0, reopened.stderr)
        self.assertEqual(json.loads(reopened.stdout), checkpoint)

    def test_missing_or_malformed_genome_does_not_create_journal(self):
        genome = self.db.with_name("genome.json")
        inputs = {
            "missing file": None,
            "malformed JSON": b"{",
            "invalid UTF-8": b"\xff",
            "deeply nested malformed JSON": b"[" * 2000,
        }
        for description, data in inputs.items():
            with self.subTest(description=description):
                if data is not None:
                    genome.write_bytes(data)
                result = self.run_cli(1, "--genome", str(genome))
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("--genome requires a readable UTF-8 JSON file", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertFalse(self.db.exists())

    def test_invalid_genome_schema_preserves_existing_journal(self):
        started = self.run_cli(1)
        self.assertEqual(started.returncode, 0, started.stderr)
        before = self.db.read_bytes()
        genome = self.db.with_name("genome.json")
        genome.write_text("{}", encoding="utf-8")

        result = self.run_cli(1, "--genome", str(genome))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("invalid --genome", result.stderr)
        self.assertIn("seed must have exactly", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.db.read_bytes(), before)

    def test_startup_clis_refuse_unrelated_sqlite_and_allow_blank_or_owned_store(self):
        for module, options in (("aquarium", ()), ("portable_host", ("--interval-ms", "20"))):
            with self.subTest(module=module):
                foreign = self.db.with_name(f"{module}-unrelated.sqlite3")
                with closing(sqlite3.connect(foreign)) as db:
                    db.execute("CREATE TABLE notes (label TEXT)")
                    db.execute("INSERT INTO notes VALUES ('keep me')")
                    db.commit()
                if os.name == "posix":
                    foreign.chmod(0o640)
                before = foreign.read_bytes(), foreign.stat().st_mode

                def invoke(db, *extra):
                    return subprocess.run(
                        [sys.executable, "-I", "-m", f"mojum_aquarium.{module}",
                         "--db", str(db), "--ticks", "1", *options, *extra], cwd=self.db.parent,
                        capture_output=True, encoding="utf-8", timeout=30,
                    )

                refused = invoke(foreign)
                self.assertEqual(refused.returncode, 2, refused.stderr)
                self.assertIn("unrelated SQLite database", refused.stderr)
                self.assertEqual(refused.stdout, "")
                self.assertNotIn("Traceback", refused.stderr)
                self.assertEqual((foreign.read_bytes(), foreign.stat().st_mode), before)
                self.assertFalse(any(foreign.with_name(foreign.name + suffix).exists()
                                     for suffix in ("-wal", "-shm", "-journal")))
                with closing(sqlite3.connect(foreign.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                    self.assertEqual(db.execute("SELECT label FROM notes").fetchall(), [("keep me",)])
                    self.assertEqual(db.execute("SELECT name FROM sqlite_schema").fetchall(), [("notes",)])

                blank = self.db.with_name(f"{module}-blank.sqlite3")
                blank.touch()
                started = invoke(blank)
                self.assertEqual(started.returncode, 0, started.stderr)
                first = json.loads(started.stdout)
                continued = invoke(blank, "--expected-head", first["journal_head"])
                self.assertEqual(continued.returncode, 0, continued.stderr)
                final = json.loads(continued.stdout)
                count_key = "stored_events" if module == "aquarium" else "journal_events"
                self.assertEqual((first[count_key], final[count_key]), (2, 3))

    def test_seed_file_admission_is_shared_by_both_startup_clis(self):
        resource = files("mojum_aquarium").joinpath("data", "genesis_seed.json")
        seed = json.loads(resource.read_text(encoding="utf-8"))
        seed["genome_id"] = "fixture-\u661f"
        encoded = json.dumps(seed, ensure_ascii=False).encode("utf-8")
        boundary = encoded + b" " * (MAX_SEED_BYTES - len(encoded))
        self.assertEqual(len(boundary), MAX_SEED_BYTES)
        genome = self.db.with_name("genome.json")

        for module, options in (("aquarium", ()), ("portable_host", ("--interval-ms", "20"))):
            with self.subTest(module=module):
                journal = self.db.with_name(f"{module}.sqlite3")

                def invoke(db, *extra):
                    return subprocess.run(
                        [sys.executable, "-I", "-m", f"mojum_aquarium.{module}",
                         "--db", str(db), "--genome", str(genome), "--ticks", "1",
                         *options, *extra], cwd=self.db.parent,
                        capture_output=True, text=True, encoding="utf-8", timeout=30,
                    )

                genome.write_bytes(boundary)
                started = invoke(journal)
                self.assertEqual(started.returncode, 0, started.stderr)
                receipt = json.loads(started.stdout)
                self.assertEqual(receipt["agent_id"], seed["genome_id"])
                saved = journal.read_bytes()

                for data, diagnostic in (
                    (boundary + b" ", "64 KiB input limit"),
                    (b'{"schema": "first", "schema": "second"}', "duplicate key"),
                    (b'{"schema": NaN}', "finite canonical numbers"),
                ):
                    with self.subTest(diagnostic=diagnostic):
                        genome.write_bytes(data)
                        for db in (self.db, journal):
                            rejected = invoke(db)
                            self.assertEqual(rejected.returncode, 2, rejected.stderr)
                            self.assertIn(diagnostic, rejected.stderr)
                            self.assertNotIn("Traceback", rejected.stderr)
                            self.assertEqual(rejected.stdout, "")
                        self.assertFalse(self.db.exists())
                        self.assertEqual(journal.read_bytes(), saved)

                genome.write_bytes(boundary)
                resumed = invoke(journal, "--expected-head", receipt["journal_head"])
                self.assertEqual(resumed.returncode, 0, resumed.stderr)
                status = json.loads(resumed.stdout)
                self.assertEqual(status["tick"] if module == "aquarium" else status["end_tick"], 2)

    def test_seed_loader_accepts_packaged_zip_resource(self):
        resource = files("mojum_aquarium").joinpath("data", "genesis_seed.json")
        expected = json.loads(resource.read_text(encoding="utf-8"))
        archive = self.db.with_name("resources.zip")
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("genesis_seed.json", resource.read_bytes())
        with zipfile.ZipFile(archive) as bundle:
            self.assertEqual(load_seed_file(zipfile.Path(bundle, "genesis_seed.json")), expected)

    def test_labs_boot_from_zip_resources_without_a_temp_directory(self):
        from mojum_aquarium import infant_play, sensory_curiosity_lab, twin_lab

        data = files("mojum_aquarium").joinpath("data")
        archive = self.db.with_name("lab-inputs.zip")
        with zipfile.ZipFile(archive, "w") as bundle:
            for name in ("first_loop.json", "genesis_seed.json"):
                bundle.writestr("data/" + name, data.joinpath(name).read_bytes())

        left, right = self.db.with_name("left.db"), self.db.with_name("right.db")
        sensory = self.db.with_name("sensory.db")
        cases = (
            (infant_play, ["--db", str(self.db), "--ticks", "1"], [self.db]),
            (sensory_curiosity_lab, ["--db", str(sensory), "--ticks", "1"], [sensory]),
            (twin_lab, ["pair", "--left-db", str(left), "--right-db", str(right),
                        "--left-id", "left", "--right-id", "right"], [left, right]),
        )
        with zipfile.ZipFile(archive) as bundle:
            for module, args, journals in cases:
                with self.subTest(module=module.__name__), patch.object(
                    module, "files", return_value=zipfile.Path(bundle)
                ), patch.object(sys, "argv", [module.__name__, *args]), patch.object(
                    tempfile, "tempdir", str(self.db.parent / "missing-temp")
                ), redirect_stdout(StringIO()) as output:
                    module.main()
                    self.assertIsInstance(json.loads(output.getvalue()), dict)
                    for journal in journals:
                        self.assertTrue(journal.is_file())

    def test_busy_journal_reports_storage_error_and_can_resume(self):
        first = self.run_cli(1)
        self.assertEqual(first.returncode, 0, first.stderr)
        checkpoint = json.loads(first.stdout)
        anchor = ("--expected-head", checkpoint["journal_head"])

        for locking_mode, transaction in (("NORMAL", "IMMEDIATE"), ("EXCLUSIVE", "EXCLUSIVE")):
            with self.subTest(locking_mode=locking_mode):
                with closing(sqlite3.connect(self.db)) as writer:
                    writer.execute(f"PRAGMA locking_mode={locking_mode}")
                    writer.execute(f"BEGIN {transaction}")
                    blocked = self.run_cli(1, *anchor)

                self.assertEqual(blocked.returncode, 1, blocked.stderr)
                self.assertEqual(blocked.stdout, "")
                self.assertIn("cannot access --db SQLite journal: database is locked", blocked.stderr)
                self.assertNotIn("Traceback", blocked.stderr)

        resumed = self.run_cli(1, *anchor)
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        report = json.loads(resumed.stdout)
        self.assertEqual((report["tick"], report["stored_events"]), (2, 3))


if __name__ == "__main__":
    unittest.main()

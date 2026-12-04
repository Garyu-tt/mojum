"""Cold-copy real synthetic Aquarium journals, including WAL and GENESIS replay."""

from contextlib import closing
import copy
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from importlib.resources import files
import tempfile
import unittest
from unittest.mock import patch

from mojum_aquarium import aquarium_cold_copy
from mojum_aquarium.aquarium import Aquarium, AquariumError, V4_MODE
from mojum_aquarium.aquarium_cold_copy import _sha256, export_cold_copy, verify_cold_copy
from mojum_aquarium.aquarium_wire import inspect_journal
from mojum_aquarium.cli_seed import MAX_SEED_BYTES
from mojum.genesis import ACQUISITION_SCHEMA


DATA = files("mojum_aquarium").joinpath("data")
SEED = json.loads((DATA / "genesis_seed.json").read_text(encoding="utf-8"))
GRAPH = json.loads((DATA / "first_loop.json").read_text(encoding="utf-8"))


class ColdAquariumCopyTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "source.sqlite3"
        self.exported = self.root / "exported.sqlite3"

    def _export(self):
        return export_cold_copy(self.source, self.exported, SEED, GRAPH)

    def _verify(self, metadata, **extra):
        args = dict(expected_agent_id=metadata["agent_id"],
                    expected_journal_head=metadata["journal_head"],
                    expected_sha256=metadata["db_sha256"],
                    expected_tick=metadata["tick"])
        args.update(extra)
        return verify_cold_copy(self.exported, SEED, GRAPH, **args)

    def test_cli_backup_and_resume_preserve_custom_virtual_clock(self):
        habitat = [sys.executable, "-I", "-m", "mojum_aquarium.aquarium"]
        copy_cli = [sys.executable, "-I", "-m", "mojum_aquarium.aquarium_cold_copy"]
        clock = ["--dt-ns", "20000000"]
        with Aquarium(self.source, SEED, GRAPH, dt_ns=20_000_000) as original:
            original.step()
            checkpoint = original.checkpoint()

        export = [*copy_cli, "export", "--db", self.source, "--output", self.exported]
        refused = subprocess.run(export, capture_output=True, text=True)
        self.assertEqual(refused.returncode, 2)
        self.assertFalse(self.exported.exists())
        receipt = json.loads(subprocess.check_output([*export, *clock]))
        self.assertEqual(receipt["journal_head"], checkpoint["journal_head"])

        verify = [*copy_cli, "verify", "--db", self.exported,
                  "--expected-head", receipt["journal_head"], "--expected-tick", "1",
                  "--expected-sha256", receipt["db_sha256"]]
        self.assertEqual(subprocess.run(verify, capture_output=True).returncode, 2)
        verified = json.loads(subprocess.check_output([*verify, *clock]))
        self.assertEqual(verified["journal_head"], receipt["journal_head"])
        resumed = json.loads(subprocess.check_output(
            [*habitat, "--db", self.exported, "--expected-head", receipt["journal_head"],
             "--ticks", "2", *clock]))
        with Aquarium(self.source, SEED, GRAPH, dt_ns=20_000_000) as original:
            original.step()
            original.step()
            self.assertEqual(resumed["journal_head"], original.checkpoint()["journal_head"])
        self.assertEqual((resumed["tick"], resumed["sim_time_ns"]), (3, 60_000_000))

    def test_backup_verify_and_trace_share_startup_seed_admission(self):
        seed = dict(SEED, genome_id="fixture-\u661f")
        encoded = json.dumps(seed, ensure_ascii=False).encode("utf-8")
        boundary = encoded + b" " * (MAX_SEED_BYTES - len(encoded))
        genome = self.root / "seed \u661f.json"
        genome.write_bytes(boundary)
        common = ("--genome", str(genome), "--dt-ns", "20000000")

        def invoke(module, *options):
            return subprocess.run(
                [sys.executable, "-I", "-m", f"mojum_aquarium.{module}", *options, *common],
                cwd=self.root, capture_output=True, encoding="utf-8", timeout=30,
            )

        boot = invoke("aquarium", "--db", str(self.source), "--ticks", "2")
        self.assertEqual(boot.returncode, 0, boot.stderr)
        saved = json.loads(boot.stdout)
        head = saved["journal_head"]
        original = self.source.read_bytes()
        export = ("export", "--db", str(self.source), "--output", str(self.exported))
        copied = invoke("aquarium_cold_copy", *export)
        self.assertEqual(copied.returncode, 0, copied.stderr)
        receipt = json.loads(copied.stdout)
        self.assertEqual((receipt["agent_id"], receipt["journal_head"], receipt["tick"]),
                         (seed["genome_id"], head, 2))
        backup = self.exported.read_bytes()
        verify = ("verify", "--db", str(self.exported), "--expected-head", head,
                  "--expected-sha256", receipt["db_sha256"], "--expected-tick", "2")
        checked = invoke("aquarium_cold_copy", *verify)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertEqual(json.loads(checked.stdout)["journal_head"], head)
        trace = self.root / "trace.jsonl"
        trace_options = ("--db", str(self.exported), "--expected-head", head,
                         "--allow-private-export", "--output")
        exported = invoke("aquarium_trace_export", *trace_options, str(trace))
        self.assertEqual(exported.returncode, 0, exported.stderr)
        self.assertEqual(json.loads(exported.stdout)["journal_head"], head)
        self.assertEqual([json.loads(line)["tick"] for line in trace.read_bytes().splitlines()[:-1]],
                         [0, 1])
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(self.exported.read_bytes(), backup)

        absent_backup = self.root / "rejected-backup.sqlite3"
        absent_trace = self.root / "rejected-trace.jsonl"
        for data, diagnostic in (
            (boundary + b" ", "64 KiB input limit"),
            (b'{"schema": "first", "schema": "second"}', "duplicate key"),
            (b'{"schema": NaN}', "finite canonical numbers"),
        ):
            with self.subTest(diagnostic=diagnostic):
                genome.write_bytes(data)
                for module, options in (
                    ("aquarium_cold_copy", (*export[:-1], str(absent_backup))),
                    ("aquarium_cold_copy", verify),
                    ("aquarium_trace_export", (*trace_options, str(absent_trace))),
                ):
                    refused = invoke(module, *options)
                    self.assertEqual(refused.returncode, 2, refused.stderr)
                    self.assertIn(diagnostic, refused.stderr)
                    self.assertNotIn("Traceback", refused.stderr)
                    self.assertEqual(refused.stdout, "")
                self.assertFalse(absent_backup.exists())
                self.assertFalse(absent_trace.exists())
                self.assertEqual(self.source.read_bytes(), original)
                self.assertEqual(self.exported.read_bytes(), backup)

    def test_readonly_journal_clis_recover_after_exclusive_writer(self):
        with Aquarium(self.source, SEED, GRAPH) as aquarium:
            aquarium.step()
            aquarium.step()
            before = aquarium.checkpoint()
        head = before["journal_head"]
        original = self.source.read_bytes()
        trace = self.root / "trace.jsonl"
        commands = (
            ("aquarium_wire", "--db", self.source, "--expected-head", head),
            ("aquarium_cold_copy", "export", "--db", self.source, "--output", self.exported),
            ("aquarium_trace_export", "--db", self.source, "--output", trace,
             "--allow-private-export", "--expected-head", head),
        )

        def invoke(module, *options):
            return subprocess.run(
                [sys.executable, "-I", "-m", f"mojum_aquarium.{module}", *map(str, options)],
                cwd=self.root, capture_output=True, encoding="utf-8", timeout=30,
            )

        with closing(sqlite3.connect(self.source)) as writer:
            writer.execute("PRAGMA locking_mode=EXCLUSIVE")
            writer.execute("BEGIN EXCLUSIVE")
            for command in commands:
                with self.subTest(module=command[0]):
                    result = invoke(*command)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("cannot access --db SQLite journal: database is busy or locked", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertFalse(self.exported.exists())
                    self.assertFalse(trace.exists())
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(list(self.root.glob(".mojum-cold-copy-*")), [])
        self.assertEqual(list(self.root.glob(".mojum-private-trace-*")), [])

        # A normal WAL writer does not prevent committed-snapshot reads.
        receipts = []
        with closing(sqlite3.connect(self.source)) as writer:
            writer.execute("BEGIN IMMEDIATE")
            for command in commands:
                with self.subTest(module=command[0]):
                    result = invoke(*command)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    receipt = json.loads(result.stdout)
                    self.assertEqual(receipt["journal_head"], head)
                    receipts.append(receipt)
        self.assertEqual((receipts[0]["frames"], receipts[0]["events"]), (2, 3))
        self.assertEqual((receipts[2]["frames"], receipts[2]["event_count"]), (2, 3))
        self.assertEqual(self.source.read_bytes(), original)
        verified = invoke("aquarium_cold_copy", "verify", "--db", self.exported,
                          "--expected-head", head, "--expected-tick", "2",
                          "--expected-sha256", receipts[1]["db_sha256"])
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertEqual(json.loads(verified.stdout)["journal_head"], head)
        with Aquarium(self.source, SEED, GRAPH, read_only=True) as aquarium:
            self.assertEqual(aquarium.checkpoint(), before)

    def test_concurrent_growth_does_not_change_the_admitted_backup(self):
        real_connect = sqlite3.connect
        source = self.source.resolve()
        destination = self.exported
        with Aquarium(source, SEED, GRAPH) as aquarium, closing(real_connect(source)) as writer:
            aquarium.step()
            original_head = aquarium.checkpoint()["journal_head"]
            page_size = writer.execute("PRAGMA page_size").fetchone()[0]
            budget = writer.execute("PRAGMA page_count").fetchone()[0] * page_size

            class RacingConnection(sqlite3.Connection):
                def backup(self, target, **kwargs):
                    # Commit through other WAL connections after the
                    # exporter checks its budget and before SQLite copies.
                    writer.execute("CREATE TABLE growth (data BLOB)")
                    writer.execute("INSERT INTO growth VALUES (zeroblob(?))", (budget * 2,))
                    writer.commit()
                    aquarium.step()
                    return super().backup(target, **kwargs)

            def connect(path, *args, **kwargs):
                if path == source.as_uri() + "?mode=ro":
                    kwargs["factory"] = RacingConnection
                return real_connect(path, *args, **kwargs)

            with patch.object(sqlite3, "connect", connect), patch.object(aquarium_cold_copy, "MAX_BACKUP_BYTES", budget):
                result = export_cold_copy(source, destination, SEED, GRAPH)

            current_pages = writer.execute("PRAGMA page_count").fetchone()[0]
            self.assertGreater(current_pages * page_size, budget)
            self.assertNotEqual(aquarium.checkpoint()["journal_head"], original_head)
            self.assertEqual(result["journal_head"], original_head)
            self.assertTrue(destination.is_file())

    def test_real_journal_roundtrip_and_independent_resume(self):
        with Aquarium(self.source, SEED, GRAPH) as source:
            for _ in range(9):
                source.step(dx=0.02)
            baseline = source.checkpoint()
            exported = self._export()  # source is still open in WAL mode
            self.assertEqual(exported["journal_head"], baseline["journal_head"])
            self.assertEqual(exported["tick"], baseline["tick"])
            self.assertEqual(exported["event_count"], 10)
            inspected = inspect_journal(self.exported, external_expected_head=exported["journal_head"])
            self.assertEqual(inspected["events"], exported["event_count"])
            self.assertEqual(self._verify(exported)["tick"], 9)
            # A second isolated process may resume the verified copy. This
            # does NOT mean both databases form a replicated organism.
            with Aquarium(self.exported, SEED, GRAPH,
                          external_expected_head=exported["journal_head"]) as imported:
                self.assertEqual(imported.checkpoint(), baseline)
                imported.step(dx=0.04)
                self.assertEqual(imported.tick, 10)
            self.assertEqual(source.checkpoint(), baseline)
            source.step(dx=0.0)
            self.assertEqual(source.tick, 10)

    def test_export_never_opens_source_as_writable_aquarium(self):
        # The backup must not initialize or replay through a writable
        # Aquarium on the original source, even when the journal is valid.
        with Aquarium(self.source, SEED, GRAPH) as writer:
            for _ in range(3):
                writer.step(dx=0.01)
            expected = writer.checkpoint()
            before_bytes = self.source.read_bytes()
            real_aquarium = Aquarium

            def no_source_writes(path, *args, **kwargs):
                if Path(path) == self.source:
                    raise AssertionError("export opened the original source writable")
                return real_aquarium(path, *args, **kwargs)

            with patch("mojum_aquarium.aquarium_cold_copy.Aquarium", side_effect=no_source_writes):
                result = self._export()
            self.assertEqual(result["journal_head"], expected["journal_head"])
            self.assertEqual(result["tick"], expected["tick"])
            self.assertEqual(self.source.read_bytes(), before_bytes)
            self.assertEqual(self._verify(result)["tick"], expected["tick"])

    def test_acquired_genome_and_shadow_neural_state_replay(self):
        with Aquarium(self.source, SEED, GRAPH) as child:
            child.step(dx=0)
            child.step(dx=0)
            acquisition = {
                "schema": ACQUISITION_SCHEMA, "event_id": "learned-fixture",
                "genome_id": SEED["genome_id"], "gene": "heartbeat_bpm",
                "delta": 15, "valid_from_tick": 2,
                "observed_at_ns": 0, "recorded_at_ns": 20_000_000,
                "source": "synthetic-unit-test", "evidence": "not real learning",
            }
            child.acquire(acquisition)
            for _ in range(8):
                child.step(dx=0)
            checkpoint = copy.deepcopy(child.checkpoint())
        metadata = self._export()
        self.assertEqual(metadata["event_count"], 12)
        self.assertEqual(self._verify(metadata)["event_count"], 12)
        with Aquarium(self.exported, SEED, GRAPH) as resumed:
            self.assertEqual(resumed.checkpoint(), checkpoint)
            self.assertEqual(resumed.genome.phenotype(10)["parameters"]["heartbeat_bpm"], 75)
            self.assertEqual(resumed.learner.snapshot(), checkpoint["neural_state"])

    def test_wrong_identity_head_tick_and_digest_fail_closed(self):
        with Aquarium(self.source, SEED, GRAPH) as child:
            for _ in range(3):
                child.step()
        metadata = self._export()
        cases = (
            {"expected_agent_id": "stranger"},
            {"expected_journal_head": "0" * 64},
            {"expected_tick": 4},
            {"expected_sha256": "f" * 64},
        )
        for case in cases:
            with self.subTest(case=case), self.assertRaises((ValueError, AquariumError)):
                self._verify(metadata, **case)

    def test_input_validation_rejects_incorrect_anchor_types(self):
        with Aquarium(self.source, SEED, GRAPH) as child:
            child.step()
        metadata = self._export()
        for bad in (None, True, 42, "", "A" * 64, "a" * 63):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self._verify(metadata, expected_journal_head=bad)

    def test_no_clobber_when_backup_filename_exists(self):
        with Aquarium(self.source, SEED, GRAPH) as child:
            child.step()
        first = self._export()
        old_bytes = self.exported.read_bytes()
        with self.assertRaises(FileExistsError):
            self._export()
        self.assertEqual(self.exported.read_bytes(), old_bytes)
        self.assertEqual(self._verify(first)["journal_head"], first["journal_head"])
        self.assertFalse(list(self.root.glob(".mojum-cold-copy-*")))

    def test_export_rejects_existing_destination_sqlite_sidecars(self):
        with Aquarium(self.source, SEED, GRAPH) as child:
            child.step()
        for suffix in ("-wal", "-shm", "-journal"):
            with self.subTest(suffix=suffix):
                sidecar = self.exported.with_name(self.exported.name + suffix)
                sidecar.write_bytes(b"existing sidecar")
                with self.assertRaisesRegex(FileExistsError, "existing SQLite sidecars"):
                    self._export()
                self.assertFalse(self.exported.exists())
                self.assertEqual(sidecar.read_bytes(), b"existing sidecar")
                sidecar.unlink()

    def test_export_rechecks_destination_after_replay(self):
        with Aquarium(self.source, SEED, GRAPH) as child:
            child.step()
        sidecar = self.exported.with_name(self.exported.name + "-wal")

        def add_sidecar_after_replay(path):
            sidecar.write_bytes(b"new sidecar")
            return _sha256(path)

        with patch("mojum_aquarium.aquarium_cold_copy._sha256", side_effect=add_sidecar_after_replay):
            with self.assertRaisesRegex(FileExistsError, "existing SQLite sidecars"):
                self._export()
        self.assertFalse(self.exported.exists())
        self.assertEqual(sidecar.read_bytes(), b"new sidecar")
        self.assertFalse(list(self.root.glob(".mojum-cold-copy-*")))

    def test_existing_empty_sqlite_source_refused_without_bootstrap(self):
        # Export must never turn an unrelated existing SQLite into an
        # Aquarium journal merely by opening it for a backup.
        with closing(sqlite3.connect(self.source)) as db:
            db.execute("CREATE TABLE unrelated_data (value TEXT)")
            db.execute("INSERT INTO unrelated_data VALUES ('keep-me')")
            db.commit()
        original = self.source.read_bytes()
        with self.assertRaisesRegex(ValueError, "existing nonempty Aquarium journal"):
            self._export()
        self.assertEqual(self.source.read_bytes(), original)
        self.assertFalse(self.exported.exists())
        self.assertFalse(Path(str(self.source) + "-wal").exists())
        self.assertFalse(Path(str(self.source) + "-shm").exists())

    def test_export_rejects_uninitialized_source_without_mutating_bytes(self):
        # An existing path is not evidence of an Aquarium journal.
        # A writable Aquarium constructor otherwise bootstraps or repairs it.
        for kind in ("empty_file", "unrelated_sqlite", "events_without_metadata",
                     "events_with_empty_metadata"):
            with self.subTest(kind=kind):
                candidate = self.root / (kind + ".sqlite3")
                if kind == "empty_file":
                    candidate.touch()
                else:
                    with closing(sqlite3.connect(candidate)) as db:
                        if kind == "unrelated_sqlite":
                            db.execute("CREATE TABLE unrelated (x INTEGER)")
                            db.execute("INSERT INTO unrelated VALUES (99)")
                        else:
                            db.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY, wire_json TEXT)")
                            db.execute("INSERT INTO events VALUES (1, '{}')")
                            if kind == "events_with_empty_metadata":
                                db.execute("CREATE TABLE metadata (k TEXT PRIMARY KEY, v TEXT)")
                        db.commit()
                before = candidate.read_bytes()
                with self.assertRaises(ValueError):
                    export_cold_copy(candidate, self.exported, SEED, GRAPH)
                self.assertEqual(candidate.read_bytes(), before)
                self.assertFalse(self.exported.exists())
                self.assertFalse(list(self.root.glob(".mojum-cold-copy-*")))

    @unittest.skipUnless(os.name == "posix", "POSIX file mode test")
    def test_export_never_chmods_or_rewrites_valid_source(self):
        # Before this fix, export reopened the original via writable Aquarium.
        # LocalNoosphere.__init__ chmod(0600) makes the violation observable.
        with Aquarium(self.source, SEED, GRAPH) as child:
            child.step()
        original = self.source.read_bytes()
        self.source.chmod(0o400)
        try:
            exported = self._export()
            self.assertEqual(self.source.stat().st_mode & 0o777, 0o400)
            self.assertEqual(self.source.read_bytes(), original)
            self.assertEqual(self._verify(exported)["tick"], 1)
        finally:
            self.source.chmod(0o600)

    def test_missing_source_does_not_create_new_database(self):
        with self.assertRaises(ValueError):
            self._export()
        self.assertFalse(self.source.exists())
        self.assertFalse(self.exported.exists())

    def test_corruption_refused_and_source_unchanged(self):
        with Aquarium(self.source, SEED, GRAPH) as child:
            child.step()
        metadata = self._export()
        original = self.source.read_bytes()
        with self.exported.open("r+b") as out:
            out.seek(0)
            out.write(b"NOT_SQLITE_JOURNAL")
        with self.assertRaises(ValueError):
            self._verify(metadata)
        self.assertEqual(self.source.read_bytes(), original)

    def test_failure_after_backup_does_not_publish_partial_file(self):
        with Aquarium(self.source, SEED, GRAPH) as child:
            child.step()
        with patch("mojum_aquarium.aquarium_cold_copy._sha256", side_effect=ValueError("fail hash")):
            with self.assertRaisesRegex(ValueError, "fail hash"):
                self._export()
        self.assertFalse(self.exported.exists())
        self.assertFalse(list(self.root.glob(".mojum-cold-copy-*")))

    @unittest.skipUnless(hasattr(os, "symlink"), "symlinks unavailable")
    def test_symlink_source_and_destination_rejected(self):
        with Aquarium(self.source, SEED, GRAPH) as child:
            child.step()
        symlink = self.root / "source-link"
        try:
            symlink.symlink_to(self.source)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(str(exc))
        with self.assertRaises(ValueError):
            export_cold_copy(symlink, self.exported, SEED, GRAPH)
        protected = self.root / "protected"
        protected.write_bytes(b"protected-data")
        self.exported.symlink_to(protected)
        with self.assertRaises(FileExistsError):
            self._export()
        self.assertEqual(protected.read_bytes(), b"protected-data")

    def test_cli_export_then_verify_in_two_processes(self):
        with Aquarium(self.source, SEED, GRAPH) as child:
            for _ in range(6):
                child.step()
        prefix = [sys.executable, "-I", "-m", "mojum_aquarium.aquarium_cold_copy"]
        exported = json.loads(subprocess.check_output(
            [*prefix, "export", "--db", str(self.source),
             "--output", str(self.exported)], text=True))
        verified = json.loads(subprocess.check_output(
            [*prefix, "verify", "--db", str(self.exported),
             "--expected-head", exported["journal_head"],
             "--expected-sha256", exported["db_sha256"],
             "--expected-tick", "6"], text=True))
        self.assertEqual(exported["tick"], verified["tick"])
        self.assertEqual(exported["journal_head"], verified["journal_head"])
        self.assertEqual(verified["event_count"], 7)
        self.assertNotIn("payload", json.dumps(verified))

    def test_cli_copies_and_cold_replays_opt_in_sensorimotor_journals(self):
        cases = (
            dict(motor_mode=V4_MODE, sensory_mode="toy_probe_v2"),
            dict(motor_mode="developmental_fixture", sensory_mode="toy_probe",
                 brain_mode="developmental_controller", temporal_mode="range_guided"),
        )
        prefix = [sys.executable, "-I", "-m", "mojum_aquarium.aquarium_cold_copy"]
        for options in cases:
            with self.subTest(options=options):
                source = self.root / f"{options['motor_mode']}.sqlite3"
                backup = source.with_suffix(".backup.sqlite3")
                wal = source.with_name(source.name + "-wal")
                flags = [arg for name, value in options.items()
                         for arg in ("--" + name.replace("_", "-"), value)]
                export = [*prefix, "export", "--db", str(source), "--output", str(backup)]
                with Aquarium(source, SEED, GRAPH, **options) as aquarium:
                    for _ in range(12):
                        aquarium.step()
                    checkpoint = aquarium.checkpoint()
                    before = (source.read_bytes(), wal.read_bytes())
                    refused = subprocess.run(export, text=True, capture_output=True)
                    self.assertEqual(refused.returncode, 2, refused.stderr)
                    self.assertIn("mode mismatch", refused.stderr)
                    self.assertFalse(backup.exists())
                    exported = json.loads(subprocess.check_output([*export, *flags]))
                    self.assertEqual((source.read_bytes(), wal.read_bytes()), before)
                self.assertEqual(exported["journal_head"], checkpoint["journal_head"])

                before = backup.read_bytes()
                verified = json.loads(subprocess.check_output([
                    *prefix, "verify", "--db", str(backup),
                    "--expected-head", checkpoint["journal_head"],
                    "--expected-sha256", exported["db_sha256"], "--expected-tick", "12",
                    *flags,
                ]))
                self.assertEqual(verified["event_count"], 13)
                self.assertEqual(verified["db_sha256_before_replay"], exported["db_sha256"])
                self.assertEqual(backup.read_bytes(), before)
                with Aquarium(backup, SEED, GRAPH, **options) as restored:
                    self.assertEqual(restored.checkpoint(), checkpoint)
                    restored.step()
                    self.assertEqual(restored.tick, 13)



if __name__ == "__main__":
    unittest.main()

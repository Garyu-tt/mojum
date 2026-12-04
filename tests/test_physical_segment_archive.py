"""R0.17 physical sealed archives: independent recovery, corruption, privacy.

All data are synthetic, created under temporary directories, never copied
from actual user PRIVATE Noosphere or touched on production/Android.
"""
import errno
import json
import os
from pathlib import Path
from shutil import copy2
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mojum_compat.noosphere import NoosphereError
from mojum_compat.segmented_noosphere import SegmentedNoosphere, _restore_lock_path
from mojum_compat.segment_archive import (
    ArchiveError, export_sealed_segments, names, publish_new,
)
from mojum_compat.segment_archive_verify import (
    verify_sealed_archive, restore_into_new_sqlite,
)
from test_segmented_noosphere import OWNER, ZERO, record


class PhysicalArchiveUnitQA(unittest.TestCase):
    def call_cli(self, *arguments, timeout):
        command = [sys.executable]
        env = os.environ.copy()
        if sys.flags.isolated:
            command.append("-I")
        else:
            # Source-tree jobs use a relative PYTHONPATH. Resolve it before
            # moving the child process into the temporary journal directory.
            env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        return subprocess.run(
            [*command, "-m", "mojum_compat.segment_archive_cli", *map(str, arguments)],
            cwd=self.root, env=env, capture_output=True, text=True, timeout=timeout,
        )

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "PRIVATE-synthetic.sqlite3"
        self.archive = self.root / "archive-a"
        self.archive.mkdir(mode=0o700)
        self.copy = self.root / "archive-b"
        self.copy.mkdir(mode=0o700)
        self.recovered = self.root / "recovered.sqlite3"

    def build(self, n=130):
        with SegmentedNoosphere(
            self.source, OWNER, segment_size=64,
        ) as journal:
            head = ZERO
            for tick in range(n):
                head = journal.append(record(tick), expected_head=head)
            return head

    def export(self, folder=None, **extra):
        with SegmentedNoosphere(
            self.source, OWNER, segment_size=64, read_only=True,
        ) as journal:
            return export_sealed_segments(
                journal, folder or self.archive,
                include_nonpublic=True, **extra,
            )

    def test_130_events_archive_128_only_then_offline_recover(self):
        head = self.build(130)
        snapshot = self.export(external_expected_head=head)
        self.assertEqual(snapshot["sealed_segments"], 2)
        self.assertEqual(snapshot["archived_events"], 128)
        self.assertEqual(snapshot["unsealed_source_events"], 2)
        self.assertNotEqual(snapshot["sealed_head"], head)
        proven = verify_sealed_archive(
            self.archive, external_expected_head=snapshot["sealed_head"],
        )
        self.assertEqual(proven["sealed_segments"], 2)
        self.assertEqual(proven["archived_events"], 128)
        self.assertTrue(proven["contains_private"])
        self.assertEqual(self.export()["copied_segments"], 0)

        # Simulate the ONLY source being unavailable. This is a test fixture
        # rename, NOT a destructive operation on a real user database.
        self.source.rename(self.root / "source-offline.sqlite3")
        result = restore_into_new_sqlite(
            self.archive, self.recovered,
            external_expected_head=snapshot["sealed_head"],
        )
        self.assertEqual(result["restored_events"], 128)
        self.assertFalse(self.source.exists())
        with SegmentedNoosphere(
            self.recovered, OWNER, segment_size=64,
        ) as recovered:
            verified = recovered.verify_chain(
                external_expected_head=snapshot["sealed_head"],
            )
            self.assertEqual(verified["segments"], 2)
            self.assertEqual(verified["count"], 128)
            self.assertEqual(
                recovered.event_at(128)["event"]["payload"]["sequence"], 127,
            )
        # Do NOT pretend unsealed tail seq129..130 was backed up.
        with self.assertRaises(ArchiveError):
            verify_sealed_archive(
                self.archive, external_expected_head=head,
            )

    def test_two_explicit_copies_byte_identical_but_same_failure_domain(self):
        self.build(192)
        first = self.export()
        second = self.export(self.copy)
        self.assertEqual(first["sealed_segments"], 3)
        self.assertEqual(second["archived_events"], 192)
        for idx in range(3):
            for name in names(idx):
                self.assertEqual(
                    (self.archive / name).read_bytes(),
                    (self.copy / name).read_bytes(),
                )
        for root in (self.archive, self.copy):
            v = verify_sealed_archive(
                root, external_expected_head=first["sealed_head"],
            )
            self.assertEqual(v["archived_events"], 192)
        # Two directories on one tmp volume are NOT two independent replicas.

    def test_restore_batches_large_events_under_byte_limit(self):
        with SegmentedNoosphere(self.source, OWNER, segment_size=64) as journal:
            head = ZERO
            for tick in range(64):
                event = record(tick)
                if tick < 24:
                    event["payload"]["fixture"] = "x" * 126_000
                head = journal.append(event, expected_head=head)
        self.export(external_expected_head=head)

        append_many = SegmentedNoosphere.append_many
        batches = []

        def record_batch(journal, events, *, expected_head):
            batches.append(tuple(event["payload"]["sequence"] for event in events))
            return append_many(journal, events, expected_head=expected_head)

        with patch.object(SegmentedNoosphere, "append_many", record_batch):
            result = restore_into_new_sqlite(
                self.archive, self.recovered, external_expected_head=head,
            )

        self.assertEqual(result["restored_events"], 64)
        self.assertEqual(result["sealed_head"], head)
        self.assertEqual([tick for batch in batches for tick in batch], list(range(64)))
        self.assertTrue(all(sum(tick < 24 for tick in batch) <= 8 for batch in batches))

    def test_export_returns_pinned_anchor_when_writer_advances_during_publication(self):
        import mojum_compat.segment_archive as archive_mod
        first_head = self.build(64)
        self.export(external_expected_head=first_head)
        publish = archive_mod.publish_new
        with SegmentedNoosphere(self.source, OWNER, segment_size=64) as writer:
            pinned_head = writer.append_many(
                [record(tick) for tick in range(64, 128)], expected_head=first_head,
            )

            def publish_then_roll_over(path, blocks):
                publish(path, blocks)
                if path.name == names(1)[1]:
                    writer.append(record(128), expected_head=pinned_head)

            with SegmentedNoosphere(
                self.source, OWNER, segment_size=64, read_only=True,
            ) as reader, patch.object(archive_mod, "publish_new", publish_then_roll_over):
                export = export_sealed_segments(
                    reader, self.archive, include_nonpublic=True,
                    external_expected_head=pinned_head,
                )
                self.assertEqual(reader.count(), 129)
            self.assertNotEqual(writer.head(), pinned_head)
        self.assertEqual(export["source_head"], pinned_head)
        self.assertEqual(export["sealed_head"], pinned_head)
        self.assertEqual(export["source_events"], 128)
        self.assertEqual(export["unsealed_source_events"], 0)
        self.assertEqual(export["copied_segments"], 1)
        self.source.rename(self.root / "source-offline.sqlite3")
        restored = restore_into_new_sqlite(
            self.archive, self.recovered, external_expected_head=export["sealed_head"],
        )
        self.assertEqual(restored["restored_events"], 128)

    def test_private_never_exported_by_default(self):
        self.build(64)
        with SegmentedNoosphere(self.source, OWNER, segment_size=64) as q:
            with self.assertRaisesRegex(ArchiveError, "explicit"):
                export_sealed_segments(q, self.archive)
            self.assertEqual(list(self.archive.iterdir()), [])

    @unittest.skipUnless(os.name == "posix", "requires POSIX permission bits")
    def test_private_never_exported_to_public_folder(self):
        self.build(64)
        with SegmentedNoosphere(self.source, OWNER, segment_size=64) as q:
            exposed = self.root / "world-readable"
            exposed.mkdir(mode=0o755)
            exposed.chmod(0o755)
            with self.assertRaisesRegex(ArchiveError, "group/other"):
                export_sealed_segments(
                    q, exposed, include_nonpublic=True,
                )
            self.assertFalse(list(exposed.iterdir()))

    @unittest.skipUnless(os.name == "posix", "requires POSIX permission bits")
    def test_private_restore_into_public_directory_is_denied(self):
        self.build(64)
        receipt = self.export()
        public = self.root / "world-readable-restore"
        public.mkdir(mode=0o755)
        public.chmod(0o755)
        target = public / "PRIVATE-synthetic-recovered.sqlite3"
        with self.assertRaisesRegex(ArchiveError, "group/other"):
            restore_into_new_sqlite(
                self.archive, target,
                external_expected_head=receipt["sealed_head"],
            )
        self.assertFalse(target.exists())
        self.assertEqual(list(public.iterdir()), [])

    def test_data_corruption_and_missing_manifest_are_rejected(self):
        self.build(128)
        receipt = self.export()
        data, manifest = names(1)
        with (self.archive / data).open("ab") as stream:
            stream.write(b"untrusted-data")
        with self.assertRaises(ArchiveError):
            verify_sealed_archive(
                self.archive, external_expected_head=receipt["sealed_head"],
            )
        with self.assertRaises(ArchiveError):
            restore_into_new_sqlite(
                self.archive, self.recovered,
                external_expected_head=receipt["sealed_head"],
            )
        self.assertFalse(self.recovered.exists())
        (self.archive / data).unlink()
        with self.assertRaises(ArchiveError):
            verify_sealed_archive(
                self.archive, external_expected_head=receipt["sealed_head"],
            )

    def test_invalid_external_head_cannot_publish_restored_source(self):
        self.build(128)
        receipt = self.export()
        with self.assertRaisesRegex(ArchiveError, "trusted anchor"):
            restore_into_new_sqlite(
                self.archive, self.recovered,
                external_expected_head="f" * 64,
            )
        self.assertFalse(self.recovered.exists())
        self.assertFalse(_restore_lock_path(self.recovered).exists())
        with self.assertRaises(ArchiveError):
            restore_into_new_sqlite(
                self.archive, self.recovered,
                external_expected_head="invalid",
            )
        self.assertFalse(self.recovered.exists())
        self.assertFalse(_restore_lock_path(self.recovered).exists())

    def test_interruption_after_data_before_manifest_fails_closed(self):
        self.build(64)
        import mojum_compat.segment_archive as archive_mod
        true_publish = archive_mod.publish_new
        calls = []

        def interrupted(path, blocks):
            calls.append(path)
            if len(calls) == 2:
                raise RuntimeError("injected interruption before manifest")
            return true_publish(path, blocks)

        with patch.object(archive_mod, "publish_new", side_effect=interrupted):
            with self.assertRaisesRegex(RuntimeError, "injected"):
                self.export()
        data, manifest = names(0)
        self.assertTrue((self.archive / data).is_file())
        self.assertFalse((self.archive / manifest).exists())
        with self.assertRaisesRegex(ArchiveError, "incomplete"):
            self.export()
        with self.assertRaises(ArchiveError):
            verify_sealed_archive(
                self.archive,
                external_expected_head="f" * 64,
            )

    @unittest.skipUnless(os.name == "posix", "POSIX archive file permissions")
    def test_permission_failure_closes_temporary_archive_file(self):
        with patch("mojum_compat.segment_archive.os.fchmod", side_effect=PermissionError) as chmod:
            with self.assertRaises(PermissionError):
                publish_new(self.archive / "member", [b"synthetic"])

        descriptor = chmod.call_args.args[0]
        try:
            os.fstat(descriptor)
        except OSError as exc:
            self.assertEqual(exc.errno, errno.EBADF)
        else:
            os.close(descriptor)
            self.fail("temporary archive file descriptor remained open")
        self.assertEqual(list(self.archive.iterdir()), [])

    def test_failed_data_write_releases_source_read_transaction(self):
        source_head = self.build(70)

        def disk_full(_path, blocks):
            next(blocks)
            raise OSError(errno.ENOSPC, "injected disk full")

        with (
            SegmentedNoosphere(self.source, OWNER, segment_size=64) as writer,
            SegmentedNoosphere(
                self.source, OWNER, segment_size=64, read_only=True,
            ) as reader,
        ):
            failure = None
            with patch("mojum_compat.segment_archive.publish_new", new=disk_full):
                try:
                    export_sealed_segments(
                        reader, self.archive, include_nonpublic=True,
                        external_expected_head=source_head,
                    )
                except OSError as exc:
                    failure = exc
            # The caller can retain a failed export's traceback. A suspended
            # source cursor must still release its SQLite read transaction.
            self.assertIsNotNone(failure)
            writer.append(record(70), expected_head=source_head)
            writer._db.execute("PRAGMA busy_timeout=0")
            checkpoint = writer._db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            self.assertEqual(tuple(checkpoint), (0, 0, 0))
            self.assertEqual(failure.errno, errno.ENOSPC)

    def test_existing_destination_and_cross_source_mismatch_fail_closed(self):
        self.build(64)
        receipt = self.export()
        self.recovered.write_text("KEEP-ME", encoding="utf-8")
        with self.assertRaisesRegex(ArchiveError, "new absent"):
            restore_into_new_sqlite(
                self.archive, self.recovered,
                external_expected_head=receipt["sealed_head"],
            )
        self.assertEqual(self.recovered.read_text(), "KEEP-ME")

        # Reuse an existing archive path with an unrelated source of the
        # same actor, same seq but different canonical event content.
        other = self.root / "unrelated.sqlite3"
        with SegmentedNoosphere(other, OWNER, segment_size=64) as log:
            head = ZERO
            for i in range(64):
                event = record(i)
                event["payload"]["classification"] = "DIFFERENT-SOURCE"
                head = log.append(event, expected_head=head)
            with self.assertRaises(ArchiveError):
                export_sealed_segments(
                    log, self.archive, include_nonpublic=True,
                )

    def test_real_offline_cli_export_verify_restore_no_private_stdout(self):
        # Explicit CLI proof: no external connector and no live user data.
        source_head = self.build(64)

        def call(*arguments):
            return self.call_cli(*arguments, timeout=20)

        base = (
            "export", "--db", self.source,
            "--agent-id", OWNER, "--segment-size", "64",
            "--archive-dir", self.archive,
            "--expected-source-head", source_head,
        )
        denied = call(*base)
        self.assertNotEqual(denied.returncode, 0)
        self.assertEqual(list(self.archive.iterdir()), [])
        source_before = self.source.read_bytes()
        allowed = call(*base, "--include-private")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assertEqual(self.source.read_bytes(), source_before)
        summary = json.loads(allowed.stdout)
        self.assertEqual(summary["archived_events"], 64)
        self.assertNotIn("PRIVATE_SYNTHETIC", allowed.stdout)
        sealed_head = summary["sealed_head"]
        self.assertEqual(sealed_head, source_head)
        self.source.rename(self.root / "synthetic-source-offline.sqlite3")
        missing = call(*base, "--include-private")
        self.assertNotEqual(missing.returncode, 0)
        self.assertFalse(self.source.exists())
        verify = call(
            "verify", "--archive-dir", self.archive,
            "--expected-sealed-head", sealed_head,
        )
        self.assertEqual(verify.returncode, 0, verify.stderr)
        self.assertEqual(json.loads(verify.stdout)["archived_events"], 64)
        restore = call(
            "restore", "--archive-dir", self.archive,
            "--new-db", self.recovered,
            "--expected-sealed-head", sealed_head,
        )
        self.assertEqual(restore.returncode, 0, restore.stderr)
        self.assertEqual(json.loads(restore.stdout)["restored_events"], 64)
        self.assertNotIn(str(self.recovered), restore.stdout)
        with SegmentedNoosphere(
            self.recovered, OWNER, segment_size=64,
        ) as q:
            self.assertEqual(
                q.verify_chain(external_expected_head=sealed_head)["count"], 64,
            )

    def test_existing_destination_sidecars_are_never_adopted(self):
        self.build(64)
        receipt = self.export()
        for suffix in ("-wal", "-shm", "-journal"):
            with self.subTest(suffix=suffix):
                leftover = self.recovered.with_name(self.recovered.name + suffix)
                leftover.write_bytes(b"existing SQLite sidecar")
                with self.assertRaisesRegex(ArchiveError, "no sidecars"):
                    restore_into_new_sqlite(
                        self.archive, self.recovered,
                        external_expected_head=receipt["sealed_head"],
                    )
                self.assertFalse(self.recovered.exists())
                self.assertEqual(leftover.read_bytes(), b"existing SQLite sidecar")
                leftover.unlink()

    def test_sidecar_created_during_reconstruction_prevents_publication(self):
        head = self.build(64)
        self.export()
        alternate = self.root / "alternate.sqlite3"
        copy2(self.source, alternate)
        with SegmentedNoosphere(alternate, OWNER, segment_size=64) as journal:
            journal.append_many(
                [record(i) for i in range(64, 70)], expected_head=head,
            )
            stale_wal = alternate.with_name(alternate.name + "-wal").read_bytes()

        native_verify = SegmentedNoosphere.verify_chain
        sidecar = self.recovered.with_name(self.recovered.name + "-wal")

        def verify_then_stage_stale_wal(journal, *, external_expected_head):
            report = native_verify(journal, external_expected_head=external_expected_head)
            sidecar.write_bytes(stale_wal)
            return report

        with patch.object(SegmentedNoosphere, "verify_chain", verify_then_stage_stale_wal):
            with self.assertRaisesRegex(ArchiveError, "sidecars"):
                restore_into_new_sqlite(
                    self.archive, self.recovered, external_expected_head=head,
                )
        self.assertFalse(self.recovered.exists())
        self.assertEqual(sidecar.read_bytes(), stale_wal)

    def test_writer_waits_for_restore_publication_lock(self):
        head = self.build(64)
        self.export()
        native_link = os.link
        blocked = []

        def try_writer_after_publish(source, destination):
            native_link(source, destination)
            with self.assertRaisesRegex(NoosphereError, "quarantined"):
                SegmentedNoosphere(destination, OWNER, segment_size=64)
            blocked.append(True)

        with patch("mojum_compat.segment_archive_verify.os.link", try_writer_after_publish):
            result = restore_into_new_sqlite(
                self.archive, self.recovered, external_expected_head=head,
            )
        self.assertEqual(result["sealed_head"], head)
        self.assertEqual(blocked, [True])
        self.assertFalse(_restore_lock_path(self.recovered).exists())

        with SegmentedNoosphere(self.recovered, OWNER, segment_size=64) as writer:
            appended = writer.append(record(64), expected_head=head)
        with SegmentedNoosphere(
            self.recovered, OWNER, segment_size=64, read_only=True,
        ) as reader:
            self.assertEqual(
                reader.verify_chain(external_expected_head=appended)["count"], 65,
            )

    def test_sidecar_race_keeps_published_destination_quarantined(self):
        head = self.build(64)
        self.export()
        alternate = self.root / "alternate-race.sqlite3"
        copy2(self.source, alternate)
        with SegmentedNoosphere(alternate, OWNER, segment_size=64) as journal:
            journal.append_many(
                [record(i) for i in range(64, 70)], expected_head=head,
            )
            stale_wal = alternate.with_name(alternate.name + "-wal").read_bytes()

        native_link = os.link
        sidecar = self.recovered.with_name(self.recovered.name + "-wal")

        def stage_stale_wal_then_publish(source, destination):
            sidecar.write_bytes(stale_wal)
            native_link(source, destination)

        with patch(
            "mojum_compat.segment_archive_verify.os.link", stage_stale_wal_then_publish,
        ):
            with self.assertRaisesRegex(ArchiveError, "quarantined"):
                restore_into_new_sqlite(
                    self.archive, self.recovered, external_expected_head=head,
                )

        self.assertTrue(self.recovered.is_file())
        self.assertEqual(sidecar.read_bytes(), stale_wal)
        self.assertTrue(_restore_lock_path(self.recovered).is_file())
        with self.assertRaisesRegex(NoosphereError, "quarantined"):
            SegmentedNoosphere(
                self.recovered, OWNER, segment_size=64, read_only=True,
            )

    def test_existing_restore_quarantine_is_preserved(self):
        head = self.build(64)
        self.export()
        lock = _restore_lock_path(self.recovered)
        lock.write_bytes(b"operator-preserved-quarantine")

        with self.assertRaisesRegex(ArchiveError, "publication lock"):
            restore_into_new_sqlite(
                self.archive, self.recovered, external_expected_head=head,
            )

        self.assertFalse(self.recovered.exists())
        self.assertEqual(lock.read_bytes(), b"operator-preserved-quarantine")

    def test_symlink_archive_file_rejected(self):
        self.build(64)
        receipt = self.export()
        data, _ = names(0)
        file = self.archive / data
        copy = self.root / "symlink-target"
        copy.write_bytes(file.read_bytes())
        file.unlink()
        try:
            file.symlink_to(copy)
        except (NotImplementedError, OSError):
            self.skipTest("symlinks unavailable on this test filesystem")
        with self.assertRaisesRegex(ArchiveError, "symlink"):
            verify_sealed_archive(
                self.archive, external_expected_head=receipt["sealed_head"],
            )

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires POSIX FIFOs")
    def test_archive_fifo_is_rejected_without_waiting_for_a_writer(self):
        self.build(64)
        receipt = self.export()
        data, _ = names(0)
        member = self.archive / data
        member.unlink()
        os.mkfifo(member, mode=0o600)
        result = self.call_cli("verify", "--archive-dir", self.archive,
                               "--expected-sealed-head", receipt["sealed_head"], timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("regular file", result.stderr)


class SegmentArchiveCLIStdoutTests(unittest.TestCase):
    """Real sealed-archive receipts remain usable on non-UTF-8 consoles."""

    owner = "fixture-星-🦋"
    private_marker = "PRIVATE-PAYLOAD-NOT-A-RECEIPT"
    encodings = ("ascii:strict", "cp1251:strict", "utf-8:strict")

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "private-source.sqlite3"
        self.archive = self.root / "sealed-archive"
        self.archive.mkdir(mode=0o700)
        events = [record(index) for index in range(64)]
        for event in events:
            event["agent_id"] = self.owner
            event["payload"]["private_marker"] = self.private_marker
        with SegmentedNoosphere(self.source, self.owner, segment_size=64) as journal:
            self.head = journal.append_many(events, expected_head=ZERO)
            export_sealed_segments(
                journal, self.archive, include_nonpublic=True,
                external_expected_head=self.head,
            )
        self.before = self.snapshot()

    def snapshot(self):
        return {
            path.relative_to(self.root): path.read_bytes()
            for path in self.root.rglob("*") if path.is_file()
        }

    def call_cli(self, encoding, *arguments):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = encoding
        if sys.flags.isolated:
            # The installed console script must see the selected encoding.
            # Use its absolute path and remove inherited Python search paths
            # instead of -I, which also ignores PYTHONIOENCODING.
            executable = "mojum-noosphere-archive" + (".exe" if os.name == "nt" else "")
            command = [str(Path(sys.executable).parent / executable)]
            env.pop("PYTHONPATH", None)
            env.pop("PYTHONHOME", None)
            env["PYTHONNOUSERSITE"] = "1"
        else:
            # Source CI uses the same module API, outside the checkout.
            src = Path(__file__).resolve().parents[1] / "src"
            env["PYTHONPATH"] = str(src)
            command = [sys.executable, "-B", "-m", "mojum_compat.segment_archive_cli"]
        return subprocess.run(
            [*command, *map(str, arguments)], cwd=self.root, env=env,
            capture_output=True, timeout=30,
        )

    def verify(self, encoding, head):
        return self.call_cli(
            encoding, "verify", "--archive-dir", self.archive,
            "--expected-sealed-head", head,
        )

    def assert_private_receipt(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        self.assertTrue(result.stdout.isascii())
        self.assertEqual(len(result.stdout.splitlines()), 1)
        self.assertNotIn(self.private_marker.encode("ascii"), result.stdout)
        self.assertNotIn(str(self.root), result.stdout.decode("ascii"))
        for member in self.archive.iterdir():
            self.assertNotIn(member.name, result.stdout.decode("ascii"))
        return json.loads(result.stdout)

    def test_unicode_identity_receipt_roundtrips_on_narrow_stdout(self):
        expected = {"operation": "verify", **verify_sealed_archive(
            self.archive, external_expected_head=self.head,
        )}
        for encoding in self.encodings:
            with self.subTest(encoding=encoding):
                receipt = self.assert_private_receipt(self.verify(encoding, self.head))
                self.assertEqual(receipt, expected)
                self.assertEqual(receipt["agent_id"], self.owner)
                self.assertEqual(self.snapshot(), self.before)

    def test_wrong_anchor_still_fails_without_a_receipt(self):
        for encoding in self.encodings:
            with self.subTest(encoding=encoding):
                result = self.verify(encoding, ZERO)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, b"")
                self.assertNotIn(b"Traceback", result.stderr)
                self.assertEqual(self.snapshot(), self.before)

    def test_cli_export_and_restore_preserve_anchored_history(self):
        destination = self.root / "second-archive"
        destination.mkdir(mode=0o700)
        exported = self.assert_private_receipt(self.call_cli(
            "ascii:strict", "export", "--db", self.source,
            "--agent-id", self.owner, "--segment-size", "64",
            "--archive-dir", destination, "--expected-source-head", self.head,
            "--include-private",
        ))
        self.assertEqual(exported["operation"], "export")
        self.assertEqual(exported["archived_events"], 64)
        self.assertEqual(exported["sealed_head"], self.head)
        self.assertEqual(
            {path.name: path.read_bytes() for path in destination.iterdir()},
            {path.name: path.read_bytes() for path in self.archive.iterdir()},
        )
        before_restore = self.snapshot()
        recovered = self.root / "recovered.sqlite3"
        restored = self.assert_private_receipt(self.call_cli(
            "cp1251:strict", "restore", "--archive-dir", destination,
            "--new-db", recovered, "--expected-sealed-head", self.head,
        ))
        self.assertEqual(restored["operation"], "restore")
        self.assertEqual(restored["restored_events"], 64)
        self.assertEqual(restored["sealed_head"], self.head)
        with SegmentedNoosphere(recovered, self.owner, segment_size=64, read_only=True) as journal:
            self.assertEqual(journal.verify_chain(external_expected_head=self.head)["count"], 64)
            self.assertEqual(journal.event_at(64)["event"]["payload"]["private_marker"], self.private_marker)
        after = self.snapshot()
        self.assertEqual({key: after[key] for key in before_restore}, before_restore)
        self.assertEqual({key: after[key] for key in self.before}, self.before)


if __name__ == "__main__":
    unittest.main()

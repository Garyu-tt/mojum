"""R0.16 atomic segmented SQLite, immutable boundary, CAS and privacy QA.

All files are disposable local fixtures; never open, repair, rewrite or
delete a user's old PRIVATE Noosphere journal.
"""
from contextlib import closing
from copy import deepcopy
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

from mojum_compat.noosphere import EVENT_SCHEMA, LocalNoosphere, NoosphereError
from mojum_compat.segmented_noosphere import (
    SegmentedNoosphere, STORE_SCHEMA, SEGMENT_SCHEMA,
    MAX_BATCH, MAX_JOURNAL_EVENTS,
)


OWNER = "synthetic-journal-fixture-001"
ZERO = "0" * 64


def record(n, *, visibility="PRIVATE", id_override=None):
    return {
        "schema": EVENT_SCHEMA,
        "event_id": id_override if id_override is not None else "synthetic-%09d" % n,
        "agent_id": OWNER,
        "topic": "fixture.synthetic",
        "observed_at_ns": n * 1000,
        "recorded_at_ns": n * 1000,
        "valid_from_ns": n * 1000,
        "valid_to_ns": None,
        "visibility": visibility,
        "source": "mojum.segmented.fixture.no-real-life",
        "source_revision": "test-seed-1",
        "payload": {"sequence": n, "classification": "PRIVATE_SYNTHETIC"},
    }


class AtomicSegmentQA(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "synthetic-segments.sqlite3"

    def open(self, segment_size=64):
        return SegmentedNoosphere(self.db, OWNER, segment_size=segment_size)

    def fill(self, store, start, end, *, batch_size=71):
        tip = store.head()
        for begin in range(start, end, batch_size):
            tip = store.append_many(
                [record(j) for j in range(begin, min(end, begin + batch_size))],
                expected_head=tip,
            )
        return tip

    def test_new_private_database_is_0600_before_sqlite_opens_it(self):
        if os.name != "posix":
            self.skipTest("POSIX file mode regression")
        original_connect = sqlite3.connect
        seen = []

        def check_mode_before_connect(database, *args, **kwargs):
            if kwargs.get("uri") is True and str(database).endswith("?mode=rw"):
                self.assertTrue(self.db.is_file(), "secure file must preexist connect")
                self.assertEqual(self.db.stat().st_mode & 0o777, 0o600)
                seen.append(True)
            return original_connect(database, *args, **kwargs)

        with patch("mojum_compat.segmented_noosphere.sqlite3.connect",
                   side_effect=check_mode_before_connect):
            with self.open() as store:
                self.assertEqual(store.head(), ZERO)
        self.assertEqual(seen, [True])

    def test_world_readable_existing_journal_is_refused_without_rewrite(self):
        if os.name != "posix":
            self.skipTest("POSIX permission regression")
        with self.open() as source:
            head = source.append(record(0), expected_head=ZERO)
        self.db.chmod(0o644)
        try:
            before = self.db.read_bytes()
            with self.assertRaisesRegex(NoosphereError, "owner-only"):
                self.open()
            with self.assertRaisesRegex(NoosphereError, "owner-only"):
                SegmentedNoosphere(self.db, OWNER, segment_size=64, read_only=True)
            self.assertEqual(self.db.read_bytes(), before)
        finally:
            self.db.chmod(0o600)
        with self.open() as source:
            self.assertEqual(source.verify_chain()["head"], head)

    def test_read_only_reopen_verifies_without_writable_setup(self):
        with self.assertRaisesRegex(NoosphereError, "must already exist"):
            SegmentedNoosphere(self.db, OWNER, segment_size=64, read_only=True)
        self.assertFalse(self.db.exists())
        with self.open() as source:
            head = source.append(record(0), expected_head=ZERO)

        before = self.db.read_bytes()
        real_connect = sqlite3.connect

        def readonly_connect(source, *args, **kwargs):
            self.assertTrue(kwargs["uri"])
            self.assertTrue(source.endswith("?mode=ro"))
            return real_connect(source, *args, **kwargs)

        with patch("mojum_compat.segmented_noosphere.sqlite3.connect",
                   side_effect=readonly_connect) as connect:
            with SegmentedNoosphere(self.db, OWNER, segment_size=64, read_only=True) as source:
                self.assertEqual(source.verify_chain(external_expected_head=head)["count"], 1)
                self.assertEqual(source.event_at(1)["event"], record(0))
                with self.assertRaisesRegex(NoosphereError, "read-only"):
                    source.append_many([record(1)], expected_head=head)
            connect.assert_called_once()
        self.assertEqual(self.db.read_bytes(), before)

    def test_195_real_events_split_four_immutable_linked_boundaries(self):
        with self.open() as q:
            final = self.fill(q, 0, 195)
            self.assertEqual(q.count(), 195)
            self.assertEqual(q.head(), final)
            report = q.verify_chain(external_expected_head=final)
            self.assertEqual((report["count"], report["segments"]), (195, 4))
            self.assertEqual(report["schema"], STORE_SCHEMA)
            b = list(q._db.execute(
                "SELECT segment_index,first_seq,prior_segment_head,schema "
                "FROM segments ORDER BY segment_index"
            ))
            self.assertEqual([r["first_seq"] for r in b], [1, 65, 129, 193])
            self.assertTrue(all(r["schema"] == SEGMENT_SCHEMA for r in b))
            self.assertEqual(b[0]["prior_segment_head"], ZERO)
            self.assertEqual(b[1]["prior_segment_head"],
                             q.event_at(64)["event_hash"])
            self.assertEqual(b[2]["prior_segment_head"],
                             q.event_at(128)["event_hash"])
            self.assertEqual(b[3]["prior_segment_head"],
                             q.event_at(192)["event_hash"])
            receipts = list(
                q.iter_segment_receipts(external_expected_head=final)
            )
            self.assertEqual(len(receipts), 4)
            self.assertEqual([x["events"] for x in receipts],
                             [64, 64, 64, 3])
            self.assertEqual(receipts[0]["prior_segment_head"], ZERO)
            self.assertEqual(receipts[-1]["segment_head"], final)
            self.assertEqual(receipts[-1]["last_seq"], 195)
            self.assertTrue(all("payload" not in x for x in receipts))
            self.assertEqual(
                [x["seq"] for x in q.iter_events(
                    include_nonpublic=True, batch_size=17, after_seq=190,
                )], [191, 192, 193, 194, 195],
            )
            self.assertEqual(
                q.dataset(limit=300)["projection"]["items"], [],
                "default projection must not expose PRIVATE events",
            )
            private = q.dataset(include_nonpublic=True, limit=3)
            self.assertEqual(len(private["projection"]["items"]), 3)
            self.assertEqual(private["projection"]["items"][0]["seq"], 1)
            self.assertNotEqual(private["sha256"], ZERO)
            with self.assertRaises(NoosphereError):
                q.verify_chain(external_expected_head="f" * 64)
        with self.open() as replay:
            self.assertEqual(replay.head(), final)
            self.assertEqual(
                replay.verify_chain(external_expected_head=final)["segments"], 4,
            )

    def test_receipts_exclude_segment_appended_after_verification(self):
        with self.open() as reader, self.open() as writer:
            prefix_head = self.fill(writer, 0, 64)
            verify = reader.verify_chain

            def verify_then_roll_over(*, external_expected_head):
                proven = verify(external_expected_head=external_expected_head)
                writer.append(record(64), expected_head=prefix_head)
                return proven

            with (
                patch.object(reader, "verify_chain", side_effect=verify_then_roll_over),
                closing(reader.iter_segment_receipts(external_expected_head=prefix_head)) as receipts,
            ):
                receipt = next(receipts)
                self.assertEqual(receipt["events"], 64)
                self.assertEqual(receipt["segment_head"], prefix_head)
                with self.assertRaisesRegex(
                    NoosphereError, "advanced during receipt generation"
                ):
                    next(receipts)

            self.assertEqual(writer.verify_chain()["segments"], 2)

    def test_receipts_keep_verified_tail_when_writer_appends_mid_stream(self):
        with self.open() as reader, self.open() as writer:
            prefix_head = self.fill(writer, 0, 65)
            with closing(reader.iter_segment_receipts(
                external_expected_head=prefix_head,
            )) as receipts:
                self.assertEqual(next(receipts)["last_seq"], 64)
                writer.append(record(65), expected_head=prefix_head)
                tail = next(receipts)
                self.assertEqual(
                    (tail["first_seq"], tail["last_seq"], tail["events"]),
                    (65, 65, 1),
                )
                self.assertEqual(tail["segment_head"], prefix_head)
                with self.assertRaisesRegex(
                    NoosphereError, "advanced during receipt generation"
                ):
                    next(receipts)

    def test_batch_rollback_crosses_segment_boundary_with_duplicate(self):
        with self.open() as q:
            self.fill(q, 0, 63)
            old_head = q.head()
            # Would create a new boundary at seq 65. Later duplicate is
            # rejected, so BOTH the event and boundary must roll back.
            with self.assertRaises(NoosphereError):
                q.append_many([
                    record(63), record(64),
                    record(65, id_override="synthetic-000000001"),
                ], expected_head=old_head)
            self.assertEqual(q.count(), 63)
            self.assertEqual(q.head(), old_head)
            self.assertEqual(q.verify_chain()["segments"], 1)
            q.append_many([record(63), record(64)], expected_head=old_head)
            self.assertEqual(q.verify_chain()["segments"], 2)

    def test_cas_stale_writer_cannot_fork_at_boundary(self):
        with self.open() as a, self.open() as b:
            self.fill(a, 0, 64)
            old_head = b.head()
            a.append(record(64), expected_head=old_head)
            new_head = a.head()
            self.assertNotEqual(new_head, old_head)
            with self.assertRaisesRegex(NoosphereError, "CAS failed"):
                b.append(record(65), expected_head=old_head)
            self.assertEqual(a.head(), new_head)
            self.assertEqual(a.count(), 65)
            self.assertEqual(a.verify_chain()["segments"], 2)
        with self.open() as q:
            self.assertEqual(q.count(), 65)
            self.assertEqual(q.head(), new_head)

    def test_commit_then_caller_crash_reopen_without_duplicate(self):
        with self.open() as q:
            self.fill(q, 0, 64)
            expected = q.head()
            real = q.append

            def write_then_crash(event, *, expected_head):
                real(event, expected_head=expected_head)
                raise RuntimeError("simulated after-commit process interruption")

            with patch.object(q, "append", side_effect=write_then_crash):
                with self.assertRaisesRegex(RuntimeError, "after-commit"):
                    q.append(record(64), expected_head=expected)
            self.assertEqual(q.count(), 65)
            with self.assertRaisesRegex(NoosphereError, "CAS failed"):
                q.append(record(64), expected_head=expected)
        with self.open() as after:
            self.assertEqual(after.count(), 65)
            self.assertEqual(after.verify_chain()["segments"], 2)
            after.append(record(65), expected_head=after.head())
            self.assertEqual(after.count(), 66)

    def test_tampered_segment_link_and_internal_event_are_detected(self):
        with self.open() as q:
            head = self.fill(q, 0, 129)
            with closing(sqlite3.connect(self.db)) as db, db:
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(
                        "DELETE FROM segments WHERE segment_index = 1"
                    )
                db.execute("DROP TRIGGER no_boundary_update")
                db.execute(
                    "UPDATE segments SET prior_segment_head = ? "
                    "WHERE segment_index = 1", ("a"*64,),
                )
            with self.assertRaisesRegex(NoosphereError, "mislinked segment"):
                q.verify_chain(external_expected_head=head)
            with closing(sqlite3.connect(self.db)) as db, db:
                db.execute(
                    "UPDATE segments SET prior_segment_head = ? "
                    "WHERE segment_index = 1",
                    (q.event_at(64)["event_hash"],),
                )
                db.execute("DROP TRIGGER no_segment_update")
                db.execute(
                    "UPDATE segmented_events SET wire_json = ? WHERE seq=129",
                    (json.dumps(record(128, visibility="PUBLIC"),
                                sort_keys=True, separators=(",", ":")),),
                )
            with self.assertRaises(NoosphereError):
                q.verify_chain(external_expected_head=head)

    def test_old_local_noosphere_and_segmented_db_refuse_migration(self):
        with self.open() as q:
            q.append(record(0), expected_head=ZERO)
            original = q.verify_chain()
        with self.assertRaises(NoosphereError):
            with LocalNoosphere(self.db, OWNER):
                pass
        with self.open() as q:
            self.assertEqual(q.verify_chain(), original)
        legacy_db = self.db.with_name("original-legacy.sqlite3")
        with LocalNoosphere(legacy_db, OWNER) as legacy:
            head = legacy.append(record(0), expected_head=ZERO)
            saved = legacy.verify_chain()
            self.assertEqual(head, saved["head"])
        with self.assertRaises(NoosphereError):
            with SegmentedNoosphere(legacy_db, OWNER, segment_size=64):
                pass
        with LocalNoosphere(legacy_db, OWNER) as legacy:
            self.assertEqual(legacy.verify_chain(), saved)

    def test_existing_journal_missing_core_table_refuses_reopen(self):
        """A damaged existing store must not be silently rebuilt as empty."""
        with self.open() as journal:
            original_head = journal.append(record(0), expected_head=ZERO)
            self.assertEqual(journal.verify_chain()["head"], original_head)

        # Simulate physical schema loss on a disposable PRIVATE fixture.
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("DROP TABLE segmented_events")

        with self.assertRaisesRegex(NoosphereError, "missing core tables"):
            self.open()

        # The failed open must not recreate the vanished events table.
        with closing(sqlite3.connect(self.db)) as db:
            tables = {
                name for (name,) in db.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
        self.assertNotIn("segmented_events", tables)
        self.assertIn("segments", tables)

    def test_limits_and_invalid_batch_leave_no_partial_rows(self):
        with self.assertRaises(NoosphereError):
            SegmentedNoosphere(self.db, OWNER, segment_size=True)
        self.assertFalse(self.db.exists())
        with self.open() as q:
            for batch in ([], tuple(), [record(0)] * (MAX_BATCH + 1)):
                with self.subTest(length=len(batch)):
                    with self.assertRaises(NoosphereError):
                        q.append_many(batch, expected_head=ZERO)
            self.assertEqual(q.count(), 0)
            q.append(record(0), expected_head=ZERO)
            for wrong in (-1, 1.5, "bad", True):
                with self.subTest(expected=wrong):
                    with self.assertRaises(NoosphereError):
                        q.append(record(1), expected_head=wrong)
            self.assertEqual(q.count(), 1)


    def test_readonly_schema_probe_closes_actual_sqlite_connection_on_all_paths(self):
        """No deferred GC: real handles are closed on success and rejection."""
        with self.open() as source:
            original_head = source.append(record(0), expected_head=ZERO)
            self.assertEqual(source.verify_chain()["head"], original_head)

        # Keep strong refs so GC cannot hide a genuine unclosed connection.
        real_connect = sqlite3.connect
        connections = []

        class ObservedConnection(sqlite3.Connection):
            close_calls = 0

            def close(self):
                self.close_calls += 1
                return super().close()

        def observed_connect(*args, **kwargs):
            if "factory" in kwargs:
                raise AssertionError("Unexpected SQLite connection factory")
            connection = real_connect(
                *args, factory=ObservedConnection, **kwargs
            )
            connections.append(connection)
            return connection

        # Separate preexisting SQLite has no segmented metadata at all:
        # one rejected SQL query (inside closing), not a writable migration.
        empty_db = self.db.with_name("synthetic-not-a-segmented-source.sqlite3")
        with closing(real_connect(empty_db)) as empty:
            empty.execute("CREATE TABLE irrelevant_fixture(value INTEGER)")

        with patch("mojum_compat.segmented_noosphere.sqlite3.connect",
                   side_effect=observed_connect):
            # Successful existing-db reopen makes two connections: readonly
            # manifest probe and normal writer. Both must close deterministically.
            with self.open() as source:
                self.assertEqual(source.verify_chain()["head"], original_head)
                self.assertEqual(source.count(), 1)

            # Post-query schema/owner rejection, after probe has already closed.
            for owner, size in (
                (OWNER, 128),
                ("different-synthetic-owner", 64),
            ):
                with self.subTest(owner=owner, segment_size=size):
                    with self.assertRaisesRegex(NoosphereError, "wrong owner"):
                        SegmentedNoosphere(
                            self.db, owner, segment_size=size,
                        )

            # Error while reading schema must close the probe immediately.
            with self.assertRaisesRegex(NoosphereError, "readable segmented manifest"):
                SegmentedNoosphere(empty_db, OWNER, segment_size=64)

        self.assertEqual(len(connections), 5, "one open plus four readonly probes")
        for index, connection in enumerate(connections):
            with self.subTest(connection_index=index):
                self.assertEqual(connection.close_calls, 1)
                with self.assertRaisesRegex(sqlite3.ProgrammingError, "closed"):
                    connection.execute("SELECT 1")

        # No source bytes need to be rewritten; journal head remains a
        # separate verification invariant even if SQLite WAL bookkeeping
        # changes the raw main-database file header across normal opens.
        with self.open() as source:
            self.assertEqual(source.count(), 1)
            self.assertEqual(source.verify_chain()["head"], original_head)


    @unittest.skipUnless(os.name == "posix", "POSIX private-file creation")
    def test_unlinked_precreated_private_file_is_not_silently_recreated(self):
        """Do not replace a vanished 0600 journal with a default-mode file."""
        self.assertFalse(self.db.exists())
        actual_connect = sqlite3.connect

        def remove_after_precreate(database, *args, **kwargs):
            if kwargs.get("uri") and "?mode=rw" in str(database):
                self.db.unlink()
            return actual_connect(database, *args, **kwargs)

        with patch("mojum_compat.segmented_noosphere.sqlite3.connect",
                   side_effect=remove_after_precreate):
            with self.assertRaises(sqlite3.OperationalError):
                self.open()
        self.assertFalse(self.db.exists(), "must not re-create lost journal")

    def test_unlinked_existing_journal_after_preflight_fails_closed(self):
        """A vanished historical store must never silently become empty."""
        with self.open() as source:
            head = source.append(record(0), expected_head=ZERO)
            self.assertEqual(source.head(), head)
        actual_connect = sqlite3.connect

        def remove_between_probe_and_writer(database, *args, **kwargs):
            if kwargs.get("uri") and "?mode=rw" in str(database):
                self.db.unlink()
            return actual_connect(database, *args, **kwargs)

        with patch("mojum_compat.segmented_noosphere.sqlite3.connect",
                   side_effect=remove_between_probe_and_writer):
            with self.assertRaises(sqlite3.OperationalError):
                self.open()
        self.assertFalse(self.db.exists(), "must not re-create lost history")


class ProjectionIntegrityQA(unittest.TestCase):
    """Only disposable fixtures are corrupted; readers must never repair them."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "projection.sqlite3"
        self.store = SegmentedNoosphere(self.path, OWNER, segment_size=64)
        self.addCleanup(self.store.close)

    def tamper(self, column, value, *, seq=1):
        self.store._db.execute("DROP TRIGGER IF EXISTS no_segment_update")
        self.store._db.execute("PRAGMA foreign_keys=OFF")
        self.store._db.execute(
            "UPDATE segmented_events SET " + column + " = ? WHERE seq = ?", (value, seq),
        )

    def readers(self, store=None):
        store = self.store if store is None else store
        return {
            "dataset": lambda: store.dataset(include_nonpublic=True),
            "stream": lambda: list(store.iter_events(include_nonpublic=True)),
            "event_at": lambda: store.event_at(1),
        }

    def test_private_wire_cannot_be_published_by_relabeling_index(self):
        head = self.store.append(record(0), expected_head=ZERO)
        self.tamper("visibility", "PUBLIC")
        with self.assertRaises(NoosphereError):
            self.store.dataset()
        with self.assertRaises(NoosphereError):
            next(self.store.iter_events())
        self.assertEqual((self.store.count(), self.store.head()), (1, head))
        self.assertEqual(self.store._db.execute(
            "SELECT visibility FROM segmented_events").fetchone()[0], "PUBLIC")

    def test_all_readers_refuse_inconsistent_indexes_and_hash_envelope(self):
        self.store.append(record(0, visibility="PUBLIC"), expected_head=ZERO)
        original = dict(self.store._db.execute("SELECT * FROM segmented_events").fetchone())
        corrupt = {"event_id": "forged-id", "recorded_at_ns": 1, "topic": "forged-topic",
                   "visibility": "PRIVATE", "prev_hash": "f" * 64,
                   "event_hash": "f" * 64, "segment_index": 1}
        for column, value in corrupt.items():
            with self.subTest(column=column):
                self.tamper(column, value)
                for name, read in self.readers().items():
                    with self.subTest(reader=name), self.assertRaises(NoosphereError):
                        read()
                self.tamper(column, original[column])

    def test_readers_validate_canonical_wire_and_schema(self):
        event = record(0, visibility="PUBLIC")
        self.store.append(event, expected_head=ZERO)
        original = self.store._db.execute("SELECT wire_json FROM segmented_events").fetchone()[0]
        invalid = [
            "not JSON", "[]", original + " ",
            original.replace('"source":', '"source":"decoy","source":'),
            json.dumps({**event, "agent_id": "another-owner"}, sort_keys=True, separators=(",", ":")),
            json.dumps({**event, "payload": {"changed": True}}, sort_keys=True, separators=(",", ":")),
        ]
        for wire in invalid:
            self.tamper("wire_json", wire)
            for name, read in self.readers().items():
                with self.subTest(wire=wire, reader=name), self.assertRaises(NoosphereError):
                    read()

    def test_json_only_filters_cannot_hide_malformed_or_duplicate_candidates(self):
        self.store.append(record(0, visibility="PUBLIC"), expected_head=ZERO)
        original = self.store._db.execute("SELECT wire_json FROM segmented_events").fetchone()[0]
        invalid = [
            "not JSON",
            original.replace('"source":', '"source":"decoy","source":'),
            original.replace('"valid_from_ns":0', '"valid_from_ns":9000,"valid_from_ns":0'),
        ]
        for wire in invalid:
            self.tamper("wire_json", wire)
            for filters in ({"source": "absent"}, {"valid_at_ns": 0},
                            {"source": "absent", "valid_at_ns": 0}):
                with self.subTest(wire=wire, filters=filters), self.assertRaises(NoosphereError):
                    self.store.dataset(**filters)

    def test_source_validity_and_limit_apply_after_candidate_validation(self):
        events = [record(n, visibility="PUBLIC") for n in range(270)]
        for event in events[:130]:
            event["source"] = "other"
        for event in events[130:260]:
            event["valid_to_ns"] = event["valid_from_ns"] + 1
        for start in range(0, len(events), 128):
            self.store.append_many(events[start:start+128], expected_head=self.store.head())
        result = self.store.dataset(source=events[-1]["source"], valid_at_ns=1_000_000, limit=2)
        self.assertEqual([item["seq"] for item in result["projection"]["items"]], [261, 262])
        self.assertEqual(self.store.dataset(source="absent")["projection"]["items"], [])
        self.assertEqual([item["seq"] for item in self.store.iter_events(after_seq=268, batch_size=1)],
                         [269, 270])
        self.assertEqual(self.store.verify_chain()["count"], 270)

    def test_readonly_reopen_refuses_corrupt_selected_rows_without_changes(self):
        self.store.append(record(0), expected_head=ZERO)
        self.tamper("visibility", "PUBLIC")
        self.store._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        before = self.path.read_bytes()
        with SegmentedNoosphere(self.path, OWNER, segment_size=64, read_only=True) as reader:
            for name, read in self.readers(reader).items():
                with self.subTest(reader=name), self.assertRaises(NoosphereError):
                    read()
        self.assertEqual(self.path.read_bytes(), before)

    def test_stream_prefix_and_bounded_dataset_close_cursors(self):
        self.store.append_many([record(0, visibility="PUBLIC"), record(1, visibility="PUBLIC")],
                               expected_head=ZERO)
        self.tamper("event_hash", "f" * 64, seq=2)
        db = self.store._db
        cursors = []

        def execute(sql, parameters=()):
            cursor = Mock(wraps=db.execute(sql, parameters))
            cursors.append(cursor)
            return cursor

        proxy = Mock(wraps=db)
        proxy.execute.side_effect = execute
        with patch.object(self.store, "_db", proxy):
            stream = self.store.iter_events(batch_size=1)
            self.assertEqual(next(stream)["seq"], 1)
            with self.assertRaises(NoosphereError):
                next(stream)
            cursors[-1].close.assert_called_once_with()
            # A bounded projection checks its selected prefix, not the whole chain.
            self.assertEqual(self.store.dataset(limit=1)["projection"]["items"][0]["seq"], 1)
            cursors[-1].close.assert_called_once_with()
            stream = self.store.iter_events(batch_size=1)
            self.assertEqual(next(stream)["seq"], 1)
            stream.close()
            cursors[-1].close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()

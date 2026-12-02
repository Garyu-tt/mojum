from concurrent.futures import ThreadPoolExecutor
import multiprocessing
import sqlite3

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from mojum_compat.qa_work_queue import IdempotencyConflict, LeaseLost, QAWorkQueue, QueueError, _payload


def _claim_process(path, worker_number, result_queue):
    try:
        claimed = []
        with QAWorkQueue(path, busy_timeout=10) as q:
            while True:
                lease = q.claim(f"process-{worker_number}", lease_seconds=300, now=2)
                if lease is None:
                    break
                claimed.append(lease.job.id)
        result_queue.put(("ok", claimed))
    except BaseException as exc:
        result_queue.put(("error", repr(exc)))

def _initialize_process(path, barrier, result_queue):
    try:
        barrier.wait(timeout=15)
        with QAWorkQueue(path, busy_timeout=15):
            pass
        result_queue.put(("ok", None))
    except BaseException as exc:
        result_queue.put(("error", repr(exc)))


class QAWorkQueueTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def test_huge_numeric_configuration_raises_queue_error(self):
        with self.assertRaises(QueueError):
            QAWorkQueue(":memory:", busy_timeout=10**10000)
        with self.assertRaises(QueueError):
            QAWorkQueue("/tmp/mojum-huge-timeout.sqlite3", busy_timeout=10**10000)


    def test_enqueue_idempotency_and_detached_payload(self):
        path = str(self.directory / "queue.db")
        payload = {"pr": 12, "head": "a" * 40}
        with QAWorkQueue(path) as q:
            first, inserted = q.enqueue("pr12:" + "a" * 40, "review", payload, now=10)
            payload["pr"] = 99
            second, duplicate = q.enqueue("pr12:" + "a" * 40, "review",
                                          {"pr": 12, "head": "a" * 40}, now=20)
            assert inserted and not duplicate
            assert first.id == second.id and second.payload["pr"] == 12
            assert second.created_at == 10
            with self.assertRaises(IdempotencyConflict):
                q.enqueue("pr12:" + "a" * 40, "review", {"pr": 13}, now=30)


    def test_claim_heartbeat_complete_and_stale_token_fencing(self):
        with QAWorkQueue(str(self.directory / "q.db")) as q:
            job, _ = q.enqueue("one", "diff", {"n": 1}, now=100)
            lease = q.claim("worker-A", lease_seconds=10, now=101)
            assert lease and lease.job.attempts == 1
            assert q.heartbeat(job.id, lease.token, lease_seconds=20, now=105) == 125
            assert q.complete(job.id, lease.token, now=106).status == "succeeded"
            with self.assertRaises(LeaseLost):
                q.complete(job.id, lease.token, now=107)


    def test_expired_lease_reclaimed_and_old_worker_fenced(self):
        with QAWorkQueue(str(self.directory / "q.db")) as q:
            job, _ = q.enqueue("reclaim", "review", {}, max_attempts=3, now=1)
            old = q.claim("worker-A", lease_seconds=5, now=2)
            # Simulate a restarted process reusing the same worker identity.
            new = q.claim("worker-A", lease_seconds=10, now=8)
            assert old and new and new.job.id == job.id and new.job.attempts == 2
            with self.assertRaises(LeaseLost):
                q.heartbeat(job.id, old.token, now=9)
            assert q.complete(job.id, new.token, now=10).status == "succeeded"


    def test_expired_last_attempt_fails_closed(self):
        with QAWorkQueue(str(self.directory / "q.db")) as q:
            job, _ = q.enqueue("last", "qa", {}, max_attempts=1, now=1)
            lease = q.claim("worker", lease_seconds=2, now=2)
            assert lease and q.claim("other", now=5) is None
            assert q.get(job.id).status == "failed"
            assert q.get(job.id).last_error_code == "LEASE_EXPIRED"
            with self.assertRaises(LeaseLost):
                q.complete(job.id, lease.token, now=6)


    def test_expired_lease_reclamation_is_batched(self):
        with QAWorkQueue(str(self.directory / "expiry-batch.db")) as q:
            jobs = []
            for index in range(501):
                job, _ = q.enqueue(f"batch-{index}", "review", {}, max_attempts=3, now=1)
                jobs.append(job)
            for index in range(501):
                assert q.claim(f"worker-{index}", lease_seconds=1, now=1) is not None
            # Each claim reclaims at most 500 expired leases in its transaction.
            # One old lease must remain untouched until the next claim.
            assert q.claim("reclaimer", now=3) is not None
            counts = q.counts()
            assert counts == {"queued": 499, "leased": 2, "succeeded": 0, "failed": 0}
            assert q.get(jobs[-1].id).status == "leased"
            assert q.claim("next-reclaimer", now=3) is not None
            counts = q.counts()
            assert counts == {"queued": 499, "leased": 2, "succeeded": 0, "failed": 0}
            for job in jobs:
                assert q.get(job.id).status in {"queued", "leased"}


    def test_retry_delay_and_attempt_budget(self):
        with QAWorkQueue(str(self.directory / "q.db")) as q:
            job, _ = q.enqueue("retry", "triage", {}, max_attempts=2, now=10)
            first = q.claim("w1", now=10)
            assert first
            queued = q.retry(job.id, first.token, delay_seconds=5, now=11)
            assert queued.status == "queued" and queued.available_at == 16
            assert q.claim("w2", now=15) is None
            second = q.claim("w2", now=16)
            assert second
            exhausted = q.retry(job.id, second.token, now=17)
            assert exhausted.status == "failed"


    def test_persistence_and_audit_never_copies_payload(self):
        path = str(self.directory / "persist.db")
        q = QAWorkQueue(path)
        job, _ = q.enqueue("persist", "ci", {"sensitive_field": "payload-value"}, now=1)
        assert q.claim("worker", now=2)
        q.close()
        with QAWorkQueue(path) as reopened:
            assert reopened.get(job.id).status == "leased"
            events = reopened.audit(job.id)
            assert [item["event"] for item in events] == ["ENQUEUED", "CLAIMED"]
            assert all("payload-value" not in str(item) for item in events)


    def test_concurrent_workers_never_double_claim(self):
        path = str(self.directory / "race.db")
        with QAWorkQueue(path) as q:
            for i in range(40):
                q.enqueue(f"job-{i}", "independent", {"i": i}, now=1)

        def worker(number):
            claimed = []
            with QAWorkQueue(path, busy_timeout=10) as q:
                while True:
                    lease = q.claim(f"worker-{number}", lease_seconds=300, now=2)
                    if lease is None:
                        return claimed
                    claimed.append(lease.job.id)

        with ThreadPoolExecutor(max_workers=12) as pool:
            batches = list(pool.map(worker, range(12)))
        ids = [job_id for batch in batches for job_id in batch]
        assert len(ids) == 40 and len(set(ids)) == 40
        with QAWorkQueue(path) as q:
            assert q.counts() == {"queued": 0, "leased": 40, "succeeded": 0, "failed": 0}


    def test_independent_processes_never_double_claim(self):
        path = str(self.directory / "process-race.db")
        with QAWorkQueue(path) as q:
            for i in range(32):
                q.enqueue(f"process-job-{i}", "independent-process", {"i": i}, now=1)

        context = multiprocessing.get_context("spawn")
        results = context.Queue()
        workers = [
            context.Process(target=_claim_process, args=(path, number, results))
            for number in range(6)
        ]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=30)
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
                worker.join()
                raise AssertionError("worker process did not finish within 30 seconds")
            assert worker.exitcode == 0

        batches = [results.get(timeout=5) for _ in workers]
        errors = [value for status, value in batches if status != "ok"]
        assert not errors, errors
        ids = [job_id for _, batch in batches for job_id in batch]
        assert len(ids) == 32 and len(set(ids)) == 32
        with QAWorkQueue(path) as q:
            assert q.counts() == {"queued": 0, "leased": 32, "succeeded": 0, "failed": 0}


    def test_strict_payload_and_option_validation(self):
        class SneakyDict(dict):
            pass

        with QAWorkQueue(str(self.directory / "validate.db")) as q:
            for payload in (SneakyDict(a=1), {"a": float("nan")}, {1: "bad"}, {"a": object()}):
                with self.assertRaises(QueueError):
                    q.enqueue("bad-" + str(id(payload)), "kind", payload)
            with self.assertRaises(QueueError):
                q.enqueue("large", "kind", {"data": "x" * 70_000})
            with self.assertRaises(QueueError):
                q.enqueue("bool", "kind", {}, max_attempts=True)
            with self.assertRaises(QueueError):
                q.claim("worker", lease_seconds=float("inf"))


    def test_due_time_filtering_and_wal(self):
        path = str(self.directory / "due.db")
        with QAWorkQueue(path) as q:
            later, _ = q.enqueue("later", "kind", {}, available_at=50, now=1)
            ready, _ = q.enqueue("ready", "kind", {}, now=1)
            lease = q.claim("worker", now=10)
            assert lease and lease.job.id == ready.id
            assert [job.id for job in q.list_jobs(status="queued")] == [later.id]
            assert q._db.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
            assert q._db.execute("PRAGMA synchronous").fetchone()[0] == 2


    def test_invalid_ids_and_limits_rejected(self):
        with QAWorkQueue(str(self.directory / "ids.db")) as q:
            with self.assertRaises(QueueError):
                q.get(True)
            with self.assertRaises(QueueError):
                q.audit(-1)
            with self.assertRaises(QueueError):
                q.list_jobs(limit=501)


    def test_expired_worker_cannot_heartbeat_before_reclaim(self):
        with QAWorkQueue(str(self.directory / "expired.db")) as q:
            job, _ = q.enqueue("expire", "kind", {}, now=1)
            lease = q.claim("worker", lease_seconds=2, now=2)
            assert lease
            with self.assertRaises(LeaseLost):
                q.heartbeat(job.id, lease.token, now=4)


    def test_read_apis_do_not_disclose_live_lease_token(self):
        with QAWorkQueue(str(self.directory / "private-token.db")) as q:
            job, _ = q.enqueue("token-test", "review", {}, now=1)
            lease = q.claim("worker", now=2)
            assert lease is not None and lease.token
            assert not hasattr(q.get(job.id), "lease_token")
            listed = q.list_jobs(status="leased")
            assert len(listed) == 1 and not hasattr(listed[0], "lease_token")
            assert all(lease.token not in repr(event) for event in q.audit(job.id))
            assert q.complete(job.id, lease.token, now=3).status == "succeeded"


    def test_schema_version_is_recorded_and_unknown_versions_fail_closed(self):
        path = str(self.directory / "versioned.db")
        q = QAWorkQueue(path)
        version = q._db.execute(
            "SELECT value FROM qa_meta WHERE key='schema_version'"
        ).fetchone()[0]
        assert version == "mojum.qa-work-queue/1"
        q._db.execute(
            "UPDATE qa_meta SET value=? WHERE key='schema_version'",
            ("mojum.qa-work-queue/999",),
        )
        q.close()
        with self.assertRaisesRegex(QueueError, "unsupported queue schema version"):
            QAWorkQueue(path)


    def test_unversioned_existing_database_is_not_adopted(self):
        path = str(self.directory / "legacy.db")
        connection = sqlite3.connect(path)
        connection.execute("CREATE TABLE qa_jobs (legacy INTEGER)")
        connection.commit()
        connection.close()
        with self.assertRaisesRegex(QueueError, "unversioned queue database"):
            QAWorkQueue(path)


    def test_payload_text_budget_precedes_serialization(self):
        with QAWorkQueue(str(self.directory / "bounded-text.db")) as q:
            def forbidden_serialize(*args, **kwargs):
                raise AssertionError("serializer must not run for oversized text")
            with patch("mojum_compat.qa_work_queue.json.dumps", forbidden_serialize):
                with self.assertRaisesRegex(QueueError, "text exceeds byte budget"):
                    q.enqueue("oversized", "review", {"data": "x" * 65_537})


    def test_payload_bounds_json_escape_expansion_before_serialization(self):
        cases = (
            {"data": chr(0) * 11_000},
            {chr(0) * 11_000: "safe"},
            {"data": chr(92) * 33_000},
            {"data": '"' * 33_000},
        )
        for payload in cases:
            with patch("mojum_compat.qa_work_queue.json.dumps",
                       side_effect=AssertionError("serializer must not run")):
                with self.assertRaisesRegex(QueueError, "serialized JSON exceeds byte budget"):
                    _payload(payload)


    def test_payload_rejects_malformed_unicode_and_oversized_integer(self):
        with QAWorkQueue(str(self.directory / "unicode-bounds.db")) as q:
            with self.assertRaisesRegex(QueueError, "valid UTF-8"):
                q.enqueue("bad-unicode", "review", {"value": "\ud800"})
            with self.assertRaisesRegex(QueueError, "valid UTF-8"):
                q.enqueue("bad-key", "review", {"\ud800": "value"})
            with self.assertRaisesRegex(QueueError, "integer exceeds bit budget"):
                q.enqueue("big-int", "review", {"value": 1 << 4096})


    def test_text_and_numeric_bounds_precede_expensive_operations(self):
        class SneakyText(str):
            def strip(self):
                raise AssertionError("subclass method must not execute")

        with QAWorkQueue(str(self.directory / "bounds.db")) as q:
            with self.assertRaises(QueueError):
                q.enqueue("x" * 1_000_000, "review", {})
            with self.assertRaises(QueueError):
                q.enqueue(SneakyText("idempotency"), "review", {})
            with self.assertRaises(QueueError):
                q.enqueue("huge-time", "review", {}, available_at=10 ** 10_000)
            with self.assertRaises(QueueError):
                q.claim("worker", lease_seconds=10 ** 10_000)

        with self.assertRaises(QueueError):
            QAWorkQueue(str(self.directory / "huge-timeout.db"), busy_timeout=10 ** 10_000)


    def test_in_memory_database_is_rejected(self):
        with self.assertRaisesRegex(QueueError, "filesystem-backed"):
            QAWorkQueue(":memory:")

    def test_concurrent_first_open_initialization_is_serialized(self):
        path = str(self.directory / "first-open-race.db")
        context = multiprocessing.get_context("spawn")
        results = context.Queue()
        barrier = context.Barrier(6)
        workers = [
            context.Process(target=_initialize_process, args=(path, barrier, results))
            for _ in range(6)
        ]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=30)
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
                worker.join()
                raise AssertionError("initializer process did not finish within 30 seconds")
            assert worker.exitcode == 0
        outcomes = [results.get(timeout=5) for _ in workers]
        errors = [value for status, value in outcomes if status != "ok"]
        assert not errors, errors
        with QAWorkQueue(path) as q:
            version = q._db.execute(
                "SELECT value FROM qa_meta WHERE key='schema_version'"
            ).fetchone()[0]
            assert version == "mojum.qa-work-queue/1"
            assert q.counts() == {"queued": 0, "leased": 0, "succeeded": 0, "failed": 0}



    def test_public_query_inputs_are_bounded_before_sqlite_or_membership(self):
        class ExplodingStatusSet:
            def __contains__(self, value):
                raise AssertionError("oversized status reached membership hashing")

        with QAWorkQueue(str(self.directory / "query-bounds.db")) as q:
            with self.assertRaisesRegex(QueueError, "SQLite integer"):
                q.get(10**10000)
            with self.assertRaisesRegex(QueueError, "SQLite integer"):
                q.audit(10**10000)
            with patch("mojum_compat.qa_work_queue._VALID_STATUSES", ExplodingStatusSet()):
                with self.assertRaisesRegex(QueueError, "status filter"):
                    q.list_jobs(status="x" * 1_000_000)


if __name__ == "__main__":
    unittest.main()

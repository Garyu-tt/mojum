"""Deterministic public Registry.executor snapshot-handoff regression."""
import unittest
from threading import Event, Thread
from unittest.mock import patch

from mojum_core.executor import Executor as RealExecutor
from mojum_core.graph import GraphError
from mojum_core.sdk import Registry


REV = "3" * 40
JOIN_TIMEOUT = 5


def manifest(plugin_id, kind, outputs):
    return {
        "schema": "mojum.plugin/1",
        "id": plugin_id,
        "version": "1.0.0",
        "api_major": 1,
        "nodes": {kind: {"inputs": {}, "outputs": outputs}},
    }


def graph(nodes):
    return {
        "schema": "mechanicus.universal-graph/1",
        "id": "snapshot-handoff",
        "revision": "1",
        "nodes": [
            {"id": node_id, "kind": kind, "config": {},
             "notes": {"purpose": "snapshot coherence regression"}}
            for node_id, kind in nodes
        ],
        "edges": [],
    }


def alpha_handler(inputs, config, tick, time_ns):
    return {"value": "alpha-old"}, []


def beta_handler(inputs, config, tick, time_ns):
    return {"value": "beta-new"}, []


class SDKExecutorSnapshotHandoffTests(unittest.TestCase):
    def test_concurrent_successful_registration_preserves_constructor_snapshot(self):
        registry = Registry()
        alpha = manifest("alpha", "alpha.emit", {"value": "value/1"})
        beta = manifest("beta", "beta.emit", {"value": "value/1"})
        registry.register(alpha, {"alpha.emit": alpha_handler}, revision=REV)

        constructor_entered = Event()
        release_constructor = Event()
        worker_finished = Event()
        observed = {}

        def delegating_executor(requested_graph, **snapshot):
            observed["ports"] = set(snapshot["ports"])
            observed["handlers"] = set(snapshot["handlers"])
            constructor_entered.set()
            if not release_constructor.wait(JOIN_TIMEOUT):
                raise AssertionError("fixture did not release delegated constructor")

            # Negative control: provider B must not leak into the captured snapshot.
            with self.assertRaises(GraphError):
                RealExecutor(graph([("b", "beta.emit")]), **snapshot)
            return RealExecutor(requested_graph, **snapshot)

        def build_first_executor():
            try:
                observed["first"] = registry.executor(graph([("a", "alpha.emit")]))
            except BaseException as exc:
                observed["worker_error"] = exc
            finally:
                worker_finished.set()

        with patch("mojum_core.sdk.Executor", side_effect=delegating_executor):
            # Daemon status is only process-exit defense; finally/join is the cleanup.
            worker = Thread(
                target=build_first_executor,
                name="old-snapshot-constructor",
                daemon=True,
            )
            worker.start()
            try:
                self.assertTrue(
                    constructor_entered.wait(JOIN_TIMEOUT),
                    "constructor handoff was not reached",
                )

                # Publication occurs after executor() captured its state.
                registry.register(beta, {"beta.emit": beta_handler}, revision=REV)
                self.assertEqual(
                    {item["id"] for item in registry.inventory()},
                    {"alpha", "beta"},
                )
            finally:
                # Release before bounded join, while the mock patch is still active.
                release_constructor.set()
                worker.join(JOIN_TIMEOUT)
                self.assertFalse(
                    worker.is_alive(),
                    "constructor worker did not terminate after fixture release",
                )
            self.assertTrue(worker_finished.is_set(), "worker did not report completion")

        if "worker_error" in observed:
            raise observed["worker_error"]
        self.assertEqual(observed["ports"], {"alpha.emit"})
        self.assertEqual(observed["handlers"], {"alpha.emit"})
        self.assertEqual(
            observed["first"].step()["outputs"]["a"], {"value": "alpha-old"}
        )

        # Positive control: a later public handoff sees both providers and handlers.
        later = registry.executor(graph([("a", "alpha.emit"), ("b", "beta.emit")]))
        self.assertEqual(
            later.step()["outputs"],
            {"a": {"value": "alpha-old"}, "b": {"value": "beta-new"}},
        )

    def test_early_assertion_failure_still_releases_and_joins_worker(self):
        """Focused cleanup control; it does not claim arbitrary thread cancellation."""
        registry = Registry()
        alpha = manifest("alpha", "alpha.emit", {"value": "value/1"})
        registry.register(alpha, {"alpha.emit": alpha_handler}, revision=REV)
        constructor_entered = Event()
        release_constructor = Event()
        worker_finished = Event()
        observed = {}

        def delegating_executor(requested_graph, **snapshot):
            constructor_entered.set()
            if not release_constructor.wait(JOIN_TIMEOUT):
                raise AssertionError("cleanup control did not release constructor")
            return RealExecutor(requested_graph, **snapshot)

        def build_executor():
            try:
                observed["executor"] = registry.executor(
                    graph([("a", "alpha.emit")])
                )
            except BaseException as exc:
                observed["worker_error"] = exc
            finally:
                worker_finished.set()

        with self.assertRaisesRegex(AssertionError, "synthetic early assertion"):
            with patch("mojum_core.sdk.Executor", side_effect=delegating_executor):
                worker = Thread(
                    target=build_executor,
                    name="early-assertion-cleanup-control",
                    daemon=True,
                )
                worker.start()
                try:
                    self.assertTrue(
                        constructor_entered.wait(JOIN_TIMEOUT),
                        "cleanup-control handoff was not reached",
                    )
                    self.fail("synthetic early assertion")
                finally:
                    release_constructor.set()
                    worker.join(JOIN_TIMEOUT)
                    self.assertFalse(
                        worker.is_alive(),
                        "cleanup-control worker did not terminate after release",
                    )

        self.assertTrue(worker_finished.is_set(), "cleanup-control worker did not finish")
        if "worker_error" in observed:
            raise observed["worker_error"]
        self.assertEqual(
            observed["executor"].step()["outputs"]["a"],
            {"value": "alpha-old"},
        )


if __name__ == "__main__":
    unittest.main()

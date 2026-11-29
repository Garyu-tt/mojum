"""Replacement R08 acceptance for loader registry/module isolation.

This is a new fixture derived from the verified original, not a recovery of the
lost strengthened artifact. Synthetic providers are benign. The test does not
claim rollback of provider module-level side effects.
"""
import hashlib
import json
import sys
import unittest
from unittest.mock import patch

from mojum_core.graph import GraphError
from mojum_core.loader import load_registry
from mojum_core.sdk import Registry


MODULE_PREFIX = "_mojum_provider_"


def bundle(plugin_id, source, *, nodes=None, revision_digit="1"):
    if nodes is None:
        nodes = {
            plugin_id + ".emit": {
                "inputs": {},
                "outputs": {"x": "value/1"},
            }
        }
    manifest = {
        "schema": "mojum.plugin/1",
        "id": plugin_id,
        "version": "1.0.0",
        "api_major": 1,
        "nodes": nodes,
    }
    raw = json.dumps(manifest, sort_keys=True).encode("utf-8")
    source_bytes = source.encode("utf-8")
    entry = {
        "id": plugin_id,
        "version": "1.0.0",
        "revision": revision_digit * 40,
        "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
    }
    return entry, (raw, source_bytes)


def lock(*entries):
    return {"schema": "mojum.release-lock/1", "plugins": list(entries)}


def graph(plugin_id):
    return {
        "schema": "mechanicus.universal-graph/1",
        "id": "r08-" + plugin_id,
        "revision": "1",
        "nodes": [{
            "id": "node",
            "kind": plugin_id + ".emit",
            "config": {},
            "notes": {"purpose": "R08 synthetic isolation acceptance"},
        }],
        "edges": [],
    }


def emitter_source(plugin_id, value):
    return (
        "def emit(inputs, config, tick, time_ns):\n"
        f"    return {{'x': {value} + tick}}, []\n"
        f"HANDLERS = {{{plugin_id + '.emit'!r}: emit}}\n"
    )


class RegisterObserver:
    """Delegate every Registry.register call and record preflight versus actual."""

    def __init__(self):
        self.events = []
        self._patcher = None

    def __enter__(self):
        original = Registry.register
        observer = self

        def delegated(registry, manifest, handlers, *, revision):
            nodes = manifest.get("nodes", {}) if isinstance(manifest, dict) else {}
            preflight = (
                isinstance(handlers, dict)
                and len(handlers) == len(nodes)
                and bool(handlers)
                and all(
                    callable(handler)
                    and getattr(handler, "__name__", None) == "<lambda>"
                    and bool(
                        getattr(handler, "__code__", None)
                        and handler.__code__.co_flags & 4
                    )
                    for handler in handlers.values()
                )
            )
            event = {
                "plugin": manifest.get("id") if isinstance(manifest, dict) else None,
                "preflight": preflight,
                "status": "pending",
                "error": None,
            }
            observer.events.append(event)
            try:
                result = original(registry, manifest, handlers, revision=revision)
            except Exception as exc:
                event["status"] = "failed"
                event["error"] = exc
                raise
            event["status"] = "success"
            return result

        self._patcher = patch.object(Registry, "register", new=delegated)
        self._patcher.start()
        return self

    def __exit__(self, exc_type, exc, traceback):
        self._patcher.stop()


class LoaderRegistryIsolationReplacement(unittest.TestCase):
    def setUp(self):
        prior_entry, prior_artifact = bundle("prior", emitter_source("prior", 40))
        self.prior_registry = load_registry(lock(prior_entry), {"prior": prior_artifact})
        self.prior_inventory = self.prior_registry.inventory()
        self.prior_executor = self.prior_registry.executor(graph("prior"))
        self.prior_handler = self.prior_executor._handlers["prior.emit"]
        self.assertEqual(self.prior_executor.step()["outputs"]["node"]["x"], 40)
        self.assertEqual(self.prior_executor.tick, 1)

    def assert_prior_remains_published_and_functional(self):
        self.assertEqual(self.prior_registry.inventory(), self.prior_inventory)
        self.assertIs(self.prior_executor._handlers["prior.emit"], self.prior_handler)
        self.assertEqual(self.prior_executor.tick, 1)
        self.assertEqual(self.prior_executor.step()["outputs"]["node"]["x"], 41)
        self.assertEqual(self.prior_executor.tick, 2)

    def exercise_second_provider_failure(
        self, second_source, exception_type, exact_message, expected_events
    ):
        first_entry, first_artifact = bundle(
            "freshone", emitter_source("freshone", 100)
        )
        second_entry, second_artifact = bundle("freshtwo", second_source)
        before_modules = {
            name for name in sys.modules if name.startswith(MODULE_PREFIX)
        }

        with RegisterObserver() as observer:
            with self.assertRaises(exception_type) as caught:
                load_registry(
                    lock(first_entry, second_entry),
                    {"freshone": first_artifact, "freshtwo": second_artifact},
                )
            self.assertEqual(str(caught.exception), exact_message)

        actual_events = [
            (event["plugin"], event["preflight"], event["status"])
            for event in observer.events
        ]
        self.assertEqual(actual_events, expected_events)
        first_actual = [
            event for event in observer.events
            if event["plugin"] == "freshone" and not event["preflight"]
        ]
        self.assertEqual(len(first_actual), 1)
        self.assertEqual(first_actual[0]["status"], "success")
        self.assertEqual(
            {name for name in sys.modules if name.startswith(MODULE_PREFIX)},
            before_modules,
        )
        self.assert_prior_remains_published_and_functional()

    def test_second_provider_registration_failure_is_isolated(self):
        self.exercise_second_provider_failure(
            "HANDLERS = {}\n",
            GraphError,
            "Handler declarations do not match manifest",
            [
                ("freshone", True, "success"),
                ("freshtwo", True, "success"),
                ("freshone", False, "success"),
                ("freshtwo", False, "failed"),
            ],
        )

    def test_second_provider_runtime_error_is_isolated(self):
        self.exercise_second_provider_failure(
            "raise RuntimeError('synthetic second provider failure')\n",
            RuntimeError,
            "synthetic second provider failure",
            [
                ("freshone", True, "success"),
                ("freshtwo", True, "success"),
                ("freshone", False, "success"),
            ],
        )

    def test_matching_exception_premature_rejection_is_detected(self):
        """Exact type/message alone cannot satisfy the registration-order proof."""
        def reject_before_preflight():
            raise GraphError("Handler declarations do not match manifest")

        with RegisterObserver() as observer:
            with self.assertRaises(GraphError) as caught:
                reject_before_preflight()
            self.assertEqual(
                str(caught.exception), "Handler declarations do not match manifest"
            )
        with self.assertRaisesRegex(
            AssertionError, "first actual registration did not succeed"
        ):
            first_actual_success = any(
                event["plugin"] == "freshone"
                and not event["preflight"]
                and event["status"] == "success"
                for event in observer.events
            )
            if not first_actual_success:
                raise AssertionError("first actual registration did not succeed")

    def test_positive_control_returns_independent_new_registry(self):
        one_entry, one_artifact = bundle("freshone", emitter_source("freshone", 100))
        two_entry, two_artifact = bundle("freshtwo", emitter_source("freshtwo", 200))
        before_modules = {
            name for name in sys.modules if name.startswith(MODULE_PREFIX)
        }

        with RegisterObserver() as observer:
            fresh_registry = load_registry(
                lock(one_entry, two_entry),
                {"freshone": one_artifact, "freshtwo": two_artifact},
            )

        self.assertEqual(
            [(e["plugin"], e["preflight"], e["status"]) for e in observer.events],
            [
                ("freshone", True, "success"),
                ("freshtwo", True, "success"),
                ("freshone", False, "success"),
                ("freshtwo", False, "success"),
            ],
        )
        self.assertIsNot(fresh_registry, self.prior_registry)
        self.assertEqual(
            [record["id"] for record in fresh_registry.inventory()],
            ["freshone", "freshtwo"],
        )
        self.assertEqual(
            {name for name in sys.modules if name.startswith(MODULE_PREFIX)},
            before_modules,
        )
        fresh_executor = fresh_registry.executor(graph("freshone"))
        self.assertEqual(fresh_executor.step()["outputs"]["node"]["x"], 100)
        self.assert_prior_remains_published_and_functional()


if __name__ == "__main__":
    unittest.main(verbosity=2)

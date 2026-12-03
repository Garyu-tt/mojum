"""Synthetic adapter self-replay interruption checks; not legacy parity evidence."""
import copy
import hashlib
import json
import sys
import unittest
from importlib.resources import files
from pathlib import Path
from unittest.mock import patch

from mojum_compat.legacy_sim import LegacySimulation
from mojum_core.executor import Executor


def blob(path):
    data = path.read_bytes()
    return hashlib.sha1(
        b"blob " + str(len(data)).encode() + b"\0" + data
    ).hexdigest()


class Interrupted(BaseException):
    pass


class InterruptSecondEnter:
    """Preserve lock behavior, but interrupt entry into step cleanup."""

    def __init__(self, lock):
        self._lock = lock
        self._entries = 0

    def __enter__(self):
        self._entries += 1
        if self._entries == 2:
            raise Interrupted("cleanup")
        self._lock.acquire()
        return self

    def __exit__(self, *_):
        self._lock.release()

    def locked(self):
        return self._lock.locked()


class ReplayAssertionCompletion(unittest.TestCase):
    def test_three_boundaries(self):
        import mojum_compat.legacy_sim as adapter
        import mojum_core.executor as core

        adapter_file = Path(adapter.__file__).resolve()
        core_file = Path(core.__file__).resolve()
        self.assertEqual(adapter_file.name, "legacy_sim.py")
        self.assertEqual(adapter_file.parent.name, "mojum_compat")
        self.assertEqual(core_file.name, "executor.py")
        self.assertEqual(core_file.parent.name, "mojum_core")
        self.assertEqual(blob(adapter_file), "7dc00e19012b2af64d53a6f36a5c903988264f14")
        self.assertEqual(blob(core_file), "9dc61e55f68ae2d0cecb5c79c56f5e2fa609b1ef")

        graph_file = files("mojum_compat").joinpath("data", "first_loop.json")
        self.assertEqual(
            hashlib.sha256(graph_file.read_bytes()).hexdigest(),
            "1c293728ce79ac14d2747827a9dbdce7bfda6fbabe595b856514c60e31209a20",
        )
        graph = json.loads(graph_file.read_text(encoding="utf-8"))
        baseline = LegacySimulation(graph)
        for _ in range(5):
            baseline.step()
        checkpoint = baseline.snapshot()
        expected_next = baseline.step()

        for mode in ("cleanup", "return", "adapter"):
            with self.subTest(mode=mode):
                live = LegacySimulation(graph)
                live.step()
                old = live.snapshot()
                original = live._executor
                old_tick = original.tick
                old_owner = original._active_step
                old_lock = original._step_lock.locked()
                checkpoint_copy = copy.deepcopy(checkpoint)
                created = []
                observed = []
                new = live._new_executor

                def tracked():
                    obj = new()
                    first = not created
                    created.append(obj)
                    if mode == "cleanup" and first:
                        obj._step_lock = InterruptSecondEnter(obj._step_lock)
                    return obj

                def trace(frame, event, arg):
                    if (
                        mode == "return"
                        and created
                        and frame.f_code is Executor.step.__code__
                        and frame.f_locals.get("self") is created[-1]
                        and event == "return"
                        and created[-1].tick == 1
                        and created[-1]._active_step is None
                    ):
                        observed.append((mode, created[-1].tick))
                        raise Interrupted(mode)
                    return trace

                original_setattr = LegacySimulation.__setattr__

                def guarded_setattr(obj, name, value):
                    if (
                        mode == "adapter"
                        and obj is live
                        and name == "_state"
                        and isinstance(value, tuple)
                        and value[0] == checkpoint["state"]["tick"]
                        and created
                        and not observed
                        and created[-1].tick == checkpoint["state"]["tick"]
                    ):
                        observed.append((mode, created[-1].tick))
                        raise Interrupted(mode)
                    return original_setattr(obj, name, value)

                with patch.object(live, "_new_executor", side_effect=tracked), patch.object(
                    LegacySimulation, "__setattr__", new=guarded_setattr
                ):
                    previous = sys.gettrace()
                    try:
                        if mode == "return":
                            sys.settrace(trace)
                        with self.assertRaisesRegex(Interrupted, "^" + mode + "$"):
                            live.restore(checkpoint_copy)
                    finally:
                        sys.settrace(previous)

                    self.assertEqual(len(created), 1)
                    rep = created[0]
                    if mode == "cleanup":
                        observed.append((mode, rep.tick))
                    self.assertEqual(observed, [(mode, 5 if mode == "adapter" else 1)])
                    self.assertIsNot(rep, original)
                    self.assertFalse(rep._step_lock.locked())
                    self.assertEqual(rep._active_step is not None, mode == "cleanup")
                    self.assertEqual(live.snapshot(), old)
                    self.assertIs(live._executor, original)
                    self.assertEqual(original.tick, old_tick)
                    self.assertIs(original._active_step, old_owner)
                    self.assertEqual(original._step_lock.locked(), old_lock)
                    self.assertFalse(live._state_lock.locked())
                    self.assertEqual(checkpoint_copy, checkpoint)

                    live.restore(checkpoint_copy)
                    self.assertEqual(len(created), 2)
                    self.assertIsNot(created[1], rep)
                    self.assertEqual(live.tick, 5)
                    self.assertEqual(live.snapshot(), checkpoint)
                    self.assertEqual(live.step(), expected_next)
                    self.assertEqual(live.snapshot(), baseline.snapshot())

                print("ASSERTED", mode, "synthetic adapter self-replay isolation/retry")


if __name__ == "__main__":
    unittest.main(verbosity=2)

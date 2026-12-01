import hashlib
import json
import unittest
from unittest.mock import patch

from mojum_core.graph import GraphError
from run_genesis_heartbeat import heartbeat_graph, heartbeat_registry, trace_steps


class GenesisHeartbeat(unittest.TestCase):
    def test_direct_suffix_evaluates_only_requested_ticks(self):
        registry = heartbeat_registry()
        graph = heartbeat_graph()
        reference = registry.executor(graph, dt_ns=250_000_000)
        expected = [reference.step() for _ in range(26)]
        for direct in (True, False):
            executor = registry.executor(graph, dt_ns=250_000_000)
            with patch.object(executor, "_evaluate", wraps=executor._evaluate) as evaluate:
                rows = list(trace_steps(executor, 24, 26, direct_resume=direct))
                self.assertEqual(rows, expected[24:])
                self.assertEqual([call.args[0] for call in evaluate.call_args_list],
                                 list(range(24 if direct else 0, 26)))

    def test_acquired_rate_drives_pulse_phase(self):
        executor = heartbeat_registry().executor(heartbeat_graph(), dt_ns=250_000_000)
        for tick, (beat, phase, pulse) in enumerate((
            (0, 0, True), (0, 250, False), (0, 500, False),
            (0, 779, False), (1, 58, True),
        )):
            with self.subTest(tick=tick):
                step = executor.step()
                phenotype = step["outputs"]["g"]["phenotype"]
                self.assertEqual(phenotype["applied_acquisition_ids"], [] if tick < 2 else ["e1"])
                self.assertEqual(step["outputs"]["body"]["pulse"], {
                    "beat_index": beat, "phase_milli": phase, "pulse": pulse, "synthetic": True,
                })
                self.assertEqual(step["effects"], [])

    def test_elapsed_beats_across_rate_changes(self):
        graph = heartbeat_graph()
        ledger = graph["nodes"][0]["config"]["ledger"]
        event, = ledger["events"]
        ledger["events"] = [
            dict(event, delta=-30, valid_from_tick=12),
            dict(event, event_id="raise", delta=90, valid_from_tick=16),
        ]
        payload = {"seed": ledger["seed"], "events": ledger["events"]}
        wire = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ledger["revision"] = hashlib.sha256(wire).hexdigest()
        executor = heartbeat_registry().executor(graph, dt_ns=250_000_000)

        # Independent oracle: advance by one quarter-second at the interval rate.
        units = 0
        for tick in range(24):
            pulse = executor.step()["outputs"]["body"]["pulse"]
            beat, phase = divmod(units, 240)
            self.assertEqual((pulse["beat_index"], pulse["phase_milli"], pulse["pulse"]),
                             (beat, 1000 * phase // 240, phase < 30), tick)
            units += 60 if tick < 12 else 30 if tick < 16 else 120

    def test_ledger_port_cannot_supply_phenotype(self):
        graph = heartbeat_graph()
        graph["edges"][0]["from"]["port"] = "ledger"
        with self.assertRaises(GraphError):
            heartbeat_registry().executor(graph)

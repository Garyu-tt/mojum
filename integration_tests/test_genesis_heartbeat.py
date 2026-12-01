import unittest

from mojum_core.graph import GraphError
from run_genesis_heartbeat import heartbeat_graph, heartbeat_registry


class GenesisHeartbeat(unittest.TestCase):
    def test_acquired_rate_drives_pulse_phase(self):
        executor = heartbeat_registry().executor(heartbeat_graph(), dt_ns=250_000_000)
        for tick, (beat, phase, pulse) in enumerate((
            (0, 0, True), (0, 250, False), (0, 558, False),
            (0, 837, False), (1, 116, True),
        )):
            with self.subTest(tick=tick):
                step = executor.step()
                phenotype = step["outputs"]["g"]["phenotype"]
                self.assertEqual(phenotype["applied_acquisition_ids"], [] if tick < 2 else ["e1"])
                self.assertEqual(step["outputs"]["body"]["pulse"], {
                    "beat_index": beat, "phase_milli": phase, "pulse": pulse, "synthetic": True,
                })
                self.assertEqual(step["effects"], [])

    def test_ledger_port_cannot_supply_phenotype(self):
        graph = heartbeat_graph()
        graph["edges"][0]["from"]["port"] = "ledger"
        with self.assertRaises(GraphError):
            heartbeat_registry().executor(graph)

"""Direct contract coverage for the two archived synthetic sensor clocks."""
import unittest

from mojum_compat.epoch_sense_v2 import (
    EPOCH_TICKS, MAX_ABSOLUTE_TICKS, EpochProprioception, EpochSenseError,
)
from mojum_compat.local_cell_sense import (
    MAX_EPISODE_TICKS, DevelopmentError, Proprioception,
)

_REVISION = "a" * 64


class AquariumSensoryWireTests(unittest.TestCase):
    def test_historical_wire_and_clock_limit_are_unchanged(self):
        old = Proprioception(MAX_EPISODE_TICKS - 1, _REVISION, 0, 1000, False)
        self.assertEqual(old.public(), {
            "schema": "mojum.developmental.proprioception/1",
            "tick": MAX_EPISODE_TICKS - 1,
            "world_revision": _REVISION,
            "position_xy": [0.0, 1000.0],
            "heartbeat_pulse": False,
            "source": "synthetic_proprioception_not_geometry",
        })
        with self.assertRaises(DevelopmentError):
            Proprioception(MAX_EPISODE_TICKS, _REVISION, 0, 0, False)

    def test_v2_wire_keeps_absolute_tick_across_epoch_boundary(self):
        before = EpochProprioception(EPOCH_TICKS - 1, 0, EPOCH_TICKS - 1,
                                    _REVISION, 0, 0, True)
        after = EpochProprioception(EPOCH_TICKS, 1, 0, _REVISION, 0, 0, True)
        self.assertEqual((before.tick, after.tick), (EPOCH_TICKS - 1, EPOCH_TICKS))
        self.assertEqual(after.public(), {
            "schema": "mojum.developmental.proprioception/2",
            "absolute_tick": EPOCH_TICKS,
            "epoch_index": 1,
            "epoch_tick": 0,
            "world_revision": _REVISION,
            "position_xy": [0.0, 0.0],
            "heartbeat_pulse": True,
            "source": "synthetic_epoch_proprioception_not_geometry",
        })

    def test_v2_rejects_inconsistent_coordinates_and_exclusive_cap(self):
        final = MAX_ABSOLUTE_TICKS - 1
        self.assertEqual(EpochProprioception(final, *divmod(final, EPOCH_TICKS),
                                            _REVISION, 0, 0, False).tick, final)
        cases = [(EPOCH_TICKS, 0, 0), (EPOCH_TICKS, 1, 1),
                 (MAX_ABSOLUTE_TICKS, *divmod(MAX_ABSOLUTE_TICKS, EPOCH_TICKS))]
        for ticks in cases:
            with self.subTest(ticks=ticks), self.assertRaises(EpochSenseError):
                EpochProprioception(*ticks, _REVISION, 0, 0, False)


if __name__ == "__main__":
    unittest.main()

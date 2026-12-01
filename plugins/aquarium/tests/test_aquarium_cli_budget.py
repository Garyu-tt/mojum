"""CLI budget preflight regression on disposable synthetic SQLite only."""

import contextlib
from importlib.resources import files
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from mojum_aquarium.aquarium import Aquarium, main


DATA = files("mojum_aquarium").joinpath("data")
SEED = json.loads(DATA.joinpath("genesis_seed.json").read_text(encoding="utf-8"))
GRAPH = json.loads(DATA.joinpath("first_loop.json").read_text(encoding="utf-8"))


class AquariumCliBudgetTests(unittest.TestCase):
    def test_exact_boundary_then_rejected_batch_preserves_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "synthetic.sqlite3"

            def invoke(ticks, error_output):
                argv = ["mojum_aquarium.aquarium", "--db", str(db), "--ticks", str(ticks)]
                with (
                    patch.object(sys, "argv", argv),
                    contextlib.redirect_stdout(io.StringIO()),
                    contextlib.redirect_stderr(error_output),
                ):
                    main()

            with patch("mojum_aquarium.aquarium.MAX_REPLAY_EVENTS", 3):
                invoke(2, io.StringIO())  # one bootstrap + two frames fills budget
                with Aquarium(db, SEED, GRAPH) as reader:
                    before_checkpoint = reader.checkpoint()
                    self.assertEqual(before_checkpoint["tick"], 2)
                    self.assertEqual(reader.store.count(), 3)
                with contextlib.closing(sqlite3.connect(db)) as conn:
                    before = conn.execute("SELECT seq, event_id, event_hash FROM events ORDER BY seq").fetchall()
                self.assertEqual(len(before), 3)
                error_output = io.StringIO()
                with self.assertRaises(SystemExit) as error:
                    invoke(1, error_output)
                self.assertEqual(error.exception.code, 2)
                self.assertIn("requested ticks exceed remaining journal event budget",
                              error_output.getvalue())
                with contextlib.closing(sqlite3.connect(db)) as conn:
                    after = conn.execute("SELECT seq, event_id, event_hash FROM events ORDER BY seq").fetchall()
                self.assertEqual(after, before)
                with Aquarium(db, SEED, GRAPH) as resumed:
                    self.assertEqual(resumed.checkpoint(), before_checkpoint)
                    self.assertEqual(resumed.store.count(), 3)
                    self.assertEqual(resumed.store.verify_chain()["count"], 3)

    def test_oversized_first_batch_does_not_append_frames(self):
        for mode, ceiling in (
            ("scripted", "MAX_REPLAY_EVENTS"),
            ("developmental_fixture", "MAX_MOTOR_REPLAY_EVENTS"),
            ("local_cell_v2b", "MAX_MOTOR_REPLAY_EVENTS"),
        ):
            with self.subTest(mode=mode):
                with tempfile.TemporaryDirectory() as tmp:
                    db = Path(tmp) / "synthetic.sqlite3"
                    argv = ["mojum_aquarium.aquarium", "--db", str(db), "--ticks", "3", "--motor-mode", mode]
                    with patch(f"mojum_aquarium.aquarium.{ceiling}", 3), patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        with self.assertRaises(SystemExit) as error:
                            main()
                    self.assertEqual(error.exception.code, 2)
                    # The constructor may persist the initial bootstrap, but never a partial frame.
                    with contextlib.closing(sqlite3.connect(db)) as conn:
                        self.assertEqual(conn.execute("SELECT COUNT(*) FROM events").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()

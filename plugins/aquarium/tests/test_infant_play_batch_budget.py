"""A resumed CLI batch must fit the remaining journal before its first frame."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from mojum_aquarium import infant_play, sensory_curiosity_lab


class JournalBatchBudgetTests(unittest.TestCase):
    def test_oversized_batch_preserves_checkpoint_and_emits_no_frames(self):
        for module in (infant_play, sensory_curiosity_lab):
            with self.subTest(module=module.__name__), tempfile.TemporaryDirectory() as folder:
                db = Path(folder) / "history.sqlite"
                def run(ticks, *options):
                    argv = [module.__name__, "--db", str(db), "--ticks", str(ticks), *options]
                    output = StringIO()
                    with patch.object(sys, "argv", argv), redirect_stdout(output):
                        module.main()
                    return json.loads(output.getvalue())["checkpoint"]

                with patch.object(module, "MAX_EVENTS", 4):
                    before = run(1)
                    output, errors = StringIO(), StringIO()
                    argv = [module.__name__, "--db", str(db), "--ticks", "3", "--watch"]
                    with patch.object(sys, "argv", argv), redirect_stdout(output), redirect_stderr(errors):
                        with self.assertRaises(SystemExit) as refused:
                            module.main()
                    self.assertEqual(refused.exception.code, 2)
                    self.assertIn("budget", errors.getvalue())
                    self.assertEqual(output.getvalue(), "")
                    self.assertEqual(run(0), before)
                    full = run(2)
                    self.assertEqual(full["tick"], 3)
                    self.assertEqual(run(0), full)


if __name__ == "__main__":
    unittest.main()

"""Verify lossless installed Twin Lab receipts on narrow stdout pipes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mojum_aquarium.twin_lab import RECEIPT_SCHEMA


LEFT_ID = "twin.left.Ж🙂"
RIGHT_ID = "twin.right.漢字"
ENCODINGS = ("utf-8:strict", "ascii:strict", "cp1251:strict")


class TwinLabStdoutTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="twin receipt %# ")
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)

    def cli(self, encoding, *args):
        env = {key: value for key, value in os.environ.items()
               if key.upper() not in {"PYTHONPATH", "PYTHONHOME"}}
        env.update(PYTHONIOENCODING=encoding, PYTHONNOUSERSITE="1")
        return subprocess.run(
            [sys.executable, "-P", "-m", "mojum_aquarium.twin_lab", *map(str, args)],
            cwd=self.work, env=env, capture_output=True, timeout=30,
        )

    def receipt(self, run):
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stderr, b"")
        receipt = json.loads(run.stdout.decode("ascii"))
        self.assertEqual(receipt["schema"], RECEIPT_SCHEMA)
        return receipt

    def pair_args(self, left, right, left_id=LEFT_ID, right_id=RIGHT_ID):
        return ("pair", "--left-db", left, "--right-db", right,
                "--left-id", left_id, "--right-id", right_id)

    def mentor_args(self, path, agent, ticks):
        return ("mentor", "--db", path, "--agent-id", agent,
                "--ticks", ticks, "--dx", "0.05", "--dy", "0")

    def test_pair_receipts_round_trip_unicode_without_clobbering(self):
        for slot, encoding in enumerate(ENCODINGS):
            with self.subTest(encoding=encoding):
                left = self.work / f"pair-left-{slot}.sqlite3"
                right = self.work / f"pair-right-{slot}.sqlite3"
                args = self.pair_args(left, right)
                report = self.receipt(self.cli(encoding, *args))
                self.assertEqual(
                    [(item["agent_id"], item["tick"], item["stored_events"])
                     for item in report["twins"]],
                    [(LEFT_ID, 0, 1), (RIGHT_ID, 0, 1)],
                )
                before = left.read_bytes(), right.read_bytes()
                duplicate = self.cli(encoding, *args)
                self.assertEqual(duplicate.returncode, 2, duplicate.stderr)
                self.assertEqual(duplicate.stdout, b"")
                self.assertEqual((left.read_bytes(), right.read_bytes()), before)

    def test_mentor_receipts_match_cold_readback_and_leave_sibling_unchanged(self):
        for slot, encoding in enumerate(ENCODINGS):
            with self.subTest(encoding=encoding):
                left = self.work / f"mentor-left-{slot}.sqlite3"
                right = self.work / f"mentor-right-{slot}.sqlite3"
                # Seed with UTF-8 so this test isolates mentor receipt handling.
                initial = self.cli("utf-8:strict", *self.pair_args(left, right))
                self.assertEqual(initial.returncode, 0, initial.stderr)
                sibling = right.read_bytes()
                for step, total in ((2, 2), (1, 3)):
                    report = self.receipt(self.cli(
                        encoding, *self.mentor_args(left, LEFT_ID, step)))
                    state = report["twin"]
                    self.assertEqual((state["agent_id"], state["tick"],
                                      state["stored_events"]), (LEFT_ID, total, total + 1))
                    after = left.read_bytes()
                    reopened = self.receipt(self.cli(
                        encoding, *self.mentor_args(left, LEFT_ID, 0)))
                    self.assertEqual(reopened, report)
                    self.assertEqual(left.read_bytes(), after)
                    self.assertEqual(right.read_bytes(), sibling)

    def test_ascii_only_receipt_preserves_pretty_printed_wire(self):
        left = self.work / "plain-left.sqlite3"
        right = self.work / "plain-right.sqlite3"
        pair = self.cli("ascii:strict", *self.pair_args(left, right, "twin-a", "twin-b"))
        mentor = self.cli("ascii:strict", *self.mentor_args(left, "twin-a", 1))
        for result in (pair, mentor):
            report = self.receipt(result)
            expected = (json.dumps(report, indent=2, ensure_ascii=False,
                                   allow_nan=False) + "\n").encode("ascii")
            self.assertEqual(result.stdout.replace(b"\r\n", b"\n"), expected)


if __name__ == "__main__":
    unittest.main()

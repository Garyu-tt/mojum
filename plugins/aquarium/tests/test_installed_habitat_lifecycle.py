"""Verify journal-head handoff across the installed lifecycle commands."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class InstalledLifecycleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def invoke(self, module, *args, db="original.db", expected_code=0):
        result = subprocess.run(
            [sys.executable, "-I", "-m", f"mojum_aquarium.{module}", *args,
             "--db", db, "--dt-ns", "20000000"],
            cwd=self.directory, capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode, expected_code, result.stderr)
        if expected_code:
            self.assertEqual(result.stdout, b"")
            return None
        return json.loads(result.stdout)

    def test_named_resident_development_survives_backup_and_resume(self):
        birth = self.invoke("aquarium", "--ticks", "3")
        named = self.invoke("aquarium_identity", "assign", "--expected-head",
                            birth["journal_head"], "--display-name", "Мира", "--actor-id", "test")
        before = self.invoke("aquarium_development", "status")
        self.assertEqual(before["journal_head"], named["journal_head"])
        self.invoke("aquarium_development", "advance", "--months", "1",
                    "--expected-head", birth["journal_head"], expected_code=2)
        self.assertEqual(self.invoke("aquarium_development", "status"), before)
        advanced = self.invoke("aquarium_development", "advance", "--months", "1",
                               "--expected-head", named["journal_head"])
        self.assertEqual(advanced["tick"], 3)
        self.assertEqual(advanced["stored_events"], before["stored_events"] + 1)
        self.assertEqual(advanced["development_months"], before["development_months"] + 1)

        backup = self.invoke("aquarium_cold_copy", "export", "--output", "backup.db")
        self.invoke("aquarium_cold_copy", "verify", "--expected-head", advanced["journal_head"],
                    "--expected-sha256", backup["db_sha256"], "--expected-tick", "3", db="backup.db")
        identity = self.invoke("aquarium_identity", "status", db="backup.db")
        self.assertEqual(identity["display_name"], "Мира")
        copied = self.invoke("aquarium_development", "status", db="backup.db")
        self.assertEqual(copied["development_months"], advanced["development_months"])
        self.assertEqual(copied["journal_head"], advanced["journal_head"])

        continued = self.invoke("aquarium", "--ticks", "1")
        self.assertEqual(self.invoke("aquarium", "--ticks", "1", db="backup.db"), continued)
        receipt = self.invoke("aquarium_trace_export", "--output", "frames.jsonl",
                              "--allow-private-export", "--expected-head", continued["journal_head"],
                              db="backup.db")
        wire = (self.directory / "frames.jsonl").read_bytes()
        self.assertEqual(hashlib.sha256(wire).hexdigest(), receipt["trace_sha256"])
        frames = [json.loads(line) for line in wire.splitlines()]
        self.assertEqual([frame["tick"] for frame in frames[:-1]], [0, 1, 2, 3])
        self.assertEqual(frames[-1]["journal_head"], continued["journal_head"])


if __name__ == "__main__":
    unittest.main()

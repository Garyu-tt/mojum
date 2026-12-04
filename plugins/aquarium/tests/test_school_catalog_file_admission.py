"""Installed school catalog admission, including writerless POSIX FIFOs."""
from importlib.resources import files
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mojum_aquarium.school import MAX_CATALOG_BYTES, SchoolContractError, load_catalog


CATALOG = files("mojum_aquarium").joinpath("data", "school_catalog_r01.json")


class CatalogFileAdmissionTests(unittest.TestCase):
    def test_posix_without_nonblocking_open_fails_before_opening(self):
        with patch("mojum_aquarium.school.os") as platform:
            platform.name = "posix"
            del platform.O_NONBLOCK
            with self.assertRaisesRegex(SchoolContractError, "nonblocking"):
                load_catalog("catalog.json")
            platform.open.assert_not_called()

    def test_regular_catalog_and_size_limit(self):
        payload = CATALOG.read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalog.json"
            path.write_bytes(payload)
            self.assertEqual(load_catalog(path), json.loads(payload))
            path.write_bytes(b" " * (MAX_CATALOG_BYTES + 1))
            with self.assertRaisesRegex(SchoolContractError, "byte limit"):
                load_catalog(path)

    @unittest.skipUnless(hasattr(os, "mkfifo") and hasattr(os, "O_NONBLOCK"),
                         "requires POSIX FIFO and nonblocking open")
    def test_writerless_fifo_rejected_by_both_clis_before_output(self):
        with tempfile.TemporaryDirectory() as directory:
            fifo = Path(directory) / "catalog"
            os.mkfifo(fifo)
            output = Path(directory) / "output"
            for module, args in (
                ("mojum_aquarium.school", ["--section", "music", "--out", str(output)]),
                ("mojum_aquarium.school_verify", ["--fixture", str(output)]),
            ):
                with self.subTest(module=module):
                    result = subprocess.run(
                        [sys.executable, "-I", "-m", module, "--catalog", str(fifo), *args],
                        cwd=directory, capture_output=True, encoding="utf-8", timeout=5,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("school catalog must be a regular file", result.stderr)
                    self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()

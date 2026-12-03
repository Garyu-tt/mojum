import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
BUILDER = TOOLS / "package_room_designer.py"
PACKAGED_HTML = ROOT / "plugins/aquarium/src/mojum_aquarium/data/room_designer.html"


class RoomDesignerSourceBuildTests(unittest.TestCase):
    def invoke_builder(self, folder, *args):
        return subprocess.run(
            [sys.executable, "-I", str(BUILDER), *args],
            cwd=folder, capture_output=True, timeout=20,
        )

    def run_builder(self, *args):
        with tempfile.TemporaryDirectory() as folder:
            process = self.invoke_builder(folder, *args)
            self.assertEqual(list(Path(folder).iterdir()), [])
        self.assertEqual(process.returncode, 0, process.stderr)
        return process

    def test_source_build_matches_packaged_html(self):
        packaged = PACKAGED_HTML.read_bytes()
        rendered = self.run_builder().stdout
        self.assertEqual(rendered, packaged)
        self.assertEqual(PACKAGED_HTML.read_bytes(), packaged)

    def test_check_from_unrelated_directory(self):
        packaged = PACKAGED_HTML.read_bytes()
        checked = self.run_builder("--check")
        self.assertEqual(checked.stdout, b"")
        self.assertEqual(PACKAGED_HTML.read_bytes(), packaged)

    def test_source_scripts_and_v2_instructions_in_bundle(self):
        template = (TOOLS / "room_designer.html").read_text(encoding="utf-8")
        rendered = self.run_builder().stdout.decode("utf-8")
        for script in ("room_designer_core.js", "room_designer_history.js", "room_walk_preview.js"):
            with self.subTest(script=script):
                marker = f'<script src="./{script}"></script>'
                source = (TOOLS / script).read_text(encoding="utf-8")
                self.assertEqual(template.count(marker), 1)
                self.assertNotIn(marker, rendered)
                self.assertEqual(rendered.count(f"<script>\n{source}</script>"), 1)
        for instruction in (
            "python -m mojum_aquarium.room_spec room.json --format json",
            "mojum-aquarium --db habitat.sqlite --room-file room.json --ticks 3",
        ):
            self.assertIn(instruction, template)
            self.assertIn(instruction, rendered)

    def test_out_publishes_exact_html_and_receipt(self):
        packaged = PACKAGED_HTML.read_bytes()
        for name in ("room.html", "room.HTML"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / name
                process = self.invoke_builder(folder, "--out", name)
                self.assertEqual(process.returncode, 0, process.stderr)
                self.assertEqual(path.read_bytes(), packaged)
                self.assertEqual(json.loads(process.stdout), {
                    "status": "NEW_STANDALONE_OFFLINE_ROOM_DESIGNER_WRITTEN",
                    "bytes": len(packaged),
                    "sha256": hashlib.sha256(packaged).hexdigest(),
                    "file": name,
                    "privacy": "local_file_only_no_journal_created",
                })
                self.assertEqual(list(Path(folder).iterdir()), [path])
                if os.name == "posix":
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(PACKAGED_HTML.read_bytes(), packaged)

    def test_out_refuses_existing_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "room.html"
            first = self.invoke_builder(folder, "--out", path.name)
            self.assertEqual(first.returncode, 0, first.stderr)
            initial = b"<html>Edited room designer</html>"
            path.write_bytes(initial)
            repeated = self.invoke_builder(folder, "--out", path.name)
            self.assertEqual(repeated.returncode, 2)
            self.assertEqual(repeated.stdout, b"")
            self.assertEqual(path.read_bytes(), initial)
            self.assertEqual(list(Path(folder).iterdir()), [path])

    def test_out_requires_existing_parent_and_html_extension(self):
        for name in ("missing/room.html", "room.txt"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                process = self.invoke_builder(folder, "--out", name)
                self.assertEqual(process.returncode, 2)
                self.assertEqual(process.stdout, b"")
                self.assertEqual(list(Path(folder).iterdir()), [])

    def test_out_and_check_are_mutually_exclusive(self):
        with tempfile.TemporaryDirectory() as folder:
            process = self.invoke_builder(folder, "--out", "room.html", "--check")
            self.assertEqual(process.returncode, 2)
            self.assertEqual(process.stdout, b"")
            self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == "__main__":
    unittest.main()

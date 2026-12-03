from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
BUILDER = TOOLS / "package_room_designer.py"
PACKAGED_HTML = ROOT / "plugins/aquarium/src/mojum_aquarium/data/room_designer.html"


class RoomDesignerSourceBuildTests(unittest.TestCase):
    def run_builder(self, *args):
        with tempfile.TemporaryDirectory() as folder:
            process = subprocess.run(
                [sys.executable, "-I", str(BUILDER), *args],
                cwd=folder, capture_output=True, timeout=20,
            )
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


if __name__ == "__main__":
    unittest.main()

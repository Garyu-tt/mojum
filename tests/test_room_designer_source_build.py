import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
BUILDER = TOOLS / "package_room_designer.py"
PACKAGED_HTML = ROOT / "plugins/aquarium/src/mojum_aquarium/data/room_designer.html"
SPEC = importlib.util.spec_from_file_location("_room_designer_source_builder", BUILDER)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load room designer source builder")
PACKAGER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PACKAGER)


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

    def test_unexpected_external_script_forms_fail_closed(self):
        template = (TOOLS / "room_designer.html").read_text(encoding="utf-8")
        marker = '<script src="./room_designer_core.js"></script>'
        rogue_tags = (
            "<script src='./unknown.js'></script>",
            '<script defer src="./unknown.js"></script>',
            '<SCRIPT SRC="./unknown.js"></SCRIPT>',
            '<script type="module" src="./unknown.js"></script>',
            '<script\nsrc="./unknown.js"></script>',
            '<script title=">" src="./unknown.js"></script>',
            '<script data-note="> trusted" SRC=./unknown.js></script>',
        )
        for rogue in rogue_tags:
            with self.subTest(rogue=rogue), tempfile.TemporaryDirectory() as folder:
                mutated = Path(folder) / "room_designer.html"
                mutated.write_text(template.replace(marker, marker + "\n" + rogue, 1),
                                   encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Unexpected external"):
                    PACKAGER.build_html(template_path=mutated)

    def test_missing_unsafe_and_wrong_script_sources_fail_closed(self):
        template = (TOOLS / "room_designer.html").read_text(encoding="utf-8")
        marker = '<script src="./room_designer_core.js"></script>'
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            mutated = folder / "room_designer.html"
            mutated.write_text(template.replace(marker, "", 1), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Expected exactly one"):
                PACKAGER.build_html(template_path=mutated)

            core = folder / "room_designer_core.js"
            paths = (core, TOOLS / "room_designer_history.js", TOOLS / "room_walk_preview.js")
            for delimiter in ("</script>", "<!--"):
                with self.subTest(delimiter=delimiter):
                    core.write_text(f"window.MojumRoomDesignerCore = {{}};\n// {delimiter}",
                                    encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "unsafe HTML delimiter"):
                        PACKAGER.build_html(script_paths=paths)

            core.write_text("console.log('wrong room source');\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Wrong room designer source"):
                PACKAGER.build_html(script_paths=paths)

    def test_source_admission_is_bounded_utf8_regular_and_nonsymlink(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            core = folder / "room_designer_core.js"
            paths = (core, TOOLS / "room_designer_history.js", TOOLS / "room_walk_preview.js")
            for data, message in (
                (b"", "size outside"),
                (b"\xff", "not UTF-8"),
                (b"x" * (PACKAGER.MAX_SOURCE_BYTES + 1), "size outside"),
            ):
                with self.subTest(message=message):
                    core.write_bytes(data)
                    with self.assertRaisesRegex(ValueError, message):
                        PACKAGER.build_html(script_paths=paths)

    def test_symlink_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            core = Path(folder) / "room_designer_core.js"
            try:
                core.symlink_to(TOOLS / "room_designer_core.js")
            except OSError:
                self.skipTest("host does not permit source symlinks")
            paths = (core, TOOLS / "room_designer_history.js", TOOLS / "room_walk_preview.js")
            with self.assertRaisesRegex(ValueError, "regular nonsymlink"):
                PACKAGER.build_html(script_paths=paths)

    def test_rendered_output_budget_is_checked_before_return(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            paths = []
            for script, global_name in zip(PACKAGER.SCRIPTS, PACKAGER.SCRIPT_GLOBALS):
                path = folder / script
                path.write_text(f"window.{global_name} = {{}};\n" + "x" * 750_000,
                                encoding="utf-8")
                paths.append(path)
            with self.assertRaisesRegex(ValueError, "2 MiB output budget"):
                PACKAGER.build_html(script_paths=paths)

    def test_crlf_checkout_preserves_exact_packaged_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            template = folder / "room_designer.html"
            template.write_bytes(
                (TOOLS / "room_designer.html").read_bytes().replace(b"\n", b"\r\n")
            )
            scripts = []
            for script in PACKAGER.SCRIPTS:
                path = folder / script
                path.write_bytes((TOOLS / script).read_bytes().replace(b"\n", b"\r\n"))
                scripts.append(path)
            self.assertEqual(
                PACKAGER.build_html(template_path=template, script_paths=scripts),
                PACKAGED_HTML.read_bytes(),
            )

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

    def test_out_preserves_existing_and_dangling_symlinks(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            existing = folder / "user-data.txt"
            existing.write_bytes(b"keep user data")
            missing = folder / "missing.txt"
            for index, target in enumerate((existing, missing)):
                link = folder / f"room-{index}.html"
                try:
                    link.symlink_to(target)
                except OSError:
                    self.skipTest("host does not permit destination symlinks")
                result = self.invoke_builder(folder, "--out", link.name)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertTrue(link.is_symlink())
                self.assertEqual(link.readlink(), target)
            self.assertEqual(existing.read_bytes(), b"keep user data")
            self.assertFalse(missing.exists())
            self.assertFalse(list(folder.glob(".mojum-room-*.part")))

    def test_out_rejects_symlink_parent_without_publishing(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            real = folder / "real"
            real.mkdir()
            alias = folder / "alias"
            try:
                alias.symlink_to(real, target_is_directory=True)
            except OSError:
                self.skipTest("host does not permit directory symlinks")
            result = self.invoke_builder(folder, "--out", "alias/room.html")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertEqual(list(real.iterdir()), [])

    def test_two_processes_have_exactly_one_complete_publish(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            command = [sys.executable, "-I", str(BUILDER), "--out", "room.html"]
            children = [subprocess.Popen(command, cwd=folder, stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE) for _ in range(2)]
            try:
                results = [child.communicate(timeout=20) for child in children]
            finally:
                for child in children:
                    if child.poll() is None:
                        child.kill()
                        child.communicate()
            codes = [child.returncode for child in children]
            self.assertEqual(sorted(codes), [0, 2], results)
            success = codes.index(0)
            receipt = json.loads(results[success][0])
            output = folder / "room.html"
            self.assertEqual(output.stat().st_size, receipt["bytes"])
            self.assertEqual(hashlib.sha256(output.read_bytes()).hexdigest(), receipt["sha256"])
            self.assertFalse(list(folder.glob(".mojum-room-*.part")))

    def test_publication_fsyncs_file_and_parent_and_cleans_failed_stage(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            real_fsync = os.fsync
            with mock.patch.object(PACKAGER.os, "fsync", side_effect=real_fsync) as fsync:
                PACKAGER.write_standalone(folder / "room.html")
            expected_calls = 2 if hasattr(os, "O_DIRECTORY") else 1
            self.assertEqual(fsync.call_count, expected_calls)

        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            with mock.patch.object(PACKAGER.os, "link", side_effect=OSError("synthetic failure")):
                with self.assertRaisesRegex(OSError, "synthetic failure"):
                    PACKAGER.write_standalone(folder / "room.html")
            self.assertEqual(list(folder.iterdir()), [])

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

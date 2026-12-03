"""Wheel editor resources and real JavaScript draft -> Aquarium integration."""
from contextlib import closing
import hashlib
from importlib.resources import files
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile

from mojum_aquarium.room_designer import SCHEMA, export_designer


# Frozen V1 standalone HTML with the V2 room launch instructions.
BUNDLE_SHA256 = "47f5b34fd62e9cb96792c81c6905fa138b2d7b7e446fd042e2062fbd185b8aa0"


class RoomDesignerPackageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.env = {**os.environ, "PYTHONIOENCODING": "ascii:strict"}
        self.env.pop("PYTHONPATH", None)

    def command(self, output):
        return [sys.executable, "-P", "-m", "mojum_aquarium.room_designer", "--output", str(output)]

    def run_cli(self, output):
        return subprocess.run(self.command(output), cwd=self.root, env=self.env,
                              capture_output=True, timeout=20)

    def assert_receipt(self, receipt, output):
        data = output.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), BUNDLE_SHA256)
        self.assertEqual(receipt, {"schema": SCHEMA, "bytes": len(data),
                                   "sha256": hashlib.sha256(data).hexdigest()})

    def test_packaged_bundle_matches_reviewed_standalone_html(self):
        data = files("mojum_aquarium").joinpath("data", "room_designer.html").read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), BUNDLE_SHA256)
        self.assertNotRegex(data, rb"<script\b[^>]*\bsrc\s*=")

    def test_export_writes_complete_bundle_and_metadata(self):
        output = self.root / "designer.html"
        self.assert_receipt(export_designer(output), output)
        self.assertEqual({path.name for path in self.root.iterdir()}, {output.name})

    def test_cli_runs_outside_checkout_with_unicode_path_and_ascii_stdout(self):
        output = self.root / "designer-\u661f.html"
        result = self.run_cli(output)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        self.assert_receipt(json.loads(result.stdout), output)
        self.assertNotIn(str(self.root).encode(), result.stdout)

    def test_existing_file_and_directory_are_preserved(self):
        file = self.root / "existing.html"
        file.write_bytes(b"existing user content")
        directory = self.root / "directory.html"
        directory.mkdir()
        for target in (file, directory):
            with self.subTest(target=target.name):
                result = self.run_cli(target)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"output already exists", result.stderr)
        self.assertEqual(file.read_bytes(), b"existing user content")
        self.assertTrue(directory.is_dir())
        self.assertEqual({path.name for path in self.root.iterdir()}, {file.name, directory.name})

    def test_existing_and_dangling_symlinks_are_preserved(self):
        existing = self.root / "user.txt"
        existing.write_bytes(b"keep user data")
        missing = self.root / "missing.txt"
        for index, target in enumerate((existing, missing)):
            link = self.root / f"designer-{index}.html"
            try:
                link.symlink_to(target)
            except (NotImplementedError, OSError):
                self.skipTest("symlink creation is unavailable")
            result = self.run_cli(link)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertTrue(link.is_symlink())
            self.assertEqual(link.readlink(), target)
        self.assertEqual(existing.read_bytes(), b"keep user data")
        self.assertFalse(missing.exists())

    def test_non_html_names_export_complete_bundle(self):
        published = set()
        for name in ("designer", "designer.txt", "designer.html.bak"):
            with self.subTest(name=name):
                output = self.root / name
                result = self.run_cli(output)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, b"")
                self.assert_receipt(json.loads(result.stdout), output)
                published.add(output)
                self.assertEqual(set(self.root.iterdir()), published)

    def test_uppercase_html_extension_exports_owner_only_on_posix(self):
        output = self.root / "designer.HTML"
        self.assert_receipt(export_designer(output), output)
        if os.name == "posix":
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)

    def test_symlink_parent_is_rejected_before_publishing(self):
        directory = self.root / "real"
        directory.mkdir()
        alias = self.root / "alias"
        try:
            alias.symlink_to(directory, target_is_directory=True)
        except (NotImplementedError, OSError):
            self.skipTest("directory symlink creation is unavailable")
        result = self.run_cli(alias / "designer.html")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"nonsymlink directory", result.stderr)
        self.assertEqual(list(directory.iterdir()), [])

    def test_missing_parent_fails_without_creating_a_directory(self):
        output = self.root / "missing" / "designer.html"
        result = self.run_cli(output)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_competing_processes_publish_only_one_complete_bundle(self):
        output = self.root / "designer.html"
        children = [subprocess.Popen(self.command(output), cwd=self.root, env=self.env,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    for _ in range(2)]
        try:
            results = [child.communicate(timeout=20) for child in children]
        finally:
            for child in children:
                if child.poll() is None:
                    child.kill()
                    child.communicate()
        self.assertEqual(sorted(child.returncode for child in children), [0, 2])
        for child, (stdout, stderr) in zip(children, results):
            if child.returncode == 0:
                self.assertEqual(stderr, b"")
                self.assert_receipt(json.loads(stdout), output)
            else:
                self.assertEqual(stdout, b"")
        self.assertEqual({path.name for path in self.root.iterdir()}, {output.name})

    def test_resource_loads_from_a_zip_package(self):
        package = self.root / "package.zip"
        with zipfile.ZipFile(package, "w") as archive:
            for name in ("__init__.py", "room_designer.py", "data/room_designer.html"):
                data = files("mojum_aquarium").joinpath(*name.split("/")).read_bytes()
                archive.writestr("mojum_aquarium/" + name, data)
        self.env["PYTHONPATH"] = str(package)
        output = self.root / "designer.html"
        result = subprocess.run([sys.executable, "-S", *self.command(output)[1:]],
                                cwd=self.root, env=self.env, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_receipt(json.loads(result.stdout), output)

    def test_bundled_editor_json_boots_and_cold_resumes_pinned_room(self):
        node = shutil.which("node")
        if node is None:
            if os.environ.get("CI"):
                self.fail("Node is required for the packaged editor integration in CI")
            self.skipTest("Node is unavailable for the optional local editor-core probe")
        output = self.root / "designer.html"
        self.assertEqual(self.run_cli(output).returncode, 0)
        # Execute the actual bundled model script, without a mock replacement
        # or a browser: edit a room and use its production draftJSON function.
        script = r"""
const fs = require('node:fs'), vm = require('node:vm');
const html = fs.readFileSync(process.argv[1], 'utf8');
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
const context = vm.createContext({TextEncoder});
vm.runInContext(scripts[0][1], context, {timeout: 3000});
const core = context.MojumRoomDesignerCore;
let room = core.clone(core.DEFAULT);
room.width = '6.0'; room.height = '5';
room = core.dragStart(room, 1.5, 2.5);
room = core.dragObstacle(room, 0, 3, 1);
process.stdout.write(core.draftJSON(room));
"""
        generated = subprocess.run([node, "-e", script, str(output)], cwd=self.root,
                                   capture_output=True, check=True, timeout=10).stdout
        self.assertIn(b'"width": 6.0', generated)
        room_file = self.root / "authored-room.json"
        room_file.write_bytes(generated)

        def run(module, *arguments):
            return subprocess.run([sys.executable, "-P", "-m", module, *map(str, arguments)],
                                  cwd=self.root, env=self.env, capture_output=True, timeout=20)

        checked = run("mojum_aquarium.room_spec", room_file, "--format", "json")
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertTrue(json.loads(checked.stdout)["valid"])
        journal = self.root / "room.sqlite3"
        base = ("--room-file", room_file, "--neural-mode", "disabled")
        first = run("mojum_aquarium.aquarium", "--db", journal, "--ticks", "2", *base)
        self.assertEqual(first.returncode, 0, first.stderr)
        first_state = json.loads(first.stdout)
        resumed = run("mojum_aquarium.aquarium", "--db", journal, "--ticks", "1", *base,
                      "--expected-head", first_state["journal_head"])
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        state = json.loads(resumed.stdout)
        self.assertEqual((state["tick"], state["stored_events"]), (3, 4))
        control = run("mojum_aquarium.aquarium", "--db", self.root / "control.sqlite3",
                      "--ticks", "3", *base)
        self.assertEqual(control.returncode, 0, control.stderr)
        self.assertEqual(state, json.loads(control.stdout))
        with closing(sqlite3.connect(journal.as_uri() + "?mode=ro", uri=True)) as db:
            wire = db.execute("SELECT wire_json FROM events WHERE seq = 1").fetchone()[0]
        self.assertEqual(json.loads(wire)["payload"]["room"], {
            "width": 6.0, "height": 5.0, "start": [1.5, 2.5],
            "obstacles": [[3.0, 1.0, 0.125, 2.0]],
        })

        room_file.write_bytes(generated.replace(b'"width": 6.0', b'"width": 7.0'))
        rejected = run("mojum_aquarium.aquarium", "--db", journal, "--ticks", "1", *base)
        self.assertEqual(rejected.returncode, 2)
        self.assertEqual(rejected.stdout, b"")
        room_file.write_bytes(generated)
        reopened = run("mojum_aquarium.aquarium", "--db", journal, "--ticks", "0", *base,
                       "--expected-head", state["journal_head"])
        self.assertEqual(reopened.returncode, 0, reopened.stderr)
        self.assertEqual(json.loads(reopened.stdout), state)


if __name__ == "__main__":
    unittest.main()

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from generate_test_module_inventory import (
    ACCEPTED_RENAMES,
    InventoryError,
    render_inventory,
)


class InventoryRowsTests(unittest.TestCase):
    def setUp(self):
        self.v1 = [*ACCEPTED_RENAMES, "tests/test_absent.py", "tests/test_provider.py",
                   "tests/test_same.py"]
        self.v2 = [*ACCEPTED_RENAMES.values(), "plugins/aquarium/tests/test_same.py"]
        self.provider = ["tests/test_provider.py", "tests/test_same.py"]
        self.candidate_pin = "a" * 40
        self.provider_pin = "b" * 40

    def generate(self):
        return render_inventory(self.v1, self.v2, self.provider,
                                self.candidate_pin, self.provider_pin)

    def test_sorted_rows_match_in_candidate_rename_provider_order(self):
        data = self.generate()
        lines = data.decode("utf-8").splitlines()
        self.assertEqual(lines[0], "v1_path\tmatch_kind\tcandidate_path\tcandidate_revision")
        self.assertTrue(data.endswith(b"\n"))
        self.assertNotIn(b"\r", data)
        rows = [line.split("\t") for line in lines[1:]]
        self.assertEqual([row[0] for row in rows], sorted(self.v1))
        matches = {path: (status, target, revision) for path, status, target, revision in rows}
        self.assertEqual(matches["tests/test_same.py"],
                         ("same-basename", "plugins/aquarium/tests/test_same.py", self.candidate_pin))
        self.assertEqual(matches["tests/test_provider.py"],
                         ("provider-same-basename", "tests/test_provider.py", self.provider_pin))
        self.assertEqual(matches["tests/test_absent.py"], ("no-listed-match", "-", "-"))
        for source, target in ACCEPTED_RENAMES.items():
            self.assertEqual(matches[source], ("accepted-rename", target, self.candidate_pin))

    def test_same_basename_precedes_explicit_rename(self):
        self.v2.append("tests/test_streaming_replay.py")
        self.assertIn(b"tests/test_streaming_replay.py\tsame-basename\ttests/test_streaming_replay.py\t",
                      self.generate())

    def test_missing_rename_target_fails_even_when_provider_matches(self):
        self.v2.remove(ACCEPTED_RENAMES["tests/test_streaming_replay.py"])
        self.provider.append("tests/test_streaming_replay.py")
        with self.assertRaisesRegex(InventoryError, "Accepted rename target is missing"):
            self.generate()

    def test_missing_frozen_source_fails(self):
        self.v1.remove("tests/test_streaming_replay.py")
        with self.assertRaisesRegex(InventoryError, "Frozen rename source is missing"):
            self.generate()

    def test_duplicates_fail_for_each_tree(self):
        for paths, label in ((self.v1, "V1"), (self.v2, "V2"), (self.provider, "provider")):
            with self.subTest(tree=label):
                paths.append("tests/nested/" + Path(paths[0]).name)
                with self.assertRaisesRegex(InventoryError, f"Duplicate {label} test basename"):
                    self.generate()
                paths.pop()


class InventoryCliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "candidate repo"
        self.provider_repo = self.root / "provider repo"
        for repo in (self.repo, self.provider_repo):
            repo.mkdir()
            self.git(repo, "init", "-q")
        for path in [*ACCEPTED_RENAMES, "tests/nested/test_same.py", "tests/test_provider.py",
                     "tests/test_absent.py"]:
            self.write(self.repo, path)
        self.v1 = self.commit(self.repo)
        shutil.rmtree(self.repo / "tests")
        for path in [*ACCEPTED_RENAMES.values(), "integration_tests/test_same.py",
                     "tests/helper.py", "examples/test_absent.py", "tests/test_ignore.txt"]:
            self.write(self.repo, path)
        self.v2 = self.commit(self.repo)
        self.write(self.provider_repo, "tests/test_provider.py")
        self.provider = self.commit(self.provider_repo)

    def git(self, repo, *args):
        return subprocess.check_output(
            ["git", "-C", str(repo), "-c", "user.name=Inventory Test",
             "-c", "user.email=inventory@example.invalid", "-c", "commit.gpgsign=false", *args]
        ).strip().decode("ascii")

    def write(self, repo, path):
        target = repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("# fixture\n", encoding="utf-8")

    def commit(self, repo):
        self.git(repo, "add", "--all")
        self.git(repo, "commit", "-qm", "snapshot")
        return self.git(repo, "rev-parse", "HEAD")

    def cli(self, *args, candidate=None):
        script = Path(__file__).with_name("generate_test_module_inventory.py")
        return subprocess.run(
            [sys.executable, str(script), "--repo", str(self.repo),
             "--provider-repo", str(self.provider_repo), "--v1", self.v1,
             "--candidate", candidate if candidate is not None else self.v2,
             "--provider", self.provider, *args],
            capture_output=True, check=False, cwd=self.root,
        )

    def test_pinned_commits_ignore_current_files_and_replacement_refs(self):
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"tests/nested/test_same.py\tsame-basename\tintegration_tests/test_same.py\t",
                      result.stdout)
        self.assertIn(b"tests/test_absent.py\tno-listed-match\t-\t-\n", result.stdout)
        self.assertNotIn(b"test_ignore", result.stdout)
        self.write(self.repo, "tests/test_absent.py")
        changed = self.commit(self.repo)
        self.git(self.repo, "replace", self.v2, changed)
        self.assertEqual(self.cli().stdout, result.stdout)

    def test_check_compares_exact_bytes_and_does_not_rewrite(self):
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = self.root / "inventory.tsv"
        saved.write_bytes(result.stdout)
        self.assertEqual(self.cli("--check", str(saved)).returncode, 0)
        malformed = result.stdout.replace(b"\n", b"\r\n")
        saved.write_bytes(malformed)
        failed = self.cli("--check", str(saved))
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertEqual(failed.stdout, b"")
        self.assertEqual(saved.read_bytes(), malformed)

    def test_rejects_non_commit_and_unpinned_revisions(self):
        blob = self.git(self.repo, "rev-parse", f"{self.v2}:tests/helper.py")
        for pin in ("HEAD", self.v2[:7], "0" * 40, blob):
            with self.subTest(pin=pin):
                result = self.cli(candidate=pin)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()

"""Tests for the downloadable split source archive artifact."""

import importlib.util
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


REPOSITORY = Path(__file__).resolve().parents[1]
HELPER = REPOSITORY / "integration_tests" / "sdist_release_artifact.py"
SPEC = importlib.util.spec_from_file_location("_sdist_release_artifact", HELPER)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load source artifact verifier")
ARTIFACT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ARTIFACT)


class SourceReleaseArtifactTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.source_commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPOSITORY, text=True
        ).strip()
        self.source_event = "pull_request"
        self.records = []
        for _, distribution, version, filename in ARTIFACT.source_projects(REPOSITORY):
            archive = self.directory / filename
            archive.write_bytes(f"{distribution}-{version}".encode("ascii"))
            self.records.append(
                ARTIFACT.archive_record(distribution, version, filename, archive)
            )
        shutil.copyfile(HELPER, self.directory / ARTIFACT.VERIFIER_NAME)
        self.write_metadata()

    def write_metadata(self):
        document = {
            "schema": ARTIFACT.SCHEMA,
            "source_commit": self.source_commit,
            "source_event": self.source_event,
            "archives": self.records,
        }
        (self.directory / ARTIFACT.MANIFEST_NAME).write_bytes(
            ARTIFACT._canonical_manifest(document)
        )
        (self.directory / ARTIFACT.CHECKSUM_NAME).write_text(
            ARTIFACT.checksum_text(self.records), encoding="ascii", newline=""
        )

    def test_exact_five_file_artifact_verifies_without_checkout(self):
        document = ARTIFACT.verify_published(
            self.directory, self.source_commit, self.source_event
        )
        self.assertEqual(document["schema"], ARTIFACT.SCHEMA)
        self.assertEqual(
            [record["distribution"] for record in document["archives"]],
            list(ARTIFACT.EXPECTED_DISTRIBUTIONS),
        )
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                str(self.directory / ARTIFACT.VERIFIER_NAME),
                "verify-published",
                str(self.directory),
                self.source_commit,
                self.source_event,
            ],
            cwd=self.directory.parent,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SOURCE_ARCHIVES_OK", result.stdout)

    def test_provider_digest_matches_sha256sum_composition(self):
        rows = b"".join(
            hashlib.sha256(path.read_bytes()).hexdigest().encode("ascii")
            + b"  "
            + path.name.encode("ascii")
            + b"\n"
            for path in sorted(self.directory.iterdir())
        )
        expected = hashlib.sha256(rows).hexdigest()
        self.assertEqual(
            ARTIFACT.artifact_digest(
                self.directory, self.source_commit, self.source_event
            ),
            expected,
        )
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                str(self.directory / ARTIFACT.VERIFIER_NAME),
                "digest",
                str(self.directory),
                self.source_commit,
                self.source_event,
            ],
            cwd=self.directory.parent,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), expected)

    def test_wrong_expected_source_or_event_is_rejected(self):
        with self.assertRaisesRegex(ARTIFACT.SourceArtifactError, "commit"):
            ARTIFACT.verify_published(
                self.directory, "0" * 40, self.source_event
            )
        with self.assertRaisesRegex(ARTIFACT.SourceArtifactError, "event"):
            ARTIFACT.verify_published(
                self.directory, self.source_commit, "push"
            )

    def test_archive_mutation_is_rejected(self):
        archive = self.directory / str(self.records[0]["filename"])
        archive.write_bytes(archive.read_bytes() + b"tampered")
        with self.assertRaisesRegex(ARTIFACT.SourceArtifactError, "payload"):
            ARTIFACT.verify_published(
                self.directory, self.source_commit, self.source_event
            )

    def test_partial_or_duplicate_checksum_manifest_is_rejected(self):
        checksum = self.directory / ARTIFACT.CHECKSUM_NAME
        valid = checksum.read_bytes()
        checksum.write_bytes(valid.splitlines(keepends=True)[0])
        with self.assertRaisesRegex(ARTIFACT.SourceArtifactError, "canonically"):
            ARTIFACT.verify_published(
                self.directory, self.source_commit, self.source_event
            )
        checksum.write_bytes(valid + valid.splitlines(keepends=True)[0])
        with self.assertRaisesRegex(ARTIFACT.SourceArtifactError, "canonically"):
            ARTIFACT.verify_published(
                self.directory, self.source_commit, self.source_event
            )

    def test_extra_missing_or_empty_file_is_rejected(self):
        extra = self.directory / "unexpected.txt"
        extra.write_text("unexpected", encoding="ascii")
        with self.assertRaisesRegex(ARTIFACT.SourceArtifactError, "five"):
            ARTIFACT.verify_published(
                self.directory, self.source_commit, self.source_event
            )
        extra.unlink()
        helper = self.directory / ARTIFACT.VERIFIER_NAME
        helper.write_bytes(b"")
        with self.assertRaisesRegex(ARTIFACT.SourceArtifactError, "empty"):
            ARTIFACT.verify_published(
                self.directory, self.source_commit, self.source_event
            )

    def test_noncanonical_or_duplicate_manifest_keys_are_rejected(self):
        manifest = self.directory / ARTIFACT.MANIFEST_NAME
        manifest.write_bytes(manifest.read_bytes().replace(b'"schema"', b'"schema" ', 1))
        with self.assertRaisesRegex(ARTIFACT.SourceArtifactError, "canonical"):
            ARTIFACT.verify_published(
                self.directory, self.source_commit, self.source_event
            )
        document = json.loads(ARTIFACT._canonical_manifest({
            "schema": ARTIFACT.SCHEMA,
            "source_commit": self.source_commit,
            "source_event": self.source_event,
            "archives": self.records,
        }))
        duplicate = ARTIFACT._canonical_manifest(document).replace(
            b'{\n  "schema"', b'{\n  "schema": "duplicate",\n  "schema"', 1
        )
        manifest.write_bytes(duplicate)
        with self.assertRaisesRegex(ARTIFACT.SourceArtifactError, "duplicate"):
            ARTIFACT.verify_published(
                self.directory, self.source_commit, self.source_event
            )

    def test_trusted_checkout_rejects_modified_shipped_verifier(self):
        ARTIFACT.verify(
            REPOSITORY, self.directory, self.source_commit, self.source_event
        )
        helper = self.directory / ARTIFACT.VERIFIER_NAME
        helper.write_bytes(helper.read_bytes() + b"\n# changed\n")
        with self.assertRaisesRegex(ARTIFACT.SourceArtifactError, "differs"):
            ARTIFACT.verify(
                REPOSITORY, self.directory, self.source_commit, self.source_event
            )

    def test_crlf_checkout_stages_the_exact_committed_verifier(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        checkout = root / "crlf-checkout"
        subprocess.run(
            [
                "git", "-c", "core.autocrlf=true", "worktree", "add",
                "--detach", str(checkout), self.source_commit,
            ],
            cwd=REPOSITORY,
            check=True,
            capture_output=True,
        )
        self.addCleanup(
            subprocess.run,
            ["git", "worktree", "remove", "--force", str(checkout)],
            check=True,
            capture_output=True,
            cwd=REPOSITORY,
        )
        work = root / "work"
        for package, _, _, filename in ARTIFACT.source_projects(checkout):
            tested = work / package / "sdist"
            tested.mkdir(parents=True)
            (tested / filename).write_bytes(f"{package}-archive".encode("ascii"))
        destination = root / "release"
        ARTIFACT.stage(
            checkout, work, destination, self.source_commit, self.source_event
        )
        committed = ARTIFACT.committed_verifier(checkout, self.source_commit)
        self.assertEqual(
            (destination / ARTIFACT.VERIFIER_NAME).read_bytes(), committed
        )
        ARTIFACT.verify(
            checkout, destination, self.source_commit, self.source_event
        )


if __name__ == "__main__":
    unittest.main()

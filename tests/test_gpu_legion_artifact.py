"""Tests for the read-only local GGUF integrity gate."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mojum_compat import gpu_legion_artifact as artifact


@unittest.skipUnless(os.name == "posix", "secure local file admission is POSIX-only")
class ArtifactCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = b"GGUF" + b"\x00\x01\x02\x03" * 137
        self.file = self.root / "model.gguf"
        self.file.write_bytes(self.data)
        self.digest = hashlib.sha256(self.data).hexdigest()

    def test_valid_exact_artifact_receipt_does_not_claim_runtime(self):
        receipt = artifact.verify(self.file, self.digest, len(self.data))
        self.assertTrue(receipt["verified"])
        self.assertEqual(receipt["observed_sha256"], self.digest)
        self.assertEqual(receipt["observed_bytes"], len(self.data))
        self.assertFalse(receipt["launch_performed"])
        self.assertFalse(receipt["runtime_compatible"])
        self.assertFalse(receipt["independent_source_authenticated"])

    def test_rejects_corrupted_content_with_same_size(self):
        self.file.write_bytes(self.data[:-1] + b"\xff")
        with self.assertRaisesRegex(artifact.ArtifactError, "SHA-256 mismatch"):
            artifact.verify(self.file, self.digest, len(self.data))

    def test_rejects_non_gguf_with_matching_hash(self):
        data = b"NOPE" + self.data[4:]
        self.file.write_bytes(data)
        with self.assertRaisesRegex(artifact.ArtifactError, "GGUF magic"):
            artifact.verify(self.file, hashlib.sha256(data).hexdigest(), len(data))

    def test_rejects_expected_size_mismatch(self):
        with self.assertRaisesRegex(artifact.ArtifactError, "size mismatch"):
            artifact.verify(self.file, self.digest, len(self.data) + 1)

    def test_rejects_symlink(self):
        shortcut = self.root / "shortcut.gguf"
        shortcut.symlink_to(self.file)
        with self.assertRaises((OSError, artifact.ArtifactError)):
            artifact.verify(shortcut, self.digest, len(self.data))

    def test_rejects_directory_and_fifo(self):
        with self.assertRaisesRegex(artifact.ArtifactError, "not a regular file"):
            artifact.verify(self.root, self.digest, len(self.data))
        fifo = self.root / "fifo"
        os.mkfifo(fifo)
        with self.assertRaises((OSError, artifact.ArtifactError)):
            artifact.verify(fifo, self.digest, len(self.data))

    def test_rejects_invalid_digest_and_size_types_before_open(self):
        for bad_digest in ("x" * 64, "A" * 64, "0" * 63, "", None):
            with self.subTest(digest=bad_digest), patch.object(
                artifact.os, "open", side_effect=AssertionError("must not open")
            ), self.assertRaises(artifact.ArtifactError):
                artifact.verify(self.file, bad_digest, len(self.data))
        for bad_size in (True, 1, -1, 1 << 80, "100"):
            with self.subTest(size=bad_size), patch.object(
                artifact.os, "open", side_effect=AssertionError("must not open")
            ), self.assertRaises(artifact.ArtifactError):
                artifact.verify(self.file, self.digest, bad_size)

    def test_cli_success_is_read_only(self):
        before = self.file.read_bytes()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = artifact.main(
                ["--file", str(self.file), "--sha256", self.digest, "--bytes", str(len(self.data))]
            )
        self.assertEqual(status, 0)
        self.assertTrue(json.loads(out.getvalue())["verified"])
        self.assertEqual(self.file.read_bytes(), before)

    def test_cli_missing_file_fails_closed(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            status = artifact.main(
                [
                    "--file",
                    str(self.root / "missing.gguf"),
                    "--sha256",
                    self.digest,
                    "--bytes",
                    str(len(self.data)),
                ]
            )
        self.assertEqual(status, 2)
        self.assertFalse(json.loads(err.getvalue())["verified"])


class UnsupportedPlatformTests(unittest.TestCase):
    def test_missing_secure_flag_fails_before_open(self):
        with patch.object(artifact.os, "O_NOFOLLOW", new=None, create=True), patch.object(
            artifact.os, "open", side_effect=AssertionError("must not open")
        ):
            with self.assertRaisesRegex(artifact.ArtifactError, "secure descriptor flags"):
                artifact.verify("unused.gguf", "0" * 64, 4)


if __name__ == "__main__":
    unittest.main()

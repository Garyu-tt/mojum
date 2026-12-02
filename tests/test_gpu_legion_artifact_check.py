"""Tests for the read-only model artifact integrity gate, without real models."""
import contextlib
import hashlib
from importlib import metadata
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from mojum_compat import gpu_legion_artifact_check as artifact


SECURE_DESCRIPTOR_FLAGS = ("O_NOFOLLOW", "O_CLOEXEC", "O_NONBLOCK")
HAS_SECURE_DESCRIPTOR_FLAGS = all(hasattr(os, name) for name in SECURE_DESCRIPTOR_FLAGS)
HAS_LOCAL_FILE_SUPPORT = os.name == "nt" or HAS_SECURE_DESCRIPTOR_FLAGS


class ArtifactCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = b"GGUF" + b"\x00\x01\x02\x03" * 137
        self.file = self.root / "модель_日本語.gguf"
        self.file.write_bytes(self.data)
        self.digest = hashlib.sha256(self.data).hexdigest()

    def tearDown(self):
        self.temp.cleanup()

    @unittest.skipUnless(HAS_LOCAL_FILE_SUPPORT, "secure local file opening required")
    def test_valid_exact_artifact_receipt_not_runtime_claim(self):
        receipt = artifact.verify(self.file, self.digest, len(self.data))
        self.assertTrue(receipt["verified"])
        self.assertEqual(receipt["observed_sha256"], self.digest)
        self.assertFalse(receipt["launch_performed"])
        self.assertFalse(receipt["runtime_compatible"])
        self.assertFalse(receipt["independent_source_authenticated"])

    @unittest.skipUnless(HAS_LOCAL_FILE_SUPPORT, "secure local file opening required")
    def test_reject_corrupted_content_same_size(self):
        self.file.write_bytes(self.data[:-1] + b"\xff")
        with self.assertRaisesRegex(artifact.ArtifactError, "SHA-256 mismatch"):
            artifact.verify(self.file, self.digest, len(self.data))

    @unittest.skipUnless(HAS_LOCAL_FILE_SUPPORT, "secure local file opening required")
    def test_reject_not_gguf_even_with_matching_hash(self):
        data = b"NOPE" + self.data[4:]
        self.file.write_bytes(data)
        with self.assertRaisesRegex(artifact.ArtifactError, "GGUF magic"):
            artifact.verify(self.file, hashlib.sha256(data).hexdigest(), len(data))

    @unittest.skipUnless(HAS_LOCAL_FILE_SUPPORT, "secure local file opening required")
    def test_reject_truncation_and_expected_size_mismatch(self):
        with self.assertRaisesRegex(artifact.ArtifactError, "size mismatch"):
            artifact.verify(self.file, self.digest, len(self.data) + 1)

    @unittest.skipUnless(HAS_SECURE_DESCRIPTOR_FLAGS, "secure POSIX descriptors required")
    def test_reject_symlink(self):
        shortcut = self.root / "shortcut.gguf"
        shortcut.symlink_to(self.file)
        with self.assertRaises((OSError, artifact.ArtifactError)):
            artifact.verify(shortcut, self.digest, len(self.data))

    @unittest.skipUnless(HAS_SECURE_DESCRIPTOR_FLAGS, "secure POSIX descriptors required")
    def test_reject_directory_and_fifo(self):
        with self.assertRaisesRegex(artifact.ArtifactError, "not a regular file"):
            artifact.verify(self.root, self.digest, len(self.data))
        fifo = self.root / "fifo"
        os.mkfifo(fifo)
        # A regression removing O_NONBLOCK must fail the test, not strand CI
        # while opening a FIFO with no writer.
        script = (
            "import sys; sys.path.insert(0, sys.argv.pop(1)); "
            "from mojum_compat.gpu_legion_artifact_check import main; "
            "raise SystemExit(main())"
        )
        result = subprocess.run(
            [sys.executable, "-I", "-c", script,
             str(Path(artifact.__file__).resolve().parents[1]),
             "--file", str(fifo), "--sha256", self.digest,
             "--bytes", str(len(self.data))],
            cwd=self.root, capture_output=True, timeout=5,
        )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertFalse(json.loads(result.stderr)["verified"])

    def test_reject_bad_digest_and_size_type(self):
        for bad in ("x"*64, "A"*64, "0"*63, "", None):
            with self.subTest(bad=bad), self.assertRaises(artifact.ArtifactError):
                artifact.verify(self.file, bad, len(self.data))
        for bad in (True, 1, -1, 1 << 80, "100"):
            with self.subTest(bad=bad), self.assertRaises(artifact.ArtifactError):
                artifact.verify(self.file, self.digest, bad)

    @unittest.skipUnless(HAS_LOCAL_FILE_SUPPORT, "secure local file opening required")
    def test_cli_success_is_read_only(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = artifact.main(["--file", str(self.file), "--sha256", self.digest,
                                "--bytes", str(len(self.data))])
        self.assertEqual(rc, 0)
        result = json.loads(out.getvalue())
        self.assertFalse(result["launch_performed"])
        self.assertTrue(result["verified"])
        self.assertEqual(self.file.read_bytes(), self.data)

    def test_cli_missing_file_fails_closed(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc = artifact.main(["--file", str(self.root / "missing.gguf"),
                                "--sha256", self.digest, "--bytes", str(len(self.data))])
        self.assertEqual(rc, 2)
        self.assertFalse(json.loads(err.getvalue())["verified"])

    def test_missing_descriptor_flags_fail_closed_without_open(self):
        for missing in SECURE_DESCRIPTOR_FLAGS:
            flags = {name: 0 for name in SECURE_DESCRIPTOR_FLAGS if name != missing}
            platform = SimpleNamespace(
                name="posix", fspath=os.fspath, open=Mock(side_effect=AssertionError("unexpected open")),
                **flags,
            )
            with self.subTest(missing=missing), patch.object(artifact, "os", platform):
                with self.assertRaisesRegex(artifact.ArtifactError, "secure descriptor flags"):
                    artifact.verify(self.file, self.digest, len(self.data))
                platform.open.assert_not_called()

    @unittest.skipUnless(sys.flags.isolated, "exercise the installed console with -I")
    def test_installed_console_receipt_and_source_unchanged(self):
        scripts = {
            entry.name: entry.value for entry in metadata.distribution("mojum-core").entry_points
            if entry.group == "console_scripts"
        }
        self.assertEqual(scripts["mojum-gpu-artifact-check"],
                         "mojum_compat.gpu_legion_artifact_check:main")
        executable = "mojum-gpu-artifact-check" + (".exe" if os.name == "nt" else "")
        launcher = Path(sysconfig.get_path("scripts")) / executable
        self.assertTrue(launcher.is_file())
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        env.pop("PYTHONHOME", None)
        env["PYTHONNOUSERSITE"] = "1"

        def run_console(digest):
            return subprocess.run(
                [str(launcher), "--file", str(self.file), "--sha256", digest,
                 "--bytes", str(len(self.data))],
                cwd=self.root, env=env, capture_output=True, timeout=15,
            )

        result = run_console(self.digest)
        if HAS_LOCAL_FILE_SUPPORT:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, b"")
            self.assertEqual(json.loads(result.stdout), {
                "schema": "mojum.gpu-legion-artifact.v1",
                "verified": True,
                "observed_sha256": self.digest,
                "observed_bytes": len(self.data),
                "format": "GGUF",
                "launch_performed": False,
                "runtime_compatible": False,
                "independent_source_authenticated": False,
            })
            result = run_console("0" * 64)
            error = "model SHA-256 mismatch"
        else:
            error = "secure descriptor flags are not available"
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(json.loads(result.stderr), {
            "schema": "mojum.gpu-legion-artifact.v1",
            "verified": False,
            "launch_performed": False,
            "error": error,
        })
        self.assertEqual(list(self.root.iterdir()), [self.file])
        self.assertEqual(self.file.read_bytes(), self.data)


if __name__ == "__main__":
    unittest.main()

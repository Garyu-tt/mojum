"""Tests for rebuilding the downloadable source archives."""

from __future__ import annotations

import base64
import csv
import hashlib
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile


REPOSITORY = Path(__file__).resolve().parents[1]
HELPER = REPOSITORY / "integration_tests" / "sdist_artifact_rebuild.py"
SPEC = importlib.util.spec_from_file_location("_sdist_artifact_rebuild", HELPER)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load source rebuild verifier")
REBUILD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REBUILD)


def committed(source_commit: str, path: str) -> bytes:
    return subprocess.check_output(
        ["git", "show", f"{source_commit}:{path}"], cwd=REPOSITORY
    )


class SourceArtifactRebuildTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.source_commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPOSITORY, text=True
        ).strip()
        self.records = [
            {
                "distribution": distribution,
                "version": "2.0.0a0",
                "filename": f"{distribution.replace('-', '_')}-2.0.0a0.tar.gz",
            }
            for distribution in REBUILD.PROJECTS
        ]
        for record in self.records:
            self.write_wheel(record)

    def wheel_path(self, record):
        project = REBUILD.PROJECTS[record["distribution"]]
        return self.directory / (
            f"{project['wheel_stem']}-{record['version']}-py3-none-any.whl"
        )

    def wheel_entries(self, record):
        distribution = record["distribution"]
        version = record["version"]
        project = REBUILD.PROJECTS[distribution]
        dist_info = f"{project['wheel_stem']}-{version}.dist-info"
        entries = {
            f"{dist_info}/METADATA": (
                f"Metadata-Version: 2.4\nName: {distribution}\n"
                f"Version: {version}\nDescription-Content-Type: text/plain\n\n"
                "Synthetic test wheel.\n"
            ).encode("ascii"),
            f"{dist_info}/WHEEL": (
                "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\n"
                "Tag: py3-none-any\n\n"
            ).encode("ascii"),
            f"{dist_info}/licenses/LICENSE": committed(
                self.source_commit, project["license"]
            ),
        }
        entries.update(
            {
                member: committed(self.source_commit, source_path)
                for member, source_path in project["canonical"].items()
            }
        )
        return entries, f"{dist_info}/RECORD"

    def write_wheel(self, record, mutate=None):
        entries, record_name = self.wheel_entries(record)
        if mutate is not None:
            mutate(entries, record_name)
        rows = []
        for name, payload in entries.items():
            digest = base64.urlsafe_b64encode(
                hashlib.sha256(payload).digest()
            ).rstrip(b"=").decode("ascii")
            rows.append((name, f"sha256={digest}", str(len(payload))))
        rows.append((record_name, "", ""))
        output = io.StringIO(newline="")
        csv.writer(output, lineterminator="\n").writerows(rows)
        entries[record_name] = output.getvalue().encode("utf-8")
        with zipfile.ZipFile(self.wheel_path(record), "w") as archive:
            for name, payload in entries.items():
                archive.writestr(name, payload)

    def verify(self):
        return REBUILD.verify_wheel_directory(
            REPOSITORY, self.directory, self.source_commit, self.records
        )

    def test_exact_core_and_aquarium_wheels_verify(self):
        wheels = self.verify()
        self.assertEqual(len(wheels), 2)

    def test_extra_or_missing_output_is_rejected(self):
        extra = self.directory / "unexpected.txt"
        extra.write_text("unexpected", encoding="ascii")
        with self.assertRaisesRegex(REBUILD.SourceRebuildError, "exactly"):
            self.verify()
        extra.unlink()
        self.wheel_path(self.records[0]).unlink()
        with self.assertRaisesRegex(REBUILD.SourceRebuildError, "exactly"):
            self.verify()

    def test_canonical_payload_mutation_is_rejected_with_valid_record(self):
        record = self.records[0]
        member = next(iter(REBUILD.PROJECTS[record["distribution"]]["canonical"]))
        self.write_wheel(
            record,
            lambda entries, _record_name: entries.__setitem__(member, b"changed"),
        )
        with self.assertRaisesRegex(REBUILD.SourceRebuildError, "committed source"):
            self.verify()

    def test_record_hash_mutation_is_rejected(self):
        wheel = self.wheel_path(self.records[0])
        with zipfile.ZipFile(wheel) as archive:
            entries = {
                entry.filename: archive.read(entry)
                for entry in archive.infolist()
            }
        entries["mojum_core/executor.py"] = b"changed"
        with zipfile.ZipFile(wheel, "w") as archive:
            for name, payload in entries.items():
                archive.writestr(name, payload)
        with self.assertRaisesRegex(
            REBUILD.SourceRebuildError, "duplicate member|RECORD hash"
        ):
            self.verify()

    def test_nonportable_wheel_tag_is_rejected(self):
        record = self.records[1]

        def mutate(entries, _record_name):
            wheel_name = next(name for name in entries if name.endswith("/WHEEL"))
            entries[wheel_name] = entries[wheel_name].replace(
                b"Tag: py3-none-any", b"Tag: cp312-cp312-win_amd64"
            )

        self.write_wheel(record, mutate)
        with self.assertRaisesRegex(REBUILD.SourceRebuildError, "portable"):
            self.verify()


if __name__ == "__main__":
    unittest.main()

"""Contract tests for the downloadable Aquarium wheelhouse provenance."""

from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest


HELPER = Path(__file__).resolve().parents[1] / "integration_tests" / "wheelhouse_provenance.py"
SPEC = importlib.util.spec_from_file_location("_wheelhouse_provenance", HELPER)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load wheelhouse provenance helper")
PROVENANCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROVENANCE)

MANIFEST_NAME = PROVENANCE.MANIFEST_NAME
MAX_MANIFEST_BYTES = PROVENANCE.MAX_MANIFEST_BYTES
WheelhouseContractError = PROVENANCE.WheelhouseContractError
verify_manifest = PROVENANCE.verify_manifest
write_manifest = PROVENANCE.write_manifest


SOURCE = "4f98beb21222f2d2302b0a3fe2d9165fe834bde1"
WHEELS = {
    "mojum_aquarium-2.0.0-py3-none-any.whl": b"aquarium-wheel",
    "mojum_core-2.0.0-py3-none-any.whl": b"core-wheel",
    "mojum_genesis_ledger-0.1.0-py3-none-any.whl": b"genesis-wheel",
}


class WheelhouseProvenanceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.wheelhouse = Path(temporary.name)
        for name, payload in WHEELS.items():
            (self.wheelhouse / name).write_bytes(payload)
        requirements = "".join(
            f"./{name} --hash=sha256:{hashlib.sha256(payload).hexdigest()}\n"
            for name, payload in sorted(WHEELS.items())
        )
        (self.wheelhouse / "requirements.txt").write_text(
            requirements,
            encoding="ascii",
            newline="",
        )

    def write(self):
        return write_manifest(self.wheelhouse, SOURCE)

    def test_exact_payload_and_source_commit_verify(self):
        manifest = self.write()
        document = verify_manifest(self.wheelhouse, SOURCE)
        self.assertEqual(document["schema"], "mojum.aquarium-wheelhouse/1")
        self.assertEqual(document["source_commit"], SOURCE)
        self.assertEqual(
            [wheel["name"] for wheel in document["wheels"]],
            sorted(WHEELS),
        )
        self.assertEqual(manifest.read_bytes(), (
            json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n"
        ).encode("ascii"))

    def test_wrong_expected_source_commit_is_rejected(self):
        self.write()
        with self.assertRaisesRegex(WheelhouseContractError, "does not match"):
            verify_manifest(self.wheelhouse, "0" * 40)

    def test_core_requirements_prints_the_one_verified_requirement(self):
        self.write()
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(PROVENANCE.main([
                "core-requirements", str(self.wheelhouse), SOURCE,
            ]), 0)
        expected = next(line for line in (self.wheelhouse / "requirements.txt")
                        .read_text(encoding="ascii").splitlines(keepends=True)
                        if line.startswith("./mojum_core-"))
        self.assertEqual(output.getvalue(), expected)

    def test_core_requirements_wrong_source_is_rejected_before_output(self):
        self.write()
        output = io.StringIO()
        with redirect_stdout(output):
            with self.assertRaisesRegex(WheelhouseContractError, "does not match"):
                PROVENANCE.main([
                    "core-requirements", str(self.wheelhouse), "0" * 40,
                ])
        self.assertEqual(output.getvalue(), "")

    def test_wheel_mutation_is_rejected(self):
        self.write()
        target = self.wheelhouse / sorted(WHEELS)[0]
        target.write_bytes(target.read_bytes() + b"tampered")
        with self.assertRaisesRegex(WheelhouseContractError, "requirements.txt"):
            verify_manifest(self.wheelhouse, SOURCE)

    def test_requirements_mutation_is_rejected(self):
        self.write()
        requirements = self.wheelhouse / "requirements.txt"
        requirements.write_bytes(
            requirements.read_bytes().replace(b"sha256:", b"sha512:", 1)
        )
        with self.assertRaisesRegex(WheelhouseContractError, "not canonical"):
            verify_manifest(self.wheelhouse, SOURCE)

    def test_extra_or_missing_wheel_is_rejected(self):
        self.write()
        extra = self.wheelhouse / "unexpected-1-py3-none-any.whl"
        extra.write_bytes(b"extra")
        with self.assertRaisesRegex(WheelhouseContractError, "exactly the three"):
            verify_manifest(self.wheelhouse, SOURCE)
        extra.unlink()
        (self.wheelhouse / sorted(WHEELS)[0]).unlink()
        with self.assertRaisesRegex(WheelhouseContractError, "exactly the three"):
            verify_manifest(self.wheelhouse, SOURCE)

    def test_manifest_is_no_clobber_and_canonical(self):
        self.write()
        with self.assertRaisesRegex(WheelhouseContractError, "already exists"):
            self.write()
        manifest = self.wheelhouse / MANIFEST_NAME
        manifest.write_bytes(manifest.read_bytes().replace(b'"schema"', b'"schema" ', 1))
        with self.assertRaisesRegex(WheelhouseContractError, "does not match"):
            verify_manifest(self.wheelhouse, SOURCE)

    def test_oversized_manifest_is_rejected_at_the_read_limit(self):
        self.write()
        manifest = self.wheelhouse / MANIFEST_NAME
        manifest.write_bytes(b" " * (MAX_MANIFEST_BYTES + 1))
        with self.assertRaisesRegex(WheelhouseContractError, "exceeds the byte limit"):
            verify_manifest(self.wheelhouse, SOURCE)

    def test_invalid_source_commit_is_rejected(self):
        for source in ("", "A" * 40, "0" * 39, "0" * 41, "../branch"):
            with self.subTest(source=source):
                with self.assertRaisesRegex(WheelhouseContractError, "lowercase 40-hex"):
                    write_manifest(self.wheelhouse, source)


if __name__ == "__main__":
    unittest.main()

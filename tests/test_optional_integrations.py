from contextlib import redirect_stdout
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from zipfile import ZIP_DEFLATED, ZipFile

from mojum_compat import optional_integrations
from mojum_compat.optional_integrations import DEFAULT_CATALOG, PRODUCT_ISSUES, SCHEMA, load_catalog


class OptionalIntegrationCatalogTests(unittest.TestCase):
    def test_catalog_is_complete_and_never_installed_by_default(self):
        data = load_catalog()
        self.assertEqual(data["schema"], SCHEMA)
        self.assertFalse(data["default_enabled"])
        self.assertEqual(data["cpu_baseline"], "stdlib-unchanged")
        self.assertEqual(PRODUCT_ISSUES, {
            item["issue"] for item in data["entries"]
        })
        self.assertTrue(all(x["optional"] and x["status"] == "planned"
                            and x["license_review"] == "required"
                            for x in data["entries"]))

    def test_valid_explicit_catalog_path(self):
        default = load_catalog()
        self.assertIsInstance(DEFAULT_CATALOG, Path)
        self.assertEqual(load_catalog(DEFAULT_CATALOG), default)
        default["entries"].reverse()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalog.json"
            path.write_text(json.dumps(default), encoding="utf-8")
            self.assertEqual(load_catalog(path), default)
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(optional_integrations.main(["--catalog", str(path), "--json"]), 0)
            self.assertEqual(json.loads(output.getvalue()), default)

    def test_zip_catalog_matches_filesystem_report(self):
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(optional_integrations.main(["--json"]), 0)
        normal_report = output.getvalue()
        package = Path(optional_integrations.__file__).resolve().parent
        script = """
import sys
import zipimport

sys.path.insert(0, sys.argv[1])
from mojum_compat import optional_integrations

assert isinstance(optional_integrations.__loader__, zipimport.zipimporter)
assert optional_integrations.__loader__.archive == sys.argv[1]
raise SystemExit(optional_integrations.main(sys.argv[2:]))
"""
        with tempfile.TemporaryDirectory() as tmp:
            archive_path = Path(tmp) / "package.zip"
            with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as archive:
                for path in [package, *sorted(package.rglob("*"))]:
                    if "__pycache__" not in path.relative_to(package).parts:
                        archive.write(path, path.relative_to(package.parent))

            command = [sys.executable, "-I", "-c", script, str(archive_path)]
            result = subprocess.run([*command, "--json"], cwd=tmp, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, normal_report)

            alternate = json.loads(normal_report)
            alternate["entries"].reverse()
            path = Path(tmp) / "catalog.json"
            path.write_text(json.dumps(alternate), encoding="utf-8")
            explicit = subprocess.run(
                [*command, "--json", "--catalog", str(path)], cwd=tmp, capture_output=True, text=True,
            )
            self.assertEqual(explicit.returncode, 0, explicit.stderr)
            self.assertEqual(json.loads(explicit.stdout), alternate)

    def check_rejected(self, blob):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "catalog.json"
            p.write_bytes(blob)
            with self.assertRaises(ValueError):
                load_catalog(p)

    def test_cannot_enable_default_dependencies(self):
        data = load_catalog()
        data["default_enabled"] = True
        self.check_rejected(json.dumps(data).encode())

    def test_cannot_promote_without_license_approval(self):
        for status in ("contract", "experiment", "accepted"):
            with self.subTest(status=status):
                data = load_catalog()
                data["entries"][0]["status"] = status
                self.check_rejected(json.dumps(data).encode())

    def test_cannot_disable_optional_gate(self):
        data = load_catalog()
        data["entries"][0]["optional"] = False
        self.check_rejected(json.dumps(data).encode())

    def test_status_advancement_requires_approved_license(self):
        for status in ("contract", "experiment", "accepted"):
            with self.subTest(status=status):
                data = load_catalog()
                data["entries"][0]["status"] = status
                self.check_rejected(json.dumps(data).encode())

        # An independently reviewed candidate may advance in a later PR.
        data = load_catalog()
        data["entries"][0]["status"] = "contract"
        data["entries"][0]["license_review"] = "approved"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalog.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(load_catalog(path)["entries"][0]["status"], "contract")

    def test_cannot_use_unsafe_reference(self):
        data = load_catalog()
        data["entries"][0]["packages"][0]["url"] = "http://internal.local/secret"
        self.check_rejected(json.dumps(data).encode())

    def test_rejects_malformed_https_origins(self):
        # urllib.parse.urlsplit() may parse these as HTTPS while leaving
        # hostname absent, malformed or containing unsafe control characters.
        invalid = (
            "https://:", "https://:443", "https://example..com/package",
            "https://-invalid.example/package", "https://localhost/path",
            "https://upstream.example:bad/path",
            "https://upstream.example\u0000.fake/path",
            "https://upstream.example/path#fragment",
        )
        for url in invalid:
            with self.subTest(url=repr(url)):
                data = load_catalog()
                data["entries"][0]["packages"][0]["url"] = url
                self.check_rejected(json.dumps(data).encode())

    def test_rejects_duplicate_issue_and_package(self):
        data = load_catalog()
        data["entries"][1]["issue"] = data["entries"][0]["issue"]
        self.check_rejected(json.dumps(data).encode())
        data = load_catalog()
        data["entries"][0]["packages"][1]["name"] = data["entries"][0]["packages"][0]["name"]
        self.check_rejected(json.dumps(data).encode())

    def test_issue_map_rejects_unknown_or_missing_issue(self):
        data = load_catalog()
        data["entries"][0]["issue"] = 123456
        self.check_rejected(json.dumps(data).encode())
        data = load_catalog()
        data["entries"].pop()
        self.check_rejected(json.dumps(data).encode())

    def test_retired_development_integrations_cannot_return(self):
        retired = {
            "fleet": (696, "llama_cpp", "https://github.com/ggml-org/llama.cpp"),
            "eval": (697, "langfuse", "https://github.com/langfuse/langfuse"),
            "schedule": (701, "ray", "https://docs.ray.io/"),
        }
        for key, (issue, package, url) in retired.items():
            with self.subTest(key=key):
                data = load_catalog()
                data["entries"].append({
                    "key": key,
                    "issue": issue,
                    "priority": "P1",
                    "status": "planned",
                    "optional": True,
                    "license_review": "required",
                    "packages": [{"name": package, "url": url}],
                })
                self.check_rejected(json.dumps(data).encode())

    def test_v1_schema_is_rejected_after_scope_correction(self):
        data = load_catalog()
        data["schema"] = "mojum.optional-integrations/1"
        self.check_rejected(json.dumps(data).encode())

    def test_accepted_status_requires_approved_license(self):
        data = load_catalog()
        data["entries"][0]["status"] = "accepted"
        data["entries"][0]["license_review"] = "required"
        self.check_rejected(json.dumps(data).encode())

    def test_duplicate_json_keys_fail_closed(self):
        self.check_rejected(b'{"schema":1,"schema":2}')

    def test_overdeep_json_rejected_without_recursion_traceback(self):
        # 30 KiB malformed-depth input is inside the file-size cap and
        # raises RecursionError in CPython json.loads without this guard.
        nested = b"[" * 15000 + b"]" * 15000
        self.assertLess(len(nested), 256 * 1024)
        self.check_rejected(nested)

    def test_oversized_registry_rejected(self):
        self.check_rejected(b"x" * (256 * 1024 + 1))

    def test_oversized_input_is_never_read_unbounded(self):
        # A full Path.read_bytes() allocates attacker-controlled file size.
        # Guard the actual read() length, including the one-byte excess probe.
        class BoundedSource(io.BytesIO):
            def read(self, size=-1):
                if size < 0 or size > 256 * 1024 + 1:
                    raise AssertionError("catalog read exceeded byte cap")
                return super().read(size)

            def close(self):
                # Path.open() is used as a context manager and closes the
                # stream. Capture the bounded read count *before* closing.
                if not self.closed:
                    self.bytes_consumed_at_close = self.tell()
                super().close()

        source = BoundedSource(b"x" * (256 * 1024 + 2))
        with mock.patch.object(Path, "open", return_value=source):
            with self.assertRaisesRegex(ValueError, "oversized integration registry"):
                load_catalog(Path("synthetic-untrusted-catalog.json"))
        self.assertTrue(source.closed)
        self.assertEqual(source.bytes_consumed_at_close, 256 * 1024 + 1)


if __name__ == "__main__":
    unittest.main()

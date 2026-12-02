import copy
import hashlib
import unittest

from mojum_aquarium.vrm_asset_policy import AssetPolicyError, SCHEMA, validate_manifest


POLICY = {
    "allowed_dependencies": ["three", "three-vrm"],
    "allowed_licenses": ["CC0-1.0", "MIT"],
    "allowed_media_types": ["model/gltf-binary"],
    "max_asset_bytes": 8_000_000,
    "max_dependencies": 8,
}


def manifest():
    return {
        "schema": SCHEMA,
        "provenance": "PUBLIC_SYNTHETIC",
        "asset": {
            "path": "avatars/dante.vrm",
            "sha256": hashlib.sha256(b"synthetic").hexdigest(),
            "size_bytes": 9,
            "media_type": "model/gltf-binary",
            "source": "local-import",
            "license": "CC0-1.0",
        },
        "dependencies": [
            {"name": "three", "version": "0.170.0", "license": "MIT"},
            {"name": "three-vrm", "version": "3.2.0", "license": "MIT"},
        ],
    }


class HostileDict(dict):
    def __iter__(self):
        raise AssertionError("hostile mapping must not be iterated")


class VrmAssetPolicyTests(unittest.TestCase):
    def test_valid_local_pinned_manifest(self):
        report = validate_manifest(manifest(), POLICY)
        self.assertTrue(report["accepted"])
        self.assertEqual(report["violations"], [])
        self.assertEqual(len(report["manifest_digest"]), 64)
        self.assertEqual(report["normalized"]["asset"]["path"], "avatars/dante.vrm")

    def test_deterministic_digest_independent_of_dependency_order(self):
        first = manifest()
        second = manifest()
        second["dependencies"].reverse()
        a = validate_manifest(first, POLICY)
        b = validate_manifest(second, POLICY)
        self.assertEqual(a["manifest_digest"], b["manifest_digest"])
        self.assertEqual(a["normalized"], b["normalized"])

    def test_input_is_not_mutated_and_output_is_detached(self):
        original = manifest()
        before = copy.deepcopy(original)
        report = validate_manifest(original, POLICY)
        self.assertEqual(original, before)
        report["normalized"]["asset"]["path"] = "tampered"
        self.assertEqual(original["asset"]["path"], "avatars/dante.vrm")

    def test_reject_remote_path_traversal_and_absolute_path(self):
        for path in ("../avatar.vrm", "/tmp/avatar.vrm", "https://example.invalid/a.vrm",
                     "avatars/../../secret.vrm", "C:/avatar.vrm"):
            candidate = manifest()
            candidate["asset"]["path"] = path
            self.assertIn("asset.path", validate_manifest(candidate, POLICY)["violations"])

    def test_reject_missing_hash_unapproved_license_and_media_type(self):
        candidate = manifest()
        candidate["asset"].update(sha256="", license="Proprietary", media_type="application/octet-stream")
        violations = validate_manifest(candidate, POLICY)["violations"]
        self.assertIn("asset.sha256", violations)
        self.assertIn("asset.license", violations)
        self.assertIn("asset.media_type", violations)

    def test_semver_rejects_leading_zero_and_empty_identifiers(self):
        for version in ("01.2.3", "1.02.3", "1.2.03", "1.2.3-01",
                        "1.2.3-", "1.2.3+.", "1.2.3-alpha..1"):
            candidate = manifest()
            candidate["dependencies"][0]["version"] = version
            with self.subTest(version=version):
                self.assertIn("dependencies[0].version",
                              validate_manifest(candidate, POLICY)["violations"])

    def test_semver_accepts_valid_prerelease_and_build_metadata(self):
        candidate = manifest()
        candidate["dependencies"][0]["version"] = "1.2.3-alpha.1+build.7"
        self.assertNotIn("dependencies[0].version",
                         validate_manifest(candidate, POLICY)["violations"])

    def test_reject_unpinned_or_unapproved_dependencies(self):
        candidate = manifest()
        candidate["dependencies"].append({"name": "unknown-lib", "version": "latest", "license": "MIT"})
        violations = validate_manifest(candidate, POLICY)["violations"]
        self.assertIn("dependencies[2].unapproved_name", violations)
        self.assertIn("dependencies[2].version", violations)

    def test_reject_duplicate_dependency_names(self):
        candidate = manifest()
        candidate["dependencies"].append(dict(candidate["dependencies"][0]))
        self.assertTrue(any(v.endswith(".duplicate") for v in validate_manifest(candidate, POLICY)["violations"]))

    def test_bool_is_not_a_valid_size_or_policy_limit(self):
        candidate = manifest()
        candidate["asset"]["size_bytes"] = True
        self.assertIn("asset.size_bytes", validate_manifest(candidate, POLICY)["violations"])
        bad_policy = dict(POLICY, max_asset_bytes=True)
        with self.assertRaises(AssetPolicyError):
            validate_manifest(manifest(), bad_policy)

    def test_reject_oversized_asset_and_dependency_list(self):
        candidate = manifest()
        candidate["asset"]["size_bytes"] = POLICY["max_asset_bytes"] + 1
        self.assertIn("asset.size_bytes", validate_manifest(candidate, POLICY)["violations"])
        bad_policy = dict(POLICY, max_dependencies=1)
        with self.assertRaises(AssetPolicyError):
            validate_manifest(manifest(), bad_policy)

    def test_exact_container_types_required(self):
        with self.assertRaises(AssetPolicyError):
            validate_manifest(HostileDict(manifest()), POLICY)
        with self.assertRaises(AssetPolicyError):
            validate_manifest(manifest(), HostileDict(POLICY))

    def test_policy_collection_type_admission_never_calls_custom_hooks(self):
        calls = []

        class HostileMeta(type):
            def __eq__(cls, other):
                calls.append("type equality")
                raise AssertionError("metaclass equality executed")

        class HostileValues(metaclass=HostileMeta):
            def __len__(self):
                calls.append("length")
                raise AssertionError("custom length executed")

            def __iter__(self):
                calls.append("iteration")
                raise AssertionError("custom iteration executed")

        for field in ("allowed_dependencies", "allowed_licenses", "allowed_media_types"):
            with self.subTest(field=field):
                bad_policy = dict(POLICY, **{field: HostileValues()})
                with self.assertRaisesRegex(AssetPolicyError, "bounded list or tuple"):
                    validate_manifest(manifest(), bad_policy)
                self.assertEqual(calls, [])

    def test_source_rejects_uri_schemes_and_drive_relative_paths(self):
        for source in ("file:avatar.vrm", "https:example.invalid", "C:avatar.vrm",
                       "https://example.invalid/avatar.vrm", "avatars/avatar.vrm"):
            with self.subTest(source=source):
                candidate = manifest()
                candidate["asset"]["source"] = source
                report = validate_manifest(candidate, POLICY)
                self.assertFalse(report["accepted"])
                self.assertIn("asset.source", report["violations"])
                self.assertEqual(report["normalized"]["asset"]["source"], "")

    def test_source_preserves_bounded_local_identifiers(self):
        for source in ("local-import", "synthetic-fixture", "artist.ref+v1"):
            with self.subTest(source=source):
                candidate = manifest()
                candidate["asset"]["source"] = source
                report = validate_manifest(candidate, POLICY)
                self.assertTrue(report["accepted"])
                self.assertEqual(report["normalized"]["asset"]["source"], source)

    def test_reject_oversized_mapping_cardinality_before_key_iteration(self):
        candidate = manifest()
        candidate.update({f"unexpected-{i}": None for i in range(10000)})
        with self.assertRaisesRegex(AssetPolicyError, "manifest has missing or unknown keys"):
            validate_manifest(candidate, POLICY)

    def test_reject_hostile_string_subclass_keys_before_hashing(self):
        class HostileKey(str):
            armed = False
            def __hash__(self):
                if self.armed:
                    raise AssertionError("hostile hash executed")
                return str.__hash__(self)
            def __eq__(self, other):
                if self.armed:
                    raise AssertionError("hostile equality executed")
                return str.__eq__(self, other)

        candidate = manifest()
        key = HostileKey("schema")
        candidate[key] = candidate.pop("schema")
        key.armed = True
        with self.assertRaises(AssetPolicyError):
            validate_manifest(candidate, POLICY)

    def test_fail_closed_on_wrong_provenance_and_schema(self):
        candidate = manifest()
        candidate["provenance"] = "PRIVATE"
        candidate["schema"] = "future/2"
        violations = validate_manifest(candidate, POLICY)["violations"]
        self.assertEqual(violations, ["provenance", "schema"])


    def test_oversized_values_are_rejected_before_digest_serialization(self):
        candidate = manifest()
        candidate["asset"]["size_bytes"] = 10 ** 10000
        candidate["asset"]["media_type"] = "m" * 100000
        candidate["asset"]["source"] = "s" * 100000
        candidate["asset"]["license"] = "l" * 100000
        report = validate_manifest(candidate, POLICY)
        self.assertFalse(report["accepted"])
        self.assertEqual(report["normalized"]["asset"]["size_bytes"], 0)
        self.assertEqual(report["normalized"]["asset"]["media_type"], "")
        self.assertEqual(report["normalized"]["asset"]["source"], "")
        self.assertEqual(report["normalized"]["asset"]["license"], "")
        self.assertEqual(len(report["manifest_digest"]), 64)

        candidate = manifest()
        candidate["dependencies"][0]["license"] = "L" * 100000
        report = validate_manifest(candidate, POLICY)
        self.assertFalse(report["accepted"])
        self.assertIn("dependencies[0].license", report["violations"])

    def test_oversized_policy_tokens_and_versions_are_rejected(self):
        bad_policy = dict(POLICY, allowed_licenses=["L" * 100000])
        with self.assertRaises(AssetPolicyError):
            validate_manifest(manifest(), bad_policy)
        candidate = manifest()
        candidate["dependencies"][0]["version"] = "1.2.3" + "x" * 100000
        report = validate_manifest(candidate, POLICY)
        self.assertFalse(report["accepted"])
        self.assertIn("dependencies[0].version", report["violations"])


if __name__ == "__main__":
    unittest.main()

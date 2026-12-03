from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "docs/cutover-inventory/v2-product-scope-catalog-20261203.json"
VALIDATOR = ROOT / "tools/validate_v2_product_scope_catalog.py"
SPEC = importlib.util.spec_from_file_location("validate_v2_product_scope_catalog", VALIDATOR)
assert SPEC is not None and SPEC.loader is not None
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)

INSTALLED_SCOPE = ROOT / "integration_tests/installed_product_scope_smoke.py"
INSTALLED_SCOPE_SPEC = importlib.util.spec_from_file_location(
    "installed_product_scope_smoke", INSTALLED_SCOPE
)
assert INSTALLED_SCOPE_SPEC is not None and INSTALLED_SCOPE_SPEC.loader is not None
installed_scope = importlib.util.module_from_spec(INSTALLED_SCOPE_SPEC)
INSTALLED_SCOPE_SPEC.loader.exec_module(installed_scope)


def load_catalog() -> dict:
    return json.loads(CATALOG.read_text(encoding="utf-8"))


class ProductScopeCatalogTests(unittest.TestCase):
    def test_repository_catalog_matches_current_transition_state(self):
        validator.validate_catalog(ROOT, CATALOG)

    def test_consumer_review_is_fully_resolved(self):
        catalog = load_catalog()
        held = [
            component["id"] for component in catalog["components"]
            if component["disposition"] == "hold-consumer-review"
        ]
        self.assertEqual(held, [])

    def test_installed_audit_covers_every_retired_python_module(self):
        catalog = load_catalog()
        expected = {
            path.removeprefix("src/").removesuffix(".py").replace("/", ".")
            for component in catalog["components"]
            if component["disposition"] == "retire-development-automation"
            for path in component["transition_paths"]
            if path.startswith(("src/mojum_compat/", "src/mojum_core/"))
            and path.endswith(".py")
        }
        self.assertEqual(set(installed_scope.RETIRED_MODULES), expected)

    def test_transition_complete_accepts_only_declared_removals_and_evidence(self):
        catalog = load_catalog()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            scripts = {}
            for component in catalog["components"]:
                for relative in component["required_paths"] + component["post_transition_paths"]:
                    path = root / relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("evidence\n", encoding="utf-8")
                for item in component["console_scripts"]:
                    if item["phase"] == "required":
                        scripts[item["name"]] = item["target"]
            (root / "pyproject.toml").write_text(
                "[project]\nname = \"scope-fixture\"\nversion = \"0\"\n[project.scripts]\n"
                + "".join(f'\"{name}\" = \"{target}\"\n' for name, target in sorted(scripts.items())),
                encoding="utf-8",
            )
            fixture_catalog = root / "catalog.json"
            fixture_catalog.write_text(json.dumps(catalog), encoding="utf-8")
            validator.validate_catalog(root, fixture_catalog, transition_complete=True)

    def test_required_path_cannot_be_missing(self):
        catalog = load_catalog()
        catalog["components"][0]["required_paths"].append("missing/product.py")
        catalog["components"][0]["required_paths"].sort()
        self._assert_rejected(catalog, "required regular file is absent")

    def test_duplicate_path_across_components_is_rejected(self):
        catalog = load_catalog()
        duplicate = catalog["components"][0]["required_paths"][0]
        catalog["components"][1]["required_paths"].append(duplicate)
        catalog["components"][1]["required_paths"].sort()
        self._assert_rejected(catalog, "path appears in multiple components")

    def test_retired_console_target_drift_is_rejected_while_present(self):
        catalog = load_catalog()
        scripts = {
            item["name"]: item["target"]
            for component in catalog["components"]
            for item in component["console_scripts"]
        }
        retired = next(
            component for component in catalog["components"]
            if component["disposition"] == "retire-development-automation"
            and component["console_scripts"]
        )
        retired["console_scripts"][0]["target"] = "mojum_compat.wrong:main"
        with mock.patch.object(validator, "_scripts", return_value=scripts):
            self._assert_rejected(catalog, "transition console script mismatches")

    def test_path_traversal_is_rejected(self):
        catalog = load_catalog()
        catalog["components"][0]["required_paths"][0] = "../outside.py"
        self._assert_rejected(catalog, "is not canonical")

    def test_unknown_disposition_is_rejected(self):
        catalog = load_catalog()
        catalog["components"][0]["disposition"] = "maybe"
        self._assert_rejected(catalog, "unknown disposition")

    def _assert_rejected(self, catalog: dict, message: str) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "catalog.json"
            path.write_text(json.dumps(copy.deepcopy(catalog)), encoding="utf-8")
            with self.assertRaisesRegex(validator.CatalogError, message):
                validator.validate_catalog(ROOT, path)


if __name__ == "__main__":
    unittest.main()

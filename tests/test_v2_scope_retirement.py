"""Regression checks for the Mojum V2 product-scope boundary."""

from __future__ import annotations

import importlib.metadata
import importlib.util
from pathlib import Path
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]


class V2ScopeRetirementTests(unittest.TestCase):
    def test_spartan_entry_points_and_sources_are_absent(self):
        metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        scripts = metadata["project"]["scripts"]
        self.assertFalse(
            [name for name in scripts if "spartan" in name.lower()],
            "retired Spartan developer commands must not be installed",
        )
        self.assertFalse(
            list((ROOT / "src" / "mojum_compat").glob("spartan*.py")),
            "retired Spartan developer modules must stay out of active V2 source",
        )
        self.assertIsNone(importlib.util.find_spec("mojum_compat.spartan_inflight_audit"))

        try:
            distribution = importlib.metadata.distribution("mojum-core")
        except importlib.metadata.PackageNotFoundError:
            return
        installed_scripts = {
            item.name for item in distribution.entry_points
            if item.group == "console_scripts"
        }
        self.assertFalse(
            [name for name in installed_scripts if "spartan" in name.lower()],
            "the built wheel must not publish retired Spartan commands",
        )

    def test_active_product_surfaces_do_not_reference_spartan(self):
        checked = [
            ROOT / "README.md",
            ROOT / ".github" / "workflows" / "v2-installed-package.yml",
            ROOT / "integration_tests" / "installed_aquarium_launcher_smoke.py",
        ]
        references = [
            path.relative_to(ROOT).as_posix()
            for path in checked
            if "spartan" in path.read_text(encoding="utf-8").lower()
        ]
        self.assertEqual(references, [])


if __name__ == "__main__":
    unittest.main()

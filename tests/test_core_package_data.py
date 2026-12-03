"""Verify the installed Core wheel exposes its compatibility resources."""

from __future__ import annotations

import importlib.util
import json
from importlib import resources
from importlib.metadata import PackageNotFoundError, files
import unittest


RESOURCE_NAMES = (
    "first_loop.json",
    "optional_integrations.json",
    "vrm_pose_projector.mjs",
)


class CorePackageDataTests(unittest.TestCase):
    def test_data_directory_is_an_explicit_package(self) -> None:
        spec = importlib.util.find_spec("mojum_compat.data")
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.origin)
        self.assertTrue(spec.origin.endswith("__init__.py"), spec.origin)
        self.assertIsNotNone(spec.submodule_search_locations)

    def test_resources_are_readable_from_the_installed_package(self) -> None:
        package_root = resources.files("mojum_compat.data")
        first_loop = json.loads(
            package_root.joinpath("first_loop.json").read_text("utf-8")
        )
        optional = json.loads(
            package_root.joinpath("optional_integrations.json").read_text("utf-8")
        )
        projector = package_root.joinpath("vrm_pose_projector.mjs").read_text("utf-8")

        self.assertIsInstance(first_loop, dict)
        self.assertIsInstance(optional, dict)
        self.assertIn("export", projector)

    def test_wheel_metadata_records_every_resource(self) -> None:
        try:
            installed = files("mojum-core")
        except PackageNotFoundError:
            self.skipTest("requires an installed mojum-core distribution")
        self.assertIsNotNone(installed)
        installed_paths = {str(path) for path in installed}
        for name in RESOURCE_NAMES:
            with self.subTest(name=name):
                self.assertIn(f"mojum_compat/data/{name}", installed_paths)


if __name__ == "__main__":
    unittest.main()

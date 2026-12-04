from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mojum_compat import vrm_pose_projector_asset as asset


class VrmPoseProjectorAssetTests(unittest.TestCase):
    def test_packaged_module_matches_frozen_digest(self):
        payload = asset._asset_bytes()
        self.assertEqual(hashlib.sha256(payload).hexdigest(), asset.EXPECTED_SHA256)
        self.assertIn(b"export function createVrmPoseProjector", payload)

    def test_export_is_exact_exclusive_and_has_bounded_receipt(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "projector.mjs"
            receipt = asset.export_asset(output)
            self.assertEqual(output.read_bytes(), asset._asset_bytes())
            self.assertEqual(receipt, {
                "schema": asset.SCHEMA,
                "output": str(output),
                "bytes": len(output.read_bytes()),
                "sha256": asset.EXPECTED_SHA256,
                "baseline_revision": asset.BASELINE_REVISION,
                "visual_only": True,
                "network_performed": False,
                "simulation_mutated": False,
            })
            with self.assertRaises(FileExistsError):
                asset.export_asset(output)

    def test_invalid_destination_is_rejected_before_publication(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(asset.ProjectorAssetError, ".mjs"):
                asset.export_asset(Path(folder) / "projector.js")
            with self.assertRaisesRegex(asset.ProjectorAssetError, "real directory"):
                asset.export_asset(Path(folder) / "missing" / "projector.mjs")

    def test_corrupt_packaged_asset_is_rejected_before_output_creation(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "projector.mjs"
            fake = type("Fake", (), {"read_bytes": lambda self: b"corrupt"})()
            with patch.object(asset.resources, "files") as files:
                files.return_value.joinpath.return_value = fake
                with self.assertRaisesRegex(asset.ProjectorAssetError, "digest mismatch"):
                    asset.export_asset(output)
            self.assertFalse(output.exists())

    def test_cli_prints_metadata_without_module_contents(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "projector.mjs"
            with patch("builtins.print") as emit:
                self.assertEqual(asset.main(["--output", str(output)]), 0)
            receipt = json.loads(emit.call_args.args[0])
            self.assertEqual(receipt["sha256"], asset.EXPECTED_SHA256)
            self.assertNotIn("createVrmPoseProjector", emit.call_args.args[0])


if __name__ == "__main__":
    unittest.main()

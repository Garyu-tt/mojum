"""Publish the frozen visual-only VRM pose projector from the installed wheel."""
from __future__ import annotations

import argparse
import hashlib
from importlib import resources
import json
import os
from pathlib import Path
from typing import Sequence


ASSET_NAME = "vrm_pose_projector.mjs"
BASELINE_REVISION = "074b14c152c8c5e3291e6e56595255386a751af9"
EXPECTED_SHA256 = "8019e818d7db0d873a373f5641b3c060ab17734ecb35da6c304322b96c59c99d"
SCHEMA = "mojum.vrm-pose-projector-export/1"


class ProjectorAssetError(ValueError):
    """The packaged asset or requested destination failed admission."""


def _asset_bytes() -> bytes:
    payload = resources.files("mojum_compat").joinpath("data", ASSET_NAME).read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ProjectorAssetError("packaged VRM projector digest mismatch")
    return payload


def export_asset(output: str | os.PathLike[str]) -> dict[str, object]:
    path = Path(output)
    if path.name != ASSET_NAME and path.suffix != ".mjs":
        raise ProjectorAssetError("output must use an .mjs filename")
    if path.name in {"", ".", ".."} or ".." in path.parts:
        raise ProjectorAssetError("invalid output path")
    parent = path.parent
    if not parent.is_dir() or parent.is_symlink():
        raise ProjectorAssetError("output parent must be an existing real directory")

    payload = _asset_bytes()
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(path, flags, 0o644)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            descriptor = -1
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        if descriptor >= 0:
            os.close(descriptor)
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        raise

    return {
        "schema": SCHEMA,
        "output": str(path),
        "bytes": len(payload),
        "sha256": EXPECTED_SHA256,
        "baseline_revision": BASELINE_REVISION,
        "visual_only": True,
        "network_performed": False,
        "simulation_mutated": False,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export the frozen visual-only VRM pose projector module",
    )
    parser.add_argument("--output", required=True, help="new .mjs output filename")
    arguments = parser.parse_args(argv)
    try:
        receipt = export_asset(arguments.output)
    except (OSError, ProjectorAssetError) as exc:
        parser.error(str(exc))
    print(json.dumps(receipt, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

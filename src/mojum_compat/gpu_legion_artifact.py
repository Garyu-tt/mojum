"""Verify a local GGUF against an operator-pinned size and SHA-256.

The verifier is deliberately read-only.  It performs no network access,
downloads, model execution, GPU access, or service changes.  A successful
receipt proves the bytes of one local file only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys


CHUNK_BYTES = 8 * 1024 * 1024
MAX_MODEL_BYTES = 64 * 1024**3
SCHEMA = "mojum.gpu-legion-artifact.v1"
SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")


class ArtifactError(ValueError):
    """The local file cannot be admitted as the pinned artifact."""


def verify(path: str | Path, expected_sha256: str, expected_bytes: int) -> dict:
    """Return a byte-integrity receipt for a securely opened local GGUF.

    Linux descriptor flags make the path admission fail closed for symbolic
    links and special files.  Platforms without those flags are rejected
    explicitly instead of silently weakening the check.
    """
    if not isinstance(expected_sha256, str) or not SHA256_RE.fullmatch(expected_sha256):
        raise ArtifactError("expected SHA-256 must be 64 lowercase hex characters")
    if type(expected_bytes) is not int or not 4 <= expected_bytes <= MAX_MODEL_BYTES:
        raise ArtifactError("expected byte count out of range")

    required_flags = tuple(
        getattr(os, name, None) for name in ("O_NOFOLLOW", "O_CLOEXEC", "O_NONBLOCK")
    )
    if any(type(flag) is not int for flag in required_flags):
        raise ArtifactError("secure descriptor flags are not available")

    descriptor = os.open(
        os.fspath(path),
        os.O_RDONLY | required_flags[0] | required_flags[1] | required_flags[2],
    )
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode):
            raise ArtifactError("model is not a regular file")
        if before.st_size != expected_bytes:
            raise ArtifactError(
                f"model size mismatch: observed {before.st_size}, expected {expected_bytes}"
            )

        hasher = hashlib.sha256()
        processed = 0
        magic = bytearray()
        while processed < expected_bytes:
            block = os.read(descriptor, min(CHUNK_BYTES, expected_bytes - processed))
            if not block:
                break
            if len(magic) < 4:
                magic.extend(block[: 4 - len(magic)])
            hasher.update(block)
            processed += len(block)
            if processed > expected_bytes:
                raise ArtifactError("model changed length while reading")

        after = os.fstat(descriptor)
        if bytes(magic) != b"GGUF":
            raise ArtifactError("model does not start with GGUF magic")
        if (
            processed != expected_bytes
            or after.st_size != before.st_size
            or after.st_mtime_ns != before.st_mtime_ns
            or after.st_ctime_ns != before.st_ctime_ns
            or after.st_ino != before.st_ino
            or after.st_dev != before.st_dev
        ):
            raise ArtifactError("model changed during verification")

        observed_sha256 = hasher.hexdigest()
        if observed_sha256 != expected_sha256:
            raise ArtifactError("model SHA-256 mismatch")
        return {
            "schema": SCHEMA,
            "verified": True,
            "observed_sha256": observed_sha256,
            "observed_bytes": processed,
            "format": "GGUF",
            "launch_performed": False,
            "runtime_compatible": False,
            "independent_source_authenticated": False,
        }
    finally:
        os.close(descriptor)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", required=True, help="local model file; never downloaded")
    parser.add_argument(
        "--sha256", required=True, help="independently obtained pinned LFS SHA-256"
    )
    parser.add_argument(
        "--bytes", type=int, required=True, help="independently obtained exact file length"
    )
    args = parser.parse_args(argv)
    try:
        result = verify(args.file, args.sha256, args.bytes)
    except (ArtifactError, OSError) as exc:
        print(
            json.dumps(
                {
                    "schema": SCHEMA,
                    "verified": False,
                    "launch_performed": False,
                    "error": str(exc),
                },
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

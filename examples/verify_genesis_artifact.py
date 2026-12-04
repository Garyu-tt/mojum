"""Verify a downloaded portable GENESIS kit before running its archives."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re
import sys
import zipfile


ARCHIVES = ("mojum-genesis.pyz", "mojum-genesis-rollback.pyz")
PAYLOADS = (*ARCHIVES, "slowdown.ledger.json", "verify-genesis.py")
MANIFEST = "SHA256SUMS"


def verify(directory: Path, expected_commit: str) -> None:
    if re.fullmatch(r"[0-9a-f]{40}", expected_commit) is None:
        raise ValueError("Expected the full 40-character lowercase Git commit suffix")

    entries = {entry.name: entry for entry in directory.iterdir()}
    if set(entries) != {*PAYLOADS, MANIFEST}:
        raise ValueError("Expected exactly the five portable kit files")
    for entry in entries.values():
        if entry.is_symlink() or not entry.is_file() or entry.stat().st_size == 0:
            raise ValueError(f"Expected a nonempty regular file: {entry.name}")

    rows = []
    for name in PAYLOADS:
        with entries[name].open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        rows.append(f"{digest}  {name}\n")
    expected_manifest = "".join(rows).encode("ascii")
    with entries[MANIFEST].open("rb") as stream:
        if stream.read(len(expected_manifest) + 1) != expected_manifest:
            raise ValueError("SHA256SUMS does not match the complete portable kit payload")

    expected_revision = expected_commit.encode("ascii")
    for name in ARCHIVES:
        with zipfile.ZipFile(entries[name]) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)):
                raise ValueError(f"{name} contains duplicate members")
            with archive.open("core-revision.txt") as revision:
                if revision.read(len(expected_revision) + 1) != expected_revision:
                    raise ValueError(f"{name} does not identify source {expected_commit}")

    print(f"PORTABLE_ARTIFACT_OK source={expected_commit} payloads={len(PAYLOADS)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("expected_commit", help="Full Git commit suffix of the artifact name")
    args = parser.parse_args()
    try:
        verify(args.directory, args.expected_commit)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print(f"Portable artifact verification failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

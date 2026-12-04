"""Write and verify provenance for the downloadable Aquarium wheelhouse."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re


SCHEMA = "mojum.aquarium-wheelhouse/1"
MANIFEST_NAME = "WHEELHOUSE.json"
REQUIREMENTS_NAME = "requirements.txt"
MAX_MANIFEST_BYTES = 64 * 1024
EXPECTED_WHEEL_PREFIXES = (
    "mojum_aquarium-",
    "mojum_core-",
    "mojum_genesis_ledger-",
)
_SOURCE_SHA = re.compile(r"[0-9a-f]{40}\Z", re.ASCII)
_REQUIREMENT = re.compile(
    r"\./([A-Za-z0-9_.+-]+\.whl) --hash=sha256:([0-9a-f]{64})\Z",
    re.ASCII,
)


class WheelhouseContractError(ValueError):
    """The wheelhouse cannot be tied to the claimed source revision."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _regular_file(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file():
        raise WheelhouseContractError(f"{label} must be a regular file")


def _wheel_records(wheelhouse: Path) -> list[dict[str, object]]:
    wheels = sorted(wheelhouse.glob("*.whl"), key=lambda path: path.name)
    names = [path.name for path in wheels]
    if len(wheels) != len(EXPECTED_WHEEL_PREFIXES) or not all(
        any(name.startswith(prefix) for name in names)
        for prefix in EXPECTED_WHEEL_PREFIXES
    ):
        raise WheelhouseContractError(
            f"expected exactly the three V2 wheels, found {names}"
        )
    records = []
    for wheel in wheels:
        _regular_file(wheel, wheel.name)
        size = wheel.stat().st_size
        if size <= 0:
            raise WheelhouseContractError(f"{wheel.name} must not be empty")
        records.append({
            "name": wheel.name,
            "bytes": size,
            "sha256": _sha256(wheel),
        })
    return records


def _requirements_record(
    wheelhouse: Path,
    wheels: list[dict[str, object]],
) -> dict[str, object]:
    requirements = wheelhouse / REQUIREMENTS_NAME
    _regular_file(requirements, REQUIREMENTS_NAME)
    raw = requirements.read_bytes()
    try:
        text = raw.decode("ascii", errors="strict")
    except UnicodeError as exc:
        raise WheelhouseContractError("requirements.txt must be ASCII") from exc

    lines = text.splitlines()
    entries = []
    for line in lines:
        match = _REQUIREMENT.fullmatch(line)
        if match is None:
            raise WheelhouseContractError("requirements.txt is not canonical")
        entries.append((match.group(1), match.group(2)))
    canonical = "".join(
        f"./{name} --hash=sha256:{digest}\n" for name, digest in entries
    )
    if text != canonical:
        raise WheelhouseContractError("requirements.txt is not canonical")

    expected = [(str(record["name"]), str(record["sha256"])) for record in wheels]
    if entries != expected:
        raise WheelhouseContractError(
            "requirements.txt does not identify the exact wheel payload"
        )
    return {
        "name": REQUIREMENTS_NAME,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def _document(wheelhouse: Path, source_commit: str) -> dict[str, object]:
    if _SOURCE_SHA.fullmatch(source_commit) is None:
        raise WheelhouseContractError("source commit must be a lowercase 40-hex SHA")
    if not wheelhouse.is_dir():
        raise WheelhouseContractError("wheelhouse must be a directory")
    wheels = _wheel_records(wheelhouse)
    return {
        "schema": SCHEMA,
        "source_commit": source_commit,
        "requirements": _requirements_record(wheelhouse, wheels),
        "wheels": wheels,
    }


def _canonical_bytes(document: dict[str, object]) -> bytes:
    return (json.dumps(
        document,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    ) + "\n").encode("ascii")


def write_manifest(wheelhouse: Path, source_commit: str) -> Path:
    """Create a canonical manifest from the exact files that will be uploaded."""
    wheelhouse = Path(wheelhouse)
    destination = wheelhouse / MANIFEST_NAME
    if destination.exists() or destination.is_symlink():
        raise WheelhouseContractError(f"{MANIFEST_NAME} already exists")
    payload = _canonical_bytes(_document(wheelhouse, source_commit))
    temporary = wheelhouse / f".{MANIFEST_NAME}.{os.getpid()}.tmp"
    try:
        temporary.write_bytes(payload)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def _no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise WheelhouseContractError(f"duplicate manifest key: {key}")
        result[key] = value
    return result


def verify_manifest(wheelhouse: Path, expected_source_commit: str) -> dict[str, object]:
    """Verify manifest bytes, source identity and every downloadable payload file."""
    wheelhouse = Path(wheelhouse)
    manifest = wheelhouse / MANIFEST_NAME
    _regular_file(manifest, MANIFEST_NAME)
    with manifest.open("rb") as stream:
        raw = stream.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise WheelhouseContractError(f"{MANIFEST_NAME} exceeds the byte limit")
    try:
        document = json.loads(
            raw.decode("ascii", errors="strict"),
            object_pairs_hook=_no_duplicate_keys,
        )
    except WheelhouseContractError:
        raise
    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise WheelhouseContractError(
            f"{MANIFEST_NAME} is not valid canonical JSON"
        ) from exc
    if type(document) is not dict:
        raise WheelhouseContractError(f"{MANIFEST_NAME} root must be an object")
    expected = _document(wheelhouse, expected_source_commit)
    if document != expected or raw != _canonical_bytes(expected):
        raise WheelhouseContractError(
            "wheelhouse provenance does not match the expected source and payload"
        )
    return document


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Write or verify Aquarium wheelhouse provenance, or emit the verified Core requirement."
    )
    parser.add_argument("mode", choices=("write", "verify", "core-requirements"))
    parser.add_argument("wheelhouse", type=Path)
    parser.add_argument("source_commit")
    args = parser.parse_args(argv)
    if args.mode == "write":
        manifest = write_manifest(args.wheelhouse, args.source_commit)
        document = verify_manifest(args.wheelhouse, args.source_commit)
        print(
            f"WHEELHOUSE_PROVENANCE_WRITTEN source={document['source_commit']} "
            f"wheels={len(document['wheels'])} manifest={manifest.name}"
        )
    elif args.mode == "verify":
        document = verify_manifest(args.wheelhouse, args.source_commit)
        print(
            f"WHEELHOUSE_PROVENANCE_OK source={document['source_commit']} "
            f"wheels={len(document['wheels'])}"
        )
    else:
        document = verify_manifest(args.wheelhouse, args.source_commit)
        # The complete verified requirements file identifies this exact wheel and digest.
        core = next(wheel for wheel in document["wheels"]
                    if wheel["name"].startswith("mojum_core-"))
        print(f"./{core['name']} --hash=sha256:{core['sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

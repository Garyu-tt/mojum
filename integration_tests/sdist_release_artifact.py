"""Stage and verify the source archives checked by the split wheel parity gate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tomllib


SCHEMA = "mojum.source-archives/1"
MANIFEST_NAME = "source-provenance.json"
CHECKSUM_NAME = "SHA256SUMS"
VERIFIER_NAME = "verify-source-archives.py"
MAX_MANIFEST_BYTES = 64 * 1024
EXPECTED_DISTRIBUTIONS = ("mojum-core", "mojum-aquarium")
_SOURCE_SHA = re.compile(r"[0-9a-f]{40}\Z", re.ASCII)
_DIGEST = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)
_VERSION = re.compile(r"[0-9][A-Za-z0-9.]*\Z", re.ASCII)


class SourceArtifactError(ValueError):
    """The source artifact does not match its claimed provenance."""


def _regular_file(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file():
        raise SourceArtifactError(f"{label} must be a regular file")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_source(source_commit: str, source_event: str) -> None:
    if _SOURCE_SHA.fullmatch(source_commit) is None:
        raise SourceArtifactError("source commit must be a lowercase 40-hex SHA")
    if source_event not in ("push", "pull_request"):
        raise SourceArtifactError(f"unexpected source event: {source_event}")


def check_checkout(repository: Path, source_commit: str, source_event: str) -> None:
    _validate_source(source_commit, source_event)
    actual_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repository, text=True
    ).strip()
    if source_commit != actual_commit:
        raise SourceArtifactError(
            f"expected checkout {source_commit}, got {actual_commit}"
        )


def committed_verifier(repository: Path, source_commit: str) -> bytes:
    """Return the verifier's unmodified bytes from the tested Git commit."""
    return subprocess.check_output(
        [
            "git",
            "show",
            f"{source_commit}:integration_tests/sdist_release_artifact.py",
        ],
        cwd=repository,
    )


def source_projects(repository: Path):
    for package, project_file in (
        ("core", "pyproject.toml"),
        ("aquarium", "plugins/aquarium/pyproject.toml"),
    ):
        project = tomllib.loads(
            (repository / project_file).read_text(encoding="utf-8")
        )["project"]
        distribution = project["name"]
        version = project["version"]
        filename = f"{distribution.replace('-', '_')}-{version}.tar.gz"
        yield package, distribution, version, filename


def archive_record(
    distribution: str,
    version: str,
    filename: str,
    path: Path,
) -> dict[str, object]:
    _regular_file(path, filename)
    size = path.stat().st_size
    if size <= 0:
        raise SourceArtifactError(f"{filename} must not be empty")
    return {
        "distribution": distribution,
        "version": version,
        "filename": filename,
        "size_bytes": size,
        "sha256": _sha256(path),
    }


def checksum_text(archives: list[dict[str, object]]) -> str:
    return "".join(
        f"{archive['sha256']}  {archive['filename']}\n" for archive in archives
    )


def _canonical_manifest(document: dict[str, object]) -> bytes:
    return (json.dumps(document, indent=2) + "\n").encode("ascii")


def _no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise SourceArtifactError(f"duplicate manifest key: {key}")
        result[key] = value
    return result


def _read_manifest(directory: Path) -> tuple[dict[str, object], bytes]:
    path = directory / MANIFEST_NAME
    _regular_file(path, MANIFEST_NAME)
    with path.open("rb") as stream:
        raw = stream.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise SourceArtifactError(f"{MANIFEST_NAME} exceeds the byte limit")
    try:
        document = json.loads(
            raw.decode("ascii", errors="strict"),
            object_pairs_hook=_no_duplicate_keys,
        )
    except SourceArtifactError:
        raise
    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise SourceArtifactError(
            f"{MANIFEST_NAME} is not valid canonical JSON"
        ) from exc
    if type(document) is not dict or raw != _canonical_manifest(document):
        raise SourceArtifactError(f"{MANIFEST_NAME} is not canonical")
    return document, raw


def _declared_archives(document: dict[str, object]) -> list[dict[str, object]]:
    if set(document) != {"schema", "source_commit", "source_event", "archives"}:
        raise SourceArtifactError("source provenance has unexpected fields")
    archives = document["archives"]
    if type(archives) is not list or len(archives) != len(EXPECTED_DISTRIBUTIONS):
        raise SourceArtifactError("expected exactly the Core and Aquarium archives")
    records = []
    for expected_distribution, record in zip(EXPECTED_DISTRIBUTIONS, archives):
        if type(record) is not dict or set(record) != {
            "distribution", "version", "filename", "size_bytes", "sha256"
        }:
            raise SourceArtifactError("source archive record has unexpected fields")
        distribution = record["distribution"]
        version = record["version"]
        filename = record["filename"]
        if distribution != expected_distribution:
            raise SourceArtifactError("source archive distributions are not canonical")
        if type(version) is not str or _VERSION.fullmatch(version) is None:
            raise SourceArtifactError("source archive version is invalid")
        expected_filename = f"{distribution.replace('-', '_')}-{version}.tar.gz"
        if filename != expected_filename:
            raise SourceArtifactError("source archive filename is not canonical")
        if type(record["size_bytes"]) is not int or record["size_bytes"] <= 0:
            raise SourceArtifactError("source archive size is invalid")
        if type(record["sha256"]) is not str or _DIGEST.fullmatch(record["sha256"]) is None:
            raise SourceArtifactError("source archive digest is invalid")
        records.append(record)
    return records


def stage(
    repository: Path,
    work: Path,
    destination: Path,
    source_commit: str,
    source_event: str,
) -> None:
    check_checkout(repository, source_commit, source_event)
    destination.mkdir(parents=True)
    archives = []
    for package, distribution, version, filename in source_projects(repository):
        tested = work / package / "sdist"
        expected = tested / filename
        if set(tested.glob("*.tar.gz")) != {expected} or not expected.is_file():
            raise SourceArtifactError(
                f"expected exactly the tested source archive {expected}"
            )
        target = destination / filename
        target.write_bytes(expected.read_bytes())
        record = archive_record(distribution, version, filename, target)
        archives.append(record)
        print(
            f"Staged {filename} from {source_commit}, "
            f"{record['size_bytes']} bytes, SHA-256 {record['sha256']}"
        )

    manifest = {
        "schema": SCHEMA,
        "source_commit": source_commit,
        "source_event": source_event,
        "archives": archives,
    }
    (destination / MANIFEST_NAME).write_bytes(_canonical_manifest(manifest))
    (destination / CHECKSUM_NAME).write_text(
        checksum_text(archives), encoding="ascii", newline=""
    )
    (destination / VERIFIER_NAME).write_bytes(
        committed_verifier(repository, source_commit)
    )


def verify_published(
    directory: Path,
    source_commit: str,
    source_event: str,
) -> dict[str, object]:
    """Verify a downloaded artifact without using a repository checkout."""
    _validate_source(source_commit, source_event)
    directory = Path(directory)
    if not directory.is_dir():
        raise SourceArtifactError("source artifact must be a directory")
    document, _ = _read_manifest(directory)
    declared = _declared_archives(document)
    if document["schema"] != SCHEMA:
        raise SourceArtifactError("source provenance schema is unsupported")
    if document["source_commit"] != source_commit:
        raise SourceArtifactError("source provenance commit does not match")
    if document["source_event"] != source_event:
        raise SourceArtifactError("source provenance event does not match")

    expected_names = {
        MANIFEST_NAME,
        CHECKSUM_NAME,
        VERIFIER_NAME,
        *(str(record["filename"]) for record in declared),
    }
    entries = list(directory.iterdir())
    if {entry.name for entry in entries} != expected_names:
        raise SourceArtifactError(
            f"expected exactly five source artifact files in {directory}"
        )
    for entry in entries:
        _regular_file(entry, entry.name)
        if entry.stat().st_size <= 0:
            raise SourceArtifactError(f"{entry.name} must not be empty")

    actual = [
        archive_record(
            str(record["distribution"]),
            str(record["version"]),
            str(record["filename"]),
            directory / str(record["filename"]),
        )
        for record in declared
    ]
    if actual != declared:
        raise SourceArtifactError("source archive payload does not match provenance")
    checksum = directory / CHECKSUM_NAME
    if checksum.read_bytes() != checksum_text(actual).encode("ascii"):
        raise SourceArtifactError("SHA256SUMS does not canonically cover both archives")
    return document


def artifact_digest(
    directory: Path,
    source_commit: str,
    source_event: str,
) -> str:
    """Return the provider digest for an already verified release directory."""
    document = verify_published(directory, source_commit, source_event)
    names = {
        MANIFEST_NAME,
        CHECKSUM_NAME,
        VERIFIER_NAME,
        *(str(record["filename"]) for record in document["archives"]),
    }
    rows = "".join(
        f"{_sha256(directory / name)}  {name}\n" for name in sorted(names)
    ).encode("ascii")
    return hashlib.sha256(rows).hexdigest()


def verify(
    repository: Path,
    directory: Path,
    source_commit: str,
    source_event: str,
) -> None:
    """Verify the artifact against the trusted checkout and its shipped helper."""
    check_checkout(repository, source_commit, source_event)
    document = verify_published(directory, source_commit, source_event)
    expected_projects = [
        (distribution, version, filename)
        for _, distribution, version, filename in source_projects(repository)
    ]
    declared_projects = [
        (record["distribution"], record["version"], record["filename"])
        for record in document["archives"]
    ]
    if declared_projects != expected_projects:
        raise SourceArtifactError(
            "source provenance does not match the checked-out project metadata"
        )
    if (directory / VERIFIER_NAME).read_bytes() != committed_verifier(
        repository, source_commit
    ):
        raise SourceArtifactError(
            "published source verifier differs from the checked-out revision"
        )


def _usage() -> str:
    return (
        "usage: sdist_release_artifact.py REPOSITORY SDIST_WORK NEW_DESTINATION "
        "SOURCE_COMMIT SOURCE_EVENT\n"
        "   or: sdist_release_artifact.py verify REPOSITORY DIRECTORY "
        "SOURCE_COMMIT SOURCE_EVENT\n"
        "   or: verify-source-archives.py verify-published DIRECTORY "
        "SOURCE_COMMIT SOURCE_EVENT\n"
        "   or: verify-source-archives.py digest DIRECTORY "
        "SOURCE_COMMIT SOURCE_EVENT"
    )


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "verify":
        verify(
            Path(sys.argv[2]).resolve(),
            Path(sys.argv[3]).resolve(),
            sys.argv[4],
            sys.argv[5],
        )
        print(
            f"Verified both source archives, provenance and verifier for {sys.argv[4]} "
            f"({sys.argv[5]})"
        )
    elif len(sys.argv) == 5 and sys.argv[1] == "verify-published":
        document = verify_published(
            Path(sys.argv[2]).resolve(), sys.argv[3], sys.argv[4]
        )
        print(
            f"SOURCE_ARCHIVES_OK source={document['source_commit']} "
            f"event={document['source_event']} archives={len(document['archives'])}"
        )
    elif len(sys.argv) == 5 and sys.argv[1] == "digest":
        print(
            artifact_digest(
                Path(sys.argv[2]).resolve(), sys.argv[3], sys.argv[4]
            )
        )
    elif len(sys.argv) == 6:
        stage(
            Path(sys.argv[1]).resolve(),
            Path(sys.argv[2]).resolve(),
            Path(sys.argv[3]).resolve(),
            sys.argv[4],
            sys.argv[5],
        )
    else:
        raise SystemExit(_usage())

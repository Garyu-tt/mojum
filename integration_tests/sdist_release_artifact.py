"""Stage and verify the source archives checked by the split wheel parity gate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tomllib


def check_checkout(repository: Path, source_commit: str, source_event: str) -> None:
    actual_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repository, text=True
    ).strip()
    if source_commit != actual_commit:
        raise ValueError(f"Expected checkout {source_commit}, got {actual_commit}")
    if source_event not in ("push", "pull_request"):
        raise ValueError(f"Unexpected source event: {source_event}")


def source_projects(repository: Path):
    for package, project_file in (
        ("core", "pyproject.toml"),
        ("aquarium", "plugins/aquarium/pyproject.toml"),
    ):
        project = tomllib.loads((repository / project_file).read_text(encoding="utf-8"))["project"]
        distribution = project["name"]
        version = project["version"]
        filename = f"{distribution.replace('-', '_')}-{version}.tar.gz"
        yield package, distribution, version, filename


def archive_record(distribution: str, version: str, filename: str, payload: bytes) -> dict:
    return {
        "distribution": distribution,
        "version": version,
        "filename": filename,
        "size_bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def checksum_text(archives: list[dict]) -> str:
    return "".join(f"{archive['sha256']}  {archive['filename']}\n" for archive in archives)


def stage(repository: Path, work: Path, destination: Path,
          source_commit: str, source_event: str) -> None:
    check_checkout(repository, source_commit, source_event)
    destination.mkdir(parents=True)
    archives = []
    for package, distribution, version, filename in source_projects(repository):
        tested = work / package / "sdist"
        expected = tested / filename
        if set(tested.glob("*.tar.gz")) != {expected} or not expected.is_file():
            raise ValueError(f"Expected exactly the tested source archive {expected}")
        payload = expected.read_bytes()
        (destination / filename).write_bytes(payload)
        record = archive_record(distribution, version, filename, payload)
        archives.append(record)
        print(f"Staged {filename} from {source_commit}, {len(payload)} bytes, SHA-256 {record['sha256']}")

    manifest = {
        "source_commit": source_commit,
        "source_event": source_event,
        "archives": archives,
    }
    (destination / "source-provenance.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (destination / "SHA256SUMS").write_text(
        checksum_text(archives),
        encoding="utf-8", newline="\n",
    )


def verify(repository: Path, directory: Path, source_commit: str, source_event: str) -> None:
    check_checkout(repository, source_commit, source_event)
    projects = list(source_projects(repository))
    expected_names = {filename for _, _, _, filename in projects} | {"SHA256SUMS", "source-provenance.json"}
    entries = list(directory.iterdir())
    if {entry.name for entry in entries} != expected_names or any(
        not entry.is_file() or entry.is_symlink() for entry in entries
    ):
        raise ValueError(f"Expected exactly four regular source artifact files in {directory}")
    archives = [
        archive_record(distribution, version, filename, (directory / filename).read_bytes())
        for _, distribution, version, filename in projects
    ]
    manifest = json.loads((directory / "source-provenance.json").read_text(encoding="utf-8"))
    if manifest != {"source_commit": source_commit, "source_event": source_event, "archives": archives}:
        raise ValueError("Downloaded source provenance does not match the checkout and archive bytes")
    if (directory / "SHA256SUMS").read_bytes() != checksum_text(archives).encode("utf-8"):
        raise ValueError("Downloaded SHA256SUMS does not match the archive bytes")
    print(f"Verified both source archives and provenance for {source_commit} ({source_event})")


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "verify":
        verify(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve(), sys.argv[4], sys.argv[5])
    elif len(sys.argv) == 6:
        stage(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(),
              Path(sys.argv[3]).resolve(), sys.argv[4], sys.argv[5])
    else:
        raise SystemExit("usage: sdist_release_artifact.py REPOSITORY SDIST_WORK NEW_DESTINATION SOURCE_COMMIT SOURCE_EVENT\n"
                         "   or: sdist_release_artifact.py verify REPOSITORY DIRECTORY SOURCE_COMMIT SOURCE_EVENT")

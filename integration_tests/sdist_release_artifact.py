"""Stage the source archives already checked by the split wheel parity gate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tomllib


def stage(repository: Path, work: Path, destination: Path,
          source_commit: str, source_event: str) -> None:
    actual_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repository, text=True
    ).strip()
    if source_commit != actual_commit:
        raise ValueError(f"Expected checkout {source_commit}, got {actual_commit}")
    if source_event not in ("push", "pull_request"):
        raise ValueError(f"Unexpected source event: {source_event}")

    destination.mkdir(parents=True)
    archives = []
    for package, project_file in (
        ("core", "pyproject.toml"),
        ("aquarium", "plugins/aquarium/pyproject.toml"),
    ):
        project = tomllib.loads((repository / project_file).read_text(encoding="utf-8"))["project"]
        distribution = project["name"]
        version = project["version"]
        filename = f"{distribution.replace('-', '_')}-{version}.tar.gz"
        tested = work / package / "sdist"
        expected = tested / filename
        if set(tested.glob("*.tar.gz")) != {expected} or not expected.is_file():
            raise ValueError(f"Expected exactly the tested source archive {expected}")
        payload = expected.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        (destination / filename).write_bytes(payload)
        archives.append({
            "distribution": distribution,
            "version": version,
            "filename": filename,
            "size_bytes": len(payload),
            "sha256": digest,
        })
        print(f"Staged {filename} from {source_commit}, {len(payload)} bytes, SHA-256 {digest}")

    manifest = {
        "source_commit": source_commit,
        "source_event": source_event,
        "archives": archives,
    }
    (destination / "source-provenance.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (destination / "SHA256SUMS").write_text(
        "".join(f"{archive['sha256']}  {archive['filename']}\n" for archive in archives),
        encoding="utf-8", newline="\n",
    )


if __name__ == "__main__":
    if len(sys.argv) != 6:
        raise SystemExit("usage: sdist_release_artifact.py REPOSITORY SDIST_WORK NEW_DESTINATION SOURCE_COMMIT SOURCE_EVENT")
    stage(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(),
          Path(sys.argv[3]).resolve(), sys.argv[4], sys.argv[5])

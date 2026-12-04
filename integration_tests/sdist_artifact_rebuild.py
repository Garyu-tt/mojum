"""Rebuild and verify the published Core and Aquarium source archives."""

from __future__ import annotations

import base64
import csv
from email import policy
from email.parser import BytesParser
import hashlib
import importlib.util
import io
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import zipfile


_ARTIFACT_PATH = Path(__file__).with_name("sdist_release_artifact.py")
_ARTIFACT_SPEC = importlib.util.spec_from_file_location(
    "_sdist_release_artifact_for_rebuild", _ARTIFACT_PATH
)
if _ARTIFACT_SPEC is None or _ARTIFACT_SPEC.loader is None:
    raise RuntimeError("cannot load source artifact verifier")
ARTIFACT = importlib.util.module_from_spec(_ARTIFACT_SPEC)
_ARTIFACT_SPEC.loader.exec_module(ARTIFACT)


PROJECTS = {
    "mojum-core": {
        "wheel_stem": "mojum_core",
        "license": "LICENSE",
        "canonical": {
            "mojum_compat/legacy_sim.py": "src/mojum_compat/legacy_sim.py",
            "mojum_core/executor.py": "src/mojum_core/executor.py",
            "mojum_compat/data/first_loop.json": (
                "src/mojum_compat/data/first_loop.json"
            ),
            "mojum_compat/data/vrm_pose_projector.mjs": (
                "src/mojum_compat/data/vrm_pose_projector.mjs"
            ),
        },
    },
    "mojum-aquarium": {
        "wheel_stem": "mojum_aquarium",
        "license": "plugins/aquarium/LICENSE",
        "canonical": {
            "mojum_aquarium/data/room_designer.html": (
                "plugins/aquarium/src/mojum_aquarium/data/room_designer.html"
            ),
            "mojum_aquarium/data/aquarium_trace_viewer.html": (
                "plugins/aquarium/src/mojum_aquarium/data/aquarium_trace_viewer.html"
            ),
            "mojum_aquarium/data/vrm_pose_projector.mjs": (
                "plugins/aquarium/src/mojum_aquarium/data/vrm_pose_projector.mjs"
            ),
        },
    },
}


class SourceRebuildError(ValueError):
    """The rebuilt wheels do not match the verified source release."""


def _committed_bytes(repository: Path, source_commit: str, path: str) -> bytes:
    return subprocess.check_output(
        ["git", "show", f"{source_commit}:{path}"], cwd=repository
    )


def _safe_member(name: str) -> None:
    path = PurePosixPath(name)
    if (
        not name
        or "\\" in name
        or path.is_absolute()
        or any(part in ("", ".", "..") for part in path.parts)
    ):
        raise SourceRebuildError(f"unsafe wheel member: {name!r}")


def _wheel_files(wheel: Path) -> dict[str, bytes]:
    if wheel.is_symlink() or not wheel.is_file():
        raise SourceRebuildError(f"wheel must be a regular file: {wheel.name}")
    files: dict[str, bytes] = {}
    with zipfile.ZipFile(wheel) as archive:
        for entry in archive.infolist():
            _safe_member(entry.filename.rstrip("/"))
            mode = entry.external_attr >> 16
            if mode and stat.S_ISLNK(mode):
                raise SourceRebuildError(
                    f"wheel contains a symbolic link: {entry.filename}"
                )
            if entry.is_dir():
                continue
            if entry.filename in files:
                raise SourceRebuildError(
                    f"wheel contains a duplicate member: {entry.filename}"
                )
            files[entry.filename] = archive.read(entry)
    return files


def _verify_record(files: dict[str, bytes], record_name: str) -> None:
    try:
        rows = list(csv.reader(io.StringIO(files[record_name].decode("utf-8"))))
    except (UnicodeError, csv.Error) as exc:
        raise SourceRebuildError("wheel RECORD is invalid") from exc
    if any(len(row) != 3 for row in rows):
        raise SourceRebuildError("wheel RECORD rows must have three fields")
    recorded = [row[0] for row in rows]
    if len(recorded) != len(set(recorded)) or set(recorded) != set(files):
        raise SourceRebuildError("wheel RECORD does not cover every member exactly once")
    for name, encoded_hash, encoded_size in rows:
        _safe_member(name)
        if name == record_name:
            if encoded_hash or encoded_size:
                raise SourceRebuildError("wheel RECORD must not hash itself")
            continue
        expected_hash = base64.urlsafe_b64encode(
            hashlib.sha256(files[name]).digest()
        ).rstrip(b"=").decode("ascii")
        if encoded_hash != f"sha256={expected_hash}":
            raise SourceRebuildError(f"wheel RECORD hash differs for {name}")
        if encoded_size != str(len(files[name])):
            raise SourceRebuildError(f"wheel RECORD size differs for {name}")


def _only_member(files: dict[str, bytes], suffix: str) -> str:
    names = [name for name in files if name.endswith(suffix)]
    if len(names) != 1:
        raise SourceRebuildError(f"wheel must contain exactly one {suffix}")
    return names[0]


def _verify_wheel(
    repository: Path,
    wheel: Path,
    record: dict[str, object],
    source_commit: str,
) -> None:
    distribution = str(record["distribution"])
    version = str(record["version"])
    project = PROJECTS.get(distribution)
    if project is None:
        raise SourceRebuildError(f"unexpected distribution: {distribution}")
    expected_name = f"{project['wheel_stem']}-{version}-py3-none-any.whl"
    if wheel.name != expected_name:
        raise SourceRebuildError(
            f"expected rebuilt wheel {expected_name}, got {wheel.name}"
        )

    files = _wheel_files(wheel)
    metadata_name = _only_member(files, ".dist-info/METADATA")
    wheel_metadata_name = _only_member(files, ".dist-info/WHEEL")
    record_name = _only_member(files, ".dist-info/RECORD")
    dist_info = metadata_name.removesuffix("/METADATA")
    if wheel_metadata_name != f"{dist_info}/WHEEL" or record_name != f"{dist_info}/RECORD":
        raise SourceRebuildError("wheel metadata directories do not match")
    _verify_record(files, record_name)

    metadata = BytesParser(policy=policy.default).parsebytes(files[metadata_name])
    if metadata["Name"] != distribution or metadata["Version"] != version:
        raise SourceRebuildError("wheel project metadata does not match provenance")
    wheel_metadata = BytesParser(policy=policy.default).parsebytes(
        files[wheel_metadata_name]
    )
    if wheel_metadata["Root-Is-Purelib"] != "true" or "py3-none-any" not in (
        wheel_metadata.get_all("Tag") or []
    ):
        raise SourceRebuildError("wheel is not the expected portable pure-Python build")

    license_name = f"{dist_info}/licenses/LICENSE"
    expected_license = _committed_bytes(
        repository, source_commit, str(project["license"])
    )
    if files.get(license_name) != expected_license:
        raise SourceRebuildError("wheel license differs from the committed source")
    canonical = project["canonical"]
    assert isinstance(canonical, dict)
    for member, source_path in canonical.items():
        if files.get(member) != _committed_bytes(
            repository, source_commit, str(source_path)
        ):
            raise SourceRebuildError(
                f"wheel payload differs from the committed source: {member}"
            )


def verify_wheel_directory(
    repository: Path,
    directory: Path,
    source_commit: str,
    records: list[dict[str, object]],
) -> list[Path]:
    expected_names = {
        f"{PROJECTS[str(record['distribution'])]['wheel_stem']}-"
        f"{record['version']}-py3-none-any.whl"
        for record in records
    }
    entries = list(directory.iterdir())
    if {entry.name for entry in entries} != expected_names:
        raise SourceRebuildError(
            f"expected exactly the rebuilt Core and Aquarium wheels, got "
            f"{sorted(entry.name for entry in entries)}"
        )
    by_name = {entry.name: entry for entry in entries}
    wheels = []
    for record in records:
        project = PROJECTS[str(record["distribution"])]
        wheel = by_name[
            f"{project['wheel_stem']}-{record['version']}-py3-none-any.whl"
        ]
        _verify_wheel(repository, wheel, record, source_commit)
        wheels.append(wheel)
    return wheels


def rebuild(
    repository: Path,
    artifact_directory: Path,
    wheel_directory: Path,
    source_commit: str,
    source_event: str,
) -> list[Path]:
    repository = repository.resolve()
    artifact_directory = artifact_directory.resolve()
    wheel_directory = wheel_directory.resolve()
    actual_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repository, text=True
    ).strip()
    if actual_commit != source_commit:
        raise SourceRebuildError(
            f"expected checkout {source_commit}, got {actual_commit}"
        )
    document = ARTIFACT.verify_published(
        artifact_directory, source_commit, source_event
    )
    if wheel_directory.exists():
        raise SourceRebuildError("wheel destination must not already exist")
    wheel_directory.mkdir(parents=True)
    for record in document["archives"]:
        archive = artifact_directory / str(record["filename"])
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-m",
                "pip",
                "--disable-pip-version-check",
                "wheel",
                "--no-index",
                "--no-deps",
                "--no-build-isolation",
                "--no-cache-dir",
                "--wheel-dir",
                os.fspath(wheel_directory),
                os.fspath(archive),
            ],
            cwd=artifact_directory,
            check=True,
        )
    wheels = verify_wheel_directory(
        repository, wheel_directory, source_commit, document["archives"]
    )
    for wheel in wheels:
        print(f"SOURCE_REBUILD_OK wheel={wheel.name} bytes={wheel.stat().st_size}")
    return wheels


def _usage() -> str:
    return (
        "usage: sdist_artifact_rebuild.py REPOSITORY ARTIFACT_DIRECTORY "
        "NEW_WHEEL_DIRECTORY SOURCE_COMMIT SOURCE_EVENT"
    )


if __name__ == "__main__":
    if len(sys.argv) != 6:
        raise SystemExit(_usage())
    rebuild(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        Path(sys.argv[3]),
        sys.argv[4],
        sys.argv[5],
    )

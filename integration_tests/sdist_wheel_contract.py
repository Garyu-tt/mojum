"""Verify the Core and Aquarium source distributions rebuild the same wheels."""

from __future__ import annotations

from email import policy
from email.parser import BytesParser
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import tomllib
import zipfile


# These packaged files have explicit byte-preserving .gitattributes rules.
# Compare to the committed blobs so two equally converted wheels cannot pass.
CORE_CANONICAL_MEMBERS = (
    "mojum_compat/legacy_sim.py",
    "mojum_core/executor.py",
    "mojum_compat/data/first_loop.json",
    "mojum_compat/data/vrm_pose_projector.mjs",
)
AQUARIUM_CANONICAL_MEMBERS = (
    "mojum_aquarium/data/room_designer.html",
    "mojum_aquarium/data/aquarium_trace_viewer.html",
    "mojum_aquarium/data/vrm_pose_projector.mjs",
)


def copy_checkout(repository: Path, destination: Path) -> None:
    tracked = subprocess.check_output(
        ["git", "ls-files", "-z"], cwd=repository
    ).split(b"\0")
    for entry in tracked:
        if entry:
            path = Path(os.fsdecode(entry))
            target = destination / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(repository / path, target)


def canonical_payload(repository: Path, package: Path,
                      members: tuple[str, ...]) -> dict[str, bytes]:
    payload = {}
    for member in members:
        path = package / "src" / member
        committed = subprocess.check_output(
            ["git", "show", f"HEAD:{path.as_posix()}"], cwd=repository
        )
        if (repository / path).read_bytes() != committed:
            raise ValueError(f"Checkout bytes differ from committed blob: {path}")
        payload[member] = committed
    return payload


def only_file(directory: Path, pattern: str) -> Path:
    files = list(directory.glob(pattern))
    if len(files) != 1:
        raise ValueError(f"Expected exactly one {pattern} in {directory}, got {files}")
    return files[0]


def build_sdist(source: Path, destination: Path) -> Path:
    destination.mkdir()
    subprocess.run(
        [sys.executable, "-I", "-c",
         "import sys; from setuptools.build_meta import build_sdist; "
         "build_sdist(sys.argv[1])", str(destination)],
        cwd=source, check=True,
    )
    return only_file(destination, "*.tar.gz")


def verify_project_metadata(raw: bytes, artifact_name: str, source: Path, project: dict) -> None:
    metadata = BytesParser(policy=policy.default).parsebytes(raw)
    description = metadata.get_payload(decode=True)
    if metadata["Name"] != project["name"] or not description or not description.strip():
        raise ValueError(f"{artifact_name} has missing or incorrect project description")
    expected_description = (source / project["readme"]).read_text(encoding="utf-8")
    actual_description = description.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    if (metadata["Description-Content-Type"] != "text/markdown"
            or actual_description != expected_description):
        raise ValueError(f"{artifact_name} description differs from declared Markdown readme")
    expected_urls = sorted(f"{label}, {url}" for label, url in project["urls"].items())
    if sorted(metadata.get_all("Project-URL", [])) != expected_urls:
        raise ValueError(f"{artifact_name} Project-URL metadata differs from pyproject.toml")


def verify_sdist(archive: Path, source: Path, project: dict) -> None:
    with tarfile.open(archive, "r:gz") as tar:
        members = {PurePosixPath(member.name): member for member in tar.getmembers()}
        roots = {path.parts[0] for path in members}
        if len(roots) != 1:
            raise ValueError(f"Expected one package root in {archive.name}")
        files = {
            PurePosixPath(*path.parts[1:]): member
            for path, member in members.items() if member.isfile()
        }
        build_inputs = {"README.md", project["readme"], "LICENSE", "pyproject.toml", "MANIFEST.in"}
        required = {PurePosixPath(name) for name in build_inputs | {"PKG-INFO"}}
        if missing := required - files.keys():
            raise ValueError(f"{archive.name} is missing {sorted(missing)}")
        if any("tests" in path.parts[1:] for path in members):
            raise ValueError(f"{archive.name} includes checkout-only tests")
        if not any(path.parts[0] == "src" and path.suffix == ".py" for path in files):
            raise ValueError(f"{archive.name} contains no Python package source")
        for name in sorted(build_inputs):
            with tar.extractfile(files[PurePosixPath(name)]) as stream:
                if stream.read() != (source / name).read_bytes():
                    raise ValueError(f"{archive.name} changed {name}")
        with tar.extractfile(files[PurePosixPath("PKG-INFO")]) as stream:
            verify_project_metadata(stream.read(), archive.name, source, project)


def build_wheel(source: Path, destination: Path) -> Path:
    destination.mkdir()
    subprocess.run(
        [sys.executable, "-I", "-m", "pip", "wheel", "--no-index", "--no-deps",
         "--no-build-isolation", "--no-cache-dir", "--wheel-dir", str(destination), str(source)],
        check=True,
    )
    return only_file(destination, "*.whl")


def wheel_payload(wheel: Path, source: Path, project: dict) -> dict[str, bytes]:
    with zipfile.ZipFile(wheel) as archive:
        names = [entry.filename for entry in archive.infolist() if not entry.is_dir()]
        if len(set(names)) != len(names):
            raise ValueError(f"{wheel.name} contains duplicate members")
        records = [name for name in names if name.endswith(".dist-info/RECORD")]
        if len(records) != 1:
            raise ValueError(f"{wheel.name} has no unique wheel RECORD")
        payload = {name: archive.read(name) for name in names if name != records[0]}

    dist_info = records[0].removesuffix("/RECORD")
    verify_project_metadata(payload[f"{dist_info}/METADATA"], wheel.name, source, project)
    if payload.get(f"{dist_info}/licenses/LICENSE") != (source / "LICENSE").read_bytes():
        raise ValueError(f"{wheel.name} does not contain its declared license text")
    return payload


def verify_package(source: Path, work: Path, canonical: dict[str, bytes]) -> None:
    project = tomllib.loads((source / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    name = project["name"]
    work.mkdir()
    direct_source = work / "direct-source"
    sdist_source = work / "sdist-source"
    shutil.copytree(source, direct_source)
    shutil.copytree(source, sdist_source)

    direct = build_wheel(direct_source, work / "direct-wheel")
    sdist = build_sdist(sdist_source, work / "sdist")
    verify_sdist(sdist, source, project)
    rebuilt = build_wheel(sdist, work / "rebuilt-wheel")

    direct_payload = wheel_payload(direct, source, project)
    rebuilt_payload = wheel_payload(rebuilt, source, project)
    for wheel, payload in ((direct, direct_payload), (rebuilt, rebuilt_payload)):
        for member, committed in canonical.items():
            if payload.get(member) != committed:
                raise ValueError(f"{wheel.parent.name}/{wheel.name} differs from committed blob: {member}")
    if direct.name != rebuilt.name:
        raise ValueError(f"Wheel names differ: {direct.name}, {rebuilt.name}")
    if direct_payload != rebuilt_payload:
        missing = direct_payload.keys() - rebuilt_payload.keys()
        added = rebuilt_payload.keys() - direct_payload.keys()
        changed = sorted(name for name in direct_payload.keys() & rebuilt_payload.keys()
                         if direct_payload[name] != rebuilt_payload[name])
        raise ValueError(f"{name} wheel payload differs: missing={sorted(missing)}, "
                         f"added={sorted(added)}, changed={changed}")
    print(f"{name}: complete source distribution, {len(direct_payload)} equal wheel members")
    print(f"{name}: {len(canonical)} canonical Git members in direct and rebuilt wheels")
    print(f"{name}: declared Markdown and Project-URL metadata verified in sdist and both wheels")


def main(repository: Path, work: Path) -> None:
    aquarium = Path("plugins/aquarium")
    core_canonical = canonical_payload(repository, Path("."), CORE_CANONICAL_MEMBERS)
    aquarium_canonical = canonical_payload(repository, aquarium, AQUARIUM_CANONICAL_MEMBERS)
    work.mkdir(parents=True)
    snapshot = work / "checkout"
    copy_checkout(repository, snapshot)
    verify_package(snapshot, work / "core", core_canonical)
    verify_package(snapshot / aquarium, work / "aquarium", aquarium_canonical)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: sdist_wheel_contract.py REPOSITORY NEW_WORK_DIRECTORY")
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())

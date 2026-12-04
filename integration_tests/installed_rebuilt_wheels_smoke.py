"""Install the verified rebuilt wheels with the pinned provider in a fresh venv."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib


PROVIDER_COMMIT = "5d8848103f3e3f11ea6735afb70209b4bce83212"


def project_identity(project_file: Path) -> tuple[str, str]:
    project = tomllib.loads(project_file.read_text(encoding="utf-8"))["project"]
    return project["name"], project["version"]


def wheel_name(identity: tuple[str, str]) -> str:
    name, version = identity
    return f"{name.replace('-', '_')}-{version}-py3-none-any.whl"


def check_inventory(directory: Path, expected: set[str]) -> None:
    entries = list(directory.iterdir())
    if {entry.name for entry in entries} != expected or any(
        entry.is_symlink() or not entry.is_file() for entry in entries
    ):
        raise ValueError(f"unexpected wheel inventory in {directory}")


def install_rebuilt_wheels(
    repository: Path, rebuilt: Path, provider: Path, work: Path
) -> None:
    repository, rebuilt, provider, work = (
        path.resolve() for path in (repository, rebuilt, provider, work)
    )
    actual_provider = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=provider, text=True
    ).strip()
    if actual_provider != PROVIDER_COMMIT:
        raise ValueError(f"expected provider {PROVIDER_COMMIT}, got {actual_provider}")
    if subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all"], cwd=provider
    ):
        raise ValueError("provider checkout must be clean before the wheel build")

    projects = (
        repository / "pyproject.toml",
        repository / "plugins/aquarium/pyproject.toml",
    )
    identities = [project_identity(project) for project in projects]
    provider_identity = project_identity(provider / "pyproject.toml")
    expected_rebuilt = {wheel_name(identity) for identity in identities}
    check_inventory(rebuilt, expected_rebuilt)
    original_bytes = {name: (rebuilt / name).read_bytes() for name in expected_rebuilt}

    work.mkdir(parents=True)
    wheelhouse = work / "wheelhouse"
    wheelhouse.mkdir()
    independent_cwd = work / "run"
    independent_cwd.mkdir()
    for name in expected_rebuilt:
        shutil.copyfile(rebuilt / name, wheelhouse / name)

    environment = {
        key: value for key, value in os.environ.items()
        if key.upper() not in {"PYTHONHOME", "PYTHONPATH"}
    }
    subprocess.run(
        [sys.executable, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
         "wheel", "--no-index", "--no-deps", "--no-build-isolation", "--no-cache-dir",
         "--wheel-dir", str(wheelhouse), str(provider)],
        cwd=independent_cwd, env=environment, check=True,
    )
    expected_all = expected_rebuilt | {wheel_name(provider_identity)}
    check_inventory(wheelhouse, expected_all)
    for name, content in original_bytes.items():
        if (wheelhouse / name).read_bytes() != content:
            raise ValueError(f"rebuilt wheel copy differs from validated wheel: {name}")

    venv = work / "venv"
    subprocess.run([sys.executable, "-I", "-m", "venv", str(venv)],
                   cwd=independent_cwd, env=environment, check=True)
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    pip = [str(python), "-I", "-m", "pip", "--isolated", "--disable-pip-version-check"]
    # Install only Aquarium explicitly. The resolver must install its two pinned dependencies.
    subprocess.run(
        [*pip, "install", "--no-index", "--no-cache-dir", "--find-links", str(wheelhouse),
         "mojum-aquarium"],
        cwd=independent_cwd, env=environment, check=True,
    )
    subprocess.run([*pip, "check"], cwd=independent_cwd, env=environment, check=True)
    subprocess.run(
        [str(python), "-I", "-c",
         "from importlib.metadata import version; import sys; "
         "expected = dict(zip(sys.argv[1::2], sys.argv[2::2])); "
         "actual = {name: version(name) for name in expected}; "
         "assert actual == expected, (actual, expected)",
         *(value for identity in (*identities, provider_identity) for value in identity)],
        cwd=independent_cwd, env=environment, check=True,
    )
    smoke = repository / "integration_tests/installed_console_entrypoints_smoke.py"
    for project in projects:
        subprocess.run([str(python), "-I", str(smoke), str(project)],
                       cwd=independent_cwd, env=environment, check=True)

    check_inventory(rebuilt, expected_rebuilt)
    check_inventory(wheelhouse, expected_all)
    for name, content in original_bytes.items():
        if (
            (rebuilt / name).read_bytes() != content
            or (wheelhouse / name).read_bytes() != content
        ):
            raise ValueError(f"validated rebuilt wheel changed during installation: {name}")
    print(f"INSTALLED_REBUILT_WHEELS_OK provider={PROVIDER_COMMIT} distributions=3")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(
            "usage: installed_rebuilt_wheels_smoke.py REPOSITORY REBUILT_WHEELS "
            "PROVIDER NEW_WORK_DIRECTORY"
        )
    install_rebuilt_wheels(*(Path(argument) for argument in sys.argv[1:]))

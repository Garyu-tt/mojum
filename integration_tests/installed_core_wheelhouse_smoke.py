"""Install just Mojum Core from the verified published wheelhouse."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tomllib


def install_core(repository: Path, wheelhouse: Path, source: str, work: Path) -> None:
    repository, wheelhouse, work = (path.resolve() for path in (repository, wheelhouse, work))
    actual = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repository, text=True
    ).strip()
    if actual != source:
        raise ValueError(f"expected checkout {source}, got {actual}")
    trusted = repository / "integration_tests/wheelhouse_provenance.py"
    shipped = wheelhouse / "verify-wheelhouse.py"
    committed = subprocess.check_output(
        ["git", "show", f"{source}:integration_tests/wheelhouse_provenance.py"],
        cwd=repository,
    )
    if shipped.read_bytes() != committed:
        raise ValueError("published wheelhouse verifier differs from committed source")
    subprocess.run(
        [sys.executable, "-I", str(trusted), "verify", str(wheelhouse), source],
        check=True,
    )
    requirement = subprocess.check_output(
        [sys.executable, "-I", str(shipped), "core-requirements", ".", source],
        cwd=wheelhouse, encoding="ascii",
    )
    original = (wheelhouse / "requirements.txt").read_text(encoding="ascii")
    core_lines = [line for line in original.splitlines(keepends=True)
                  if line.startswith("./mojum_core-")]
    if len(core_lines) != 1 or requirement != core_lines[0]:
        raise ValueError("Core requirement differs from the verified requirements.txt")

    if work.is_relative_to(wheelhouse) or work.is_relative_to(repository):
        raise ValueError("fresh work directory must be outside the wheelhouse and checkout")
    work.mkdir(parents=True)
    requirements = work / "core-requirements.txt"
    requirements.write_text(requirement, encoding="ascii", newline="")
    venv = work / "venv"
    environment = {
        key: value for key, value in os.environ.items()
        if key.upper() not in {"PYTHONHOME", "PYTHONPATH"}
    }
    subprocess.run(
        [sys.executable, "-I", "-m", "venv", str(venv)],
        cwd=work, env=environment, check=True,
    )
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    pip = [str(python), "-I", "-m", "pip", "--isolated", "--disable-pip-version-check"]
    subprocess.run(
        [*pip, "install", "--no-index", "--no-deps", "--no-cache-dir", "--require-hashes",
         "-r", str(requirements)],
        cwd=wheelhouse, env=environment, check=True,
    )
    subprocess.run([*pip, "check"], cwd=work, env=environment, check=True)

    project = repository / "pyproject.toml"
    version = tomllib.loads(project.read_text(encoding="utf-8"))["project"]["version"]
    subprocess.run(
        [str(python), "-I", "-c",
         "from importlib.metadata import distribution, distributions; import sys; "
         "assert distribution('mojum-core').version == sys.argv[1]; "
         "assert {dist.metadata['Name'].lower() for dist in distributions()}.isdisjoint("
         "{'mojum-aquarium', 'mojum-genesis-ledger'})", version],
        cwd=work, env=environment, check=True,
    )
    subprocess.run(
        [str(python), "-I", str(repository / "integration_tests/installed_console_entrypoints_smoke.py"),
         str(project)],
        cwd=work, env=environment, check=True,
    )
    print(f"INSTALLED_CORE_WHEELHOUSE_OK source={source} version={version} distributions=1")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(
            "usage: installed_core_wheelhouse_smoke.py REPOSITORY WHEELHOUSE SOURCE_COMMIT NEW_WORK_DIRECTORY"
        )
    install_core(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]))

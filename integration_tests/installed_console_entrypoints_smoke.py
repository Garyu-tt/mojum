"""Verify every console script published by an installed Mojum Core wheel."""

from __future__ import annotations

import importlib.metadata
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: installed_console_entrypoints_smoke.py PYPROJECT")

    project_file = Path(sys.argv[1]).resolve()
    project = tomllib.loads(project_file.read_text(encoding="utf-8"))
    distribution_name = project["project"]["name"]
    expected = project["project"]["scripts"]

    distribution = importlib.metadata.distribution(distribution_name)
    installed = {
        entry.name: entry.value
        for entry in distribution.entry_points
        if entry.group == "console_scripts"
    }
    if installed != expected:
        raise RuntimeError(
            f"installed {distribution_name} console scripts differ from pyproject.toml: "
            f"installed={installed!r} expected={expected!r}"
        )

    clean_environment = {
        key: value
        for key, value in os.environ.items()
        if key.upper() not in {"PYTHONHOME", "PYTHONPATH"}
    }
    scripts_directory = str(Path(sys.executable).parent)

    with tempfile.TemporaryDirectory(prefix="mojum console entrypoints ") as folder:
        work = Path(folder)
        for name, entry in sorted(installed.items()):
            executable = shutil.which(name, path=scripts_directory)
            if executable is None:
                raise RuntimeError(f"installed console executable is missing: {name}")
            result = subprocess.run(
                [executable, "--help"],
                cwd=work,
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=clean_environment,
                timeout=15,
            )
            if result.returncode != 0 or result.stderr:
                raise RuntimeError(
                    f"installed console help failed for {name} ({entry}): "
                    f"returncode={result.returncode} stderr={result.stderr!r}"
                )
            if "usage:" not in result.stdout.lower():
                raise RuntimeError(f"installed console help has no usage for {name}")

        if list(work.iterdir()):
            raise RuntimeError("installed console help wrote to its working directory")

    print(
        f"INSTALLED_CONSOLE_ENTRYPOINTS_OK "
        f"distribution={distribution_name} commands={len(installed)}"
    )


if __name__ == "__main__":
    main()

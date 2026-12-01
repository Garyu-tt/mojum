"""Exercise the installed launcher and its SQLite state outside the checkout."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import venv


def run(*command, cwd):
    return subprocess.run(
        [str(arg) for arg in command], cwd=cwd, check=True, timeout=240,
    )


def checkpoint(launcher, workspace, journal, ticks, *options):
    env = {key: value for key, value in os.environ.items()
           if key.upper() not in {"PYTHONHOME", "PYTHONPATH"}}
    result = subprocess.run(
        [str(launcher), "--db", str(journal), "--ticks", str(ticks), *options],
        cwd=workspace, capture_output=True, text=True,
        encoding="utf-8", env=env, timeout=60,
    )
    if result.returncode:
        raise RuntimeError(
            f"Installed Aquarium exited {result.returncode}: {result.stderr.strip()}"
        )
    return json.loads(result.stdout)


def main():
    checkout = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="mojum-ci-") as folder:
        work = Path(folder)
        wheels = work / "wheels"
        wheels.mkdir()
        run(sys.executable, "-I", "-m", "pip", "wheel", "--no-deps",
            "--wheel-dir", wheels, checkout, checkout / "genesis-provider",
            checkout / "plugins" / "aquarium", cwd=work)
        manifest = wheels / "requirements.txt"
        packages = sorted(wheels.glob("*.whl"))
        if len(packages) != 3:
            raise RuntimeError(f"Expected the three V2 wheels, found {packages}")
        manifest.write_text("".join(
            f"./{wheel.name} --hash=sha256:{hashlib.sha256(wheel.read_bytes()).hexdigest()}\n"
            for wheel in packages
        ), encoding="ascii")

        habitat = work / "habitat"
        venv.EnvBuilder(with_pip=True).create(habitat)
        scripts = habitat / ("Scripts" if os.name == "nt" else "bin")
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        launcher = scripts / ("mojum-aquarium.exe" if os.name == "nt" else "mojum-aquarium")
        run(python, "-I", "-m", "pip", "install", "--no-index",
            "--require-hashes", "-r", manifest, cwd=wheels)
        run(python, "-I", "-m", "pip", "check", cwd=work)

        journal = work / "cold restart \u0436.sqlite3"
        first = checkpoint(launcher, work, journal, 2)
        if not journal.is_file() or (first["tick"], first["stored_events"]) != (2, 3):
            raise RuntimeError("The installed launcher did not write the expected first checkpoint")
        resumed = checkpoint(launcher, work, journal, 3, "--expected-head", first["journal_head"])
        direct = checkpoint(launcher, work, work / "continuity control.sqlite3", 5)
        if (resumed["tick"], resumed["stored_events"]) != (5, 6) or resumed != direct:
            raise RuntimeError("Cold restart did not match a fresh uninterrupted five-tick run")
        if checkpoint(launcher, work, journal, 0, "--expected-head", resumed["journal_head"]) != resumed:
            raise RuntimeError("Zero-tick reopen changed the expected checkpoint")
        print(f"INSTALLED_AQUARIUM_RESTART_OK os={os.name} ticks=5 events=6")

        # Exercise the installed transfer's platform-specific publication
        # path with short synthetic v2B journals, without external fixtures.
        transfer_tests = checkout / "plugins" / "aquarium" / "tests" / "test_v2a_v2b_migration.py"
        run(python, "-I", transfer_tests, "-v",
            "TransferDestinationSidecarTests.test_clean_destination_still_reopens_at_the_reported_head",
            "TransferDestinationSidecarTests.test_frame_budget_rejects_before_opening_the_source_for_replay",
            cwd=work)
        print(f"INSTALLED_AQUARIUM_TRANSFER_OK os={os.name} cases=2")


if __name__ == "__main__":
    main()

"""Exercise the installed launcher and its SQLite state outside the checkout."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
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


def build_wheelhouse(checkout, work):
    wheels = work / "wheels"
    wheels.mkdir()
    run(sys.executable, "-I", "-m", "pip", "wheel", "--no-deps",
        "--wheel-dir", wheels, checkout, checkout / "genesis-provider",
        checkout / "plugins" / "aquarium", cwd=work)
    manifest = wheels / "requirements.txt"
    manifest.write_text("".join(
        f"./{wheel.name} --hash=sha256:{hashlib.sha256(wheel.read_bytes()).hexdigest()}\n"
        for wheel in sorted(wheels.glob("*.whl"))
    ), encoding="ascii")
    return wheels


def validate_wheelhouse(wheels):
    packages = sorted(p.name for p in wheels.glob("*.whl") if p.is_file())
    expected = ("mojum_aquarium-", "mojum_core-", "mojum_genesis_ledger-")
    if len(packages) != len(expected) or not all(
            any(name.startswith(prefix) for name in packages) for prefix in expected):
        raise RuntimeError(f"Expected the three V2 wheels, found {packages}")
    manifest = wheels / "requirements.txt"
    names = []
    for line in manifest.read_text(encoding="ascii").splitlines():
        entry = re.fullmatch(r"\./([A-Za-z0-9_.+-]+\.whl) --hash=sha256:[0-9a-f]{64}", line)
        if not entry:
            raise RuntimeError("Wheelhouse manifest must use local wheel names and SHA-256 hashes")
        names.append(entry.group(1))
    if sorted(names) != packages:
        raise RuntimeError("Wheelhouse manifest does not name exactly the three supplied wheels")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheelhouse", type=Path, help="Use an existing hashed artifact without rebuilding")
    options = parser.parse_args()
    checkout = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="mojum-ci-") as folder:
        work = Path(folder)
        wheels = (options.wheelhouse.resolve() if options.wheelhouse is not None
                  else build_wheelhouse(checkout, work))
        manifest = validate_wheelhouse(wheels)
        input_kind = "artifact" if options.wheelhouse is not None else "local-build"
        print(f"INSTALLED_AQUARIUM_WHEELHOUSE source={input_kind} os={os.name} wheels=3", flush=True)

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

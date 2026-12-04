"""Compare the installed Noosphere demo against the frozen V1 fixture receipt."""

from importlib.metadata import distribution
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import tempfile


# Produced by examples/noosphere_demo.py on frozen V1 commit 074b14c.
EXPECTED = {
    "status": "MOJUM_NOOSPHERE_R01_SYNTHETIC_FIXTURE",
    "persistent_reopen": True,
    "record_count": 12,
    "head_sha256": "8a0e960bb8bdd56b4bd98f273f5516d6c6535443922885c0708a664f6134f8f0",
    "dataset_sha256": "c1166619b1bf4e0929c8e4c4aa5fa4805960f378e0e9ebcca96aaad85d51adaf",
    "offline": True,
    "neural_model_connected": False,
    "encrypted": False,
    "replicated": False,
}


def main():
    entries = {entry.name: entry.value for entry in distribution("mojum-core").entry_points
               if entry.group == "console_scripts"}
    assert entries["mojum-noosphere-demo"] == "mojum_compat.noosphere_demo:main"
    suffix = ".exe" if os.name == "nt" else ""
    launcher = Path(sysconfig.get_path("scripts")) / ("mojum-noosphere-demo" + suffix)
    module = [sys.executable, "-I", "-m", "mojum_compat.noosphere_demo"]

    with tempfile.TemporaryDirectory(prefix="noosphere-demo ж ") as folder:
        work = Path(folder)
        env = {key: value for key, value in os.environ.items()
               if key.upper() not in {"PYTHONPATH", "PYTHONHOME", "TMPDIR", "TMP", "TEMP"}}
        env.update(PYTHONNOUSERSITE="1", PYTHONUTF8="1", TMPDIR=str(work), TMP=str(work), TEMP=str(work))

        def invoke(command):
            return subprocess.run(command, cwd=work, env=env, capture_output=True,
                                  encoding="utf-8", timeout=60)

        outputs = []
        for command in ([str(launcher)], module, [str(launcher)]):
            result = invoke(command)
            assert result.returncode == 0 and not result.stderr, result
            assert json.loads(result.stdout) == EXPECTED
            assert not list(work.iterdir())
            outputs.append(result.stdout)
        assert outputs[0] == outputs[1] == outputs[2]

        rejected = invoke([str(launcher), "unexpected-input"])
        assert rejected.returncode == 2 and not rejected.stdout, rejected
        assert not list(work.iterdir())

    print(f"INSTALLED_CORE_NOOSPHERE_DEMO_OK os={os.name} records=12")


if __name__ == "__main__":
    main()

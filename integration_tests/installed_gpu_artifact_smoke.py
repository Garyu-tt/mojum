"""Exercise the installed GPU artifact verifier without a model or GPU."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import hashlib
from importlib.metadata import distribution
import io
import json
from pathlib import Path
import tempfile

from mojum_compat import gpu_legion_artifact as artifact


def main() -> None:
    entry, = [
        item
        for item in distribution("mojum-core").entry_points
        if item.group == "console_scripts" and item.name == "mojum-gpu-artifact"
    ]
    installed_main = entry.load()
    assert installed_main is artifact.main

    data = b"GGUF" + bytes(range(64))
    digest = hashlib.sha256(data).hexdigest()
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
        model = Path(temp) / "fixture.gguf"
        model.write_bytes(data)
        original = model.read_bytes()

        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = installed_main(
                ["--file", str(model), "--sha256", digest, "--bytes", str(len(data))]
            )
        assert status == 0 and not err.getvalue(), err.getvalue()
        receipt = json.loads(out.getvalue())
        assert receipt["verified"] is True
        assert receipt["observed_sha256"] == digest
        assert receipt["observed_bytes"] == len(data)
        assert receipt["launch_performed"] is False
        assert receipt["runtime_compatible"] is False
        assert model.read_bytes() == original

    print("INSTALLED_GPU_ARTIFACT_OK format=GGUF bytes=68 launch_performed=false")


if __name__ == "__main__":
    main()

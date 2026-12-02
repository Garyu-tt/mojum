"""Exercise the installed Spartan patch preflight outside the checkout."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


PATCH = (
    b"diff --git a/src/mojum/example.py b/src/mojum/example.py\n"
    b"index 1111111..2222222 100644\n"
    b"--- a/src/mojum/example.py\n"
    b"+++ b/src/mojum/example.py\n"
    b"@@ -1 +1 @@\n"
    b"-old\n"
    b"+new\n"
)


def invoke(console: Path, checkout: Path, patch: bytes, allow: str = "src/mojum/"):
    env = {key: value for key, value in os.environ.items()
           if key.upper() not in {"PYTHONHOME", "PYTHONPATH"}}
    return subprocess.run(
        [str(console), "--allow", allow, "--checkout", str(checkout)],
        input=patch, capture_output=True, env=env, timeout=30,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--console", type=Path, required=True)
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="mojum-patch-preflight-") as folder:
        checkout = Path(folder)
        source = checkout / "src" / "mojum" / "example.py"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"old\n")
        before = source.read_bytes()

        accepted = invoke(options.console, checkout, PATCH)
        expected = {
            "status": "candidate",
            "sha256": hashlib.sha256(PATCH).hexdigest(),
            "files": ["src/mojum/example.py"],
            "changed_lines": 2,
            "warning": "lexical preflight only; apply and test in a credential-free sandbox",
        }
        if accepted.returncode or accepted.stderr or json.loads(accepted.stdout) != expected:
            raise RuntimeError(f"installed patch preflight rejected a bounded diff: {accepted.stderr!r}")
        refused = invoke(options.console, checkout, PATCH.replace(b"src/mojum/", b"docs/"))
        if refused.returncode != 2 or refused.stderr or json.loads(refused.stdout)["status"] != "reject":
            raise RuntimeError("installed patch preflight admitted an out-of-scope diff")
        if source.read_bytes() != before:
            raise RuntimeError("installed patch preflight changed the checkout")
        print(f"INSTALLED_SPARTAN_PATCH_PREFLIGHT_OK os={os.name} files=1 changed_lines=2")


if __name__ == "__main__":
    main()

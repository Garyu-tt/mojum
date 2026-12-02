#!/usr/bin/env python3
"""Exercise the installed Spartan in-flight audit on synthetic local telemetry."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def event(at_ms, kind, request_id, worker):
    record = {
        "at_ms": at_ms,
        "kind": kind,
        "request_id": request_id,
        "worker": worker,
        "model": "synthetic-model",
    }
    if kind == "finish":
        record.update({
            "outcome": "ok",
            "input_tokens": 10,
            "output_tokens": 4,
            "cost_usd": "0.001",
            "response_id": "response-" + request_id,
        })
    return record


def run(console, source, target):
    return subprocess.run(
        [str(console), "--input", str(source), "--target", str(target), "--require-target"],
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )


def main():
    suffix = ".exe" if os.name == "nt" else ""
    console = Path(sys.executable).parent / ("mojum-spartan-inflight-audit" + suffix)
    if not console.is_file():
        raise RuntimeError(f"Installed Spartan audit console is missing: {console}")

    with tempfile.TemporaryDirectory(prefix="mojum-spartan-audit-") as folder:
        source = Path(folder) / "synthetic telemetry ж.jsonl"
        events = [
            *(event(100, "start", f"request-{index}", f"worker-{index}") for index in range(3)),
            *(event(200, "finish", f"request-{index}", f"worker-{index}") for index in range(3)),
        ]
        source.write_text(
            "".join(json.dumps(item, sort_keys=True) + "\n" for item in events),
            encoding="utf-8",
        )
        original = source.read_bytes()

        accepted = run(console, source, 3)
        if accepted.returncode or accepted.stderr:
            raise RuntimeError(f"Installed Spartan audit failed: {accepted.stderr}")
        report = json.loads(accepted.stdout)
        if (
            report["successful_peak"]["peak_distinct_workers"] != 3
            or report["successful_peak"]["peak_requests"] != 3
            or report["completed"] != 3
            or report["successful"] != 3
            or report["unfinished"] != 0
            or report["input_tokens"] != 30
            or report["output_tokens"] != 12
            or report["cost_usd"] != "0.003"
            or not report["target_met_in_log"]
        ):
            raise RuntimeError("Installed Spartan audit returned an unexpected receipt")

        below_target = run(console, source, 4)
        if below_target.returncode != 1 or below_target.stderr:
            raise RuntimeError("Installed Spartan audit did not enforce --require-target")
        if source.read_bytes() != original:
            raise RuntimeError("Installed Spartan audit changed its source telemetry")

    print(f"INSTALLED_SPARTAN_INFLIGHT_AUDIT_OK os={os.name} workers=3 source_unchanged=yes")


if __name__ == "__main__":
    main()

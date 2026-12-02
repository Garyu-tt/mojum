#!/usr/bin/env python3
"""Exercise the installed GPU canary console against a local synthetic server."""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
import threading


SECRET = "SYNTHETIC_GENERATED_CONTENT_MUST_NOT_LEAK"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        self.server.request_body = self.rfile.read(min(length, 8192))
        body = json.dumps({
            "model": SECRET,
            "choices": [{"message": {"content": SECRET}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 2},
        }).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


def run(console: Path, endpoint: str) -> subprocess.CompletedProcess[str]:
    environment = {
        key: value for key, value in os.environ.items()
        if key.lower() not in {"all_proxy", "http_proxy", "https_proxy", "no_proxy"}
    }
    return subprocess.run(
        [str(console), "--endpoint", endpoint, "--model", "gpt-oss-20b", "--timeout", "4"],
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
        env=environment,
    )


def main() -> None:
    scripts = Path(sys.executable).parent
    console = scripts / ("mojum-gpu-canary.exe" if os.name == "nt" else "mojum-gpu-canary")
    if not console.is_file():
        raise RuntimeError(f"Installed console is missing: {console}")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.request_body = b""
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        endpoint = f"http://127.0.0.1:{server.server_address[1]}/v1/chat/completions"
        completed = run(console, endpoint)
        if completed.returncode != 0:
            raise RuntimeError(f"Installed canary failed: {completed.stderr}")
        report = json.loads(completed.stdout)
        if report["successful_responses"] != 1 or report["failed_responses"] != 0:
            raise RuntimeError("Installed canary did not record one successful response")
        if report["deployment_performed"] or report["model_identity_attested"]:
            raise RuntimeError("Canary receipt overstated deployment or model identity")
        if report["model_artifact_verified"] or report["gpu_compute_concurrency_verified"]:
            raise RuntimeError("Canary receipt overstated artifact or GPU evidence")
        serialized = json.dumps(report)
        if SECRET in serialized or any(item["content_logged"] for item in report["results"]):
            raise RuntimeError("Canary receipt leaked generated content")
        request = json.loads(server.request_body)
        expected = [{"role": "user", "content": "Reply with exactly two words: hello world."}]
        if request["messages"] != expected:
            raise RuntimeError("Installed canary did not send the fixed prompt")

        rejected = run(console, "http://example.invalid:8080/v1/chat/completions")
        if rejected.returncode != 2 or rejected.stdout:
            raise RuntimeError("Installed canary did not reject an external endpoint")
        error = json.loads(rejected.stderr)
        if error.get("deployment_performed") is not False:
            raise RuntimeError("Rejected request did not preserve the inactive deployment receipt")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)

    print(f"INSTALLED_GPU_LOOPBACK_CANARY_OK os={os.name} cases=2 content_logged=false")


if __name__ == "__main__":
    main()

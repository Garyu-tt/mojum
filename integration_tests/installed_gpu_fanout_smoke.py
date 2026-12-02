#!/usr/bin/env python3
"""Exercise the installed GPU fanout console against two loopback replicas."""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import threading


PORTS = (18180, 18181)
SECRET = "SYNTHETIC_FANOUT_CONTENT_MUST_STAY_IN_PRIVATE_OUTPUT"


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class Handler(BaseHTTPRequestHandler):
    def _json(self, payload: object) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            self._json({"status": "ok"})
            return
        if self.path == "/slots":
            count = 2 if self.server.server_port == PORTS[0] else 1
            self._json([
                {"id": index, "n_ctx": 2048, "is_processing": False}
                for index in range(count)
            ])
            return
        self.send_error(404)

    def do_POST(self) -> None:
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        request = json.loads(self.rfile.read(length))
        with self.server.observation_lock:
            self.server.request_bodies.append(request)
        task_prompt = request["messages"][1]["content"]
        self._json({
            "model": "GPT20B",
            "choices": [{"message": {
                "content": f"{SECRET}:{self.server.server_port}:{task_prompt}",
            }}],
            "usage": {"completion_tokens": 3},
        })

    def log_message(self, format: str, *args: object) -> None:
        pass


def run(console: Path, *arguments: object) -> subprocess.CompletedProcess[str]:
    blocked = {"all_proxy", "http_proxy", "https_proxy", "no_proxy",
               "pythonhome", "pythonpath"}
    environment = {
        key: value for key, value in os.environ.items()
        if key.lower() not in blocked
    }
    return subprocess.run(
        [str(console), *(str(argument) for argument in arguments)],
        check=False, capture_output=True, text=True, timeout=30,
        env=environment,
    )


def require_success(completed: subprocess.CompletedProcess[str], operation: str) -> dict:
    if completed.returncode != 0:
        raise RuntimeError(f"Installed fanout {operation} failed: {completed.stderr}")
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Installed fanout {operation} emitted invalid JSON") from exc


def main() -> None:
    scripts = Path(sys.executable).parent
    suffix = ".exe" if os.name == "nt" else ""
    console = scripts / ("mojum-gpu-fanout" + suffix)
    if not console.is_file():
        raise RuntimeError(f"Installed console is missing: {console}")

    servers: list[ReusableThreadingHTTPServer] = []
    threads: list[threading.Thread] = []
    try:
        for port in PORTS:
            server = ReusableThreadingHTTPServer(("127.0.0.1", port), Handler)
            server.observation_lock = threading.Lock()
            server.request_bodies = []
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            servers.append(server)
            threads.append(thread)

        with tempfile.TemporaryDirectory(prefix="mojum-gpu-fanout-") as folder:
            work = Path(folder)
            tasks = work / "tasks.json"
            tasks.write_text(json.dumps([
                {"id": "paired", "agent_id": 1, "clones": 2,
                 "prompt": "review-one", "max_tokens": 16},
                {"id": "single", "agent_id": 2, "clones": 1,
                 "prompt": "review-two", "max_tokens": 16},
            ]), encoding="utf-8")

            status = require_success(run(console, "--status"), "status probe")
            if (status["active_physical_model_backends"] != 2
                    or status["observed_slot_capacity"] != 3
                    or status["currently_free_slots"] != 3
                    or not status["no_models_started"]
                    or not status["no_inference_performed"]):
                raise RuntimeError("Installed fanout status overstated or missed capacity")

            plan = require_success(run(console, "--tasks", tasks), "plan")
            if (plan["planned_requests"] != 3
                    or plan["per_model_assignments"] != {"18180": 2, "18181": 1}
                    or plan["model_calls_performed"] != 0):
                raise RuntimeError("Installed fanout produced an unexpected bounded plan")
            if any(server.request_bodies for server in servers):
                raise RuntimeError("Plan-only fanout performed inference")

            output = work / "private-results.json"
            receipt = require_success(
                run(console, "--tasks", tasks, "--execute", "--output", output),
                "execution",
            )
            if (receipt != {"completed": 3, "content_printed": False,
                            "failed": 0, "saved_to": str(output)}):
                raise RuntimeError("Installed fanout execution receipt is incorrect")
            if SECRET in receipt or SECRET in json.dumps(receipt):
                raise RuntimeError("Installed fanout printed generated content")
            if not output.is_file():
                raise RuntimeError("Installed fanout did not create its output")
            if os.name == "posix" and stat.S_IMODE(output.stat().st_mode) != 0o600:
                raise RuntimeError("Installed fanout output is not mode 0600")

            report = json.loads(output.read_text(encoding="utf-8"))
            if (report["schema"] != "mojum.gpu-legion-fanout.v1"
                    or report["inference_requests_completed"] != 3
                    or report["inference_requests_failed"] != 0
                    or report["partial_batch"]):
                raise RuntimeError("Installed fanout private report is incorrect")
            ports = [item["port"] for item in report["results"] if item["task_id"] == "paired"]
            if sorted(ports) != list(PORTS):
                raise RuntimeError("Two clones did not use distinct physical backends")
            if SECRET not in json.dumps(report):
                raise RuntimeError("Private output did not retain generated content")

            observed = [body for server in servers for body in server.request_bodies]
            if len(observed) != 3:
                raise RuntimeError("Installed fanout issued an unexpected request count")
            for body in observed:
                if (body.get("model") != "GPT20B" or body.get("stream") is not False
                        or body.get("temperature") != 0 or body.get("max_tokens") != 16):
                    raise RuntimeError("Installed fanout changed the bounded request envelope")

            repeated = run(console, "--tasks", tasks, "--execute", "--output", output)
            if repeated.returncode == 0 or len([
                    body for server in servers for body in server.request_bodies]) != 3:
                raise RuntimeError("Existing output was not refused before inference")
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()
        for thread in threads:
            thread.join(timeout=3)

    print(f"INSTALLED_GPU_FANOUT_OK os={os.name} requests=3 content_logged=false")


if __name__ == "__main__":
    main()

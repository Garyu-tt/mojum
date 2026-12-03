"""Actual headless Chrome smoke: real R0.13 SQLite -> PRIVATE JSONL -> HTML.

This uses the unmodified viewer HTML, a temporary local-only test script
injected *after* the application inline script, and preinstalled Chromium.
No Playwright/Selenium, npm downloads, browser dev server, mock DOM, network
requests, remote secrets, production databases, or external service calls.
"""

from __future__ import annotations

import argparse
from html.parser import HTMLParser
import json
import os
from pathlib import Path
from importlib.resources import files
import re
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import Request, urlopen


from mojum_aquarium.aquarium import Aquarium
from mojum_aquarium.aquarium_trace_export import export_private_trace

DATA = files("mojum_aquarium").joinpath("data")
SEED = json.loads(DATA.joinpath("genesis_seed.json").read_text(encoding="utf-8"))
GRAPH = json.loads(DATA.joinpath("first_loop.json").read_text(encoding="utf-8"))
VIEWER = DATA.joinpath("aquarium_trace_viewer.html")
TIMEOUT_STDERR_EDGE_BYTES = 32_768


class Probe(HTMLParser):
    def __init__(self):
        super().__init__()
        self.smoke = None

    def handle_starttag(self, tag, attrs):
        if tag == "html":
            self.smoke = dict(attrs).get("data-real-chrome-smoke")


def chrome_binary():
    for name in ("google-chrome-stable", "google-chrome", "chromium",
                 "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    if os.name == "nt":
        for prefix in ("ProgramFiles", "ProgramFiles(x86)"):
            root = os.environ.get(prefix)
            if root:
                candidate = Path(root) / "Google/Chrome/Application/chrome.exe"
                if candidate.is_file():
                    return str(candidate)
    raise RuntimeError("Google Chrome/Chromium not installed; cannot claim browser smoke")


def report_windows_chrome_version(chrome):
    """Record metadata before the smoke so a browser timeout keeps its version."""
    if os.name != "nt":
        return
    version = None
    powershell = Path(os.environ.get("SystemRoot", r"C:\Windows")).joinpath(
        "System32", "WindowsPowerShell", "v1.0", "powershell.exe"
    )
    # Read the selected executable's file metadata, without launching Chrome.
    # Passing the path as data also keeps spaces and quotes out of the script.
    env = dict(os.environ, MOJUM_CHROME_VERSION_PATH=os.path.abspath(chrome))
    try:
        probe = subprocess.run(
            [str(powershell), "-NoProfile", "-NonInteractive", "-Command",
             "(Get-Item -LiteralPath $env:MOJUM_CHROME_VERSION_PATH"
             " -ErrorAction Stop).VersionInfo.ProductVersion"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=env, text=True, timeout=5, check=True,
        )
        candidate = probe.stdout.strip()
        if re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,8}){3}", candidate):
            version = candidate
    except (OSError, UnicodeError, subprocess.SubprocessError):
        pass
    print(json.dumps({"browser_binary": Path(chrome).name,
                      "browser_product_version": version},
                     sort_keys=True, ensure_ascii=True), flush=True)


def instrumented_html(original_html, source_text):
    # Only a *test-owned, synthetic* local SQLite history is placed here.
    # Escaping '<' prevents any accidental closing of the inline script.
    literal = json.dumps(source_text, ensure_ascii=True).replace("<", "\\u003c")
    boot = r"""
<script>
window.addEventListener("load", async () => {
  const el = id => document.getElementById(id);
  try {
    const file = new File([__TRACE__], "verified.synthetic.private.jsonl",
                          {type: "text/plain"});
    const picker = el("file");
    Object.defineProperty(picker, "files", {
      configurable: true, value: [file]
    });
    picker.dispatchEvent(new Event("change", {bubbles:true}));
    let loaded = false;
    for (let retry=0;retry<100;retry++) {
      if (el("tick").textContent === "0") {loaded=true;break;}
      await new Promise(resolve=>setTimeout(resolve,10));
    }
    if (!loaded) throw Error("local JSONL import did not finish");
    const first = {
      tick: el("tick").textContent,
      action: el("action").textContent,
      probe: el("probe").textContent,
      measured: el("deflection").textContent,
      prediction: el("prediction").textContent,
      brain: el("brain").textContent
    };
    const canvas=el("room").getBoundingClientRect();
    const viewport={
      width:window.innerWidth,
      scrollWidth:document.documentElement.scrollWidth,
      canvasWidth:canvas.width,
      canvasHeight:canvas.height,
      controlsWidth:el("play").getBoundingClientRect().width
    };
    el("seek").value="1";
    el("seek").dispatchEvent(new Event("input",{bubbles:true}));
    const second={
      tick:el("tick").textContent,
      prediction:el("prediction").textContent,
      counter:el("counter").textContent,
      source:el("status").textContent
    };
    el("end").click();
    const guided = {
      tick: el("tick").textContent,
      action: el("action").textContent,
      prediction: el("motion-prediction").textContent,
      transition: el("motion-transition").textContent,
      isVisible: !el("motion-details").hidden && !el("transition-details").hidden,
      activeEvent: el("events").querySelector(".active").textContent,
    };
    document.documentElement.dataset.realChromeSmoke = JSON.stringify({
      first,second,guided,viewport
    });
  } catch (error) {
    document.documentElement.dataset.realChromeSmoke =
      JSON.stringify({error:String(error && error.message || error)});
  }
});
</script>
""".replace("__TRACE__", literal)
    if original_html.count("</body>") != 1:
        raise AssertionError("viewer page missing unique body end")
    return original_html.replace("</body>", boot + "\n</body>")


def _desktop_timeout_evidence(stdout, stderr):
    stdout_size = stdout.seek(0, os.SEEK_END)
    stderr_size = stderr.seek(0, os.SEEK_END)
    stdout.seek(0)
    dom_started = b"<html" in stdout.read(4096).lower()

    # Phase markers are sufficient here; keep raw diagnostics out of the report.
    stderr.seek(0)
    if stderr_size <= 2 * TIMEOUT_STDERR_EDGE_BYTES:
        stderr_windows = (stderr.read(stderr_size),)
    else:
        stderr_start = stderr.read(TIMEOUT_STDERR_EDGE_BYTES)
        stderr.seek(stderr_size - TIMEOUT_STDERR_EDGE_BYTES)
        stderr_end = stderr.read(TIMEOUT_STDERR_EDGE_BYTES)
        stderr_windows = (stderr_start, stderr_end)
    devtools_ready = any(
        b"devtools listening on" in window.lower()
        for window in stderr_windows
    )

    phase_hint = "dom_dump_started" if dom_started else (
        "devtools_ready_pre_dom" if devtools_ready else "pre_dom_unknown"
    )
    return {
        "stdout_bytes": stdout_size,
        "stderr_bytes": stderr_size,
        "dom_started": dom_started,
        "devtools_ready": devtools_ready,
        "phase_hint": phase_hint,
    }


def run_desktop_chrome(command, *, timeout=40):
    # Wait on the browser itself, not on pipe EOF from its helper processes.
    # Files also leave portable progress counters available if Chrome times out.
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        start = time.monotonic()
        try:
            run = subprocess.run(command, stdout=stdout, stderr=stderr,
                                 timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            evidence = _desktop_timeout_evidence(stdout, stderr)
            raise AssertionError(
                f"real Chrome timed out after {time.monotonic() - start:.1f}s "
                f"(limit={timeout}s, stdout_bytes={evidence['stdout_bytes']}, "
                f"stderr_bytes={evidence['stderr_bytes']}, "
                f"dom_started={evidence['dom_started']}, "
                f"devtools_ready={evidence['devtools_ready']}, "
                f"phase_hint={evidence['phase_hint']})"
            ) from None
        if run.returncode:
            end = stderr.seek(0, os.SEEK_END)
            stderr.seek(max(0, end - 500))
            raise AssertionError(
                f"real Chrome exited with status {run.returncode}: "
                + stderr.read(500).decode("utf-8", errors="replace")
            )
        stdout.seek(0)
        return stdout.read().decode("utf-8", errors="replace")


def inspect_actual_browser(chrome, html, *, width, height):
    with tempfile.TemporaryDirectory(prefix="mojum-real-chrome-") as scratch:
        page = Path(scratch) / "viewer.actual.chromium.html"
        page.write_text(html, encoding="utf-8")
        command = [
            chrome, "--headless=new", "--no-sandbox",
            "--disable-gpu", "--disable-dev-shm-usage",
            "--no-first-run", "--disable-background-networking",
            "--disable-extensions", "--disable-sync", "--disable-component-update",
            "--window-size=" + str(width) + "," + str(height),
            "--user-data-dir=" + str(Path(scratch) / "chrome-profile"),
            "--virtual-time-budget=3500",
            "--dump-dom", page.as_uri(),
        ]
        found = Probe()
        found.feed(run_desktop_chrome(command))
        if found.smoke is None:
            raise AssertionError(
                "actual Chromium DOM does not contain completed viewer smoke output"
            )
        result = json.loads(found.smoke)
        if "error" in result:
            raise AssertionError("actual browser fixture failed: " + result["error"])
        return result


def inspect_actual_mobile_chromedriver(chrome, html, *, width, height):
    """Emulate *exact CSS pixels* via Chrome DevTools, not window-size hint.

    GitHub ubuntu-24.04 ships Chrome and ChromeDriver. Use only Python's
    urllib over loopback WebDriver; no Selenium/Playwright/npm dependency.
    """
    binary = shutil.which("chromedriver")
    if not binary:
        hint = os.environ.get("CHROMEWEBDRIVER", "")
        candidates = [Path(hint)] if hint else []
        if hint:
            candidates.append(Path(hint) / "chromedriver")
        binary = next((str(p) for p in candidates if p.is_file()), None)
    if not binary:
        raise RuntimeError("ChromeDriver unavailable: cannot claim 390px mobile viewport")
    with tempfile.TemporaryDirectory(prefix="mojum-actual-mobile-") as scratch:
        file = Path(scratch) / "viewer.actual.mobile.html"
        file.write_text(html, encoding="utf-8")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        driver = subprocess.Popen(
            [binary, "--port=" + str(port),
             "--allowed-ips=127.0.0.1", "--log-level=SEVERE"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        prefix = "http://127.0.0.1:" + str(port)
        session_id = None

        def web_driver(method, suffix, body=None):
            data = json.dumps(body).encode("utf-8") if body is not None else None
            req = Request(prefix + suffix, data=data, method=method,
                          headers={"Content-Type": "application/json"})
            with urlopen(req, timeout=5) as response:
                result = json.loads(response.read().decode("utf-8"))
            value = result.get("value")
            if isinstance(value, dict) and value.get("error"):
                raise RuntimeError("ChromeDriver API error: " + str(value["error"]))
            return value

        try:
            for _ in range(70):
                if driver.poll() is not None:
                    raise RuntimeError("ChromeDriver failed to start")
                try:
                    web_driver("GET", "/status")
                    break
                except (URLError, ConnectionError):
                    time.sleep(0.1)
            else:
                raise RuntimeError("ChromeDriver did not become ready")
            response = web_driver("POST", "/session", {
                "capabilities": {
                    "alwaysMatch": {
                        "browserName": "chrome",
                        "goog:chromeOptions": {
                            "binary": chrome,
                            "args": [
                                "--headless=new", "--no-sandbox",
                                "--disable-gpu", "--disable-dev-shm-usage",
                                "--no-first-run", "--disable-background-networking",
                                "--disable-extensions", "--disable-sync",
                                "--disable-component-update",
                            ],
                        },
                    },
                },
            })
            session_id = response["sessionId"]
            route = "/session/" + session_id
            web_driver("POST", route + "/goog/cdp/execute", {
                "cmd": "Emulation.setDeviceMetricsOverride",
                "params": {
                    "width": width,
                    "height": height,
                    "deviceScaleFactor": 1,
                    "mobile": True,
                    "screenWidth": width,
                    "screenHeight": height,
                },
            })
            web_driver("POST", route + "/url", {"url": file.as_uri()})
            for _ in range(70):
                raw = web_driver("POST", route + "/execute/sync", {
                    "script": (
                        "return document.documentElement"
                        ".getAttribute('data-real-chrome-smoke')"
                    ),
                    "args": [],
                })
                if raw:
                    result = json.loads(raw)
                    if "error" in result:
                        raise AssertionError(result["error"])
                    return result
                time.sleep(0.1)
            raise AssertionError("actual mobile browser never loaded JSONL telemetry")
        finally:
            if session_id:
                try:
                    web_driver("DELETE", "/session/" + session_id)
                except Exception:
                    pass
            driver.terminate()
            try:
                driver.wait(timeout=5)
            except subprocess.TimeoutExpired:
                driver.kill()
                driver.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--desktop-only", action="store_true", help="run without ChromeDriver")
    args = parser.parse_args()
    chrome = chrome_binary()
    report_windows_chrome_version(chrome)
    viewports = [(1280, 800, "desktop")]
    if not args.desktop_only:
        viewports.append((390, 844, "mobile"))
    with tempfile.TemporaryDirectory(prefix="mojum-private-chrome-fixture-") as tmp:
        private = Path(tmp)
        db = private / "one-organism.sqlite3"
        trace = private / "recorded.private.jsonl"
        modes = dict(motor_mode="developmental_fixture", sensory_mode="toy_probe",
                     temporal_mode="range_guided")
        with Aquarium(db, SEED, GRAPH, **modes) as aquarium:
            for _ in range(5):
                aquarium.step()
        with Aquarium(db, SEED, GRAPH, **modes) as aquarium:
            guided_frame = aquarium.step()
            head = aquarium.checkpoint()["journal_head"]
        assert guided_frame["developmental_controller"]["intent"]["kind"] == "north"
        assert guided_frame["range_guidance"]["predictions"]["north"]["observations"] == 1
        export_private_trace(
            db, trace, SEED, GRAPH, allow_private_export=True,
            expected_journal_head=head, **modes,
        )
        data = trace.read_text(encoding="utf-8")
        original = VIEWER.read_text(encoding="utf-8")
        injected = instrumented_html(original, data)
        reports = []
        for width, height, mode in viewports:
            report = (inspect_actual_mobile_chromedriver(
                chrome, injected, width=width, height=height
            ) if mode == "mobile" else inspect_actual_browser(
                chrome, injected, width=width, height=height
            ))
            first, second, viewport = (
                report["first"], report["second"], report["viewport"]
            )
            assert first["tick"] == "0", (mode,"first tick")
            assert first["action"] == "Восток"
            assert first["probe"] == "Запрошена", (mode,"probe")
            assert first["measured"] == "0.75", (mode,"measured touch")
            assert first["prediction"] == "—", (mode,"blank at birth")
            assert first["brain"] == "UNIMPLEMENTED", (mode,"not a fake brain")
            assert second["tick"] == "1", (mode,"next tick")
            assert second["prediction"] == "0.75", (mode,"learned prediction")
            assert second["counter"] == "2 / 6", (mode, "counter")
            guided = report["guided"]
            assert guided["tick"] == "5" and guided["action"] == "Север", (mode, guided)
            assert guided["isVisible"] and guided["prediction"] == "1 × 10 см · 1 набл.", (mode, guided)
            assert guided["transition"] == "0 × 10 см → 1 × 10 см", (mode, guided)
            assert "Север" in guided["activeEvent"], (mode, guided)
            assert "verified.synthetic.private.jsonl" in second["source"]
            assert "SHA-256 кадров совпадает" in second["source"], (
                mode, "WebCrypto digest was not visibly verified", second["source"]
            )
            assert viewport["width"] > 0
            if mode == "mobile":
                assert viewport["width"] == 390, (
                    "Chrome must render actual 390 CSS-px mobile viewport", viewport
                )
            assert viewport["canvasWidth"] >= 100
            assert viewport["canvasHeight"] >= 60
            assert viewport["controlsWidth"] > 0
            assert viewport["scrollWidth"] <= viewport["width"] + 2, (
                mode, "horizontal overflow", viewport
            )
            reports.append({
                "viewport":mode,
                "source":"real replay-verified local SQLite + PRIVATE JSONL",
                "actual_browser":True,
                "first_tick":first["tick"],
                "second_tick":second["tick"],
                "measured_contact":first["measured"],
                "next_prediction":second["prediction"],
                "guided_tick":guided["tick"],
                "guided_action":"north",
                "predicted_distance_bucket":1,
                "measured_distance_transition":[0, 1],
                "css_viewport_width_px":viewport["width"],
                "canvas_width_px":round(viewport["canvasWidth"]),
                "horizontal_overflow":False,
            })
    print(json.dumps({
        "status":"PASS_ACTUAL_HEADLESS_CHROME",
        "browser_binary":Path(chrome).name,
        "reports":reports,
        "privacy":"synthetic local only; no screenshots or private frames uploaded",
    }, sort_keys=True, ensure_ascii=True))


if __name__ == "__main__":
    main()

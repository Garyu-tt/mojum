import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
PLUGIN_SRC = ROOT / "plugins/aquarium/src"
SMOKE = ROOT / "plugins/aquarium/tests/smoke_real_chromium_viewer.py"


def load_smoke_module():
    sys.path.insert(0, str(PLUGIN_SRC))
    aquarium = types.ModuleType("mojum_aquarium.aquarium")
    aquarium.Aquarium = object
    trace_export = types.ModuleType("mojum_aquarium.aquarium_trace_export")
    trace_export.export_private_trace = lambda *args, **kwargs: None
    saved = {
        name: sys.modules.get(name)
        for name in (
            "mojum_aquarium",
            "mojum_aquarium.aquarium",
            "mojum_aquarium.aquarium_trace_export",
        )
    }
    sys.modules["mojum_aquarium.aquarium"] = aquarium
    sys.modules["mojum_aquarium.aquarium_trace_export"] = trace_export
    try:
        spec = importlib.util.spec_from_file_location(
            "_chrome_smoke_diagnostics", SMOKE
        )
        if spec is None or spec.loader is None:
            raise RuntimeError("cannot load Chrome smoke diagnostics")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(PLUGIN_SRC))
        for name, previous in saved.items():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous


SMOKE_MODULE = load_smoke_module()


class ChromeTimeoutPhaseDiagnosticsTests(unittest.TestCase):
    def evidence(self, stdout=b"", stderr=b""):
        with (
            tempfile.TemporaryFile() as stdout_file,
            tempfile.TemporaryFile() as stderr_file,
        ):
            stdout_file.write(stdout)
            stderr_file.write(stderr)
            return SMOKE_MODULE._desktop_timeout_evidence(stdout_file, stderr_file)

    def test_dom_dump_has_priority_over_devtools_marker(self):
        stdout = b"<!doctype html><html><body>"
        stderr = b"DevTools listening on ws://127.0.0.1/devtools/browser/id"
        evidence = self.evidence(stdout, stderr)
        self.assertEqual(evidence, {
            "stdout_bytes": len(stdout),
            "stderr_bytes": len(stderr),
            "dom_started": True,
            "devtools_ready": True,
            "phase_hint": "dom_dump_started",
        })

    def test_devtools_ready_before_dom_is_distinguished(self):
        evidence = self.evidence(
            b"",
            b"DevTools listening on ws://127.0.0.1/devtools/browser/id",
        )
        self.assertFalse(evidence["dom_started"])
        self.assertTrue(evidence["devtools_ready"])
        self.assertEqual(evidence["phase_hint"], "devtools_ready_pre_dom")

    def test_silent_pre_dom_timeout_remains_unknown(self):
        evidence = self.evidence()
        self.assertEqual(evidence["phase_hint"], "pre_dom_unknown")
        self.assertEqual(evidence["stdout_bytes"], 0)
        self.assertEqual(evidence["stderr_bytes"], 0)

    def test_bounded_edges_find_start_and_end_markers(self):
        padding = b"x" * (SMOKE_MODULE.TIMEOUT_STDERR_EDGE_BYTES * 3)
        marker = b"DevTools listening on ws://local"
        for stderr, expected in (
            (marker + b"\n" + padding, True),
            (padding + b"\n" + marker, True),
            (
                padding[:len(padding) // 2]
                + marker
                + padding[len(padding) // 2:],
                False,
            ),
        ):
            with self.subTest(marker_at_start=stderr.startswith(b"DevTools")):
                evidence = self.evidence(stderr=stderr)
                self.assertEqual(evidence["devtools_ready"], expected)
                self.assertEqual(evidence["stderr_bytes"], len(stderr))

    def test_noncontiguous_edges_do_not_form_a_synthetic_marker(self):
        edge = SMOKE_MODULE.TIMEOUT_STDERR_EDGE_BYTES
        prefix = b"DevTools listen"
        suffix = b"ing on"
        stderr = (
            b"x" * (edge - len(prefix))
            + prefix
            + b"unrelated-middle"
            + suffix
            + b"y" * (edge - len(suffix))
        )
        self.assertNotIn(b"devtools listening on", stderr.lower())
        self.assertFalse(self.evidence(stderr=stderr)["devtools_ready"])

    def test_contiguous_marker_across_edge_boundary_is_found(self):
        edge = SMOKE_MODULE.TIMEOUT_STDERR_EDGE_BYTES
        prefix = b"DevTools listen"
        suffix = b"ing on"
        stderr = (
            b"x" * (edge - len(prefix))
            + prefix
            + suffix
            + b"y" * (edge - len(suffix))
        )
        self.assertLessEqual(len(stderr), 2 * edge)
        self.assertTrue(self.evidence(stderr=stderr)["devtools_ready"])

    def test_timeout_message_contains_only_bounded_classification(self):
        def timeout(command, **kwargs):
            kwargs["stdout"].write(b"<!doctype html><html>")
            kwargs["stderr"].write(b"private raw diagnostic")
            raise subprocess.TimeoutExpired(command, kwargs["timeout"])

        with mock.patch.object(SMOKE_MODULE.subprocess, "run", side_effect=timeout), \
             mock.patch.object(SMOKE_MODULE.time, "monotonic", side_effect=(10.0, 50.2)):
            with self.assertRaisesRegex(
                AssertionError,
                r"stdout_bytes=21, stderr_bytes=22, dom_started=True, "
                r"devtools_ready=False, phase_hint=dom_dump_started",
            ) as raised:
                SMOKE_MODULE.run_desktop_chrome(["chrome"], timeout=40)
        self.assertNotIn("private raw diagnostic", str(raised.exception))

    def test_successful_desktop_output_is_unchanged(self):
        def success(command, **kwargs):
            kwargs["stdout"].write(b"<html>complete</html>")
            return subprocess.CompletedProcess(command, 0)

        with mock.patch.object(SMOKE_MODULE.subprocess, "run", side_effect=success):
            self.assertEqual(
                SMOKE_MODULE.run_desktop_chrome(["chrome"]),
                "<html>complete</html>",
            )


if __name__ == "__main__":
    unittest.main()

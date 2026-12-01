"""Keep SQLite allocation-site diagnostics useful without leaking test DBs."""
from contextlib import redirect_stdout
import io
import runpy
import sqlite3
import sys
import tempfile
import tracemalloc
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch


_audit = runpy.run_path(str(Path(__file__).with_name("audit_aquarium_handles.py")))


class SQLiteLeakDiagnosticTests(unittest.TestCase):
    def test_warning_includes_connection_creation_site_with_tracemalloc(self):
        already_tracing = tracemalloc.is_tracing()
        if not already_tracing:
            tracemalloc.start(5)
        try:
            with tempfile.TemporaryDirectory() as directory:
                conn = sqlite3.connect(str(Path(directory) / "synthetic.sqlite3"))
                try:
                    leaked = warnings.WarningMessage(
                        ResourceWarning("unclosed database in test connection"),
                        ResourceWarning, "later_gc.py", 99, source=conn,
                    )
                    message = _audit["_leak_diagnostic"](leaked)
                    self.assertIn("later_gc.py:99", message)
                    self.assertIn("SQLITE_LEAK_ALLOCATION_TRACE", message)
                    self.assertIn("SQLite connection allocation (oldest first)", message)
                    self.assertIn("test_sqlite_leak_audit_diagnostics.py:", message)
                finally:
                    conn.close()
        finally:
            if not already_tracing:
                tracemalloc.stop()

    def test_missing_warning_source_has_accurate_fallback(self):
        leaked = warnings.WarningMessage(
            ResourceWarning("unclosed database"), ResourceWarning,
            "late_finalizer.py", 12,
        )
        with patch.object(tracemalloc, "is_tracing", return_value=True):
            message = _audit["_leak_diagnostic"](leaked)
        self.assertIn("late_finalizer.py:12", message)
        self.assertIn("traceback unavailable in this interpreter", message)

        with patch.object(tracemalloc, "is_tracing", return_value=False):
            message = _audit["_leak_diagnostic"](leaked)
        self.assertIn("rerun with PYTHONTRACEMALLOC=1", message)


    def test_aquarium_audit_failure_prints_diagnostic(self):
        leaked = warnings.WarningMessage(
            ResourceWarning("unclosed database"), ResourceWarning,
            "late_finalizer.py", 12,
        )
        result = unittest.TestResult()
        result.testsRun = 1
        output = io.StringIO()
        main = _audit["main"]
        with patch.dict(main.__globals__, {
                "capture_sqlite_warnings": lambda run: (result, [leaked]),
        }), patch.object(sys, "argv", ["audit_aquarium_handles.py"]), \
                patch.object(tracemalloc, "is_tracing", return_value=False), \
                redirect_stdout(output):
            self.assertEqual(main(), 1)
        self.assertIn("tests=1 skipped=0 unclosed_databases=1", output.getvalue())
        self.assertIn("AQUARIUM_HANDLES_AUDIT_FAIL late_finalizer.py:12",
                      output.getvalue())
        self.assertIn("rerun with PYTHONTRACEMALLOC=1", output.getvalue())
        self.assertIn("python -I -X tracemalloc=1", output.getvalue())


if __name__ == "__main__":
    unittest.main()

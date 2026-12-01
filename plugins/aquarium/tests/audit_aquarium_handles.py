"""Fail the installed Aquarium tests on deferred SQLite handle warnings.

The long epoch-restart case has its own mandatory audit and is excluded
here to avoid running it twice. Child-process warnings are out of scope.
"""
from __future__ import annotations

import argparse
import gc
from pathlib import Path
import sqlite3
import unittest
import warnings


def capture_sqlite_warnings(run):
    """Collect SQLite destructor warnings under normal warning semantics."""
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always", ResourceWarning)
        result = run()
        gc.collect()
    leaks = [
        item for item in captured
        if issubclass(item.category, ResourceWarning)
        and "unclosed database" in str(item.message)
    ]
    return result, leaks


def _run_installed_suite():
    here = Path(__file__).resolve().parent
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    modules = (*here.glob("test_aquarium*.py"), *here.glob("test_portable_host*.py"),
               here / "test_body_genetics.py", here / "test_developmental_brain.py")
    for module in sorted(modules):
        if module.name != "test_aquarium_epoch_restart.py":
            suite.addTests(loader.discover(str(here), pattern=module.name))
    return unittest.TextTestRunner(verbosity=1).run(suite)


def _self_test():
    def dispose_closed():
        connection = sqlite3.connect(":memory:")
        connection.close()

    def dispose_unclosed():
        sqlite3.connect(":memory:")

    _, closed = capture_sqlite_warnings(dispose_closed)
    _, unclosed = capture_sqlite_warnings(dispose_unclosed)
    print(f"AQUARIUM_HANDLES_SELF_TEST closed={len(closed)} "
          f"unclosed={len(unclosed)}", flush=True)
    return int(bool(closed) or len(unclosed) != 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    if parser.parse_args().self_test:
        return _self_test()
    result, leaks = capture_sqlite_warnings(_run_installed_suite)
    print(f"AQUARIUM_HANDLES_AUDIT tests={result.testsRun} "
          f"skipped={len(result.skipped)} unclosed_databases={len(leaks)}",
          flush=True)
    for leak in leaks:
        print(warnings.formatwarning(leak.message, leak.category,
                                     leak.filename, leak.lineno))
    no_passing = result.testsRun <= len(result.skipped) + len(result.expectedFailures)
    return int(no_passing or not result.wasSuccessful() or bool(leaks))


if __name__ == "__main__":
    raise SystemExit(main())

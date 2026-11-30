"""Offline packaging contract checks for Mojum distribution metadata and wheel contents."""
from __future__ import annotations

import importlib
import importlib.util
import re
import sys
import tempfile
import tomllib
import unittest
import zipfile
from fnmatch import fnmatchcase
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

FORBIDDEN_ARCHIVE_PARTS = {
    "tests", "tools", "docs", ".git", ".github", "__pycache__",
    "private", "journals", "secrets",
}
FORBIDDEN_ARCHIVE_SUFFIXES = (".env", ".pem", ".key", ".sqlite", ".sqlite3", ".db")


def parse_release(value: str) -> tuple[int, ...]:
    """Parse a stable numeric release, failing closed on other version forms."""
    parts = value.split(".")
    if not parts or any(not part.isdigit() for part in parts):
        raise ValueError(f"unparseable stable release: {value!r}")
    return tuple(int(part) for part in parts)


def required_setuptools_release(config: dict) -> tuple[str, tuple[int, ...]]:
    """Return the setuptools lower bound declared by the build-system contract."""
    requirements = config["build-system"]["requires"]
    matches = []
    for requirement in requirements:
        match = re.fullmatch(r"setuptools\s*>=\s*([0-9]+(?:\.[0-9]+)*)", requirement)
        if match:
            matches.append(match.group(1))
    if len(matches) != 1:
        raise ValueError("build-system must declare exactly one setuptools>= numeric minimum")
    return matches[0], parse_release(matches[0])


def archive_path_is_safe(name: str) -> bool:
    """Return whether a POSIX wheel member avoids forbidden development/private paths."""
    parts = tuple(part.casefold() for part in PurePosixPath(name).parts)
    if set(parts) & FORBIDDEN_ARCHIVE_PARTS:
        return False
    if any(part.endswith(FORBIDDEN_ARCHIVE_SUFFIXES) for part in parts):
        return False
    if any(part.startswith(".env") for part in parts):
        return False
    if any(part.endswith(".dist-info") for part in parts[1:-1]):
        return False
    return True


class PackagingContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        cls.project = cls.config["project"]

    def test_runtime_has_no_mandatory_third_party_dependencies(self):
        self.assertGreaterEqual(
            tuple(map(int, self.project["requires-python"].lstrip(">=").split("."))),
            (3, 11),
        )
        self.assertEqual(self.project.get("dependencies", []), [])

    def test_every_console_entry_point_resolves_to_a_callable(self):
        scripts = self.project["scripts"]
        self.assertTrue(scripts)
        for command, target in scripts.items():
            with self.subTest(command=command, target=target):
                module_name, separator, attribute = target.partition(":")
                self.assertEqual(separator, ":")
                value = importlib.import_module(module_name)
                for part in attribute.split("."):
                    value = getattr(value, part)
                self.assertTrue(callable(value), f"{command} target is not callable")

    def test_package_data_globs_match_existing_files(self):
        patterns = self.config["tool"]["setuptools"]["package-data"]["mojum"]
        self.assertTrue(patterns)
        package_root = SRC / "mojum"
        shipped = [
            p.relative_to(package_root).as_posix()
            for p in package_root.rglob("*")
            if p.is_file()
        ]
        for pattern in patterns:
            self.assertTrue(any(fnmatchcase(p, pattern) for p in shipped), pattern)

    def test_default_graph_resource_is_present(self):
        resource = SRC / "mojum" / "data" / "first_loop.json"
        self.assertTrue(resource.is_file())
        self.assertGreater(resource.stat().st_size, 0)

    def test_build_backend_and_package_discovery_use_src_layout(self):
        self.assertEqual(self.config["build-system"]["build-backend"], "setuptools.build_meta")
        setuptools = self.config["tool"]["setuptools"]
        self.assertEqual(setuptools["package-dir"][""], "src")
        self.assertIn("mojum*", setuptools["packages"]["find"]["include"])

    def test_archive_path_guard_rejects_mixed_case_forbidden_paths(self):
        forbidden = (
            "mojum/PRIVATE/fixture.json",
            "mojum/Secrets/key.pem",
            "mojum/Journals/trace.sqlite",
            "mojum/.ENV.production",
            "mojum/cache/Api.KEY",
        )
        for name in forbidden:
            with self.subTest(name=name):
                self.assertFalse(archive_path_is_safe(name))

    def test_archive_path_guard_allows_runtime_modules_and_resources(self):
        allowed = (
            "mojum/__init__.py",
            "mojum/aquarium.py",
            "mojum/data/first_loop.json",
            "mojum-0.1.0.dist-info/METADATA",
        )
        for name in allowed:
            with self.subTest(name=name):
                self.assertTrue(archive_path_is_safe(name))

    def test_offline_wheel_contains_runtime_and_required_data_only(self):
        # Use the already-installed PEP 517 backend directly. No pip resolver,
        # build isolation, package index, network, or extra dependency is used.
        # Broad stdlib-only repository matrices do not provision build tooling.
        # The dedicated packaging workflow installs setuptools and runs this check.
        required_text, required_release = required_setuptools_release(self.config)
        if importlib.util.find_spec("setuptools") is None:
            self.skipTest(
                f"setuptools is absent; build-system requires setuptools>={required_text}"
            )
        try:
            installed_text = version("setuptools")
            installed_release = parse_release(installed_text)
        except PackageNotFoundError:
            self.skipTest(
                f"setuptools metadata is absent; build-system requires setuptools>={required_text}"
            )
        except ValueError as error:
            self.skipTest(
                f"setuptools version {installed_text!r} cannot be compared with required "
                f">={required_text}: {error}"
            )
        if installed_release < required_release:
            self.skipTest(
                f"setuptools {installed_text} is below build-system minimum {required_text}"
            )
        from setuptools import build_meta

        with tempfile.TemporaryDirectory(prefix="mojum-wheel-") as directory:
            wheel_name = build_meta.build_wheel(directory)
            wheel_path = Path(directory) / wheel_name
            self.assertTrue(wheel_path.is_file(), "backend did not create a wheel")
            with zipfile.ZipFile(wheel_path) as archive:
                names = archive.namelist()

            self.assertIn("mojum/data/first_loop.json", names)
            runtime_modules = [
                name for name in names
                if name.startswith("mojum/") and name.endswith(".py")
            ]
            self.assertTrue(runtime_modules, "wheel contains no Python runtime modules")

            for name in names:
                self.assertTrue(archive_path_is_safe(name), f"forbidden path packaged: {name}")


if __name__ == "__main__":
    unittest.main()

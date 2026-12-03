#!/usr/bin/env python3
"""Validate the Mojum V2 product-scope catalog against a checkout."""

from __future__ import annotations

import argparse
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tomllib


SCHEMA = "mojum.v2-product-scope-catalog/1"
OWNER_ISSUE = 1804
TRANSITION_PR = 1807
MAX_CATALOG_BYTES = 128 * 1024
MAX_COMPONENTS = 32
MAX_PATHS = 256
DISPOSITIONS = {
    "retain-product-runtime",
    "hold-consumer-review",
    "retire-development-automation",
    "retain-product-evidence",
}
COMPONENT_KEYS = {
    "id",
    "disposition",
    "decision",
    "required_paths",
    "transition_paths",
    "post_transition_paths",
    "console_scripts",
}
CONSOLE_KEYS = {"name", "target", "phase"}
REQUIRED_COMPONENTS = {
    "local-resource-capacity",
    "gpu-model-diagnostics",
    "external-agent-security",
    "mesh-runtime-infrastructure",
    "development-agent-orchestration",
    "scope-retirement-evidence",
}
ID_RE = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
CONSOLE_RE = re.compile(r"mojum-[a-z0-9-]{1,63}\Z")
TARGET_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*:[A-Za-z_][A-Za-z0-9_]*\Z")


class CatalogError(ValueError):
    """The catalog or checkout violates the declared product boundary."""


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise CatalogError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _load_catalog(path: Path) -> dict[str, object]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise CatalogError(f"catalog unavailable: {path}") from exc
    if len(raw) > MAX_CATALOG_BYTES:
        raise CatalogError("catalog exceeds 128 KiB")
    try:
        value = json.loads(raw, object_pairs_hook=_unique_object)
    except CatalogError:
        raise
    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise CatalogError("catalog is not bounded UTF-8 JSON") from exc
    if type(value) is not dict:
        raise CatalogError("catalog root must be an object")
    return value


def _relative_path(value: object, field: str) -> str:
    if type(value) is not str or not value or len(value) > 240:
        raise CatalogError(f"{field} must be a bounded relative path")
    if "\\" in value:
        raise CatalogError(f"{field} must use POSIX separators")
    path = PurePosixPath(value)
    if path.is_absolute() or path.as_posix() != value or any(
        part in ("", ".", "..") for part in path.parts
    ):
        raise CatalogError(f"{field} is not canonical: {value}")
    return value


def _regular_file(root: Path, relative: str) -> bool:
    path = root.joinpath(*PurePosixPath(relative).parts)
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise CatalogError(f"unable to inspect path: {relative}") from exc
    return stat.S_ISREG(mode)


def _scripts(root: Path) -> dict[str, str]:
    path = root / "pyproject.toml"
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise CatalogError("pyproject.toml is unavailable or invalid") from exc
    scripts = data.get("project", {}).get("scripts", {})
    if type(scripts) is not dict or any(
        type(name) is not str or type(target) is not str
        for name, target in scripts.items()
    ):
        raise CatalogError("project.scripts must be a string mapping")
    return scripts


def validate_catalog(
    root: Path,
    catalog_path: Path,
    *,
    transition_complete: bool = False,
) -> None:
    root = root.resolve()
    catalog = _load_catalog(catalog_path)
    if set(catalog) != {
        "schema", "owner_issue", "transition_pr", "base_commit", "components"
    }:
        raise CatalogError("catalog root has missing or unknown fields")
    if catalog["schema"] != SCHEMA:
        raise CatalogError("unsupported catalog schema")
    if catalog["owner_issue"] != OWNER_ISSUE:
        raise CatalogError("catalog must be owned by issue 1804")
    if catalog["transition_pr"] != TRANSITION_PR:
        raise CatalogError("catalog transition must be PR 1807")
    base = catalog["base_commit"]
    if type(base) is not str or re.fullmatch(r"[0-9a-f]{40}", base) is None:
        raise CatalogError("base_commit must be a full lowercase commit SHA")
    components = catalog["components"]
    if type(components) is not list or not 1 <= len(components) <= MAX_COMPONENTS:
        raise CatalogError("components must contain 1..32 entries")

    scripts = _scripts(root)
    ids: set[str] = set()
    paths: set[str] = set()
    console_names: set[str] = set()
    path_count = 0

    for component in components:
        if type(component) is not dict or set(component) != COMPONENT_KEYS:
            raise CatalogError("component has missing or unknown fields")
        component_id = component["id"]
        if type(component_id) is not str or ID_RE.fullmatch(component_id) is None:
            raise CatalogError("component id is invalid")
        if component_id in ids:
            raise CatalogError(f"duplicate component id: {component_id}")
        ids.add(component_id)
        disposition = component["disposition"]
        if disposition not in DISPOSITIONS:
            raise CatalogError(f"unknown disposition for {component_id}")
        decision = component["decision"]
        if type(decision) is not str or not 20 <= len(decision) <= 500:
            raise CatalogError(f"decision is not bounded for {component_id}")

        groups: dict[str, list[str]] = {}
        for field in ("required_paths", "transition_paths", "post_transition_paths"):
            values = component[field]
            if type(values) is not list or any(type(item) is not str for item in values):
                raise CatalogError(f"{field} must be a string list for {component_id}")
            normalized = [_relative_path(item, field) for item in values]
            if normalized != sorted(normalized) or len(normalized) != len(set(normalized)):
                raise CatalogError(f"{field} must be sorted and unique for {component_id}")
            groups[field] = normalized
            path_count += len(normalized)
            for relative in normalized:
                if relative in paths:
                    raise CatalogError(f"path appears in multiple components: {relative}")
                paths.add(relative)

        if disposition == "retire-development-automation":
            if groups["required_paths"] or groups["post_transition_paths"]:
                raise CatalogError("retired components may contain only transition paths")
            if not groups["transition_paths"]:
                raise CatalogError("retired component has no transition paths")
        elif groups["transition_paths"]:
            raise CatalogError("only retired components may contain transition paths")
        if disposition == "hold-consumer-review" and groups["post_transition_paths"]:
            raise CatalogError("held components cannot defer required paths")

        for relative in groups["required_paths"]:
            if not _regular_file(root, relative):
                raise CatalogError(f"required regular file is absent: {relative}")
        for relative in groups["transition_paths"]:
            if transition_complete and _regular_file(root, relative):
                raise CatalogError(f"retired path remains after transition: {relative}")
        for relative in groups["post_transition_paths"]:
            if transition_complete and not _regular_file(root, relative):
                raise CatalogError(f"post-transition evidence is absent: {relative}")

        console = component["console_scripts"]
        if type(console) is not list or len(console) > 32:
            raise CatalogError(f"console_scripts must be a bounded list for {component_id}")
        for item in console:
            if type(item) is not dict or set(item) != CONSOLE_KEYS:
                raise CatalogError("console script has missing or unknown fields")
            name, target, phase = item["name"], item["target"], item["phase"]
            if type(name) is not str or CONSOLE_RE.fullmatch(name) is None:
                raise CatalogError("console script name is invalid")
            if type(target) is not str or TARGET_RE.fullmatch(target) is None:
                raise CatalogError(f"console target is invalid: {name}")
            if name in console_names:
                raise CatalogError(f"console script appears twice: {name}")
            console_names.add(name)
            if phase == "required":
                if disposition == "retire-development-automation":
                    raise CatalogError("retired console script cannot be required")
                if scripts.get(name) != target:
                    raise CatalogError(f"required console script mismatches: {name}")
            elif phase == "transition":
                if disposition != "retire-development-automation":
                    raise CatalogError("transition console script must be retired")
                if name in scripts and scripts[name] != target:
                    raise CatalogError(f"transition console script mismatches: {name}")
                if transition_complete and name in scripts:
                    raise CatalogError(f"retired console script remains: {name}")
            else:
                raise CatalogError(f"unknown console phase: {phase}")

    if ids != REQUIRED_COMPONENTS:
        missing = ", ".join(sorted(REQUIRED_COMPONENTS - ids))
        extra = ", ".join(sorted(ids - REQUIRED_COMPONENTS))
        raise CatalogError(f"component coverage mismatch; missing={missing}; extra={extra}")
    if path_count > MAX_PATHS:
        raise CatalogError("catalog contains more than 256 paths")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--catalog",
        type=Path,
        default=Path("docs/cutover-inventory/v2-product-scope-catalog-20261203.json"),
    )
    parser.add_argument("--transition-complete", action="store_true")
    args = parser.parse_args(argv)
    catalog_path = args.catalog
    if not catalog_path.is_absolute():
        catalog_path = args.root / catalog_path
    try:
        validate_catalog(
            args.root,
            catalog_path,
            transition_complete=args.transition_complete,
        )
    except CatalogError as exc:
        print(f"product-scope catalog invalid: {exc}", file=sys.stderr)
        return 2
    print("product-scope catalog valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

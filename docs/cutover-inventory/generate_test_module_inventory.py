"""Reproduce the frozen V1 test-module path inventory from local Git commits."""

import argparse
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys


V1_TEST_DIRS = ("tests",)
V2_TEST_DIRS = ("tests", "plugins/aquarium/tests", "integration_tests")
ACCEPTED_RENAMES = {
    "tests/test_development_cas_integration.py":
        "plugins/aquarium/tests/test_aquarium_development_cas_integration.py",
    "tests/test_development_committed_head.py":
        "plugins/aquarium/tests/test_aquarium_development_committed_head.py",
    "tests/test_development_journal.py":
        "plugins/aquarium/tests/test_aquarium_development_journal.py",
    "tests/test_streaming_replay.py":
        "plugins/aquarium/tests/test_aquarium_streaming_replay.py",
}
HEADER = ("v1_path", "match_kind", "candidate_path", "candidate_revision")


class InventoryError(ValueError):
    """The supplied trees cannot produce an unambiguous inventory."""


def git_output(repo, *args):
    result = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(repo), *args], capture_output=True, check=False
    )
    if result.returncode:
        diagnostic = result.stderr.decode("utf-8", errors="replace").strip()
        raise InventoryError(f"Git {args[0]} failed in {repo}: {diagnostic}")
    return result.stdout


def test_paths(repo, revision, directories):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise InventoryError(f"Expected a full lowercase commit SHA: {revision!r}")
    resolved = git_output(repo, "rev-parse", "--verify", f"{revision}^{{commit}}")
    if resolved.strip() != revision.encode("ascii"):
        raise InventoryError(f"Pin does not identify a commit directly: {revision}")
    raw_paths = git_output(repo, "ls-tree", "-r", "-z", "--name-only", revision, "--", *directories)
    selected = []
    for raw_path in raw_paths.split(b"\0"):
        if not raw_path:
            continue
        basename = raw_path.rsplit(b"/", 1)[-1]
        if not (basename.startswith(b"test") and basename.endswith(b".py")):
            continue
        try:
            path = raw_path.decode("utf-8")
        except UnicodeDecodeError as error:
            raise InventoryError("Test paths must be UTF-8") from error
        if any(character in path for character in "\t\r\n"):
            raise InventoryError(f"Test path cannot be represented in the TSV: {path!r}")
        selected.append(path)
    return sorted(selected)


def index_by_basename(paths, label):
    index = {}
    for path in paths:
        basename = PurePosixPath(path).name
        if basename in index:
            raise InventoryError(
                f"Duplicate {label} test basename {basename!r}: {index[basename]!r}, {path!r}"
            )
        index[basename] = path
    return index


def render_inventory(v1_paths, v2_paths, provider_paths, candidate, provider):
    index_by_basename(v1_paths, "V1")
    v2_index = index_by_basename(v2_paths, "V2")
    provider_index = index_by_basename(provider_paths, "provider")
    v1_set = set(v1_paths)
    v2_set = set(v2_paths)
    for source in ACCEPTED_RENAMES:
        if source not in v1_set:
            raise InventoryError(f"Frozen rename source is missing: {source}")
    rows = [HEADER]
    for path in sorted(v1_paths):
        basename = PurePosixPath(path).name
        if basename in v2_index:
            row = (path, "same-basename", v2_index[basename], candidate)
        elif path in ACCEPTED_RENAMES:
            target = ACCEPTED_RENAMES[path]
            if target not in v2_set:
                raise InventoryError(f"Accepted rename target is missing: {target}")
            row = (path, "accepted-rename", target, candidate)
        elif basename in provider_index:
            row = (path, "provider-same-basename", provider_index[basename], provider)
        else:
            row = (path, "no-listed-match", "-", "-")
        rows.append(row)
    return ("\n".join("\t".join(row) for row in rows) + "\n").encode("utf-8")


def generate_inventory(repo, provider_repo, v1, candidate, provider):
    return render_inventory(
        test_paths(repo, v1, V1_TEST_DIRS),
        test_paths(repo, candidate, V2_TEST_DIRS),
        test_paths(provider_repo, provider, V1_TEST_DIRS),
        candidate,
        provider,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2],
                        help="local repository containing the V1 and V2 commits")
    parser.add_argument("--provider-repo", type=Path,
                        help="local GENESIS repository (defaults to --repo)")
    parser.add_argument("--v1", required=True, help="full frozen V1 commit SHA")
    parser.add_argument("--candidate", required=True, help="full V2 commit SHA")
    parser.add_argument("--provider", required=True, help="full provider commit SHA")
    parser.add_argument("--check", type=Path,
                        help="compare generated bytes to this file instead of producing output")
    args = parser.parse_args(argv)
    try:
        inventory = generate_inventory(
            args.repo, args.provider_repo or args.repo, args.v1, args.candidate, args.provider
        )
        if args.check is not None:
            if inventory != args.check.read_bytes():
                print(f"Inventory differs from pinned trees: {args.check}", file=sys.stderr)
                return 1
            print(f"Inventory matches pinned trees: {args.check}", file=sys.stderr)
        else:
            sys.stdout.buffer.write(inventory)
    except (InventoryError, OSError) as error:
        print(f"Inventory error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

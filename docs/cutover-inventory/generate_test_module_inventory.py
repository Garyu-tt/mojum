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
RETAINED_PRODUCT_RENAMES = {
    "tests/test_infant_existing_journal.py":
        "plugins/aquarium/tests/test_infant_play_existing_journal.py",
    "tests/test_room_contract_immutable.py":
        "tests/test_world_room_immutable.py",
    "tests/test_room_replay_cli.py":
        "plugins/aquarium/tests/test_aquarium_room_replay_cli.py",
    "tests/test_room_start_preflight.py":
        "plugins/aquarium/tests/test_aquarium_room_start_preflight.py",
}
RETAINED_PRODUCT_RENAMES_BATCH2 = {
    "tests/test_cli_replay_smoke_peer3.py":
        "plugins/aquarium/tests/test_aquarium_cli_replay_smoke_peer3.py",
    "tests/test_twin_study.py":
        "plugins/aquarium/tests/test_genesis_twin_study.py",
}
RETAINED_PRODUCT_RENAMES_BATCH3 = {
    "tests/test_cli_batch_budget.py":
        "plugins/aquarium/tests/test_aquarium_cli_budget.py",
}
RETAINED_PRODUCT_RENAMES_BATCH4 = {
    "tests/test_cli_sensory_scene.py":
        "plugins/aquarium/tests/test_aquarium_sensory_export_roundtrip.py",
}
RETAINED_PRODUCT_RENAMES_BATCH5 = {
    "tests/test_controller_raw_wire.py":
        "plugins/aquarium/tests/test_developmental_brain.py",
}
RETAINED_PRODUCT_RENAMES_BATCH6 = {
    "tests/test_sim_pinned_graph_hash.py":
        "plugins/aquarium/tests/test_sim_restore_replay.py",
}
RETAINED_PRODUCT_RENAMES_BATCH7 = {
    "tests/test_legion_http_response_cleanup.py":
        "tests/test_gpu_legion_canary.py",
}
RETAINED_PRODUCT_RENAMES_BATCH8 = {
    "tests/test_package_room_designer.py":
        "tests/test_room_designer_source_build.py",
}
HEADER = ("v1_path", "match_kind", "candidate_path", "candidate_revision")
SPARTAN_RETIREMENT = "Spartan local development-agent orchestration retired by #1804"
QA_RETIREMENT = "Local development-agent QA/PR evidence tooling retired by #1804"
MERGE_RETIREMENT = "Local development-agent merge evaluator retired by #1804"
RETIRED_DEVELOPMENT_TESTS = {
    "tests/test_spartan_budget_private_storage.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_capacity_connect_cleanup.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_capacity_probe.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_coordinator.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_coordinator_connect_cleanup.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_coordinator_privacy.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_inflight_audit.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_inflight_exact_cost.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_inflight_meter.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_lifetime_budget.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_local_fleet.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_mirbi_profile.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_patch_guard.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_patch_preflight.py": SPARTAN_RETIREMENT,
    "tests/test_spartan_worktree.py": SPARTAN_RETIREMENT,
    "tests/test_qa_work_queue.py": QA_RETIREMENT,
    "tests/test_qa_lifecycle.py": QA_RETIREMENT,
    "tests/test_qa_runnable_selection.py": QA_RETIREMENT,
    "tests/test_qa_ci_evidence.py": QA_RETIREMENT,
    "tests/test_qa_pr_snapshot.py": QA_RETIREMENT,
    "tests/test_pr_queue_triage.py": QA_RETIREMENT,
    "tests/test_independent_review_gate.py": QA_RETIREMENT,
    "tests/test_merge_gate.py": MERGE_RETIREMENT,
    "tests/test_merge_gate_aliases.py": MERGE_RETIREMENT,
    "tests/test_merge_gate_hybrid_state.py": MERGE_RETIREMENT,
    "tests/test_merge_gate_snapshot_input.py": MERGE_RETIREMENT,
    "tests/test_gpu_legion_fanout.py": "Spartan-specific GPU development-agent fanout retired by #1804",
    "tests/test_cpu_legion_multihost_capacity.py": "Spartan #478 multihost development-agent capacity retired by #1804",
}
RETIRED_EXTERNAL_AGENT_TESTS = {
    "tests/test_agent_heartbeat.py": "Cezar external developer-agent heartbeat (#717) retired by #1804 and #1811",
    "tests/test_agent_key_lifecycle.py": "Cezar external developer-agent key lifecycle (#1303) retired by #1804 and #1811",
    "tests/test_external_agent_ingress_limit.py": "Cezar external developer-agent ingress bounds (#1240) retired by #1804 and #1811",
}
RETIRED_LEGACY_CPU_WORKER_TESTS = {
    "tests/test_cpu_legion.py": "Legacy CPU software-development worker retired by #1804 and #1830",
}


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


def render_inventory(v1_paths, v2_paths, provider_paths, candidate, provider,
                     *, retire_development_automation=False,
                     retire_development_automation_final=False,
                     retire_legacy_cpu_worker_test=False,
                     retain_product_renames=False,
                     retain_product_renames_batch2=False,
                     retain_product_renames_batch3=False,
                     retain_product_renames_batch4=False,
                     retain_product_renames_batch5=False,
                     retain_product_renames_batch6=False,
                     retain_product_renames_batch7=False,
                     retain_product_renames_batch8=False):
    index_by_basename(v1_paths, "V1")
    v2_index = index_by_basename(v2_paths, "V2")
    provider_index = index_by_basename(provider_paths, "provider")
    v1_set = set(v1_paths)
    v2_set = set(v2_paths)
    accepted_renames = dict(ACCEPTED_RENAMES)
    retain_product_renames_batch7 = retain_product_renames_batch7 or retain_product_renames_batch8
    retain_product_renames_batch6 = retain_product_renames_batch6 or retain_product_renames_batch7
    retain_product_renames_batch5 = retain_product_renames_batch5 or retain_product_renames_batch6
    retain_product_renames_batch4 = retain_product_renames_batch4 or retain_product_renames_batch5
    retain_product_renames_batch3 = retain_product_renames_batch3 or retain_product_renames_batch4
    if (retain_product_renames or retain_product_renames_batch2
            or retain_product_renames_batch3):
        accepted_renames.update(RETAINED_PRODUCT_RENAMES)
    if retain_product_renames_batch2 or retain_product_renames_batch3:
        accepted_renames.update(RETAINED_PRODUCT_RENAMES_BATCH2)
    if retain_product_renames_batch3:
        accepted_renames.update(RETAINED_PRODUCT_RENAMES_BATCH3)
    if retain_product_renames_batch4:
        accepted_renames.update(RETAINED_PRODUCT_RENAMES_BATCH4)
    if retain_product_renames_batch5:
        accepted_renames.update(RETAINED_PRODUCT_RENAMES_BATCH5)
    if retain_product_renames_batch6:
        accepted_renames.update(RETAINED_PRODUCT_RENAMES_BATCH6)
    if retain_product_renames_batch7:
        accepted_renames.update(RETAINED_PRODUCT_RENAMES_BATCH7)
    if retain_product_renames_batch8:
        accepted_renames.update(RETAINED_PRODUCT_RENAMES_BATCH8)
    for source in accepted_renames:
        if source not in v1_set:
            raise InventoryError(f"Frozen rename source is missing: {source}")
    retired_tests = {}
    if retire_development_automation or retire_development_automation_final:
        retired_tests.update(RETIRED_DEVELOPMENT_TESTS)
    if retire_development_automation_final:
        retired_tests.update(RETIRED_EXTERNAL_AGENT_TESTS)
    if retire_legacy_cpu_worker_test:
        retired_tests.update(RETIRED_LEGACY_CPU_WORKER_TESTS)
    rows = [(*HEADER, "scope_rationale") if retired_tests else HEADER]
    for path in sorted(v1_paths):
        basename = PurePosixPath(path).name
        if basename in v2_index:
            row = (path, "same-basename", v2_index[basename], candidate)
        elif path in accepted_renames:
            target = accepted_renames[path]
            if target not in v2_set:
                raise InventoryError(f"Accepted rename target is missing: {target}")
            row = (path, "accepted-rename", target, candidate)
        elif basename in provider_index:
            row = (path, "provider-same-basename", provider_index[basename], provider)
        else:
            row = (path, "no-listed-match", "-", "-")
        if retired_tests:
            rationale = retired_tests.get(path, "-")
            if rationale != "-":
                row = (path, "intentionally-retired", row[2], row[3])
            row = (*row, rationale)
        rows.append(row)
    return ("\n".join("\t".join(row) for row in rows) + "\n").encode("utf-8")


def generate_inventory(repo, provider_repo, v1, candidate, provider,
                       *, retire_development_automation=False,
                       retire_development_automation_final=False,
                       retire_legacy_cpu_worker_test=False,
                       retain_product_renames=False,
                       retain_product_renames_batch2=False,
                       retain_product_renames_batch3=False,
                       retain_product_renames_batch4=False,
                       retain_product_renames_batch5=False,
                       retain_product_renames_batch6=False,
                       retain_product_renames_batch7=False,
                       retain_product_renames_batch8=False):
    return render_inventory(
        test_paths(repo, v1, V1_TEST_DIRS),
        test_paths(repo, candidate, V2_TEST_DIRS),
        test_paths(provider_repo, provider, V1_TEST_DIRS),
        candidate,
        provider,
        retire_development_automation=retire_development_automation,
        retire_development_automation_final=retire_development_automation_final,
        retire_legacy_cpu_worker_test=retire_legacy_cpu_worker_test,
        retain_product_renames=retain_product_renames,
        retain_product_renames_batch2=retain_product_renames_batch2,
        retain_product_renames_batch3=retain_product_renames_batch3,
        retain_product_renames_batch4=retain_product_renames_batch4,
        retain_product_renames_batch5=retain_product_renames_batch5,
        retain_product_renames_batch6=retain_product_renames_batch6,
        retain_product_renames_batch7=retain_product_renames_batch7,
        retain_product_renames_batch8=retain_product_renames_batch8,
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
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--retire-development-automation", action="store_true",
                       help="apply the initial #1804 scope and add the scope_rationale column")
    scope.add_argument("--retire-development-automation-final", action="store_true",
                       help="apply the final #1804 scope including #1811 and add the scope_rationale column")
    parser.add_argument("--retire-legacy-cpu-worker-test", action="store_true",
                        help="classify the exact legacy CPU worker test as retired under #1804 and #1830")
    retained = parser.add_mutually_exclusive_group()
    retained.add_argument("--retain-product-renames", action="store_true",
                          help="classify the first reviewed V2 product-test rename batch")
    retained.add_argument("--retain-product-renames-batch2", action="store_true",
                          help="classify both reviewed V2 product-test rename batches")
    retained.add_argument("--retain-product-renames-batch3", action="store_true",
                          help="classify all three reviewed V2 product-test rename batches")
    retained.add_argument("--retain-product-renames-batch4", action="store_true",
                          help="classify all four reviewed V2 product-test rename batches")
    retained.add_argument("--retain-product-renames-batch5", action="store_true",
                          help="classify all five reviewed V2 product-test rename batches")
    retained.add_argument("--retain-product-renames-batch6", action="store_true",
                          help="classify all six reviewed V2 product-test rename batches")
    retained.add_argument("--retain-product-renames-batch7", action="store_true",
                          help="classify all seven reviewed V2 product-test rename batches")
    retained.add_argument("--retain-product-renames-batch8", action="store_true",
                          help="classify all eight reviewed V2 product-test rename batches")
    parser.add_argument("--check", type=Path,
                        help="compare generated bytes to this file instead of producing output")
    args = parser.parse_args(argv)
    try:
        inventory = generate_inventory(
            args.repo, args.provider_repo or args.repo, args.v1, args.candidate, args.provider,
            retire_development_automation=args.retire_development_automation,
            retire_development_automation_final=args.retire_development_automation_final,
            retire_legacy_cpu_worker_test=args.retire_legacy_cpu_worker_test,
            retain_product_renames=args.retain_product_renames,
            retain_product_renames_batch2=args.retain_product_renames_batch2,
            retain_product_renames_batch3=args.retain_product_renames_batch3,
            retain_product_renames_batch4=args.retain_product_renames_batch4,
            retain_product_renames_batch5=args.retain_product_renames_batch5,
            retain_product_renames_batch6=args.retain_product_renames_batch6,
            retain_product_renames_batch7=args.retain_product_renames_batch7,
            retain_product_renames_batch8=args.retain_product_renames_batch8,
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

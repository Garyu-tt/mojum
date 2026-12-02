# Remaining frozen V1 test paths at 5d481cf

The [5d481cf inventory](v1-test-module-migration-20261202-5d481cf.tsv) lists
48 V1 paths without a match under the original basename and four approved
rename rules. All entries below are pinned to that inventory. Names in the
V1 column are relative to the frozen V1 `tests/` directory. Related test
paths in the accepted V2 tree are starting points for assertion-level
comparison. This classification records neither test equivalence nor a
product decision to exclude a surface from the cutover.

## Related tests at different paths (8)

| Frozen V1 module | Accepted V2 test path to compare | Introducing PR |
| --- | --- | ---: |
| `test_cli_replay_smoke_peer3.py` | `plugins/aquarium/tests/test_aquarium_cli_replay_smoke_peer3.py` | #1640 |
| `test_infant_existing_journal.py` | `plugins/aquarium/tests/test_infant_play_existing_journal.py` | #1736 |
| `test_offline_viewer_controls.py` | `plugins/aquarium/tests/test_offline_viewer_playback_controls.py` | #1657 |
| `test_package_room_designer.py` | `plugins/aquarium/tests/test_room_designer_package.py` | #1625 |
| `test_room_contract_immutable.py` | `tests/test_world_room_immutable.py` | #1642 |
| `test_room_replay_cli.py` | `plugins/aquarium/tests/test_aquarium_room_replay_cli.py` | #1640 |
| `test_room_start_preflight.py` | `plugins/aquarium/tests/test_aquarium_room_start_preflight.py` | #1640 |
| `test_twin_study.py` | `plugins/aquarium/tests/test_genesis_twin_study.py` | #1762 |

These paths are present in the accepted tree. Their introducing PRs are
identified by first-parent path-addition history. Keep the four original
inventory mappings unchanged so the snapshots remain directly comparable.

A direct comparison of the frozen and candidate test files establishes the
following specific assertion dispositions for six rows:

| Frozen suite | Archived cases | Disposition at 5d481cf |
| --- | ---: | --- |
| CLI peer3 reopen | 1 | Original journal reopen and mode-pin assertions; subprocess invokes the installed Aquarium in isolation from the temporary journal directory. |
| Room immutability | 6 | Test bodies unchanged; only the Core compatibility import differs. |
| Room replay CLI | 2 | Original pinned room/start replay assertions; installed isolated subprocess replaces the source-tree command. |
| Room start preflight | 2 | Original invalid-start and cold-reopen assertions; resources and imports come from the installed package. |
| Twin study | 13 | Test bodies unchanged; the study module is imported from the installed Aquarium. |
| Infant existing journal | 7 | All seven named archived cases remain; incompatible-history fixture now uses an Aquarium journal rather than a sensory lab journal, and zero-tick CLI rejection has a stricter exit/diagnostic check. An eighth case checks graph-file admission. Exact equivalence of the old different-lab fixture needs separate review. |

The five direct adaptations preserve 24 archived cases, and the infant
suite retains the seven named cases with the noted fixture change. The
installed-package workflow discovers the Core room suite through
`test_world_room*.py`; the Habitat workflow runs the other five suites.
The viewer-controls and room-designer packaging suites have redesigned
test methods and need separate assertion comparison.

## Existing documented assertion disposition (1)

`test_sim_pinned_graph_hash.py` has the previously documented disposition
in [Required CI coverage](REQUIRED_CI_COVERAGE.md#disposition-of-the-two-graph-and-fixture-regression-gaps).
That evidence is recorded separately from the mechanical path inventory.

## Related installed contract suites for further comparison (4)

| Frozen V1 module | Related V2 tests to inspect |
| --- | --- |
| `test_cli_batch_budget.py` | `plugins/aquarium/tests/test_aquarium_cli_budget.py`, `plugins/aquarium/tests/test_infant_play_batch_budget.py` |
| `test_cli_sensory_scene.py` | `plugins/aquarium/tests/test_aquarium_cli_sensory_scene.py` |
| `test_controller_raw_wire.py` | `tests/test_reactive_controller_standalone.py`, `plugins/aquarium/tests/test_aquarium_wire.py` |
| `test_sensory_graph_input.py` | `plugins/aquarium/tests/test_graph_cli_json.py`, `plugins/aquarium/tests/test_graph_byte_limit.py`, `plugins/aquarium/tests/test_aquarium_graph_execution_admission.py` |

## Development and provider review (2)

- `test_development.py`
- `test_genesis_prefix_sweep.py`

Compare these paths against the restored Aquarium lifecycle and
`test_development_clock.py` suites and the pinned GENESIS provider test tree.
The provider's eight test paths do not include either basename. An equivalent
assertion set and corresponding execution evidence remain to be established.

## Optional distribution and example review (6)

- `test_cloth_flex_mujoco317_current_main.py`
- `test_cloth_flex_mujoco_runtime.py`
- `test_cloth_flex_spike.py`
- `test_optional_integrations.py`
- `test_rigid_cloth_benchmark.py`
- `test_vizdoom_example.py`

These legacy tests identify optional simulation integrations, example
surfaces and catalog validation for explicit distribution-scope review.
The installed V2 optional dependency and package-contract tests are related
coverage. Their presence does not establish that each old example or
integration is part of the current wheel contract.

## Legacy compute and service tools (8)

- `test_cpu_legion.py`
- `test_cpu_legion_multihost_capacity.py`
- `test_gpu_legion_artifact_check.py`
- `test_gpu_legion_canary.py`
- `test_gpu_legion_capped_placement.py`
- `test_gpu_legion_fanout.py`
- `test_gpu_legion_plan.py`
- `test_legion_http_response_cleanup.py`

Review separately from the installed offline Core/Aquarium runtime. The
restored offline placement and capacity contracts have their own test paths.
The absence of these old tool paths leaves their scope and parity open.

## Legacy QA metadata and queue review (4)

- `test_pr_queue_triage.py`
- `test_qa_pr_snapshot.py`
- `test_qa_runnable_selection.py`
- `test_qa_work_queue.py`

The accepted tree contains offline QA evidence, review, lifecycle and merge
preflight tests. Their path correspondence is already in the inventory.
The four queue/snapshot paths above still need a separate comparison at this
revision. Subsequently, #1765 was accepted as integration commit
`b3cedf1a427a4b2709e50bdeaa5a36636412b06b` on 2026-12-02 and addresses the
runnable-selection path. That later acceptance is outside the 5d481cf snapshot.

## Legacy worker coordination and budget tools (15)

- `test_spartan_budget_private_storage.py`
- `test_spartan_capacity_connect_cleanup.py`
- `test_spartan_capacity_probe.py`
- `test_spartan_coordinator.py`
- `test_spartan_coordinator_connect_cleanup.py`
- `test_spartan_coordinator_privacy.py`
- `test_spartan_inflight_audit.py`
- `test_spartan_inflight_exact_cost.py`
- `test_spartan_inflight_meter.py`
- `test_spartan_lifetime_budget.py`
- `test_spartan_local_fleet.py`
- `test_spartan_mirbi_profile.py`
- `test_spartan_patch_guard.py`
- `test_spartan_patch_preflight.py`
- `test_spartan_worktree.py`

These legacy tool paths need a separate scope decision for the cutover.
The current offline runtime and metadata-only checks do not establish
coverage of the original worker coordination contracts.

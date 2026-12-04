# P0 scope correction for V2 development automation (#1804)

The owner scope correction on 2026-12-03 retires Spartan and local
development-agent orchestration from the active V2 product. The frozen V1
cutover history and independent product acceptance evidence remain available.
Ordinary hosted CI, required checks and branch protection continue to apply.

This inventory records the first cleanup against the pre-cleanup accepted
integration `c898a539bad0e326b133dd25233c78fd2b7c5699` and its subsequent
accepted update `f86c29b9a657d2ec9a4a86adcf38bea3995f92f7` (#1796). The frozen V1
reference remains `074b14c152c8c5e3291e6e56595255386a751af9` and the GENESIS
provider remains `5d8848103f3e3f11ea6735afb70209b4bce83212`. Paths are
relative to the Mojum root. The accepted V2 restoration PR numbers below
provide provenance for removal; their merged history is preserved.

## First cleanup of active product sources and tests

| Source in the pre-cleanup V2 tree | V2 restoration PR | Matching V1 test paths removed from V2 |
| --- | --- | --- |
| `src/mojum_compat/spartan_inflight_audit.py` | #1800 | `tests/test_spartan_inflight_audit.py` |
| `src/mojum_compat/gpu_legion_fanout.py` | #1797 | `tests/test_gpu_legion_fanout.py` |
| `src/mojum_compat/cpu_legion_multihost_capacity.py` | #1778 | `tests/test_cpu_legion_multihost_capacity.py` |
| `src/mojum_compat/qa_work_queue.py` | #1766 | `tests/test_qa_work_queue.py` |
| `src/mojum_compat/qa_lifecycle.py` | #1750 | `tests/test_qa_lifecycle.py` |
| `src/mojum_compat/qa_runnable_selection.py` | #1765 | `tests/test_qa_runnable_selection.py` |
| `src/mojum_compat/qa_ci_evidence.py` | #1746 | `tests/test_qa_ci_evidence.py` |
| `src/mojum_compat/qa_pr_snapshot.py` | #1768 | `tests/test_qa_pr_snapshot.py` |
| `src/mojum_compat/pr_queue_triage.py` | #1772 | `tests/test_pr_queue_triage.py` |
| `src/mojum_compat/independent_review_gate.py` | #1753 | `tests/test_independent_review_gate.py` |
| `src/mojum_core/merge_gate.py` | #1758 | `tests/test_merge_gate.py`, `tests/test_merge_gate_aliases.py`, `tests/test_merge_gate_hybrid_state.py`, `tests/test_merge_gate_snapshot_input.py` |

The audit and GPU fanout originate in frozen V1 `tools/spartan_inflight_audit.py`
(#496) and `tools/gpu_legion_fanout.py` (#582). The multihost capacity planner
originates in `tools/cpu_legion_capacity.py` (#494) under the Spartan CPU
Legion work (#478). The local queue and evidence contracts originate in the
corresponding `src/mojum/qa_*.py`, `src/mojum/independent_review_gate.py`,
`src/mojum/merge_gate.py` and `tools/pr_queue_triage.py` V1 paths. Their
purpose is local development-agent supervision, PR triage and acceptance
evaluation. No active product source imports these eleven retired modules.

### Packaging, documentation and installed checks

| Surface | Exact removed or changed items |
| --- | --- |
| `pyproject.toml` | Five retired console entry points `mojum-spartan-inflight-audit`, `mojum-gpu-fanout`, `mojum-multihost-capacity`, `mojum-pr-queue-triage`, `mojum-merge-gate`. The deleted modules leave the automatically discovered Core package. Core declares `dependencies = []`; no mandatory runtime dependency change is needed. |
| Standalone docs and example | `docs/CPU_LEGION_MULTIHOST_CAPACITY_R01.md`, `docs/GPU_LEGION_FANOUT_R01.md`, `examples/cpu_legion_inventory.example.json`. |
| `README.md` | Sections headed **Select runnable QA work offline**, **Claim local QA jobs across processes**, **Admit a public pull-request snapshot offline**, **Triage a bounded pull-request queue offline**, **Inspect a CI evidence snapshot offline**, **Validate a hypothetical QA state transition offline**, **Evaluate independent review evidence offline**, **Preflight an exact-head merge snapshot**, **Plan bounded capacity across synthetic host inventories**, **Fan out bounded work across two local model replicas**, and **Audit completed model-call concurrency from local telemetry**. |
| Installed smoke fixtures | `integration_tests/installed_gpu_fanout_smoke.py`, `integration_tests/installed_spartan_inflight_audit_smoke.py` removed. Their calls in `integration_tests/installed_aquarium_launcher_smoke.py` are removed. |
| `.github/workflows/v2-installed-package.yml` | Removed dedicated steps **Verify installed multi-host capacity advisory**, **Verify installed loopback GPU fanout**, **Verify installed Spartan in-flight audit**, **Verify installed offline CI evidence evaluator**, **Verify installed offline PR queue triage**, **Verify installed independent review evidence evaluator**, **Verify installed exact-head merge preflight**. |
| Package-boundary regression | `integration_tests/installed_product_scope_smoke.py` verifies all fourteen retired module imports and five console entry points/launchers are absent from the installed wheel and environment after the external-agent resolution in #1811 and the unified audit in #1816. It runs in **Verify retired development tooling is absent** in the existing installed-package workflow and in `integration_tests/installed_aquarium_launcher_smoke.py`. |

The workflow names, job contexts, product smoke checks, independent mesh and
motor-gate QA and all required branch checks remain in place. The removed
offline merge evaluator was a local development tool. Hosted branch protection
and actual review/merge requirements are independent of that package module.

## PR dispositions

| PR | Verified scope and disposition |
| --- | --- |
| [#1802](https://github.com/Garyu-tt/mojum/pull/1802), head `ac5ec61` | Proposed Spartan patch preflight in `src/mojum_compat/spartan_patch_preflight.py`, `tests/test_spartan_patch_preflight.py`, `integration_tests/installed_spartan_patch_preflight_smoke.py`, with `pyproject.toml`, `README.md`, `.github/workflows/v2-installed-package.yml` and `integration_tests/installed_aquarium_launcher_smoke.py` wiring. Entire delta is obsolete under #1804. Closed unmerged after scope verification. |
| [#1803](https://github.com/Garyu-tt/mojum/pull/1803), head `be04b325` | Only changes `tests/test_spartan_inflight_audit.py`. Entire delta covers the retired #1800 tool. Closed unmerged after scope verification. |
| [#1796](https://github.com/Garyu-tt/mojum/pull/1796) | Ordinary product archival regression and CI. Independently accepted and merged at `f86c29b9a657d2ec9a4a86adcf38bea3995f92f7` after all 15 CI families and 63 Actions jobs passed. |

Other V1 PRs in the [frozen cutover inventory](v1-cutover-pr-inventory.tsv)
remain candidates for individual scope verification. Development-only
candidate PR numbers from that pinned inventory include #512, #612, #688,
#714, #741, #742, #744, #749, #889, #945, #985, #986, #1000, #1089, #1111,
#1151, #1325 and #1535. The #697 catalog-related candidates #720, #730 and
#732, the #701 candidate #745, and the #986 QA follow-up #1027 need the same
exact-head review before disposition. Mixed bundles #1449 (NATS, Spartan
and kinematics) and #1529 (CPU Legion, school file admission and neural
LOD) require individual path classification. The table is historical, so
current PR status, base and full head delta must be checked before closure.

## Frozen test reclassification and current release evidence

All 254 frozen V1 module identities remain in the path inventory. The first
cleanup reclassifies exactly 28 frozen paths as `intentionally-retired`
with scope rationale. Fourteen were present under V2 test paths before
cleanup, and fourteen were already absent. The exact Spartan set comprises
the following 15 paths.

- `tests/test_spartan_budget_private_storage.py`
- `tests/test_spartan_capacity_connect_cleanup.py`
- `tests/test_spartan_capacity_probe.py`
- `tests/test_spartan_coordinator.py`
- `tests/test_spartan_coordinator_connect_cleanup.py`
- `tests/test_spartan_coordinator_privacy.py`
- `tests/test_spartan_inflight_audit.py`
- `tests/test_spartan_inflight_exact_cost.py`
- `tests/test_spartan_inflight_meter.py`
- `tests/test_spartan_lifetime_budget.py`
- `tests/test_spartan_local_fleet.py`
- `tests/test_spartan_mirbi_profile.py`
- `tests/test_spartan_patch_guard.py`
- `tests/test_spartan_patch_preflight.py`
- `tests/test_spartan_worktree.py`

The other 13 comprise the QA/PR/merge, fanout and multihost test paths in
the first table. These are explicit frozen paths in the [inventory
generator](generate_test_module_inventory.py), with a rationale for each.
The original archived source, tests, docs and CI remain at the frozen V1
reference. In particular the archived `tools/spartan_*.py` source and
`.github/workflows/spartan-*.yml` workflows are historical evidence and
should not be restored to active V2.

| Frozen path classification | Pre-cleanup, original matching | Pre-cleanup, #1804 scope | First cleanup tree, #1804 scope |
| --- | ---: | ---: | ---: |
| Same basename under active V2 test directories | 217 | 203 | 203 |
| Accepted rename | 4 | 4 | 4 |
| Same basename in pinned GENESIS provider | 2 | 2 | 2 |
| No listed match requiring separate product/scope review | 31 | 17 | 17 |
| Intentionally retired | — | 28 | 28 |
| Total frozen modules | 254 | 254 | 254 |
| Retired paths still having a test counterpart | — | 14 | 0 |

The first cleanup tree column is verified against the published immutable
source and generator commit `8228b497c9eb37794991d8ace9a845a2f0200d15` in
the [scoped TSV](v1-test-module-migration-p0-8228b497c9eb37794991d8ace9a845a2f0200d15.tsv).
All 28 retired rows have no remaining candidate test counterpart.
The `candidate_path` and `candidate_revision` columns continue
to report any actual matching path and tree, including a retired path
still present in the input tree. A retired match does not count as a
coverage requirement. The explicit `scope_rationale` column records the
scope decision. Default invocation reproduces the original four-column
historical table format byte-for-byte, with no retirement override.

Reproduce the published scoped inventory from the checkout root (the three
pins must be present in the local repository).

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate 8228b497c9eb37794991d8ace9a845a2f0200d15 \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation > \
  docs/cutover-inventory/v1-test-module-migration-p0-8228b497c9eb37794991d8ace9a845a2f0200d15.tsv
```

Use the same pins and flag with `--check <new-file>` to verify the generated
bytes. The `--retire-development-automation` flag retains the initial
28-path classification for this historical snapshot. All earlier TSVs and
the historical coverage narrative remain available.

## Reviewed product surfaces and resolved consumer review

Do not infer retirement from a name alone. The following modules have
development-oriented origins but broader diagnostic or security potential.
The accepted [product-scope catalog](v2-product-scope-catalog-20261203.json)
(#1809) retains CPU capacity, GPU diagnostics and Mesh infrastructure as
product runtime. Its external-agent hold was resolved by the accepted #1811
consumer review, with the installed absence audit extended in #1816.
The pre-cleanup product source imports no modules in the CPU, GPU or
external-agent groups below; the references are primarily in tests, packaging,
README and CI. The catalog records explicit path and console-script decisions.

| Surface and exact active paths | Frozen provenance, V2 PR | Current disposition |
| --- | --- | --- |
| `src/mojum_compat/cpu_legion_capacity.py`, `tests/test_cpu_legion_capacity.py`, `mojum-local-capacity` | `src/mojum/cpu_legion_capacity.py` (#490), originally a read-only cgroup capacity preflight for Spartan #478; #1728 | Retain the generic local cgroup capacity diagnostic as product runtime under #1809. |
| `src/mojum_compat/gpu_legion_plan.py`, `src/mojum_compat/gpu_legion_artifact_check.py`, `src/mojum_compat/gpu_legion_canary.py` | Frozen `tools/gpu_legion_plan.py` and `tools/gpu_legion_artifact_check.py` (#504 under #478), `tools/gpu_legion_canary.py` (#509); #1782, #1790/#1791, #1793 | Retain GPU placement, model artifact integrity and loopback canary as product model diagnostics under #1809. |
| `tests/test_gpu_legion_plan.py`, `tests/test_gpu_legion_capped_placement.py`, `tests/test_gpu_legion_artifact_check.py`, `tests/test_gpu_legion_canary.py`, `integration_tests/installed_gpu_placement_smoke.py`, `integration_tests/installed_gpu_canary_smoke.py`, `examples/gpu_legion_7xp106.synthetic.json`, `docs/GPU_LEGION_CAPPED_PLACEMENT_R01.md`, `docs/GPU_LEGION_LOOPBACK_CANARY_R01.md` | GPU diagnostics above | Keep matching coverage, examples, installed checks and CLI entries `mojum-gpu-placement`, `mojum-gpu-artifact-check`, `mojum-gpu-canary` while their module contracts remain active. |
| `src/mojum_compat/agent_heartbeat.py`, `src/mojum_compat/agent_key_lifecycle.py`, `src/mojum_compat/external_agent_ingress_limit.py` and `tests/test_agent_heartbeat.py`, `tests/test_agent_key_lifecycle.py`, `tests/test_external_agent_ingress_limit.py` | Frozen `src/mojum/` modules; external Cezar agent work #717, key lifecycle #1303, ingress #1240, heartbeat fix #1422; #1737, #1755, #1745/#1748 | Retired by #1811 after named product consumer review. The [resolution evidence](P0_EXTERNAL_AGENT_SECURITY_RESOLUTION_20261203.md) retains Mesh and Noosphere product security. |
| `src/mojum_compat/mesh_contract.py`, `src/mojum_compat/fencing.py`, `src/mojum_compat/placement.py`, `src/mojum_compat/placement_verify.py`, `src/mojum_compat/nats_delivery_contract.py` | Product Mesh #12 and Noosphere #8 work, including fencing #31, advisory placement #50, placement verifier #524 and NATS product contract | Preserve genuine product mesh, fencing, placement and messaging. |

Accepted PR #1810 removed the development-only optional integration entries
`fleet` #696, `eval` #697 and `schedule` #701 from
`src/mojum_compat/data/optional_integrations.json`. The reviewed contract
`mojum.optional-integrations/2` retains eleven product entries, including
`multi` #698 (Mesh and Noosphere), and rejects the three retired entries.
The unit tests, installed offline console smoke and installed-package workflow
all enforce the eleven-entry receipt. See the [optional integration scope
correction](P0_OPTIONAL_INTEGRATION_SCOPE_20261203.md) for the exact issue
scope and current schema decision.

## Final scoped frozen test inventory after #1811 and #1816

The accepted #1811 resolution adds exactly three frozen test paths to the
development-automation retirement set, with Cezar provenance documented
in the [consumer review](P0_EXTERNAL_AGENT_SECURITY_RESOLUTION_20261203.md).

| Frozen test path | Retirement rationale |
| --- | --- |
| `tests/test_agent_heartbeat.py` | External developer-agent heartbeat (#717) |
| `tests/test_agent_key_lifecycle.py` | External developer-agent key lifecycle (#1303) |
| `tests/test_external_agent_ingress_limit.py` | External developer-agent ingress bounds (#1240) |

The [final scoped snapshot](v1-test-module-migration-p0-final-e97f4cd0c7305d8e9fd7552f8c44ae0bb3e01866.tsv)
is pinned to accepted integration `e97f4cd0c7305d8e9fd7552f8c44ae0bb3e01866`. The frozen V1
and provider pins are unchanged. The final mode retains all 254 frozen
identities and classifies 31 exact paths as intentionally retired.

| Frozen path classification | Initial retirement mode on this pin | Final retirement mode on this pin |
| --- | ---: | ---: |
| Same basename under active V2 test directories | 200 | 200 |
| Accepted rename | 4 | 4 |
| Same basename in pinned GENESIS provider | 2 | 2 |
| No listed match requiring separate product/scope review | 20 | 17 |
| Intentionally retired | 28 | 31 |
| Total frozen modules | 254 | 254 |
| Retired paths still having a test counterpart | 0 | 0 |

The three paths added by the final mode move from `no-listed-match` to
`intentionally-retired` on this pin. All 31 retired paths have no matching
candidate or provider test counterpart. If a later pinned tree has a
counterpart, the generator continues to report its actual path and
revision alongside the retirement decision. The separate installed
absence audit covers fourteen retired modules and five entry points
after #1816. Retained product security and required CI remain in scope.

Reproduce the final scoped snapshot with the new explicit flag.

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate e97f4cd0c7305d8e9fd7552f8c44ae0bb3e01866 \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-e97f4cd0c7305d8e9fd7552f8c44ae0bb3e01866.tsv
```

Omit `--check` to generate the same TSV bytes. The original four-column
mode and the initial `--retire-development-automation` mode continue
to reproduce all seven previously published inventories byte-for-byte.
Path evidence describes matches, absences and explicit scope decisions.
Assertion-level parity and execution of surviving tests require hosted
CI on the exact candidate.

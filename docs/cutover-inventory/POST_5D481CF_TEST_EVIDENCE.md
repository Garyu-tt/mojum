# Test-path evidence after the 5d481cf inventory

This follow-up is pinned to accepted integration
`55e1e8e0fb446c89938c18332116edd292de0021` (#1771), frozen V1
`074b14c152c8c5e3291e6e56595255386a751af9` and the GENESIS provider
`5d8848103f3e3f11ea6735afb70209b4bce83212`. It does not change the
[historical inventory](v1-test-module-migration-20261202-5d481cf.tsv) or
its [assertion dispositions](v1-unmatched-test-disposition-20261202-5d481cf.md).

| Mechanical path match | 5d481cf | 55e1e8e |
| --- | ---: | ---: |
| Same basename under active V2 tests | 199 | 206 |
| Explicit accepted rename | 4 | 4 |
| Same basename in the separate provider | 3 | 2 |
| No listed match | 48 | 42 |
| Total frozen test paths | 254 | 254 |

Six previously unmatched basenames now appear in the installed suites:
`test_qa_runnable_selection.py` (#1765), `test_qa_work_queue.py` (#1766),
`test_qa_pr_snapshot.py` (#1768), `test_genesis_prefix_sweep.py` (#1770),
`test_pr_queue_triage.py` (#1772), and `test_sensory_graph_input.py` (#1774).
The already matched `test_genesis_timeline.py` moved from a provider-only
match to an active Habitat match (#1767). #1771 also restored the historical
SensoryPlay wrong-lab fixture alongside the Aquarium fixture, without
changing that suite's filename.

## Existing controller wire assertion

The frozen `test_controller_raw_wire.py` path has no mechanical match.
Its read-only rejection and event-digest preservation assertions are
covered by `plugins/aquarium/tests/test_developmental_brain.py` in
`test_controller_replay_rejects_noncanonical_sqlite_wire`. The
[pinned Habitat job](https://github.com/Garyu-tt/mojum/actions/runs/46886408859/job/143478645598)
checked out `79dd38dcb905a7939de3d206392ba14be793b84a` (whose tree equals
5d481cf) and passed that exact case. This is specific assertion evidence;
the historical related-test suggestions and filename classifications are
not changed.

## Reproduce the pinned bytes

From the repository root with the three pinned Git objects available:

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate 55e1e8e0fb446c89938c18332116edd292de0021 \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --check docs/cutover-inventory/v1-test-module-migration-20261202-55e1e8e.tsv
```

These counts do not measure complete behavior or test execution. They
are not approval for #1589 or a decision about protected checks.

## Follow-up after #1779

The separate [86c11a5 snapshot](v1-test-module-migration-20261202-86c11a5.tsv)
uses the same frozen V1 and GENESIS provider. It records 210 same-basename
paths, four accepted renames, two provider-only paths and 38 paths with no
listed mechanical match (254 total). The only four classification changes
from 55e1e8e are new same-basename paths:

| Frozen test basename | Active V2 suite | Accepted PR |
| --- | --- | --- |
| `test_development.py` | `plugins/aquarium/tests/test_development.py` | #1773 |
| `test_optional_integrations.py` | `tests/test_optional_integrations.py` | #1776 |
| `test_cpu_legion_multihost_capacity.py` | `tests/test_cpu_legion_multihost_capacity.py` | #1778 |
| `test_rigid_cloth_benchmark.py` | `plugins/aquarium/tests/test_rigid_cloth_benchmark.py` | #1779 |

The frozen `test_cli_batch_budget.py` remains mechanically unmatched.
Its whole-batch rejection assertions are covered by
`plugins/aquarium/tests/test_aquarium_cli_budget.py` in
`test_exact_boundary_then_rejected_batch_preserves_journal`: the CLI
rejects the over-budget batch with exit 2, the persisted event identities
and hashes remain unchanged, and the reopened checkpoint and verified
chain still contain the original three events. The
[Python 3.13 Habitat job](https://github.com/Garyu-tt/mojum/actions/runs/46910741031/job/143565143039)
checked out accepted 325b615 and passed the named assertion in the isolated
installed suite. The test file is byte-identical at 86c11a5. This evidence
does not change the path classifier or establish the old Aquarium gate.

Reproduce the newer snapshot from the same three Git histories:

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate 86c11a513c38d4df9b719f82cf0a13dfef4b6c1d \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --check docs/cutover-inventory/v1-test-module-migration-20261202-86c11a5.tsv
```

# Retained product-test rename evidence — second batch

This 2026-12-03 follow-up to the
[first retained rename review](P0_RETAINED_TEST_RENAMES_20261203.md) records
two further frozen V1 product suites whose complete tests already run in V2
under package-specific names. The accepted V2 revision is
`905f5c356a63e71994c47644a4a0f311841b2db8`. Frozen V1 remains
`074b14c152c8c5e3291e6e56595255386a751af9`, and the separate GENESIS
provider remains `5d8848103f3e3f11ea6735afb70209b4bce83212`.

| Frozen V1 path | Retained V2 path | Exact review evidence |
| --- | --- | --- |
| `tests/test_cli_replay_smoke_peer3.py` | `plugins/aquarium/tests/test_aquarium_cli_replay_smoke_peer3.py` | The single new-journal, cold-reopen and neural-mode pin test is unchanged. V2 replaces source-tree `PYTHONPATH` execution with isolated installed `mojum_aquarium.aquarium` execution. |
| `tests/test_twin_study.py` | `plugins/aquarium/tests/test_genesis_twin_study.py` | All thirteen test methods and assertions are byte-identical. Only the implementation import moves from `mojum.twin_study` to `mojum_aquarium.twin_study`; the pinned `mojum.genesis` contract remains unchanged. |

These retained tests add no runtime, packaging, entry-point or CI definition
change. Together with the first batch they reduce product/scope review paths
from 17 to 11 while keeping all 31 development-automation retirements intact.

The immutable
[`v1-test-module-migration-p0-final-905f5c356a63e71994c47644a4a0f311841b2db8.tsv`](v1-test-module-migration-p0-final-905f5c356a63e71994c47644a4a0f311841b2db8.tsv)
contains all 254 frozen test paths. It records 200 same-basename matches, ten
accepted renames, two provider matches, 11 paths still requiring review and
31 intentional retirements.

Reproduce the snapshot from a checkout containing all three pinned commits.

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate 905f5c356a63e71994c47644a4a0f311841b2db8 \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final \
  --retain-product-renames-batch2 \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-905f5c356a63e71994c47644a4a0f311841b2db8.tsv
```

All nine earlier snapshots remain immutable and reproducible with their
original candidate revisions and generator modes.

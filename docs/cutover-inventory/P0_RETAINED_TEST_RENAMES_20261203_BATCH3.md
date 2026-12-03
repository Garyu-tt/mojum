# Retained product-test rename evidence — third batch

This 2026-12-03 follow-up records the frozen V1 CLI batch-budget regression
whose complete contract runs in the installed V2 Aquarium suite under an
architecture-specific name. The accepted V2 revision is
`c8076d4932c806b1ab9c9bec30ca170a25f40249`. Frozen V1 remains
`074b14c152c8c5e3291e6e56595255386a751af9`, and the separate GENESIS
provider remains `5d8848103f3e3f11ea6735afb70209b4bce83212`.

| Frozen V1 path | Retained V2 path | Review evidence |
| --- | --- | --- |
| `tests/test_cli_batch_budget.py` | `plugins/aquarium/tests/test_aquarium_cli_budget.py` | V2 retains the exact three-event ceiling, two-tick initial batch, rejected one-tick continuation, exit code and diagnostic, checkpoint equality, event count and hash-chain verification. It additionally compares every committed sequence/event ID/hash before and after rejection and checks whole-batch rejection for scripted, developmental-fixture and local-cell modes. |

The frozen V1 method passed directly at its pinned revision. Both installed V2
methods passed with the pinned Core, Aquarium and GENESIS distributions. This
classification changes inventory evidence only. Runtime, packaging, entry
points and CI definitions are unchanged.

The immutable
[`v1-test-module-migration-p0-final-c8076d4932c806b1ab9c9bec30ca170a25f40249.tsv`](v1-test-module-migration-p0-final-c8076d4932c806b1ab9c9bec30ca170a25f40249.tsv)
contains all 254 frozen test paths. It records 200 same-basename matches, 11
accepted renames, two provider matches, ten paths still requiring review and
31 intentional retirements.

Reproduce the snapshot from a checkout containing all three pinned commits.

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate c8076d4932c806b1ab9c9bec30ca170a25f40249 \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final \
  --retain-product-renames-batch3 \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-c8076d4932c806b1ab9c9bec30ca170a25f40249.tsv
```

All ten earlier snapshots remain immutable and reproducible with their
original candidate revisions and generator modes.

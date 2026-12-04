# Retained product-test rename evidence

This 2026-12-03 follow-up to the final #1804 scope inventory records four
frozen V1 product tests whose V2 ports already existed under architecture-aware
names. The accepted V2 revision is
`b365ec91aa292572fd16856ea52e3f2dfad7789e`. Frozen V1 remains
`074b14c152c8c5e3291e6e56595255386a751af9`, and the separate GENESIS
provider remains `5d8848103f3e3f11ea6735afb70209b4bce83212`.

| Frozen V1 path | Retained V2 path | Evidence |
| --- | --- | --- |
| `tests/test_infant_existing_journal.py` | `plugins/aquarium/tests/test_infant_play_existing_journal.py` | The complete existing-journal admission, immutable rejection, deterministic restart and CLI restart coverage is retained. V2 additionally covers Aquarium and sensory-lab mismatches, bounded graph input and isolated installed-module execution. |
| `tests/test_room_contract_immutable.py` | `tests/test_world_room_immutable.py` | The test module is retained with the same six geometry immutability and fail-closed numeric cases. Only the V2 compatibility-package import changed. |
| `tests/test_room_replay_cli.py` | `plugins/aquarium/tests/test_aquarium_room_replay_cli.py` | The same authored-room cold-copy, verification, trace export, pinned start and no-mutation assertions run through the installed Aquarium package. |
| `tests/test_room_start_preflight.py` | `plugins/aquarium/tests/test_aquarium_room_start_preflight.py` | The same invalid-start no-journal and valid-start deterministic reopen cases use packaged seed and graph resources. |

These are retained product checks. Their classification does not change runtime,
packaging, console scripts, required CI or the 31 intentionally retired
development-automation tests. It reduces paths requiring separate product review
from 17 to 13.

The immutable
[`v1-test-module-migration-p0-final-b365ec91aa292572fd16856ea52e3f2dfad7789e.tsv`](v1-test-module-migration-p0-final-b365ec91aa292572fd16856ea52e3f2dfad7789e.tsv)
contains all 254 frozen test paths. It records 200 same-basename matches, eight
accepted renames, two provider matches, 13 paths still requiring review and 31
intentional retirements.

Reproduce the snapshot from a checkout containing all three pinned commits.

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate b365ec91aa292572fd16856ea52e3f2dfad7789e \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final \
  --retain-product-renames \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-b365ec91aa292572fd16856ea52e3f2dfad7789e.tsv
```

All earlier snapshots remain immutable and reproducible with their original
candidate revisions and generator modes.

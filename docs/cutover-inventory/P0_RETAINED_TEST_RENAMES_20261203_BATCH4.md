# Retained product-test rename evidence — fourth batch

This 2026-12-03 follow-up records the frozen V1 sensory-scene export
regression whose complete contract runs in the installed V2 Aquarium suite
under an architecture-specific name. The accepted V2 revision is
`5f43e7fe2a5552b930c8d08d2de226bf204b6746`. Frozen V1 remains
`074b14c152c8c5e3291e6e56595255386a751af9`, and the separate GENESIS
provider remains `5d8848103f3e3f11ea6735afb70209b4bce83212`.

| Frozen V1 path | Retained V2 path | Review evidence |
| --- | --- | --- |
| `tests/test_cli_sensory_scene.py` | `plugins/aquarium/tests/test_aquarium_sensory_export_roundtrip.py` | All ten test methods and their assertions are retained. They cover empty authored scenes for both sensor versions, built-in and default scenes, room-dimension and manifest mismatches, fixed-geometry rejection, invalid selectors, private-export opt-in, independent anchors, exact trace/cold-copy round trips and no-side-effect failures. V2 additionally invokes the installed `mojum_aquarium` modules with isolated mode (`python -I`) instead of injecting the source tree through `PYTHONPATH`. |

The frozen V1 ten-method suite passed directly at its pinned revision. The
installed V2 ten-method suite passed with wheels built from the pinned Core,
Aquarium and GENESIS revisions. This classification changes inventory
evidence only. Runtime, packaging, entry points and CI definitions are
unchanged.

The immutable
[`v1-test-module-migration-p0-final-5f43e7fe2a5552b930c8d08d2de226bf204b6746.tsv`](v1-test-module-migration-p0-final-5f43e7fe2a5552b930c8d08d2de226bf204b6746.tsv)
contains all 254 frozen test paths. It records 200 same-basename matches, 12
accepted renames, two provider matches, nine paths still requiring review and
31 intentional retirements.

Reproduce the snapshot from a checkout containing all three pinned commits.

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate 5f43e7fe2a5552b930c8d08d2de226bf204b6746 \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final \
  --retain-product-renames-batch4 \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-5f43e7fe2a5552b930c8d08d2de226bf204b6746.tsv
```

All eleven earlier snapshots remain immutable and reproducible with their
original candidate revisions and generator modes.

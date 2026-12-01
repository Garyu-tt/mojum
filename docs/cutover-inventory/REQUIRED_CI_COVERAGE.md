# Required CI coverage at the V2 cutover

Evidence for #1589 and #1543, not a release or branch-protection decision.
Compared frozen V1 `074b14c152c8c5e3291e6e56595255386a751af9` against V2
`16e88e997477d6e4c8ff05c66dcd23a6232a700e`. The main ruleset requires three
job families on each of Python 3.11, 3.12 and 3.13. All ten V2 workflows
passed at the pinned V2 revision. None supplied the nine required names.
An existing V2 test is partial coverage only where it checks the named behavior.

| Required V1 family | What V1 actually ran | What V2 demonstrates | Coverage still needed before replacing the V1 gate |
| --- | --- | --- | --- |
| `aquarium-stdlib` | Full Aquarium regression, epoch stress, Python 3.13 SQLite resource-warning audit, and offline habitat runs including reopening the same journal | Core/GENESIS graph smoke, Core checkpoint/replay and portable synthetic heartbeat/episode fixtures | Runnable offline habitat, journal restart and state continuity, SQLite handle lifecycle, and relevant neural/world/epoch regressions. Core replay is not real journal restart. |
| `motor-gate-stdlib` | `tests/test_motor_gate.py` against `src/mojum/motor_gate.py` | Generic typed graph/executor and plugin contracts | Equivalent tests of the actual motor admission contract and fail-closed rejects, not generic port typing alone. |
| `mesh-stdlib` | `tests/test_mesh_contract.py` against `src/mojum/mesh_contract.py` | No mesh protocol suite identified in the V2 workflows | Equivalent tests of the actual mesh protocol and its rejection/compatibility behavior. |

At the pinned V2 commit the original producer workflows
`.github/workflows/aquarium-integration-ci.yml`, `.github/workflows/motor-gate-qa.yml`
and `.github/workflows/mesh-qa.yml` are absent, as are the three runtime modules
named above (Aquarium: `src/mojum/aquarium.py`) and the dedicated SQLite warning,
motor, and mesh test paths. Presence of the archive is recoverability evidence,
not evidence for behavior of the V2 merge candidate.

## Cutover sequence

1. Keep the current required gates intact while the migration is open.
2. For each surface, identify the V2 package or plugin and add compatibility
   tests derived from the archived behavior. If a surface is intentionally out
   of scope, document the explicit product decision and its consequence instead
   of claiming parity.
3. Run the proposed replacement matrix on the exact candidate and verify the
   named test discovery and results on all supported Python versions.
4. Make any eventual protection transition a separately reviewed maintainer
   decision. Do not reuse a required V1 job name for a V2-only smoke check.
   Independent approval of the last push remains a separate gate.

## Mesh compatibility in V2

The V2 package exposes the frozen offline protocol as `mojum_compat.mesh_contract`.
Its source matches V1 commit `074b14c152c8c5e3291e6e56595255386a751af9`.
The `mesh-stdlib` matrix runs the archived MeshContractTests with the V2 import
path. The install matrix also runs those tests against the wheel outside the
checkout. Callers supply authentication and enrollment decisions before asking
for the sorted intersection of capabilities.

## Aquarium journal compatibility

The V2 wheel exposes the archived SQLite journal as
`mojum_compat.noosphere.LocalNoosphere`. The event schema, on-disk format
and implementation match the frozen V1 baseline. The wheel tests exercise
reopen, revision checks, rollback, owner isolation and connection cleanup.
Full habitat restart, neural/world regression and epoch stress remain separate
Aquarium acceptance criteria.

## World and neural replay

The V2 wheel includes the V1 point-room model and shadow pulse predictor under
`mojum_compat`. The installed-package matrix starts the pinned V1 Aquarium
for 120 ticks and reopens its SQLite journal for another 30. At both checkpoints
V2 verifies the chain, replays the recorded movement and sensory inputs, and
compares every world observation and learning result plus both final states.
Running the habitat itself in V2 and reproducing the epoch stress suite remain
open requirements for the Aquarium gate.

## Installed habitat startup and restart

The separate Aquarium distribution now runs the habitat against V2 Core and
the pinned GENESIS ledger. The installed-habitat matrix compares complete
V1 and V2 checkpoints at ticks 120 and 150, resumes a V1-created journal
from the V2 command and covers disabled-mode startup. The full Aquarium
regression and epoch stress coverage remain open for the required gate.

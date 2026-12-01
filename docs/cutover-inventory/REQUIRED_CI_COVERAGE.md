# Required CI coverage at the V2 cutover

Evidence for #1589 and #1543, not a release or branch-protection decision.

## Maintainer handoff, 2026-12-01

This section records what remains before [#1589](https://github.com/Garyu-tt/mojum/pull/1589)
can move to `main`. It does not authorize cutover or replace the historical
inventory below. The observed PR head was `80b18d1bdea5d400844f3d5c5aae2d5adf4e7e4e`,
against `main` at `074b14c152c8c5e3291e6e56595255386a751af9`.

- **Windows distribution evidence:** integration accepted
  `80b18d1bdea5d400844f3d5c5aae2d5adf4e7e4e` (#1658). The
  [Windows verification job](https://github.com/Garyu-tt/mojum/actions/runs/46749593299/job/143018745412)
  downloaded the same-run Linux-built wheelhouse for PR preview
  `d4650b8e9abbebccd69f8b28679672202955b71f`. It installed all three wheels
  offline using the supplied SHA-256 manifest without rebuilding.
  Anchored restart and both journal-transfer cases passed. This verifies a
  preview, not a release artifact for a commit in `main`.
- **Protected checks:** the observed `main` rule still requires GitHub Actions
  jobs `aquarium-stdlib`, `motor-gate-stdlib` and `mesh-stdlib`, each for
  Python 3.11, 3.12 and 3.13. Integration supplies the six original Motor Gate
  and Mesh producers. V2's `installed-habitat` matrix and Windows
  `windows-wheelhouse-replay` are additional evidence, not producers of any
  of the three required `aquarium-stdlib` names.
- **Independent review:** a qualified reviewer other than the person who made
  the last push must approve the final head, and review threads must be
  resolved. Recheck after any push. No approval of the observed candidate was
  recorded at this checkpoint.

The maintainer decision is whether to retain the old Aquarium gates and
demonstrate behaviorally equivalent checks against the actual V2 candidate,
or separately approve a V2-specific gate plan with an explicit list of
migrated, replaced and intentionally deferred V1 surfaces. Neither running
the frozen V1 suite against V1 nor renaming a narrower V2 smoke suite proves
candidate parity. This handoff changes no protection or workflow.

Before merging #1589, re-fetch the rules and the exact PR head, confirm
GitHub reports every required Actions result and the independent approval for
that head, and use the ordinary protected merge route. After an authorized
cutover, require the installed jobs and the Windows no-rebuild consumer to
pass on the resulting `main` commit. Verify the corresponding downloadable
`mojum-aquarium-wheels-<main-sha>` artifact and the hashes of all three wheels
before announcing release. Keep the preview and final release evidence separate.

## Accepted integration snapshot, 2026-12-01

Frozen V1: `074b14c152c8c5e3291e6e56595255386a751af9`.
Accepted V2 integration: `484099029d2a49cb4149882a75f582167e4428fb`
(merge of #1643). The Aquarium wheel uses the pinned GENESIS provider
`5d8848103f3e3f11ea6735afb70209b4bce83212`.

| Required V1 family | V2 evidence at this snapshot | Gate status |
| --- | --- | --- |
| `motor-gate-stdlib` | Actual archived MotorGate suite in the compatibility namespace and installed-wheel check | All three original job names passed ([run 46732833653](https://github.com/Garyu-tt/mojum/actions/runs/46732833653)). |
| `mesh-stdlib` | Actual archived mesh contract suite in the compatibility namespace and installed-wheel check | All three original job names passed ([run 46732833891](https://github.com/Garyu-tt/mojum/actions/runs/46732833891)). |
| `aquarium-stdlib` | Installed Aquarium matrix, real SQLite journal continuation, separate V4 epoch stress, installed test-discovery audit and versioned trace/cold-copy lifecycle | V2's `installed-habitat` matrix has distinct job names. The three V1 required names have no producer on this snapshot. |

All 13 workflow families returned success for the accepted V2 revision,
including all three installed habitat jobs ([run 46732833859](https://github.com/Garyu-tt/mojum/actions/runs/46732833859)).

The installed habitat checks build Core, Aquarium and GENESIS wheels, then test
the installed packages outside the checkout. The workflow compares complete
V1/V2 checkpoint output after 120 and 150 ticks and after both journals append
five more ticks using V2. Disabled-mode startup is tested separately. The
accepted coverage also includes policy identity, shadow prediction, durable
development/name events, competing writers, read-only cold backup verification,
trace export/viewer, authored rooms and portable host. See
[`v2-aquarium-habitat.yml`](../../.github/workflows/v2-aquarium-habitat.yml).

The dedicated epoch case runs a real 10,050-frame journal, recovers from an
interruption after a durably committed epoch marker, checks all 10,052 events
and cold-reopens the resulting checkpoint. It fails on skipped tests or
deferred SQLite connection warnings. The separate installed Core matrix also
runs the 100,000-event segmented Noosphere boundary case
([`v2-installed-package.yml`](../../.github/workflows/v2-installed-package.yml)).

Combined local acceptance of #1643 used the exact eventual merge tree
`11cf3bf35ebab86714dde2762b1ee294cee135e7`: CPython 3.13.5 completed 526
installed Aquarium tests, zero skips and zero unclosed databases. The auditor
discovers all `test*.py` modules under the installed Aquarium test directory
except the epoch-restart test, which has its own warning audit. It captures
in-process deferred warnings; browser and child-process coverage has separate
entry points. The pinned V2 Core compatibility matrix passed all 24 jobs
([run 46732833693](https://github.com/Garyu-tt/mojum/actions/runs/46732833693)).
The installed package matrix passed all three versions
([run 46732833804](https://github.com/Garyu-tt/mojum/actions/runs/46732833804)).

### Frozen test-module migration inventory

The [pinned inventory](v1-test-module-migration.tsv) accounts for each of the
254 Python `test*.py` files in V1's `tests/` tree. It classifies path
correspondence only, using the accepted V2 snapshot and the installed GENESIS
provider above.

| Inventory status | V1 modules |
| --- | ---: |
| Same basename under active V2 tests | 68 |
| Explicit accepted rename (#1637, #1639) | 4 |
| Same basename in the pinned separate GENESIS provider | 3 |
| No listed match | 179 |
| Total | 254 |

The accepted V2 tree contains 94 Python test modules: 29 in `tests/`, 59 in
`plugins/aquarium/tests/`, and six in `integration_tests/`. The separate
provider contains eight. Of the 27 V1 `test_aquarium*.py` files, 26 have
a same-basename V2 counterpart. The remaining one is
`test_aquarium_cell_policy_v3.py` (#1628, still open at this snapshot).

A same-basename row identifies a candidate for comparison, not assertion
parity or proof of execution. A provider match identifies the pinned
dependency's test path; the host workflow builds and uses that dependency,
but this inventory does not assume that every provider test at that revision
runs in the host matrix. An unmatched row can have equivalent coverage in a
differently named test. In particular,
`test_cli_sensory_scene.py` and `test_aquarium_cli_sensory_scene.py`
are distinct V1 suites, so the former is not inferred as a renamed match.

To reproduce the inventory from the three pinned Git revisions:

1. List files with `git ls-tree -r --name-only SHA -- DIR...`. Restrict
   paths to Python files with basenames beginning with `test`, using
   `tests/` for V1/provider and the three directories above for V2.
2. For each sorted V1 path, look for its basename in V2 first. For the only
   four confirmed renamed rows, use the explicit target path recorded in
   the TSV. Then compare unmatched basenames against the pinned provider.
3. Record the path and revision of the first match; otherwise mark the row
   `no-listed-match` with `-` for the path and revision. For behavioral parity,
   compare test bodies and verify
   actual discovery/results on the candidate rather than relying on names.

### Outstanding release decisions

The original V1 `aquarium-stdlib` producer compiled all source and tests, then
discovered the full V1 test tree (including non-Aquarium modules). On Python
3.13 it ran that discovery inside a deferred-warning audit. The installed V2
habitat matrix covers a real supported runtime, but it does not yet establish
equivalence to that full original gate.

Work still open at the pinned evidence snapshot included historical local-cell transfer (#1628),
sensory-association replay (#1634), body and developmental controller
regression coverage (#1635), sensory-scene export (#1636), cold CLI continuity
(#1640) and room walk parity (#1642). Their candidate trees and local results
are not included as accepted coverage in this snapshot. Other unmatched
modules include separate infant/sensory-curiosity runners, development-clock
and additional world field contracts. Compare these with the approved cutover
scope and decide explicitly which are migrated, replaced by equivalent
coverage, or intentionally deferred. The TSV is the starting queue for this
review, not a count of unresolved defects.

The remaining required-gate transition needs the separately reviewed
maintainer decision described below. Keep the existing main protection in
place until that decision and the independent review of the last candidate
push are complete.

## Initial V2 evidence (historical snapshot)

Compared frozen V1 `074b14c152c8c5e3291e6e56595255386a751af9` against V2
`16e88e997477d6e4c8ff05c66dcd23a6232a700e`. The main ruleset requires three
job families on each of Python 3.11, 3.12 and 3.13. All ten V2 workflows
passed at the pinned V2 revision. None supplied the nine required names.
An existing V2 test is partial coverage only where it checks the named behavior.

| Required V1 family | What V1 actually ran | What V2 demonstrates | Coverage missing at the initial V2 snapshot |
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

5. Before announcing release, verify the installed package and habitat checks
   on the exact resulting commit in `main` and verify the matching downloadable
   offline wheelhouse and its recorded SHA-256 hashes. Both workflows currently
   run on PRs targeting `main`, but their push triggers name only
   `integration/v2-cutover`. The habitat artifact is keyed to the workflow
   commit SHA, so a cutover PR preview is not proof of an artifact for the final
   `main` commit. Establish a reviewed way to run these workflows on that
   revision independently of any required-check-name decision.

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
At that stage, running the habitat itself in V2 and reproducing the epoch stress
suite were open requirements for the Aquarium gate.

## Installed habitat startup and restart

The separate Aquarium distribution now runs the habitat against V2 Core and
the pinned GENESIS ledger. The installed-habitat matrix compares complete
V1 and V2 checkpoints at ticks 120 and 150, resumes a V1-created journal
from the V2 command and covers disabled-mode startup. At that earlier snapshot, the full Aquarium
regression and epoch stress coverage remained open for the required gate.

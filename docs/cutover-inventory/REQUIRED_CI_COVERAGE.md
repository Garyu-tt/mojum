# Required CI coverage at the V2 cutover

Evidence for #1589 and #1543, not a release or branch-protection decision.

The [#1804 P0 scope correction](P0_DEVELOPMENT_AUTOMATION_RETIREMENT_20261203.md)
reclassifies exact frozen development-automation test paths as intentionally
retired from active V2. After #1811, #1816, seven retained product-test
rename reviews and the [installed cloth-spike port](README.md#installed-mujoco-cloth-spike), its
[31-path scoped snapshot](v1-test-module-migration-p0-final-6c361a97e3962fd746952f58cb641b66c9020e48.tsv)
has 204 active basename matches, 15 accepted renames, two provider
matches, two paths requiring separate product/scope review and 31 retired
paths with no counterparts (254 total). The subsequent
[legacy CPU worker test disposition](README.md#legacy-cpu-worker-test-disposition)
adds one retired path using a separate opt-in flag. The
[latest final scoped snapshot](v1-test-module-migration-p0-final-d702b50db74486766b871b8ae2d02e6c1738ff01.tsv)
has 204 active basename matches, 15 accepted renames, two provider matches,
one path requiring separate review (`tests/test_package_room_designer.py`)
and 32 retired paths with no counterparts (254 total). Accepted integration
`659dcd7590526652bb09ea5c3f297b4e05875c8b` contains the reviewed room
designer source build and the installed filename-compatibility correction.
Its [test-ownership and assertion-disposition review](P0_ROOM_DESIGNER_SOURCE_BUILD_MIGRATION_20261203.md)
and cumulative `--retain-product-renames-batch8` mode assign that last path to
an active V2 suite, leaving zero unmatched rows in the newest pinned inventory.
The mapping does not prove complete assertion parity. Source-builder gaps
remain tracked by #1878 and stay part of release review. The installed absence audit
covers fourteen retired modules and five entry points. Use the explicit
`--retire-development-automation-final` and
`--retain-product-renames-batch8` inventory modes with
`--retire-legacy-cpu-worker-test` for new release evidence.
Use batch 7 for the preceding 32-retirement snapshot and the former scope flag
with batch 7 alone for the 31-path scoped snapshot.
The initial 28-path snapshot remains reproducible with
`--retire-development-automation`; the following historical cutover
records remain reproducible in the original four-column mode. Required
product CI and branch protection continue to apply.

## Frozen test paths at 5d481cf, 2026-12-02

This path inventory is pinned to accepted integration
`5d481cf25d4cfd3e94c7240feaf4cf2c5a8758ec` (merge of #1764), frozen V1/main
`074b14c152c8c5e3291e6e56595255386a751af9`, and the GENESIS provider
`5d8848103f3e3f11ea6735afb70209b4bce83212`. All earlier pinned snapshots
remain available below. Subsequent changes, including #1765, require their
own snapshot.

The [5d481cf inventory](v1-test-module-migration-20261202-5d481cf.tsv)
contains all 254 frozen V1 test modules. The candidate contains 236 test
modules (81 under `tests/`, 149 under `plugins/aquarium/tests/`, six under
`integration_tests/`), and the pinned provider contains eight. Neither
contains duplicate test basenames.

| Inventory status | `4840990` | `c5298d5` | `128f174` | `5d481cf` |
| --- | ---: | ---: | ---: | ---: |
| Same basename under active V2 tests | 68 | 145 | 164 | 199 |
| Explicit accepted rename (#1637, #1639) | 4 | 4 | 4 | 4 |
| Same basename in the pinned separate GENESIS provider | 3 | 3 | 3 | 3 |
| No listed match | 179 | 102 | 83 | 48 |
| Total V1 modules | 254 | 254 | 254 | 254 |

Thirty-five paths that had no listed match at 128f174 now have a
same-basename counterpart. The accepted changes include offline lifecycle
and delivery contracts, placement and ingress metadata, scripted school
production and verification, sensory-curiosity fixtures, and the offline
QA evidence and preflight suites. All 27 frozen `test_aquarium*.py` modules
continue to have same-basename counterparts. The
[remaining-path classification](v1-unmatched-test-disposition-20261202-5d481cf.md)
accounts for all 48 unmatched rows and identifies related accepted tests,
prior assertion dispositions and surfaces requiring separate scope review.
The counts describe paths. Assertion-level equivalence and CI execution
require separate evidence.

### Reproduce and check the inventories

The standalone standard-library
[generator/checker](generate_test_module_inventory.py) implements the original
three-step inventory procedure. It reads local immutable Git commits, uses
exact full commit IDs and the four frozen rename mappings, and rejects
ambiguous duplicate basenames and missing rename paths. It emits sorted,
UTF-8, LF-terminated TSV bytes. Its check mode compares bytes without
rewriting the file. The commits must be available as objects in the local
repositories. If the provider is in a separate clone, pass
`--provider-repo /path/to/GENESIS`.

From the Mojum checkout root, check the newest inventory:

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate 5d481cf25d4cfd3e94c7240feaf4cf2c5a8758ec \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --check docs/cutover-inventory/v1-test-module-migration-20261202-5d481cf.tsv
```

To regenerate instead of checking, omit `--check` and capture stdout in a
new file. Use raw LF bytes when checking an existing TSV, including on
Windows where automatic Git line-ending conversion may otherwise change
its bytes. Reuse the same V1 and provider pins with each historical
candidate and file:

| Candidate commit | Existing file to check |
| --- | --- |
| `484099029d2a49cb4149882a75f582167e4428fb` | `v1-test-module-migration.tsv` |
| `c5298d5e52e2342f54e2e4bfeeafb49b4eb83630` | `v1-test-module-migration-20261202.tsv` |
| `128f1743cbb1428c486d9760f122b16bee083c27` | `v1-test-module-migration-20261202-128f174.tsv` |

The checker reproduced all four TSVs byte-for-byte, including the three
unaltered historical snapshots. The isolated generator contract tests
cover matching precedence, duplicate and missing rename paths, pinned Git
object selection, separate provider checkout and byte mismatch rejection.
Run them with the standard library from the checkout root:

```sh
python -m unittest discover -s docs/cutover-inventory \
  -p test_generate_test_module_inventory.py
```

### Hosted CI evidence for the pinned integration

The #1589 preview `79dd38dcb905a7939de3d206392ba14be793b84a` has frozen
main and `5d481cf25d4cfd3e94c7240feaf4cf2c5a8758ec` as parents, in that
order. Its tree `dd9ee58b6b260ece4c4f2ed43f9d9c629db3e53f` equals the
accepted integration tree. The following run and representative job links
record checkout of that exact preview, including its compatibility matrix
and same-run Windows consumer.

| Workflow family | Successful run | Successful jobs | Preview checkout evidence |
| --- | --- | ---: | --- |
| Core and GENESIS smoke | [46886408771](https://github.com/Garyu-tt/mojum/actions/runs/46886408771) | 3/3 | [143478645345](https://github.com/Garyu-tt/mojum/actions/runs/46886408771/job/143478645345) |
| Core backward compatibility | [46886408869](https://github.com/Garyu-tt/mojum/actions/runs/46886408869) | 24/24 | [143478645395](https://github.com/Garyu-tt/mojum/actions/runs/46886408869/job/143478645395) |
| Core checkpoint migration | [46886409229](https://github.com/Garyu-tt/mojum/actions/runs/46886409229) | 3/3 | [143478646563](https://github.com/Garyu-tt/mojum/actions/runs/46886409229/job/143478646563) |
| Core executor extraction | [46886409208](https://github.com/Garyu-tt/mojum/actions/runs/46886409208) | 3/3 | [143478645834](https://github.com/Garyu-tt/mojum/actions/runs/46886409208/job/143478645834) |
| Core graph extraction | [46886409170](https://github.com/Garyu-tt/mojum/actions/runs/46886409170) | 3/3 | [143478645742](https://github.com/Garyu-tt/mojum/actions/runs/46886409170/job/143478645742) |
| Installed local-cell journal transfer | [46886409221](https://github.com/Garyu-tt/mojum/actions/runs/46886409221) | 3/3 | [143478646806](https://github.com/Garyu-tt/mojum/actions/runs/46886409221/job/143478646806) |
| Mojum mesh contract independent QA | [46886409007](https://github.com/Garyu-tt/mojum/actions/runs/46886409007) | 3/3 | [143478646606](https://github.com/Garyu-tt/mojum/actions/runs/46886409007/job/143478646606) |
| Mojum motor-gate independent QA | [46886409167](https://github.com/Garyu-tt/mojum/actions/runs/46886409167) | 3/3 | [143478646722](https://github.com/Garyu-tt/mojum/actions/runs/46886409167/job/143478646722) |
| Plugin artifact loader contract | [46886409210](https://github.com/Garyu-tt/mojum/actions/runs/46886409210) | 3/3 | [143478646160](https://github.com/Garyu-tt/mojum/actions/runs/46886409210/job/143478646160) |
| Plugin SDK contract | [46886409033](https://github.com/Garyu-tt/mojum/actions/runs/46886409033) | 3/3 | [143478645597](https://github.com/Garyu-tt/mojum/actions/runs/46886409033/job/143478645597) |
| Portable GENESIS demo | [46886408807](https://github.com/Garyu-tt/mojum/actions/runs/46886408807) | 1/1 | [143478645575](https://github.com/Garyu-tt/mojum/actions/runs/46886408807/job/143478645575) |
| Real GENESIS migration integration | [46886409038](https://github.com/Garyu-tt/mojum/actions/runs/46886409038) | 3/3 | [143478645750](https://github.com/Garyu-tt/mojum/actions/runs/46886409038/job/143478645750) |
| V2 installed Aquarium habitat | [46886408859](https://github.com/Garyu-tt/mojum/actions/runs/46886408859) | 4/4 | [143478645598](https://github.com/Garyu-tt/mojum/actions/runs/46886408859/job/143478645598) |
| V2 installed Aquarium on Windows | [46886408822](https://github.com/Garyu-tt/mojum/actions/runs/46886408822) | 1/1 | [143478645888](https://github.com/Garyu-tt/mojum/actions/runs/46886408822/job/143478645888) |
| V2 installed package | [46886408798](https://github.com/Garyu-tt/mojum/actions/runs/46886408798) | 3/3 | [143478645665](https://github.com/Garyu-tt/mojum/actions/runs/46886408798/job/143478645665) |

The [Python 3.13 Habitat job](https://github.com/Garyu-tt/mojum/actions/runs/46886408859/job/143478645598)
reported `AQUARIUM_EPOCH_AUDIT tests=1 skipped=0 unclosed_databases=0` and
`AQUARIUM_HANDLES_AUDIT tests=1368 skipped=0 unclosed_databases=0`.
The archived CLI, room and twin-study cases at their adapted paths and
all eight installed infant-existing-journal cases identified in the
remaining-path classification executed successfully in this job. The
[3.13 installed Core job](https://github.com/Garyu-tt/mojum/actions/runs/46886408798/job/143478645665)
ran the `test_world_room*.py` discovery containing the restored room
immutability cases. The
[3.13 transfer job](https://github.com/Garyu-tt/mojum/actions/runs/46886409221/job/143478646806)
passed 24 migration tests and 12 archived local-cell policy tests.

The [3.12 artifact producer](https://github.com/Garyu-tt/mojum/actions/runs/46886408859/job/143478645489)
uploaded `mojum-aquarium-wheels-79dd38dcb905a7939de3d206392ba14be793b84a`
(ID `15608501901`). The
[same-run Windows consumer](https://github.com/Garyu-tt/mojum/actions/runs/46886408859/job/143485701465)
reported the matching archive digest
`sha256:72ecd4714cf49d19391742baaa4b71f09cfa3456b021d598e6dccfdfc62a547f`
and `INSTALLED_AQUARIUM_WHEELHOUSE source=artifact os=nt wheels=3`.
It verified the individual wheel hashes and used them without rebuilding.
Its success markers include `INSTALLED_AQUARIUM_RESTART_OK os=nt ticks=5 events=6`,
`INSTALLED_AQUARIUM_PACKAGE_CONTRACT_OK os=nt cases=4`,
`INSTALLED_AQUARIUM_TRANSFER_OK os=nt cases=2` and
`INSTALLED_AQUARIUM_REAL_VIEWER_OK os=nt mode=desktop`. The
[separate native Windows job](https://github.com/Garyu-tt/mojum/actions/runs/46886408822/job/143478645888)
also completed a local-build wheelhouse run.

### Protected-main handoff

The [main rules endpoint](https://api.github.com/repos/Garyu-tt/mojum/rules/branches/main)
was checked again on 2026-12-02. Ruleset 27857245 requires the following
nine GitHub Actions contexts (integration ID 15368), with strict up-to-date
status checking.

| Required context family | Versions | Producer on the pinned candidate |
| --- | --- | --- |
| `motor-gate-stdlib` | 3.11, 3.12, 3.13 | Present, three successful jobs |
| `mesh-stdlib` | 3.11, 3.12, 3.13 | Present, three successful jobs |
| `aquarium-stdlib` | 3.11, 3.12, 3.13 | Absent; the installed Habitat and companion workflows use other job names. |

The same ruleset requires one approval, dismissal after a new push,
independent approval of the last push, resolution of review threads and
an extra approval for unattributed changes. The six required contexts with
successful producers and 15 successful workflow families remain preview
results. The three missing original Aquarium contexts require a separately
reviewed maintainer decision. Preserve the existing protections until the
approved resolution and final independent review. This refresh records
path and selected assertion evidence and makes no gate or release decision.

Before merging #1589, refresh the exact candidate, rules, all required
checks and independent review. After an authorized protected merge, the
installed package, Habitat, native Windows and local-cell transfer
workflows must run on the resulting `main` SHA. All four pinned workflows
already declare `main` push triggers. Verify the downloadable wheelhouse
for that final SHA, its three wheel hashes and the same-run Windows replay.
The preview artifact and its digest above apply only to the preview.

## Accepted integration evidence at 128f174, 2026-12-02

This snapshot is pinned to accepted integration
`128f1743cbb1428c486d9760f122b16bee083c27` (merge of #1729),
frozen V1/main `074b14c152c8c5e3291e6e56595255386a751af9`, and the
GENESIS provider `5d8848103f3e3f11ea6735afb70209b4bce83212`.
The #1589 preview `22871f43bc9c9448c783cbb45ad2702d6d916475`
has those main and integration parents, in that order. Its tree
`529e6e3fe087d1f5e931cdc90f072554bad892a2` equals the integration
tree. Earlier evidence below is preserved. Later merges, including #1730,
are outside this snapshot and require evidence at their own revisions.

All 15 PR workflow families completed successfully for this exact preview.
The linked representative job in every family logged checkout of the preview
SHA. The job counts below refer to the full run, including the compatibility
matrix and the Windows consumer of the Habitat artifact.

| Workflow family | Successful run | Successful jobs | Preview checkout evidence |
| --- | --- | ---: | --- |
| Core and GENESIS smoke | [46846577370](https://github.com/Garyu-tt/mojum/actions/runs/46846577370) | 3/3 | [143340316169](https://github.com/Garyu-tt/mojum/actions/runs/46846577370/job/143340316169) |
| Core backward compatibility | [46846577209](https://github.com/Garyu-tt/mojum/actions/runs/46846577209) | 24/24 | [143340315849](https://github.com/Garyu-tt/mojum/actions/runs/46846577209/job/143340315849) |
| Core checkpoint migration | [46846577215](https://github.com/Garyu-tt/mojum/actions/runs/46846577215) | 3/3 | [143340315530](https://github.com/Garyu-tt/mojum/actions/runs/46846577215/job/143340315530) |
| Core executor extraction | [46846577424](https://github.com/Garyu-tt/mojum/actions/runs/46846577424) | 3/3 | [143340315610](https://github.com/Garyu-tt/mojum/actions/runs/46846577424/job/143340315610) |
| Core graph extraction | [46846577533](https://github.com/Garyu-tt/mojum/actions/runs/46846577533) | 3/3 | [143340316744](https://github.com/Garyu-tt/mojum/actions/runs/46846577533/job/143340316744) |
| Installed local-cell journal transfer | [46846577149](https://github.com/Garyu-tt/mojum/actions/runs/46846577149) | 3/3 | [143340315205](https://github.com/Garyu-tt/mojum/actions/runs/46846577149/job/143340315205) |
| Mojum mesh contract independent QA | [46846577230](https://github.com/Garyu-tt/mojum/actions/runs/46846577230) | 3/3 | [143340317832](https://github.com/Garyu-tt/mojum/actions/runs/46846577230/job/143340317832) |
| Mojum motor-gate independent QA | [46846577335](https://github.com/Garyu-tt/mojum/actions/runs/46846577335) | 3/3 | [143340317010](https://github.com/Garyu-tt/mojum/actions/runs/46846577335/job/143340317010) |
| Plugin artifact loader contract | [46846577311](https://github.com/Garyu-tt/mojum/actions/runs/46846577311) | 3/3 | [143340316672](https://github.com/Garyu-tt/mojum/actions/runs/46846577311/job/143340316672) |
| Plugin SDK contract | [46846577261](https://github.com/Garyu-tt/mojum/actions/runs/46846577261) | 3/3 | [143340315892](https://github.com/Garyu-tt/mojum/actions/runs/46846577261/job/143340315892) |
| Portable GENESIS demo | [46846577402](https://github.com/Garyu-tt/mojum/actions/runs/46846577402) | 1/1 | [143340317028](https://github.com/Garyu-tt/mojum/actions/runs/46846577402/job/143340317028) |
| Real GENESIS migration integration | [46846577462](https://github.com/Garyu-tt/mojum/actions/runs/46846577462) | 3/3 | [143340317096](https://github.com/Garyu-tt/mojum/actions/runs/46846577462/job/143340317096) |
| V2 installed Aquarium habitat | [46846577554](https://github.com/Garyu-tt/mojum/actions/runs/46846577554) | 4/4 | [143340316805](https://github.com/Garyu-tt/mojum/actions/runs/46846577554/job/143340316805) |
| V2 installed Aquarium on Windows | [46846577385](https://github.com/Garyu-tt/mojum/actions/runs/46846577385) | 1/1 | [143340316583](https://github.com/Garyu-tt/mojum/actions/runs/46846577385/job/143340316583) |
| V2 installed package | [46846577515](https://github.com/Garyu-tt/mojum/actions/runs/46846577515) | 3/3 | [143340316750](https://github.com/Garyu-tt/mojum/actions/runs/46846577515/job/143340316750) |

The [3.13 Habitat job](https://github.com/Garyu-tt/mojum/actions/runs/46846577554/job/143340316805)
reported `AQUARIUM_EPOCH_AUDIT tests=1 skipped=0 unclosed_databases=0`
and `AQUARIUM_HANDLES_AUDIT tests=1172 skipped=0 unclosed_databases=0`.
All four graph/fixture assertions below executed successfully in the
[3.11](https://github.com/Garyu-tt/mojum/actions/runs/46846577554/job/143340317246),
[3.12](https://github.com/Garyu-tt/mojum/actions/runs/46846577554/job/143340317204)
and 3.13 Habitat jobs. The
[3.13 transfer job](https://github.com/Garyu-tt/mojum/actions/runs/46846577149/job/143340315905)
completed 24 migration tests and 12 archived local-cell policy tests.

The [3.12 artifact producer](https://github.com/Garyu-tt/mojum/actions/runs/46846577554/job/143340317204)
uploaded `mojum-aquarium-wheels-22871f43bc9c9448c783cbb45ad2702d6d916475`
(ID `15587712451`). The
[same-run Windows consumer](https://github.com/Garyu-tt/mojum/actions/runs/46846577554/job/143345458744)
reported the same archive digest as the producer,
`sha256:7bcb35466a99a6aed543e633af9263f2cb0ceb348151e20365f039c9066acca4`,
and `INSTALLED_AQUARIUM_WHEELHOUSE source=artifact os=nt wheels=3`.
It checked the three wheel hashes without rebuilding. Its successful
markers include `INSTALLED_AQUARIUM_RESTART_OK os=nt ticks=5 events=6`,
`INSTALLED_AQUARIUM_INFANT_PLAY_OK os=nt ticks=5 events=6`,
`INSTALLED_AQUARIUM_PACKAGE_CONTRACT_OK os=nt cases=4`,
`INSTALLED_CORE_LEGACY_FIXTURE_OK os=nt ticks=2`,
`INSTALLED_AQUARIUM_TRANSFER_OK os=nt cases=2` and
`INSTALLED_AQUARIUM_REAL_VIEWER_OK os=nt mode=desktop`.
The separate [native Windows job](https://github.com/Garyu-tt/mojum/actions/runs/46846577385/job/143340316583)
also completed a local-build wheelhouse run. These artifacts and results apply
to the preview.

### Frozen test-module migration inventory

The [128f174 inventory](v1-test-module-migration-20261202-128f174.tsv)
contains all 254 frozen V1 test modules, using the same basename and four
approved rename rules as both older inventories. The candidate contains 195
test modules (64 under `tests/`, 125 under `plugins/aquarium/tests/`, six
under `integration_tests/`); the provider contains eight. Neither has
duplicate test basenames.

| Inventory status | 2026-12-01 (`4840990`) | 2026-12-02 (`c5298d5`) | 2026-12-02 (`128f174`) |
| --- | ---: | ---: | ---: |
| Same basename under active V2 tests | 68 | 145 | 164 |
| Explicit accepted rename (#1637, #1639) | 4 | 4 | 4 |
| Same basename in the pinned separate GENESIS provider | 3 | 3 | 3 |
| No listed match | 179 | 102 | 83 |
| Total V1 modules | 254 | 254 | 254 |

Nineteen previously unmatched paths acquired a same-basename counterpart,
from #1713 through #1729. The accepted changes include the offline graph
audit, synthetic fixtures and stand-alone runner, epoch diagnostics,
installation contracts, offline storage declarations, and read-only CPU
capacity advisory. All 27 frozen `test_aquarium*.py` modules still match.
These counts describe paths; assertion-level equivalence and execution
must be checked separately. For reproduction, use the three pinned revisions
above and the procedure under the earlier snapshot. The same procedure
reproduced the earlier 2026-12-02 TSV byte-for-byte before generating this
new inventory. Retain the old inventories as evidence of their own snapshots.

### Disposition of the two graph and fixture regression gaps

| Frozen V1 assertion | Accepted implementation and installed test | Disposition |
| --- | --- | --- |
| Both file-based graph CLI entry points reject ambiguous graph JSON before execution. | #1719 restored `plugins/aquarium/tests/test_graph_cli_json.py::GraphCliJsonTests.test_both_clis_reject_duplicate_members_before_execution`. It invokes the installed fixture and Aquarium modules in an isolated temporary directory and retains the original return-code, diagnostic, empty stdout and no-journal assertions. | Same assertion contract, with adapted installed module paths and a bounded subprocess deadline. |
| A graph without an episode sink can run two ticks and returns the last frame's clock with no last episode. | #1719 restored `GraphCliJsonTests.test_fixture_cli_runs_graph_without_episode_sink` in the same file. The packaged Core graph is byte-identical to frozen V1. | Same assertion contract. |
| A legacy checkpoint identifies the pinned graph and can replay non-empty history on the original graph even if the caller changes its source. | #1666 added `plugins/aquarium/tests/test_sim_restore_replay.py::SimulationRestoreReplayTests.test_checkpoint_hash_uses_pinned_graph_after_caller_mutation`. It compares the pinned digest, frames and complete checkpoint with an independent control, checks a changed graph cannot restore the checkpoint, then compares restored continuation. | Equivalent native-JSON graph identity and replay evidence. |
| A V1 dict subclass changes its graph during copying and the runner still pins the original graph. | The same accepted suite's `test_graph_subclass_rejected_before_custom_copy` checks that V2 rejects non-native graph subclasses before invoking a copy hook. | Deliberate stricter V2 input boundary, rather than a promise to execute custom mapping hooks. |

The old `test_sim_pinned_graph_hash.py` basename therefore remains unmatched in
the path inventory. The behavioral disposition is recorded here through the
two tests in the installed replay suite. The explicit V2 changes include
a 10,000-tick replay ceiling (#1719) and the native-JSON admission boundary.
The historical tests do not establish parity beyond those documented
contracts. Both suites remain wired into the installed Habitat matrix. The
four named V2 tests also passed locally against the fresh installed 128f174
wheelhouse.
The restored `tests/test_mojum.py` baseline (#1725) additionally covers
the installed Core-only graph and 120-tick fixture execution, replay and
history isolation. The installed package suite (#1723) asserts the current
three-wheel metadata, original resource contents and outside-checkout
start/restart.

### Protected cutover remains open

The earlier 2026-12-02 observation of the main rules endpoint recorded nine
required original contexts. The actual workflow job producers in this
candidate still include `motor-gate-stdlib` and `mesh-stdlib`, each for
3.11, 3.12 and 3.13. The original `aquarium-stdlib` family remains absent:
the installed Habitat workflow and companion suites use different job names.
Before cutover, refresh the rules endpoint and the exact head, resolve the
three missing contexts through the separately reviewed maintainer decision,
and independently review the last push. The path inventory's remaining
83 unmatched rows are a migration review queue, not proof of 83 defects.
No protection or workflow changes are proposed in this refresh.
After an authorized main merge, verify the installed-package, Habitat,
native Windows and local-cell transfer runs and downloadable wheel hashes on
the actual resulting main commit.

## Accepted integration evidence and remaining handoff, 2026-12-02

This refresh is pinned to accepted integration `c5298d5e52e2342f54e2e4bfeeafb49b4eb83630`
(merge of #1712), frozen V1/main `074b14c152c8c5e3291e6e56595255386a751af9`,
and the same GENESIS provider `5d8848103f3e3f11ea6735afb70209b4bce83212`.
It preserves the historical snapshots below. Later PRs must be assessed at
their own revisions.

All 15 workflow families reported success for the [#1589](https://github.com/Garyu-tt/mojum/pull/1589)
cutover preview `c8adebf577528be7ff24d47666deefa6095cadbe`. The preview has the
frozen main and accepted integration commits as parents, and its tree
`dbff345b167eca710223f9dde2d2f1149b0ba455` equals the accepted integration tree.
At least one job log from each of the 15 families confirms checkout of this
preview. The runs verify the candidate before cutover. Release verification
still requires runs on the resulting commit in `main`.

| Workflow family | Successful run and relevant results |
| --- | --- |
| Mojum Motor Gate | [46827289154](https://github.com/Garyu-tt/mojum/actions/runs/46827289154), all three `motor-gate-stdlib` jobs |
| Mojum Mesh | [46827289191](https://github.com/Garyu-tt/mojum/actions/runs/46827289191), all three `mesh-stdlib` jobs |
| V2 installed package | [46827289939](https://github.com/Garyu-tt/mojum/actions/runs/46827289939), all three Python versions |
| V2 installed Aquarium habitat | [46827289251](https://github.com/Garyu-tt/mojum/actions/runs/46827289251), all three Python versions and Windows wheelhouse replay |
| V2 installed Aquarium on Windows | [46827289129](https://github.com/Garyu-tt/mojum/actions/runs/46827289129), native build and restart/transfer smoke |
| Installed local-cell journal transfer | [46827289124](https://github.com/Garyu-tt/mojum/actions/runs/46827289124), transfer matrix on all three Python versions |
| Core backward compatibility | [46827289464](https://github.com/Garyu-tt/mojum/actions/runs/46827289464), 24/24 jobs |
| Core and GENESIS smoke | [46827289409](https://github.com/Garyu-tt/mojum/actions/runs/46827289409) |
| Real GENESIS migration integration | [46827289469](https://github.com/Garyu-tt/mojum/actions/runs/46827289469) |
| Core checkpoint migration | [46827289127](https://github.com/Garyu-tt/mojum/actions/runs/46827289127) |
| Core graph extraction | [46827289257](https://github.com/Garyu-tt/mojum/actions/runs/46827289257) |
| Core executor extraction | [46827289104](https://github.com/Garyu-tt/mojum/actions/runs/46827289104) |
| Plugin SDK contract | [46827289574](https://github.com/Garyu-tt/mojum/actions/runs/46827289574) |
| Plugin artifact loader contract | [46827289226](https://github.com/Garyu-tt/mojum/actions/runs/46827289226) |
| Portable GENESIS demo | [46827289141](https://github.com/Garyu-tt/mojum/actions/runs/46827289141) |

The [Python 3.13 habitat job](https://github.com/Garyu-tt/mojum/actions/runs/46827289251/job/143275373814)
reported `AQUARIUM_EPOCH_AUDIT tests=1 skipped=0 unclosed_databases=0` and
`AQUARIUM_HANDLES_AUDIT tests=1100 skipped=0 unclosed_databases=0`.
The dedicated [Python 3.13 transfer job](https://github.com/Garyu-tt/mojum/actions/runs/46827289124/job/143275372647)
passed 24 migration tests and 12 historical local-cell policy tests against
the pinned archive revisions in the workflow. The
[Windows wheelhouse consumer](https://github.com/Garyu-tt/mojum/actions/runs/46827289251/job/143280296482)
downloaded artifact `mojum-aquarium-wheels-c8adebf577528be7ff24d47666deefa6095cadbe`
(ID `15578866759`) from its own run. The
[Python 3.12 producer](https://github.com/Garyu-tt/mojum/actions/runs/46827289251/job/143275373320)
and the consumer logs record the matching upload and download archive digest
`sha256:c8eaba1cb8589eb26ba3df8a9b187c571372ea83c876220a6d0f45f45fa19338`.
The installed launcher smoke verified the three wheels using the supplied hash
manifest without rebuilding, and reported `INSTALLED_PACED_HOST_OK os=nt ticks=5 events=6 stale_anchor_rejected=1`
and `INSTALLED_AQUARIUM_TRANSFER_OK os=nt cases=2`.
The artifact digest identifies this preview's archive, while its wheel
manifest provides the individual wheel hashes.

### Refreshed frozen test-module migration inventory

The [2026-12-02 inventory](v1-test-module-migration-20261202.tsv) maps every
frozen V1 test module with the same method as the earlier inventory. The
candidate contains 176 Python `test*.py` modules, with 53 under `tests/`, 117 under
`plugins/aquarium/tests/` and six under `integration_tests/`. The provider
contains eight. There are no duplicate basenames in the candidate or provider
test directories.

| Inventory status | 2026-12-01 (`4840990`) | 2026-12-02 (`c5298d5`) |
| --- | ---: | ---: |
| Same basename under active V2 tests | 68 | 145 |
| Explicit accepted rename (#1637, #1639) | 4 | 4 |
| Same basename in the pinned separate GENESIS provider | 3 | 3 |
| No listed match | 179 | 102 |
| Total V1 modules | 254 | 254 |

All 27 frozen V1 `test_aquarium*.py` files now have same-basename counterparts,
including `test_aquarium_cell_policy_v3.py` from #1628. Other accepted surfaces
since the earlier snapshot include the sensory associations, developmental
controller, sensory-scene export, cold CLI continuity and room walk parity
listed in its outstanding work. The path inventory also reflects later
restorations such as private creative-school activities, checkpoint envelopes,
storage diagnostics and the offline graph editor.

The rows still describe path correspondence only. In particular,
`test_graph_cli_json.py` and `test_sim_pinned_graph_hash.py` have no listed
match. #1666 integrated related assertions into existing suites
`test_graph_v1_lossless_json.py` and `test_sim_restore_replay.py`. The original
modules still require assertion-level comparison. Similarly,
a matching provider basename establishes source correspondence at a pinned
dependency revision. Provider suite execution needs separate workflow evidence.
The 1100 executed Aquarium cases and the 176 source modules are different counts.

To reproduce the new TSV, use the three full revisions at the start of this
section and the three-step path inventory procedure below. Use the same four
explicit rename mappings from `v1-test-module-migration.tsv`. Each target
remains present in the new candidate. Sort rows by V1 path, preserve the
four-column header and status strings, and record `c5298d5...` in full for
candidate matches, the provider revision for provider matches and `-` for
unmatched paths and revisions. The previous TSV remains immutable evidence of
the earlier snapshot.

### Remaining decision on the protected cutover

The [main rules endpoint](https://api.github.com/repos/Garyu-tt/mojum/rules/branches/main)
observed on 2026-12-02 still requires the nine original status contexts, each
with the GitHub Actions integration ID 15368 and strict up-to-date checks.

| Required status family | Python versions | Actual producer on this candidate |
| --- | --- | --- |
| `motor-gate-stdlib` | 3.11, 3.12, 3.13 | Present and successful |
| `mesh-stdlib` | 3.11, 3.12, 3.13 | Present and successful |
| `aquarium-stdlib` | 3.11, 3.12, 3.13 | Absent. The `installed-habitat` family and its companion checks use different job names. |

The same rule requires one approval, dismissal after new pushes, independent
approval of the last push, resolution of review threads and an extra approval
when changes are unattributed. Three original contexts remain missing alongside
the six successful original contexts and the additional V2 evidence.

The remaining maintainer decision concerns the original Aquarium gate, which
discovered the full V1 test tree and also performed its separate lifecycle
checks. The 102 unmatched rows include separate synthetic runners and scripted
fixtures, alternate test entry points, packaging and optional integrations,
and operational tooling. Some may already have assertion-level replacements,
while other surfaces need migration or an explicit deferral decision. Each
disposition requires evidence beyond path correspondence. For each remaining
relevant V1 contract, record its accepted candidate suite and assertion/result evidence,
an equivalent replacement with reviewed evidence, or an intentional deferral
with the product consequence. Then separately review whether to retain the
original Aquarium gate with behaviorally equivalent evidence or approve new
V2-specific required checks. Use behaviorally equivalent evidence for every
retained job name.

At this refresh, the installed package, habitat and native Windows workflows
already listen to pushes to `main`. The local-cell transfer workflow listened
to PRs targeting `main` but to pushes only on the integration branch. This
handoff also adds `main` to that workflow's push trigger to run the historical
journal conversion matrix on the resulting protected main commit. The job
names, checks and protection rules are untouched.

Before merging #1589, maintainers must fetch the current rules and final head,
check all required names against the actual candidate, confirm independent
approval of the last push and resolved review threads, and use the protected
merge route. After an authorized cutover, require the four installed workflow
families above to complete successfully on the resulting `main` SHA, including
local-cell transfer and Windows no-rebuild replay. Verify the downloadable
`mojum-aquarium-wheels-<main-sha>` archive and its three wheel hashes. The
preview artifact cited here cannot be used as evidence for that final release.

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
   offline wheelhouse and its recorded SHA-256 hashes. At the earlier accepted
   snapshot (`4840990`), the installed-package and habitat workflows ran on PRs targeting `main`
   but their push triggers named only `integration/v2-cutover`. The 2026-12-02
   refresh above records the updated main-push coverage. The habitat artifact
   is keyed to the workflow commit SHA, so a cutover PR preview is not proof
   of an artifact for the final `main` commit. Require successful checks on
   that revision independently of any required-check-name decision.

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

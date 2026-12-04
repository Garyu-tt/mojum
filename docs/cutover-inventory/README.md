# Open PR inventory for the V2 cutover

Snapshot taken 2026-12-01 against PR #1589 at `099d35c26c5cd8f023c7099175f23df1aa45df33`. Both main and the V1 backup `legacy/v1-cutover-20261201` pointed at `074b14c152c8c5e3291e6e56595255386a751af9`. The GitHub merge preview `d8ea919a9b8219f1decebadb1286e8e300a6aa01` had the same tree as the V2 candidate. Relative to V1 it adds 55 paths, removes 655 and modifies one (rename detection disabled).

[Open PR inventory](v1-cutover-pr-inventory.tsv) records all 373 open PRs returned by the repository search, including 260 classified as targeting `main` in the pinned table. Each head and tree was independently resolved from Git pull refs. For main-targeted PRs the table also records the merge base with V1 and a comparison of every changed path. The other 113 PRs have head and tree identities only.

| Main-targeted disposition | PRs |
| --- | ---: |
| Empty delta from merge base (#1563 and #1564) | 2 |
| All changed entries already match V2 (#1589 itself) | 1 |
| At least one changed entry differs from V2 | 257 |

Of those 257, **256** have at least one changed path whose end state differs from both snapshots. These rows need patch review. The count describes byte-level differences and does not establish how many features require migration. Earlier V1 revisions and files moved or adapted under a new path can produce differences.

## Evidence for migration decisions

- **GENESIS timeline #1203.** The timeline source, test, workflow and timeline documentation match their V1 backup blobs exactly. The fifth change removes a backup runbook; that path is also absent from V2. Use the archived V1 source and tests as the starting point for a timeline port. The V2 candidate lacks the original timeline source and test paths.
- **Aquarium #59.** All five changed entries differ from both snapshots. They include the developmental policy, aquarium changes and two test files. Compare these with later Aquarium candidates (#75, #95, #395 and #431) before selecting a port.
- **Core #1552.** All 56 reported changed entries match V2 at the same path. Its complete tree equals the pinned `099d35c` snapshot of #1589, not subsequent cutover revisions. **GENESIS #1550** has 15 of 18 changed entries differing from both trees. The portable build loads this provider by immutable revision; source-tree identity alone does not establish plugin integration.
- **#1563 and #1564.** Both complete trees equal the frozen V1 backup. Their current heads add no file changes for extraction. Issue acceptance criteria still need a separate decision.

[Selected path comparisons](v1-cutover-path-audit.tsv) records 215 changed-path entries across the selected PRs. A comparison includes Git mode, object type and object ID. An absent path is compared as an explicit state.

## Reproduce a row

Fetch main at the frozen revision and the recorded PR head with their histories. Run `git merge-base V1_SHA HEAD_SHA`, then `git diff --no-renames --name-only MERGE_BASE HEAD_SHA`. For each reported path inspect `git ls-tree -r` on the PR head, frozen V1 and pinned V2. Count a match with V2 first, then a V1-only match, then differences from both. The three counts sum to the changed-path count. Use the pinned commits when branch tips move. Tree-equality groups identify identical snapshots across PR numbers; acceptance and closure require a separate review.

## Frozen test-module migration

See [Required CI coverage](REQUIRED_CI_COVERAGE.md) for the pinned migration
snapshots and reproducible local Git inventory procedure. The
[5d481cf TSV](v1-test-module-migration-20261202-5d481cf.tsv) and its
[remaining-path classification](v1-unmatched-test-disposition-20261202-5d481cf.md)
identify the accepted test paths and remaining migration review.

See the [55e1e8e follow-up](POST_5D481CF_TEST_EVIDENCE.md) for a later
pinned snapshot and the controller wire assertion disposition.

The [#1804 P0 development-automation retirement inventory](P0_DEVELOPMENT_AUTOMATION_RETIREMENT_20261203.md)
records the 2026-12-03 product scope correction, exact retired paths,
resolved external-agent consumer review (#1811) and explicit-scope test
inventory procedure. The [final scoped snapshot](v1-test-module-migration-p0-final-e97f4cd0c7305d8e9fd7552f8c44ae0bb3e01866.tsv)
classifies 31 of 254 frozen test paths as intentionally retired with no
remaining test counterparts. The full installed audit covers fourteen
retired modules and five entry points after #1816. Use the final scope
for subsequent release evidence while preserving all historical pinned
snapshots above, including the initial 28-path scoped inventory.

The [first P0 legacy PR dispositions](P0_RETIRED_LEGACY_PR_DISPOSITIONS_20261203.md)
record ten individually reviewed, closed-unmerged legacy PRs with exact
Git path evidence and closure receipts.

The [second P0 legacy PR dispositions](P0_RETIRED_LEGACY_PR_DISPOSITIONS_20261203_BATCH2.md)
record seven further exact closures and identify the stacked and mixed
candidates held for separate scope review.

The [third P0 legacy stacked PR dispositions](P0_RETIRED_STACKED_PR_DISPOSITIONS_20261203.md)
record the subsequent ordered closure of three retired-only stacks and
the exact individual and inherited Git deltas.

The [mixed legacy PR path review](P0_MIXED_LEGACY_PATH_REVIEW_20261203.md)
records the standalone retired #1325 disposition and the specific retained
product evidence and remaining review paths for mixed #1449 and #1529.

The [resolved mixed legacy PR dispositions](P0_RESOLVED_MIXED_LEGACY_DISPOSITIONS_20261203.md)
record the subsequent ordered closures of #1449 and #1326 after acceptance
of their retained V2 product paths and the follow-up contract correction.
Mixed #1529 remains held for separate scope review.

The [retained product-test rename evidence](P0_RETAINED_TEST_RENAMES_20261203.md)
maps four frozen V1 tests to their existing V2 Core and Aquarium ports and
reduces the final product/scope review list from 17 paths to 13.

The [second retained product-test rename evidence](P0_RETAINED_TEST_RENAMES_20261203_BATCH2.md)
records exact installed-CLI and GENESIS twin-study ports and reduces the
remaining product/scope review list from 13 paths to 11.

The [third retained product-test rename evidence](P0_RETAINED_TEST_RENAMES_20261203_BATCH3.md)
records the stronger installed Aquarium CLI batch-budget port and reduces the
remaining product/scope review list from 11 paths to ten.

### Sensory scene export

At candidate `5f43e7fe2a5552b930c8d08d2de226bf204b6746`, the ten frozen
`tests/test_cli_sensory_scene.py` cases run as
`plugins/aquarium/tests/test_aquarium_sensory_export_roundtrip.py`.
The port changes imports, resource lookup and subprocess isolation. The
scenarios and assertions are identical. They exercise private trace export,
cold copy and verification for default and empty scenes, including rejection
of a mismatched scene or missing independent verification anchors.

Reproduce the [254-path inventory](v1-test-module-migration-p0-final-5f43e7fe2a5552b930c8d08d2de226bf204b6746.tsv) from the repository root:

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate 5f43e7fe2a5552b930c8d08d2de226bf204b6746 \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final --retain-product-renames-batch4 \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-5f43e7fe2a5552b930c8d08d2de226bf204b6746.tsv
```

### Controller raw-wire replay

At candidate `b690ad6c914c439782613387ca152783c0a87793`, frozen
`tests/test_controller_raw_wire.py` is retained as
`DevelopmentalBrainContractTests.test_controller_replay_rejects_noncanonical_sqlite_wire`
in `plugins/aquarium/tests/test_developmental_brain.py`. Both regressions
corrupt only a disposable SQLite frame while preserving its parsed event and
committed hash. They prove that non-strict chain verification accepts the
logical event, strict verification rejects its noncanonical wire bytes, and
the developmental controller refuses to reopen it. The V2 case strengthens
the mutation from trailing whitespace to a fully reformatted JSON wire.

Reproduce the updated
[254-path inventory](v1-test-module-migration-p0-final-b690ad6c914c439782613387ca152783c0a87793.tsv)
from the repository root:

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate b690ad6c914c439782613387ca152783c0a87793 \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final --retain-product-renames-batch5 \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-b690ad6c914c439782613387ca152783c0a87793.tsv
```

### Simulation pinned graph identity

At candidate `2b9b745af5c371127d93b6078bb161eab0e695fe`, frozen
`tests/test_sim_pinned_graph_hash.py` is retained in
`plugins/aquarium/tests/test_sim_restore_replay.py`. The V1 regression copies
a mutable mapping subclass before its caller-side mutation and proves that the
checkpoint identifies the executed graph. V2 enforces a stricter native-JSON
admission boundary, then proves caller mutation cannot change the pinned graph,
checkpoint hash, executed frames, cold restore or continued replay. A separate
case rejects mapping subclasses before invoking their copy hooks.

Reproduce the updated
[254-path inventory](v1-test-module-migration-p0-final-2b9b745af5c371127d93b6078bb161eab0e695fe.tsv)
from the repository root:

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate 2b9b745af5c371127d93b6078bb161eab0e695fe \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final --retain-product-renames-batch6 \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-2b9b745af5c371127d93b6078bb161eab0e695fe.tsv
```

### Legion HTTP response cleanup

At candidate `5b30087f6e38e133b96189b40d1ebc1eba799e0e`, frozen
`tests/test_legion_http_response_cleanup.py` is a mixed-scope test. Its CPU
development-agent assertion belongs to the orchestration retired by #1804.
Its still-active GPU canary assertion is retained in
`tests/test_gpu_legion_canary.py`.

Both assertions construct an `HTTPError` with an owned response body. The V2
regression exercises the installed canary contract directly, proves the body
is closed before control returns, preserves the original error as the cause,
and requires the public diagnostic to contain only the HTTP status code. The
active canary therefore keeps the resource-cleanup and redaction behavior
without restoring the retired CPU development-agent client.

Reproduce the updated
[254-path inventory](v1-test-module-migration-p0-final-5b30087f6e38e133b96189b40d1ebc1eba799e0e.tsv)
from the repository root:

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate 5b30087f6e38e133b96189b40d1ebc1eba799e0e \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final --retain-product-renames-batch7 \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-5b30087f6e38e133b96189b40d1ebc1eba799e0e.tsv
```

### Installed MuJoCo cloth spike

Candidate `6c361a97e3962fd746952f58cb641b66c9020e48` restores the three
frozen optional-integration test paths for the bounded headless cloth spike.
The implementation now ships as `mojum_compat.cloth_flex_spike` with the
`mojum-cloth-flex-spike` console command. The default wheel remains free of
third-party dependencies and can generate the self-contained MJCF offline.

The structural suite exercises XML admission, bounded work, percentile and
penetration calculations, and fail-closed handling of non-finite solver data.
The dedicated optional workflow installs exactly MuJoCo 3.17.0 and exercises
the installed wheel on Python 3.11 and 3.12. It compiles the flex model,
drives the articulated anchor, checks finite solver state in all four contact
modes, and validates the bounded JSON report. This experiment remains
separate from Aquarium and does not claim garment, body-contact, realtime or
hardware behavior.

Reproduce the resulting
[254-path inventory](v1-test-module-migration-p0-final-6c361a97e3962fd746952f58cb641b66c9020e48.tsv)
from the repository root:

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate 6c361a97e3962fd746952f58cb641b66c9020e48 \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final --retain-product-renames-batch7 \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-6c361a97e3962fd746952f58cb641b66c9020e48.tsv
```

### Legacy CPU worker test disposition

At accepted candidate `d702b50db74486766b871b8ae2d02e6c1738ff01`, the frozen
`tests/test_cpu_legion.py` (blob `4b1d73b1d8bda1d36e2ab5839cddcab66caa8dcc`)
and its legacy worker path `tools/cpu_legion.py` (blob
`14fbfa7300abbc2352a8f08710c66c302f2bda92`) are absent from V2. The
accepted [mixed legacy review](P0_MIXED_LEGACY_PATH_REVIEW_20261203.md)
([#1830](https://github.com/Garyu-tt/mojum/pull/1830)) records this worker
test as retired under [#1804](https://github.com/Garyu-tt/mojum/issues/1804).
The generic capacity diagnostic retains its accepted product-runtime classification
under [#1809](https://github.com/Garyu-tt/mojum/pull/1809). Its source
`src/mojum_compat/cpu_legion_capacity.py`, test
`tests/test_cpu_legion_capacity.py` and `mojum-local-capacity` command
remain in V2. The historical [#1529](https://github.com/Garyu-tt/mojum/pull/1529)
and [#1556](https://github.com/Garyu-tt/mojum/pull/1556) remain open for
separate review.

The separate `--retire-legacy-cpu-worker-test` flag records this exact
frozen path. At the pinned candidate, using it with the previous final
scope and batch7 flags gives 204 same-basename matches, 15 accepted renames,
two provider matches, 32 intentionally retired paths and one unmatched
path (`tests/test_package_room_designer.py`), for 254 frozen test paths.
At that pinned candidate, the room designer source-builder remained subject
to separate review. All earlier snapshots remain reproducible with their
original flags.

Reproduce the updated
[254-path inventory](v1-test-module-migration-p0-final-d702b50db74486766b871b8ae2d02e6c1738ff01.tsv)
from the repository root:

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate d702b50db74486766b871b8ae2d02e6c1738ff01 \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final --retain-product-renames-batch7 \
  --retire-legacy-cpu-worker-test \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-d702b50db74486766b871b8ae2d02e6c1738ff01.tsv
```

### Final room designer test-path ownership

Accepted integration `659dcd7590526652bb09ea5c3f297b4e05875c8b`
contains the reviewed source builder, exact packaged-output check, publication
work from #1869, #1872 and #1828, and installed filename compatibility from
#1875. The [pinned ownership and assertion review](P0_ROOM_DESIGNER_SOURCE_BUILD_MIGRATION_20261203.md)
maps frozen `tests/test_package_room_designer.py` to
`tests/test_room_designer_source_build.py`. The installed companion suite has
separate symlink, concurrent publication, zip-resource and Aquarium
cold-restart evidence. It does not substitute for uncovered source-builder
assertions, which remain tracked by #1878.

The cumulative `--retain-product-renames-batch8` mode produces the final
[254-path inventory](v1-test-module-migration-p0-final-659dcd7590526652bb09ea5c3f297b4e05875c8b.tsv):
204 same-basename matches, 16 accepted renames, two provider matches, 32
intentional retirements and zero unmatched paths. Earlier modes and snapshots
remain unchanged. This count closes path ownership only and must not be used
as evidence that #1878 is complete.

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate 659dcd7590526652bb09ea5c3f297b4e05875c8b \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final --retain-product-renames-batch8 \
  --retire-legacy-cpu-worker-test \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-659dcd7590526652bb09ea5c3f297b4e05875c8b.tsv
```

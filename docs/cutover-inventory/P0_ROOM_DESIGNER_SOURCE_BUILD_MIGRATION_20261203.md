# P0 room designer test-path ownership evidence

This review classifies the last unassigned frozen V1 test path in the scoped
V2 cutover inventory. It is pinned to frozen V1
`074b14c152c8c5e3291e6e56595255386a751af9`, accepted V2 integration
`659dcd7590526652bb09ea5c3f297b4e05875c8b`, and the separate GENESIS
provider `5d8848103f3e3f11ea6735afb70209b4bce83212`.

The frozen `tests/test_package_room_designer.py` blob is
`b05bccb5cde1ecfc52a58393e9a99c8dc340fdbf`. The reviewed V2 source-build
suite is `tests/test_room_designer_source_build.py`, blob
`1788f8acf3ed903d223a77af97af23a61441b5be`. The installed companion suite
is `plugins/aquarium/tests/test_room_designer_package.py`, blob
`eda25931c79420a7cd415cfc3a22226a6dc3167f`.

## Observed coverage and remaining parity work

The inventory mapping identifies the V2 suite that owns the source-build
contract. It does not assert that a filename match or accepted rename proves
complete assertion parity. The frozen assertions have the following reviewed
disposition.

| Frozen contract | Observed V2 evidence | Uncovered or separate work |
| --- | --- | --- |
| Inline the exact three scripts into one offline file | The source-build suite checks each exact marker, exact inlined source bytes and byte equality with the packaged HTML. The installed suite checks that the accepted packaged artifact contains no external script source. | The source builder has no mutation test or parser guard for arbitrary external script tags. |
| Reject stale or unsafe source input | The source builder requires exactly one occurrence of each expected marker. | At this pinned snapshot it does not reject every unexpected external script form, unsafe `</script>` or `<!--` delimiter, a wrong script global, nonsymlink/size/UTF-8 source violations, or an oversized result. Successor hardening is tracked by #1878. |
| Publish exact bytes once with digest, privacy receipt and owner-only POSIX permissions | The source suite checks exact packaged bytes, receipt fields and mode `0600`. It checks an existing ordinary destination remains unchanged. | At this pinned snapshot the source suite does not exercise a symlink destination or competing publishers, and the publisher does not explicitly `fsync` the file or parent directory. #1878 owns the successor source-publication assertions. |
| Reject unsuitable output paths without modifying user content | The source suite covers a missing parent and its source-specific `.html` suffix contract. The installed suite covers existing files/directories, dangling and existing symlinks, a symlinked parent and concurrent publication. | The installed exporter is a separate CLI and cannot substitute for missing source-builder tests. After #1875 it intentionally accepts ordinary filenames, while the repository source builder retains its `.html` restriction. |
| Load and run the installed offline artifact | The installed suite verifies zip-resource loading, real editor JavaScript, room admission and deterministic Aquarium cold restart. | This is installed-product integration evidence, separate from source-builder parity. |

The retained-product decision is therefore explicit. The path is assigned to
the active V2 source-build suite instead of being retired. This inventory row
closes test ownership only. Release approval must confirm the disposition of
#1878 and cannot infer complete room-designer parity from the zero-unmatched
count. This pinned snapshot remains a record of `659dcd7` even after successor
hardening is accepted.

## Final scoped inventory

`--retain-product-renames-batch8` cumulatively includes the seven earlier
reviewed rename batches and this ownership mapping:

```text
tests/test_package_room_designer.py -> tests/test_room_designer_source_build.py
```

With the final development-automation scope and the separate legacy CPU
worker disposition, the pinned 254-path inventory contains 204 active
same-basename matches, 16 accepted renames, two provider matches and 32
intentional retirements. No `no-listed-match` row remains. Historical modes
do not enable batch 8, so every earlier pinned inventory remains reproducible.

Reproduce the inventory from the repository root:

```sh
python docs/cutover-inventory/generate_test_module_inventory.py \
  --v1 074b14c152c8c5e3291e6e56595255386a751af9 \
  --candidate 659dcd7590526652bb09ea5c3f297b4e05875c8b \
  --provider 5d8848103f3e3f11ea6735afb70209b4bce83212 \
  --retire-development-automation-final --retain-product-renames-batch8 \
  --retire-legacy-cpu-worker-test \
  --check docs/cutover-inventory/v1-test-module-migration-p0-final-659dcd7590526652bb09ea5c3f297b4e05875c8b.tsv
```

This is path ownership and assertion-disposition evidence for the V2 cutover.
Exact-head CI, #1878, release approval and branch protection remain separate
decisions.

# Room designer source build

The standalone room designer installed by Aquarium has its editable source
template and three JavaScript sources under `tools/`.

The scripts are restored byte-for-byte from frozen V1 commit
`074b14c152c8c5e3291e6e56595255386a751af9`.

| Source | Frozen Git blob |
| --- | --- |
| `tools/room_designer_core.js` | `36654c7adf01784c968f51b6ad4e78b55e5e8fbc` |
| `tools/room_designer_history.js` | `547a87120fccd91beba861dcf9705a131e1e0a25` |
| `tools/room_walk_preview.js` | `256ff060db94499d070793379a7f0e0ab911b8b7` |

The template `tools/room_designer.html` comes from frozen blob
`d166d31b62fa55aa4aa13323cb92d659d20f2697`, with the launch instruction
footnote adapted to the V2 standalone artifact accepted in
[#1625](https://github.com/Garyu-tt/mojum/pull/1625). Its adapted blob is
`2f23330f0cad17423665b6e84b94d06ce8bd6a82`.

The source build inlines the three script tags in the fixed template and emits
UTF-8 HTML with LF line endings. The resulting bytes match the existing
`plugins/aquarium/src/mojum_aquarium/data/room_designer.html`, with SHA-256
`47f5b34fd62e9cb96792c81c6905fa138b2d7b7e446fd042e2062fbd185b8aa0`.

Edit the template and scripts under `tools/` for future source changes. The
default builder emits the result to stdout. Check the existing packaged
artifact and run the source-build tests from the repository root:

```sh
python tools/package_room_designer.py --check
python -m unittest discover -s tests -p test_room_designer_source_build.py -v
```

The stdout and `--check` modes are read-only. To publish the generated HTML to
a new standalone file in an existing directory, run:

```sh
python tools/package_room_designer.py --out room.html
```

The output filename must have an `.html` extension (case-insensitive). The
builder publishes a complete file, refuses an existing destination, and uses
owner-only permissions on POSIX. Its JSON receipt includes the destination,
byte count, SHA-256 and status `NEW_STANDALONE_OFFLINE_ROOM_DESIGNER_WRITTEN`.
It also records `privacy: local_file_only_no_journal_created`. The builder
does not create directories or a journal. `--out` and `--check` are mutually
exclusive.

The installed Aquarium export remains a separate capability. The final frozen
test path ownership, observed assertion coverage and remaining source-builder
parity work are recorded in the
[room designer test-path evidence](cutover-inventory/P0_ROOM_DESIGNER_SOURCE_BUILD_MIGRATION_20261203.md).

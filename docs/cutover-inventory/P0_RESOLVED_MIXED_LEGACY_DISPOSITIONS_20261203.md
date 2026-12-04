# P0 resolved mixed legacy PR dispositions

This 2026-12-03 follow-up to the accepted [mixed legacy path review](P0_MIXED_LEGACY_PATH_REVIEW_20261203.md)
(#1830) records the disposition of the mixed aggregate #1449 and its
kinematics-evaluator source PR #1326 under owner
[#1804](https://github.com/Garyu-tt/mojum/issues/1804). The frozen V1
`main` and `legacy/v1-cutover-20261201` both remained at
`074b14c152c8c5e3291e6e56595255386a751af9`. Both reviewed legacy deltas
have the same frozen-main merge-base, `56df04217efc78f801599af887d4de638aa3df8e`.
The original review and its [23-row ledger](v1-mixed-legacy-path-review-20261203.tsv)
remain unchanged. This ledger records the later decisions.

## Accepted product evidence

The reviewed aggregate #1449 has four parents in order, comprising the
historical base, #1320 (NATS), #1325 (retired development tooling) and
#1326 (kinematics evaluator). Its full 12-path delta is the union of the three
source deltas, with exact corresponding source blobs. The four retired
#1325 paths remain absent from accepted V2 under the existing scope decision.
Three accepted PRs cover the V2 counterparts of the other eight paths.

- [#1732](https://github.com/Garyu-tt/mojum/pull/1732), merged at
  `89bad4c3903a76dcbe328ddcb4a97865c55058b8`, retains the original NATS
  source and the 13 original test cases with an import-only adaptation,
  incorporates the suite into the installed Core matrix and documents the
  offline delivery contract in the README.
- [#1835](https://github.com/Garyu-tt/mojum/pull/1835), merged at
  `cf64aa0f93eceb6c4956ec0a94642ddd43984779`, retains the exact original
  evaluator source and all 26 original test cases with an import-only
  adaptation, incorporates the suite into the installed Core matrix and
  adapts the evaluator documentation for the V2 import and provenance.
- [#1851](https://github.com/Garyu-tt/mojum/pull/1851) follows those ports
  with the independently accepted exact-native type contract correction.
  All 39 original test methods retain their ASTs. Four added ordinary
  contract regressions give 29 evaluator and 14 NATS tests.

The pinned final accepted comparison revision is the #1851 merge
`25cd6f2fca99af3959c147dc674d55aa1bdfa556`, tree
`de9d4b053b02b9413e937977fff3dc577df8e915`. It has parents
`694979a74f28c31dd7d42622bd1abcd9f811e3f4` and
`c5e6d94a9171d7d6bb87a81c2056c2292f5dc7c3`, and matches the checked
merge preview `ab1243b059e5dde95efbce45b3c54e8efc2f1462`. The exact
applicable hosted gate passed all 15 workflow families and 63 jobs, with
29 evaluator and 14 NATS tests per installed Core Python version, a
1467-test Aquarium audit (zero skips and zero unclosed databases), 30
installed launchers, and the paired Windows wheelhouse replay. The actual
paired Windows artifact was `15724451769` (500493 bytes), with matching
expected and downloaded SHA-256
`9c6f31c82c73edf681482711300951b8183452bbea131661b09e00436235a9e3`.
See the [acceptance receipt](https://github.com/Garyu-tt/mojum/pull/1851#issuecomment-7379931708).

## Ordered historical closures

Fresh independent dependency review resolved all 352 open PR heads
without errors. #1449 had no other open descendants, and #1326 had only
#1449 as an open descendant. Neither historical branch was the target of
an open PR. The open aggregate #1589 was expected. The apparent NATS
path overlap in the nine precursor split PRs #1544 through #1552 consisted
solely of inherited removals in their frozen-main deltas. Their individual
base-to-head deltas touched none of the four historical NATS paths. No
competing claim was found. The review confirmed the exact accepted V2
counterpart objects and unchanged live historical branch heads.

The aggregate was closed unmerged first. A fresh exact metadata and
branch-target check then confirmed that the sole dependent aggregate was
closed and no open branch targets remained before #1326 was closed.

| Order | PR | Reviewed head | Reviewed tree | Full PR path entries | Closure evidence |
| ---: | --- | --- | --- | ---: | --- |
| 1 | [#1449](https://github.com/Garyu-tt/mojum/pull/1449) | `bc1cb98158ffd7e78b5edf3c90e6ae746fb3fc02` | `9b708384053be87d4238dc69b1bdc0afdcac824a` | 12 | [Disposition](https://github.com/Garyu-tt/mojum/pull/1449#issuecomment-7379979331) |
| 2 | [#1326](https://github.com/Garyu-tt/mojum/pull/1326) | `3a755b140d64f8c032b4b7b6102d002bc9cb28ff` | `5d42b41d5094520d3a83eb2e6b1031a460452af3` | 4 | [Disposition](https://github.com/Garyu-tt/mojum/pull/1326#issuecomment-7379988024) |

Both historical branches, `qa/16d2-integration-1320-1325-1326-20261125`
and `build/702-kinematics-benchmark-20261124`, their commits, review
history and the frozen V1 remain preserved. The closures did not merge
either legacy branch or restore retired development tooling. Mixed
[#1529](https://github.com/Garyu-tt/mojum/pull/1529) remains open and held
for its distinct outstanding scope review.

## Ledger accounting and reproduction

The [resolved path ledger](v1-resolved-mixed-legacy-dispositions-20261203.tsv)
records all 16 full PR delta entries in closure order. These comprise 12
inherited aggregate entries in #1449 and four individual entries in
#1326. The 12 distinct paths include four already recorded by the prior
#1325 closure, adding eight paths to the previous distinct-path union.
The prior batches account for 24 closed-unmerged PRs, 131 individual
entries and 119 distinct paths. With these two closures, the cumulative
ledger records 26 closed-unmerged PRs, 147 full PR changed-path entries
including the 12 newly recorded inherited aggregate entries, and 127
distinct paths. Excluding those 12 aggregate entries, the cumulative
individual-entry count is 135. The prior pinned counts remain unchanged.

The TSV retains each historical source head and blob, the initial
accepted revision and its counterpart path/blob (where retained), and
the final accepted comparison revision and counterpart path/blob. A
`-` records the absence of a counterpart. For each historical head,
the following commands verify the complete frozen merge-base delta and
the listed objects with Git metadata.

```sh
git merge-base "$FROZEN_BASE" "$HEAD"
git rev-parse "$HEAD^{tree}"
git diff --name-status --no-renames "$MERGE_BASE" "$HEAD"
git ls-tree -r "$HEAD" -- "$PATH_TO_CHECK"
git ls-tree -r "$SOURCE_HEAD" -- "$PATH_TO_CHECK"
git ls-tree -r "$ACCEPTED_V2" -- "$COUNTERPART_PATH"
```

For retained paths, the same object lookup at the `initial_accepted_revision`
verifies the initial counterpart hashes. The `same_path_v2_blob` column
records the earlier path at the final comparison revision (even if there
is also a renamed or adapted counterpart). For retired paths the original
path is absent in that revision, and no active counterpart is claimed.
Use the live PR metadata separately to determine any later state or ref
changes. This disposition adds no product implementation or CI change.

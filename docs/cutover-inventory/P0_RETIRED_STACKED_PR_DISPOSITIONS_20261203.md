# P0 legacy stacked PR dispositions — third ordered batch

This 2026-12-03 follow-up to the accepted
[first](P0_RETIRED_LEGACY_PR_DISPOSITIONS_20261203.md) (#1812) and
[second](P0_RETIRED_LEGACY_PR_DISPOSITIONS_20261203_BATCH2.md) (#1814)
batches resolves three historical stacks under owner
[#1804](https://github.com/Garyu-tt/mojum/issues/1804).
Frozen V1 `main` and `legacy/v1-cutover-20261201` remained at
`074b14c152c8c5e3291e6e56595255386a751af9`. The accepted V2 comparison
revision is `b365ec91aa292572fd16856ea52e3f2dfad7789e`
(tree `f9d67efa5d0ff17ef648c047fa0f461a0d9f527f`).

Two independent reviews examined the six live drafts at their exact
heads, parent branch relationships, complete individual merge-base
deltas and full inherited frozen-main deltas for each child. All six
concern retired development-agent tooling. All 42 individual delta
entries (33 distinct paths) and all inherited child delta paths are
absent from accepted V2.

The other open PRs were checked for additional descendants or path
overlap. The review found no other open dependent, product/mixed change
or overlap with the external-agent retirement #1811. The three
parents each had exactly their stated child, and the children had no
open descendants. The full open-PR snapshot at review contained
356 PRs, including these six.

## Ordered closures

Every child was closed unmerged before its parent. After the children
were closed, fresh open-by-base checks and live PR metadata confirmed
zero remaining open descendants before each parent was closed.
The table records the actual closure sequence and individual exact-head
disposition comments. Each PR branch, review history and frozen V1
are preserved.

| Order | PR | Dependency role | Rationale | Individual path entries | Full inherited child entries | Closure evidence |
| ---: | --- | --- | --- | ---: | ---: | --- |
| 1 | [#714](https://github.com/Garyu-tt/mojum/pull/714) | Child of #688 | Cezar developer-agent fleet, task/PR/QA observability follow-up to #688; only retired developer tooling. | 12 | 25 | [Disposition](https://github.com/Garyu-tt/mojum/pull/714#issuecomment-7369395114) |
| 2 | [#1027](https://github.com/Garyu-tt/mojum/pull/1027) | Child of #986 | Dedicated QA matrix solely for retired Spartan retry-policy parent #986. | 1 | 4 | [Disposition](https://github.com/Garyu-tt/mojum/pull/1027#issuecomment-7369399499) |
| 3 | [#977](https://github.com/Garyu-tt/mojum/pull/977) | Child of #889 | Dedicated QA remediation for retired developer PR stack audit #889. | 3 | 4 | [Disposition](https://github.com/Garyu-tt/mojum/pull/977#issuecomment-7369404061) |
| 4 | [#688](https://github.com/Garyu-tt/mojum/pull/688) | Parent of #714 | Cezar developer-agent Telegram UI and fleet observability for retired local development orchestration. | 19 | — | [Disposition](https://github.com/Garyu-tt/mojum/pull/688#issuecomment-7369424610) |
| 5 | [#986](https://github.com/Garyu-tt/mojum/pull/986) | Parent of #1027 | Offline Spartan developer-worker retry-policy helper and dedicated tests/docs. | 3 | — | [Disposition](https://github.com/Garyu-tt/mojum/pull/986#issuecomment-7369427280) |
| 6 | [#889](https://github.com/Garyu-tt/mojum/pull/889) | Parent of #977 | Offline Spartan developer PR stack metadata audit, dedicated tests/docs/QA. | 4 | — | [Disposition](https://github.com/Garyu-tt/mojum/pull/889#issuecomment-7369430143) |

The [exact Git path evidence](v1-retired-stacked-pr-dispositions-20261203.tsv) contains 42 `individual`
rows and 33 additional `inherited-frozen` rows for the three children.
The first kind is the actual PR delta, against its current base branch's
reviewed head using the Git merge-base. The second kind is the complete
child delta, against frozen main using the independently pinned frozen
merge-base. The rows record exact head/tree and comparison SHAs,
Git change kinds, closure order and comment IDs. All rows describe
closed-unmerged scope dispositions. The prior two batches are unchanged.
Cumulatively the three batches account for 23 closed-unmerged PRs,
127 individual changed-path entries and 115 distinct paths. The 33
inherited verification rows are additional evidence and do not inflate
that cumulative count.

## Historical parent divergence

Child [#977](https://github.com/Garyu-tt/mojum/pull/977) targets
`build/pr-stack-dag-audit-20261123-1710` (parent #889), whose reviewed
current head is `99e133a893adc748e1f03bf28d54dafcedecd662`.
The actual merge-base with child head
`a3de583829d06d36065c6574ed8c6032cf2c09f9` is the historical
`208f0153e18a789da15251a0ad21fd27ca7a2fa5`; five commits are
parent-only and three child-only. The individual child delta has three
paths and the full frozen-main child delta has four paths. Both are
retired-only. This exact historical relationship is preserved; closing
the child and then the parent required no merge, rebase or branch change.
The other children #714 and #1027 have the reviewed current parent heads
as their actual merge-bases.

## Reproduce the review

Use the full Git commits in the TSV. The comparison base is the reviewed
current parent head for child individual rows, and frozen main for parent
individual and child inherited rows.

```sh
git merge-base "$COMPARISON_BASE" "$HEAD"
git rev-parse "$HEAD^{tree}"
git diff --name-status --no-renames "$MERGE_BASE" "$HEAD"
git ls-tree -r "$ACCEPTED_V2" -- "$PATH_TO_CHECK"
```

The first two results must equal the corresponding pinned row.
The complete diff must match all rows of the given PR and delta kind,
and each listed path must be absent in its pinned accepted V2 tree.
Use current PR metadata separately to check any later branch or state
changes.

Mixed bundle [#1449](https://github.com/Garyu-tt/mojum/pull/1449) (including
standalone #1325) and [#1529](https://github.com/Garyu-tt/mojum/pull/1529)
remain outside this batch and require individual product-path review.
The prior held-stack table remains historical evidence as of its
original review pin; this batch records the subsequent ordered decisions.

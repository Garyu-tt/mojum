# P0 legacy development PR dispositions — second individually reviewed batch

This 2026-12-03 follow-up to the accepted
[first batch](P0_RETIRED_LEGACY_PR_DISPOSITIONS_20261203.md) (#1812) records
seven further dedicated retired developer-automation PRs under owner
[#1804](https://github.com/Garyu-tt/mojum/issues/1804).
Frozen V1 `main` and `legacy/v1-cutover-20261201` remained at
`074b14c152c8c5e3291e6e56595255386a751af9`. The accepted V2 comparison
revision is `94695232305224c8dc295c8c5ea1577431e058e2`
(tree `a4577a62d3f7ba192698739a6eb9662cbcad3047`).

Two independent reviews examined the remaining suggested historical PRs,
using live PR metadata, exact Git heads and trees, complete merge-base path
deltas, purpose and open dependent branches. Seven main-targeted drafts had
unambiguous retired developer-only scope and no open stacked dependents.
All 43 changed paths are distinct and absent from the accepted V2 tree.
There are no shared paths with the first batch and no overlap with the
external-agent security scope of #1811.

Each of the seven was individually rechecked immediately before closure,
with an exact-head disposition comment. All seven are now closed unmerged
at those reviewed heads. Their branches, PR/review history and frozen V1
are preserved.

| PR | Retired scope | Rationale | Changed paths | Closure evidence |
| --- | --- | --- | ---: | --- |
| [#612](https://github.com/Garyu-tt/mojum/pull/612) | #478/#415 | Cezar developer GitHub synchronization, work-intake, admission, reconciliation and developer dashboard tooling. | 24 | [Disposition](https://github.com/Garyu-tt/mojum/pull/612#issuecomment-7365162989) |
| [#945](https://github.com/Garyu-tt/mojum/pull/945) | #478 | Spartan developer-work issue-scope claim reservation. | 3 | [Disposition](https://github.com/Garyu-tt/mojum/pull/945#issuecomment-7365163882) |
| [#985](https://github.com/Garyu-tt/mojum/pull/985) | #958/#478 | Spartan developer-work pull-request collision auditing. | 3 | [Disposition](https://github.com/Garyu-tt/mojum/pull/985#issuecomment-7365165078) |
| [#1000](https://github.com/Garyu-tt/mojum/pull/1000) | #478 | Spartan development-worker provider idempotency helper. | 3 | [Disposition](https://github.com/Garyu-tt/mojum/pull/1000#issuecomment-7365166157) |
| [#1089](https://github.com/Garyu-tt/mojum/pull/1089) | #478 | Spartan development-worker provider budget integration. | 4 | [Disposition](https://github.com/Garyu-tt/mojum/pull/1089#issuecomment-7365167231) |
| [#1111](https://github.com/Garyu-tt/mojum/pull/1111) | #478 | Spartan development-worker provider usage receipt helper. | 3 | [Disposition](https://github.com/Garyu-tt/mojum/pull/1111#issuecomment-7365168275) |
| [#1151](https://github.com/Garyu-tt/mojum/pull/1151) | #478 | Spartan development-worker provider rate-window helper. | 3 | [Disposition](https://github.com/Garyu-tt/mojum/pull/1151#issuecomment-7365169711) |

The [exact path evidence](v1-retired-pr-dispositions-20261203-batch2.tsv) records full immutable head, tree and
merge-base SHAs, all 43 changed paths and their Git change kinds, the
accepted V2 comparison commit and closure-comment IDs. All changes are
additions in the respective historical merge-base-to-head deltas. The
first and second batches account for 17 closed-unmerged PRs, 85 changed-path
entries and 82 distinct paths. The original pinned inventories remain
available.

Reproduce each row with the pinned Git object procedure in the
[first batch](P0_RETIRED_LEGACY_PR_DISPOSITIONS_20261203.md#reproduce-an-individual-review).
Compare the complete diff per PR and confirm every path is absent in the
specified accepted V2 revision.

## Held candidates and dependencies

The following three main-targeted parent PRs have open stacked child PRs.
These pairs remain open pending a separate ordered review of both exact
deltas. The starting parent and child heads were still open when this
batch was recorded.

| Parent PR and exact head | Open child PR and exact head | Child base branch |
| --- | --- | --- |
| [#688](https://github.com/Garyu-tt/mojum/pull/688) `6dd2dfca82f58a00bf982e52f9a9228c339e8b06` | [#714](https://github.com/Garyu-tt/mojum/pull/714) `23dbd6455118975650e63bfe4955359b7df00631` | `ops/cezar-telegram-rebuild-r01-20261122` |
| [#986](https://github.com/Garyu-tt/mojum/pull/986) `89abb4f084bf7adadd3ae09a529461deb49cbcb1` | [#1027](https://github.com/Garyu-tt/mojum/pull/1027) `f2bb4a37af71860475e29ccacaf451193153a4a9` | `build/953-spartan-retry-policy-20261123` |
| [#889](https://github.com/Garyu-tt/mojum/pull/889) `99e133a893adc748e1f03bf28d54dafcedecd662` | [#977](https://github.com/Garyu-tt/mojum/pull/977) `a3de583829d06d36065c6574ed8c6032cf2c09f9` | `build/pr-stack-dag-audit-20261123-1710` |

[#1325](https://github.com/Garyu-tt/mojum/pull/1325) at
`2524e53292d9f40b11ca0eeb5af169af611f03ac` also remains open.
Its [historical QA comment](https://github.com/Garyu-tt/mojum/pull/1325#issuecomment-7165106974)
records that the source is incorporated in the open mixed integration
[#1449](https://github.com/Garyu-tt/mojum/pull/1449) at
`bc1cb98158ffd7e78b5edf3c90e6ae746fb3fc02` with #1320/#1326.
Review the mixed integration paths separately before deciding the
standalone PR's disposition. Mixed bundle #1529 and external-agent
security scope #1811 are outside this batch.

The held candidates do not count as closed, superseded or accepted. Their
product and dependency review is still required.

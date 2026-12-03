# P0 legacy development PR dispositions — first individually reviewed batch

This 2026-12-03 inventory records the first ten legacy PR dispositions under
owner [#1804](https://github.com/Garyu-tt/mojum/issues/1804). The V2 product-scope
catalog was accepted in #1809, the developer-only optional entries were
removed in #1810, and the broader active retirement was accepted in #1807.
The frozen V1 `main` and `legacy/v1-cutover-20261201` both remained at
`074b14c152c8c5e3291e6e56595255386a751af9`. The accepted V2 tree checked for
this batch is integration commit `6c583602f01920be461b5f362c17063a3563145a`
(tree `d15b8c5518ab453b8496d74acd0ea9f3e3c6a285`).

Two independent reviews examined each candidate's live state, exact Git
head and tree, merge base with frozen main, full changed-path set and
scope. All ten PRs were open, unmerged and targeted `main` at review time.
All 42 changed-path entries (39 distinct paths) are absent from the accepted
V2 tree. The overlap between the alternatives #741 and #745 accounts for
the repeated paths. No open PR was based on any of the ten head branches.

Each PR was individually rechecked immediately before closure and received
an exact-head disposition comment. All ten are now closed unmerged at the
reviewed heads. Their branches, PR/review history and frozen V1 remain
available.

| PR | Retired scope | Rationale | Changed paths | Closure evidence |
| --- | --- | --- | ---: | --- |
| [#512](https://github.com/Garyu-tt/mojum/pull/512) | #478 | Provider-budget ledger for the retired Spartan development-worker admission boundary. | 4 | [Disposition](https://github.com/Garyu-tt/mojum/pull/512#issuecomment-7364279093) |
| [#720](https://github.com/Garyu-tt/mojum/pull/720) | #697 | Developer patch/test/PR/QA observability for retired Spartan/Cezar lifecycle; eval entry was removed in #1810. | 4 | [Disposition](https://github.com/Garyu-tt/mojum/pull/720#issuecomment-7364284944) |
| [#730](https://github.com/Garyu-tt/mojum/pull/730) | #697 | Developer quality tracing for Spartan and QA under the retired #697 evaluation entry; generic module name has no product-runtime purpose in this PR. | 4 | [Disposition](https://github.com/Garyu-tt/mojum/pull/730#issuecomment-7364285771) |
| [#732](https://github.com/Garyu-tt/mojum/pull/732) | #697 | Developer quality tracing solely for retired Spartan/Cezar lifecycle; eval entry was removed in #1810. | 4 | [Disposition](https://github.com/Garyu-tt/mojum/pull/732#issuecomment-7364286621) |
| [#741](https://github.com/Garyu-tt/mojum/pull/741) | #701 | Delegated scheduling and recovery solely for retired Spartan/Cezar developer work; catalog entry schedule was removed in #1810. | 5 | [Disposition](https://github.com/Garyu-tt/mojum/pull/741#issuecomment-7364280018) |
| [#742](https://github.com/Garyu-tt/mojum/pull/742) | #696 | Local model admission wired to retired Spartan provider budget, dedicated developer-worker fleet slice removed from optional catalog in #1810. | 5 | [Disposition](https://github.com/Garyu-tt/mojum/pull/742#issuecomment-7364280898) |
| [#744](https://github.com/Garyu-tt/mojum/pull/744) | #696 | Offline capacity matrix solely for retired Spartan development-worker provider admission; fleet entry was removed in #1810. | 5 | [Disposition](https://github.com/Garyu-tt/mojum/pull/744#issuecomment-7364281856) |
| [#745](https://github.com/Garyu-tt/mojum/pull/745) | #701 | Delegated executor handoff and developer PR-intent gate; schedule entry was removed in #1810. | 4 | [Disposition](https://github.com/Garyu-tt/mojum/pull/745#issuecomment-7364287544) |
| [#749](https://github.com/Garyu-tt/mojum/pull/749) | #696 | Local provider admission solely for retired Spartan development-worker fleet; fleet entry was removed in #1810. | 4 | [Disposition](https://github.com/Garyu-tt/mojum/pull/749#issuecomment-7364282837) |
| [#1535](https://github.com/Garyu-tt/mojum/pull/1535) | #478/#1413 | MSYS2 portability maintenance exclusively for retired Spartan developer worktree tooling. | 3 | [Disposition](https://github.com/Garyu-tt/mojum/pull/1535#issuecomment-7364283698) |

The [exact path evidence](v1-retired-pr-dispositions-20261203.tsv) records full immutable head, tree and
merge-base SHAs, every changed path and its Git change kind, the accepted V2
comparison commit and the closure-comment ID. The `A` and `M` values
describe the original merge-base-to-PR delta, rather than a V2 migration
plan. All rows have the explicit `closed-unmerged` disposition.

## Reproduce an individual review

Fetch or otherwise obtain the pinned Git objects for the PR, frozen V1 and
accepted V2 from the repository. For the selected TSV row, use the whole
PR delta rather than a mutable branch tip.

```sh
git merge-base "$FROZEN_BASE" "$HEAD"
git rev-parse "$HEAD^{tree}"
git diff --name-status --no-renames "$MERGE_BASE" "$HEAD"
git ls-tree -r "$ACCEPTED_V2" -- "$PATH_TO_CHECK"
```

The first two results must match the pinned row. The diff must match all
rows for that PR, and the last query must be empty for each listed path.
Check current PR metadata separately if using this historical snapshot in
a later release review.

## Remaining scope

This batch covers dedicated Spartan development tooling and the retired
`fleet` (#696), `eval` (#697) and `schedule` (#701) integration candidates.
In particular, the generic filename in #730 was reviewed against its
explicit developer-quality-tracing purpose before disposition. Product
Mesh/Noosphere, local model diagnostics and ordinary independent QA remain
in scope as decided in #1809 and #1810.

The [original open-PR inventory](v1-cutover-pr-inventory.tsv) and the
[scoped frozen-test inventory](P0_DEVELOPMENT_AUTOMATION_RETIREMENT_20261203.md)
remain historical evidence. This batch makes no scope decision for the
other candidates, including mixed product bundles #1449 and #1529.
External-agent security ownership is reviewed separately in #1811.

# P0 mixed legacy PR path review

This 2026-12-03 review follows the three accepted legacy disposition
batches under owner [#1804](https://github.com/Garyu-tt/mojum/issues/1804).
It examines the previously held standalone #1325 and mixed #1449/#1529
at their exact frozen-main merge-base deltas. The frozen V1 `main`
and `legacy/v1-cutover-20261201` remain at
`074b14c152c8c5e3291e6e56595255386a751af9`. The accepted V2 comparison
revision is `5f43e7fe2a5552b930c8d08d2de226bf204b6746`
(tree `1b6fb266bb07f39a63a367940c5ba03a981de3db`).

Two independent reviews verified all 23 changed-path entries (19 distinct),
source provenance, exact accepted counterparts and dependency relationships.
The [path-level evidence](v1-mixed-legacy-path-review-20261203.tsv) records full head/tree/merge-base and
source blob identities, actual V2 path/blob evidence, scope decision and
PR disposition. A missing original path alone establishes no product
equivalence.

| PR | Reviewed head | Retired entries | Accepted product evidence | Product review still required | PR disposition |
| --- | --- | ---: | --- | --- | --- |
| [#1325](https://github.com/Garyu-tt/mojum/pull/1325) | `2524e53292d9f40b11ca0eeb5af169af611f03ac` | 4 | — | — | Closed unmerged |
| [#1449](https://github.com/Garyu-tt/mojum/pull/1449) | `bc1cb98158ffd7e78b5edf3c90e6ae746fb3fc02` | 4 | 4 NATS | 4 kinematics-evaluator | Held open |
| [#1529](https://github.com/Garyu-tt/mojum/pull/1529) | `586839ed2aa4ed8139762948d82b7538613657d3` | 1 | Adapted school source (1) | 4 neural LOD and 1 school catalog test | Held open |

## Standalone retired scope and mixed dependency

The four paths in #1325 are the exact dedicated development-tooling
slice excluded by owner #1804. They are absent from accepted V2 and
present byte-identically in #1449. The mixed integration commit #1449
has four ordered parents.

- `56df04217efc78f801599af887d4de638aa3df8e` (historical base).
- `39768e780262a3f41c4db6e25bd72bad92cb41a0` (#1320).
- `2524e53292d9f40b11ca0eeb5af169af611f03ac` (#1325).
- `3a755b140d64f8c032b4b7b6102d002bc9cb28ff` (#1326).

The review examined the full 350-open-PR snapshot and exact heads. No
PR targets the branch of #1325, #1449 or #1529. #1449 is the sole open
exact-head descendant of #1325; the four paths overlap no other open
PR. The branch and all historical objects remain available.
After a fresh exact-head and dependency check, standalone #1325 was
[closed unmerged](https://github.com/Garyu-tt/mojum/pull/1325#issuecomment-7371824909).
The mixed #1449 stays open unchanged. Closing #1325 changes no branch
or mixed product history.

The prior three disposition batches cover 23 PRs, 127 individual
changed-path entries and 115 distinct paths. Adding the four unique
standalone #1325 paths gives 24 closed-unmerged PRs, 131 individual
entries and 119 distinct paths. The 19 reviewed entries of the two
held mixed PRs are review evidence, not closures.

## Mixed #1449 — NATS and kinematics

The NATS portion originates in #1320. Accepted #1732 installs
`src/mojum_compat/nats_delivery_contract.py` with the exact source blob
`f91bf0ae4aac0c5333ab2a735d827d7ac8d8f24f`. Its 13 archived test cases
and assertion bodies are unchanged apart from the compatibility
package import. The existing installed-package matrix executes this
contract; the installed README and product-scope catalog document its
offline scope. The historical standalone workflow and document remain
in Git history. This verifies the accepted NATS portion of the mixed PR.

The four kinematics-evaluator paths originate in #1326 and represent
a separate optional synthetic report contract. Neither its exact
module/test nor corresponding report contract occurs in the accepted
tree. The planar kinematics reference provides a different contract,
so its presence cannot establish equivalence. Retain the four paths
for a separate product-scope and assertion review. #1449 remains open.

## Mixed #1529 — school and separate product scope

The historical school source change originates in #1415. Accepted
#1759 adapts the bounded regular-file catalog admission in
`plugins/aquarium/src/mojum_aquarium/school.py`. The related installed
school tests cover portions of the contract. The exact archived
catalog-specific admission and unsupported-platform guard assertions
remain to be independently demonstrated. This is a coverage gap, not
a demonstrated current runtime defect.

The four synthetic neural LOD paths originate in #1519, with later
changes to the source/tests in #1529. No matching accepted module,
test or descriptor contract was found. Other neural and proposal
contracts have distinct scope and do not establish equivalence. Hold
those product paths for individual scope review.

The CPU Legion change in #1529 is a test-only adjustment to a
retired developer-worker tool, distinct from the retained generic
local capacity diagnostic. Its absence is intentional under #1804.
The two unresolved product areas mean #1529 remains open.

## Reproduce the review

For each PR, fetch the exact frozen and PR Git objects and compare the
complete merge-base delta with the TSV. The exact V2 counterpart
blobs are pinned independently of original paths.

```sh
git merge-base "$FROZEN_BASE" "$HEAD"
git rev-parse "$HEAD^{tree}"
git diff --name-status --no-renames "$MERGE_BASE" "$HEAD"
git ls-tree -r "$ACCEPTED_V2" -- "$PATH_TO_CHECK"
git rev-parse "$ACCEPTED_V2:$COUNTERPART_PATH"
```

Check live PR state separately from this historical record. Existing
accepted product tests and workflow gates remain required. This review
adds no product implementation or CI change.

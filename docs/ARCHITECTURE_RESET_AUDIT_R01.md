# Architecture reset audit R0.1

## Status and scope

This is a consolidated, evidence-first migration checkpoint for the Mojum 2.0
architecture reset. It is not approval for a rewrite, promotion of an
unmerged PR, proof that every orchestrator has stopped feature work, or a
completed plugin pilot. Preserve the legacy tree and its tests until the
remaining gates below are independently satisfied.

## Immutable baseline and inventory

The legacy source baseline is commit
`074b14c152c8c5e3291e6e56595255386a751af9`. Comparing the baseline tree with audit revision
`8792796dedd9480aaeb7f95317f399f8802663a6` shows only this added document.
An inventory of that baseline tree contains 129 Python source modules, 260
Python files under `tests/` (254 matching `test_*.py` and six other scripts),
and 73 GitHub Actions workflow files.

The reported static-audit artifact for the same baseline uses schema
`mojum.migration.static-audit/1`, from workflow run
[46071120821](https://github.com/Garyu-tt/mojum/actions/runs/46071120821),
artifact 15233251359. Its reported contents are 129 modules, 166 import
edges, zero parse errors, 69 standalone candidates, 260 test files, 73
workflows, and one strongly connected component:
`segment_archive` / `segment_archive_verify`. The artifact ZIP SHA-256 was
reported as
`e33d51f8751cc4bfa5f043508e24c021128c1f5f3f96ca60703e1daf9203a735`.
These figures describe a static snapshot; they do not prove dynamic runtime
edges, behavior, complete dependency closure, or plugin compatibility. The
archived JSON and ZIP digest were independently checked in #1562. The audit
generator was not rerun during that check.

Useful current contracts and limitations are documented in
[architecture](ARCHITECTURE.md), [graph v2 bridge](GRAPH_V2_CONTRACT_BRIDGE.md),
[offline graph audit CLI](GRAPH_V2_OFFLINE_AUDIT_CLI.md), and
[backlog](BACKLOG.md). In particular, executable graph v1 is a typed DAG;
graph v2 remains an opt-in, non-executable audit/interop format. The v1
validator has a fixed built-in port registry, and `Simulation` executes only
six built-in node kinds. Neither is yet a general plugin SDK.

## Minimal core and contract boundary

Candidate core, subject to architecture approval:

1. A versioned Universal Graph IR schema, strict validator, canonical identity,
   and deterministic execution contract.
2. A small executor with no domain-specific plugin imports or knowledge.
3. Versioned plugin descriptors and typed input/output contracts, with
   explicit compatibility, artifact identity, dependency pins, and rollback.
4. Contract tests that run against every supported plugin API version.

This is a target, not a claim that today's implementation has those
boundaries. Retain `mechanicus.universal-graph/1` and its current deterministic
behavior as the compatibility baseline. Do not silently reinterpret its
schema, expand core limits to accommodate a plugin, or execute untrusted
plugin code. The proposed descriptor/registration mechanism and the exact
minimal core API still require review and a versioned specification.

## Component disposition

| Domain | Demonstrated evidence | Audit disposition / constraint |
| --- | --- | --- |
| Universal Graph IR and executor | `src/mojum/graph.py`, `src/mojum/sim.py`; graph v1 validation and six built-in executor node kinds. v2 bridge and audit CLI are explicitly non-executable. | **Adapt** the stable v1 behavior behind a smaller core contract. **Hold** executable plugins, cycles, privacy enforcement, and any incompatible IR change for a separately versioned and approved contract. |
| GENESIS and Aquarium | The released synthetic fixture and its pinned journal/replay limitations are described in [architecture](ARCHITECTURE.md). | **Adapt** only small, declared data contracts. Do not equate seed-ledger behavior with full organism development or treat unmerged GENESIS work as released. |
| Cloth tooling | Baseline blobs and isolated test suites were reported for `cloth_damage` (16), `cloth_schedule` (11), `cloth_self_intersection` (10), and `cloth_snapshot` (20); 57/57 tests passed both in-tree and in a minimal isolated import environment on CPython 3.13. | **Reuse** these four standalone pure-data tools as plugin candidates. This does not certify the separate contact telemetry work, a solver, or full-size core transport. |
| Kinematics and joint validation | Baseline blobs and isolated suites were reported for `joint_limits` (15), `joint_continuity` (19), and `planar_kinematics_reference` (8); 42/42 tests passed in-tree and in isolation on CPython 3.13. | **Reuse** the small standalone validators/reference. **Hold** large sample transport: a 64-joint × 512-tick input is 1,006,995 compact JSON bytes and exceeds the existing 262,144-byte executor step limit. The planar reference is not a 3D solver. |
| Noosphere and segmented archive | Baseline suites reported 30/30, 23/23, and 21/21 for Noosphere, segmented Noosphere, and physical segment archive; these three reported suite counts sum to 74. Core candidate checks are separate. A synthetic archive stress case with 1,024 large events passed; larger stress was not completed. | **Preserve** archive wire `mojum.noosphere.physical-segment-archive/1` and existing replay fixtures. **Hold** durable executor publication: current batching does not atomically coordinate executor tick, persistence, acknowledgment, and replay identity. |
| Sensorimotor, mesh, tooling, and other domains | Implemented behavior and explicit non-goals are catalogued in [architecture](ARCHITECTURE.md); the static audit covers source imports, not all runtime relationships. | **Unknown / audit further** by domain. Distinguish tested behavior from proposals, optional integrations, and unmerged PRs before assigning a migration action. |

The cloth and kinematics test counts and boundary probes above are reported
baseline evidence, not CI results for a new plugin contract. Preserve their
existing tests and replay fixtures; any adapter must keep their schemas,
units, limits, and hashes unchanged unless a separately reviewed versioned
migration is approved.

Exact baseline source blobs and test references for the isolated candidates:

| Component | Baseline source path and blob | Baseline test reference |
| --- | --- | --- |
| Cloth damage | `src/mojum/cloth_damage.py` — `76367431df0a15942f9c0b1524eaeced03f72454` | `tests/test_cloth_damage.py` |
| Cloth schedule | `src/mojum/cloth_schedule.py` — `c5ecc4671c610acf0484fa782969efd35aa3cf02` | `tests/test_cloth_schedule.py` |
| Cloth self-intersection | `src/mojum/cloth_self_intersection.py` — `380a632c9b953f33a32a8bbf1315a5234c0bf9dd` | `tests/test_cloth_self_intersection.py` |
| Cloth snapshot | `src/mojum/cloth_snapshot.py` — `8f5e9b5ae33ab0ba4c25d6d8d1d29b8fcde52c83` | `tests/test_cloth_snapshot.py` |
| Joint limits | `src/mojum/joint_limits.py` — `7611231239db93fc5edb0edf229665f3aa3bd9b9` | `tests/test_joint_limits.py` |
| Joint continuity | `src/mojum/joint_continuity.py` — `94f3ec7069f69f54740fee62eb53a3af3add4611` | `tests/test_joint_continuity.py` |
| Planar kinematics reference | `src/mojum/planar_kinematics_reference.py` — `afdc8ee98c482a2feeae15ef710cef236b51fa92` | `tests/test_planar_kinematics_reference.py` |

The source blobs above were checked against the pinned baseline tree. The
reported isolated test runs are evidence from the issue discussion; this
report does not claim to have rerun those tests.

The local state/replay evidence also has these baseline references:
`src/mojum/noosphere.py`
(`9f1fb8694d5f3d33ac180d981fd43d947905bdb0`),
`src/mojum/segmented_noosphere.py`
(`c7df67aa3e49fc38518e2654163823ca993fcddb`),
`src/mojum/segment_archive.py`
(`49bbf5887a9e0ad500e25d33126ce2144d0fffeb`), and
`src/mojum/segment_archive_verify.py`
(`b752b0ad8222a5d9144e930358ecff6698aca1ae`). The cited test files are
`tests/test_noosphere.py`, `tests/test_segmented_noosphere.py`, and
`tests/test_physical_segment_archive.py`.

## Existing PRs and evidence status

No unmerged implementation is accepted as shipped architecture. The following
PR evidence is useful for audit planning only; each requires current exact-head
CI, independent review, and applicable branch-protection checks before it can
support promotion:

| PR | Reported scope and evidence | Status for this audit |
| --- | --- | --- |
| [#1552](https://github.com/Garyu-tt/mojum/pull/1552) | Draft core-compatibility work; its description was reported as an 18-job matrix with three pinned unreleased GENESIS revisions. Positive-test guards were separately reported for matrix, graph, SDK, and checkpoint workflows. | **Unmerged candidate.** Historical test counts do not apply to a changed head. Re-run every required check on the exact current head and refresh coordinated pins before compatibility claims. |
| [#1553](https://github.com/Garyu-tt/mojum/pull/1553) | PFD migration audit tooling. The exact head `289f5e95d770acd8f62136c5c6df77dcfaf62dc1` was reported to pass two invocations of 33 named tests, including depth-error isolation and HTTP-protocol-error isolation. | **Unmerged candidate; HOLD.** These tests establish narrow tool behavior, not audit completeness, release authorization, or universal JSON-depth policy. |
| [#1550](https://github.com/Garyu-tt/mojum/pull/1550) | Genesis-ledger workflow positive-test guard reported at head `2c01544f3271e38a47eac0ca1fcb4ababd285f3b`; local subprocess oracle 10/10 versus 8/10 before the guard. | **Unmerged candidate.** Exact-head hosted CI and independent review remain necessary. |
| [#1513](https://github.com/Garyu-tt/mojum/pull/1513) | Installed-wheel offline fixture evidence reported at exact head `c14e56c563d50d2863d83d41af9072d0a0df2939`, including Python 3.11 and 3.13. | **Historical evidence only.** It is not current core compatibility or proof of a 3.12 installed-wheel lane. |
| [#1542](https://github.com/Garyu-tt/mojum/pull/1542) | Identified as the dispatcher pilot. | **Proposed pilot; not evidence of a passed plugin pilot.** Pilot ownership and its acceptance gates are separate from this report. |

This table transcribes reported evidence, not a live GitHub status check. It
does not assert that any PR remains open or that its recorded head is current.

## Proposed migration order and approval gates

1. **Keep the freeze and baseline.** Make no broad feature expansion, legacy
   deletion, or bulk PR closure. Verify operational freeze and reassignment
   separately across orchestrators.
2. **Complete the audit.** Preserve the static artifact and source SHA; add
   runtime-edge observations, public/internal interface inventory, persisted
   schema inventory, test/CI mapping, exact current PR heads, duplicate
   analysis, and per-component source SHA plus test references. Mark unknowns
   explicitly.
3. **Approve the core and IR contracts.** Compare the existing v1 spec and
   implementation; publish a versioned plugin descriptor, compatibility
   policy, dependency/artifact pinning, API-change approval, and rollback
   semantics. Do not build the SDK or alter v1 before approval.
4. **Run one small pure-data plugin pilot.** Use an independent plugin branch
   and version, pinned API, contract/scope CI, deterministic acceptance, a
   protected merge gate, and a tested rollback. Require ordinary successful
   tests, not only skips or expected failures. Do not routinely merge `main`
   into plugin branches.
5. **Migrate proven standalone candidates.** Begin with isolated pure-data
   validators/tools, retaining their current tests, replay fixtures, dedicated
   workflows, and exact baseline source references. Treat interfaces needing
   large payloads, durable writes, or cross-component state as HOLD until the
   relevant artifact/replay contract exists.
6. **Scale only after pilot acceptance.** Publish the audit report and
   migration order for approval; expand migration and resume feature work only
   after the pilot passes and the approval is recorded.

## Open blockers

- The static import graph is not a runtime dependency graph; dynamic imports,
  entry points, generated behavior, and persisted schemas need explicit
  inventory.
- The candidate core, plugin descriptor, and Universal Graph IR compatibility
  contract have not been approved.
- Core/plugin contract tests must cover all supported plugin API versions at
  exact heads; a passing historical matrix or local subprocess probe is not a
  substitute.
- Large cloth/kinematics inputs and durable executor-to-Noosphere commit/replay
  consistency need a versioned artifact/reference or atomic coordination
  contract. Do not silently truncate or broaden core limits.
- Branch protection, independent review, pilot rollback, operational freeze,
  and agent reassignment require live verification. This document does not
  establish them.

**Decision:** audit and pilot preparation only. No destructive rewrite,
legacy retirement, API promotion, or feature-freeze release is authorized by
this report.

# Core extraction R01 (audit candidate)
Baseline: 074b14c152c8c5e3291e6e56595255386a751af9. No product features or legacy updates.

The executable wire remains mechanicus.universal-graph/1. The v2 bridge is audit-only; do not conflate Mojum product version 2.0 with IR wire v2. Preserve canonical UTF-8 JSON, five root keys, typed DAG and size limits, exact endpoints, deterministic topological order, and existing rejection behavior. Domain kinds must be supplied as declarative registry data by an external composition layer; the core does not name any provider. This candidate copies the v1 validator with required explicit ports injection; _json_nesting.py is unchanged. Differential tests use the pinned legacy fixture and rejection cases, plus an arbitrary non-domain registry.

The initial graph extraction described above predates the current executor and plugin loader. The runnable migration example below uses both. Existing full regression suite remains in legacy. The differential tests here are only a small first slice. Keep legacy sim.py unchanged until effect staging and replay semantics are covered. Registry input is trusted configuration, not a sandbox for executing Python. No claims of runtime isolation or compatibility with all plugins. Independent review and expanded contract tests required before promotion.

## Run the Core + GENESIS migration example

From this checkout, fetch the pinned plugin once and run the example:

```sh
git fetch origin 7aa64e26569c621aac117d3d982ec1fe802a8f07
PYTHONPATH=src python examples/run_genesis_graph.py
```

The example loads the plugin through the Core registry using the checked-in
release lock, then runs the one-node integration graph. Each line of JSON
reports the tick, synthetic heartbeat and applied event IDs. Ticks 0 and 1
report 60 bpm. Event `e1` takes effect on tick 2, raising the rate to 67 bpm
for ticks 2 and 3. Once the pinned Git objects are present, runs are offline.

### Move the example to another machine

After fetching the pinned plugin above, build a single Python archive from
the same checkout. Choose an unused output filename.

```sh
PYTHONPATH=src python examples/build_genesis_demo.py mojum-genesis.pyz
python mojum-genesis.pyz
```

Copy the archive to the target machine and run the second command there
with Python 3.12 or 3.13. The archive includes the Core, graph, plugin bundle
and release lock. The same registry verifies the bundle and runs the four
ticks locally. The target needs only the Python standard library.

The **Portable GENESIS demo** workflow builds and runs the archive on pull
requests to the compatibility and Core v2 branches and on pushes to the
compatibility branch. A successful run provides a `mojum-genesis-<commit>`
artifact for 14 days. Unzip it, run `sha256sum -c SHA256SUMS` from the
extracted directory, then run `python mojum-genesis.pyz`.

Run `python mojum-genesis.pyz --heartbeat` to route the projected GENESIS
phenotype and ledger into a second node. It prints five JSON records with
beat count, phase and pulse. Both archive modes run offline.

To pause just before the acquisition at tick 2 and continue in a new process:

```sh
python mojum-genesis.pyz --heartbeat --stop-at 2 --save heartbeat.cursor
python mojum-genesis.pyz --heartbeat --resume heartbeat.cursor
```

Use a new cursor filename. The default heartbeat run ends at tick boundary 5.
The second command verifies the cursor against the exact archive bytes,
then evaluates the bundled graph directly at each remaining tick. Its pulse
phase is computed from the ledger and simulated time. You can copy both files to the target machine.

### Run the first-loop episode trace

```sh
python mojum-genesis.pyz --episodes > episodes.jsonl
```

The six-node graph passes the GENESIS heartbeat to the interoception fixture.
The brain placeholder receives that sensory frame and the static room's light
level. The memory fixture stages one episode per tick. The command prints those
five episodes as JSON lines, including the heartbeat change after acquisition
and the first completed beat at one second. The brain reports
`UNIMPLEMENTED` with a null action. Redirecting stdout saves the trace locally.

To collect the same episode trace in two processes, use a fresh cursor path:

```sh
python mojum-genesis.pyz --episodes --stop-at 2 --save episodes.cursor > episodes.jsonl &&
python mojum-genesis.pyz --episodes --resume episodes.cursor >> episodes.jsonl
```

The second command evaluates and emits only ticks 2 through 4. Each cursor identifies both the archive and its trace mode.

### Run the installed legacy stdout-only fixture

The Core wheel also includes the six-kind R0.1 synthetic first-loop fixture.
Run it with the packaged graph, or supply an explicit local V1 graph path:

```sh
mojum-fixture --ticks 2
mojum-fixture path/to/graph.json --ticks 2 --dt-ms 10
```

The JSON receipt contains the final frame, graph and snapshot digests, and the
last in-memory episode when the graph has an episode sink. It writes no files.
The tick count follows the installed `LegacySimulation` replay ceiling of
10,000 ticks (the historical CLI allowed 100,000), and
`--dt-ms` accepts integers from 1 through 1,000. The default fixture requires
only the Core wheel.

### Run an external ledger

The portable artifact includes `slowdown.ledger.json`, a second valid GENESIS
snapshot. Its acquisition reduces the heart rate from 60 to 48 bpm at tick 2.
Run from the extracted directory:

```sh
python mojum-genesis.pyz --ledger slowdown.ledger.json
python mojum-genesis.pyz --episodes --ledger slowdown.ledger.json
```

All three trace modes accept a regular UTF-8 JSON file containing a
`mojum.genesis.ledger/1` snapshot with its provider-generated revision.
When resuming a run started with an external ledger, pass that ledger again.
Whitespace and key order may change between runs. The provider verifies its
content before any trace or cursor is emitted.

### Inspect the non-executable graph-v2 and nested editor envelopes

The installed Core compatibility package keeps the frozen V1 graph-v2 audit
and its nested React Flow/Rete projection. The validators use the six legacy
fixture node kinds and preserve the original V1 graph digest. The V2 envelope
is an offline audit representation.

```python
from mojum_compat.graph_v2 import upgrade_v1, validate_v2, downgrade_v2
from mojum_compat.graph_editor_nested import export_nested_editor, import_nested_editor

source = {
    "schema": "mechanicus.universal-graph/1", "id": "fixture", "revision": "r1",
    "nodes": [{"id": "genome", "kind": "genesis.seed", "config": {"bpm": 60},
               "notes": {"purpose": "synthetic fixture"}}],
    "edges": [],
}
parent = upgrade_v1(source)
assert validate_v2(parent)["execution"] == "NOT_SUPPORTED"
assert downgrade_v2(parent) == source
child = upgrade_v1(dict(source, revision="child-r1"))
containers = [{
    "id": "nested-seed", "parent_node": "genome", "child_graph": child,
    "position": {"x": 20, "y": 40},
    "portals": [{"id": "seed-out", "direction": "output", "node": "genome",
                 "port": "genome", "child_node": "genome", "child_port": "genome",
                 "type": "genome/1"}],
}]
wire = export_nested_editor(parent, containers, "reactflow")
result = import_nested_editor(wire, expected_revision="r1", expected_sha256=wire["source_sha256"])
assert result["execution"] == "NOT_PERFORMED"
assert result["containers"][0]["id"] == "nested-seed"
```

V1 graphs continue through the existing executable Core validator. Upgraded
and nested envelopes can be verified and projected without running the graphs.

To work with a local trusted fixture without executing it, use the installed
`mojum-graph-audit` command (also available as
`python -I -m mojum_compat.graph_audit_cli`):

```sh
mojum-graph-audit audit --input graph.json
mojum-graph-audit upgrade --input graph.json --output new-v2.json
mojum-graph-audit downgrade --input new-v2.json --output restored-v1.json
```

Audit prints counts and digests, not node contents. The export operations
require new filenames in a directory you control and may carry private graph
metadata; the visibility labels are not access control.

### Observe later acquisitions

Use `--ticks N` to emit ticks 0 through N-1 in any trace mode. On resume,
N is the absolute end boundary. For example, these commands run a 20-tick
episode trace across two processes with a pause before tick 12:

```sh
python mojum-genesis.pyz --episodes --stop-at 12 --save late.cursor > late.jsonl &&
python mojum-genesis.pyz --episodes --resume late.cursor --ticks 20 >> late.jsonl
```

The accepted range is 0 through 10,000 ticks per run, matching the migration
replay budget. The default projection still runs four ticks, and the default
heartbeat and episode traces run five.

To pause more than once, pass the previous cursor to `--resume` and a new
filename to `--save`. Each output contains only the requested interval.
For example, to run the external slowdown ledger in three separate processes:

```sh
python mojum-genesis.pyz --episodes --ledger slowdown.ledger.json --stop-at 12 --save tick12.cursor > part1.jsonl
python mojum-genesis.pyz --episodes --ledger slowdown.ledger.json --resume tick12.cursor --stop-at 24 --save tick24.cursor > part2.jsonl
python mojum-genesis.pyz --episodes --ledger slowdown.ledger.json --resume tick24.cursor --ticks 36 > part3.jsonl
```

After each command succeeds, the three files contain ticks 0–11, 12–23 and
24–35 respectively. Use fresh output paths for each segment.

These cursors are specific to the packaged GENESIS heartbeat and episode
demos. To continue, use the same archive bytes, trace mode, and external
ledger, if one was supplied. The cursor identifies the next tick and checks
the archive and ledger revision; its checksum detects corruption, not
authenticity. A fresh process computes the requested continuation from the
packaged inputs. It does not restore arbitrary Python objects or replay
external writes.

The generic `mojum_core` executor has no public portable snapshot or restore
API. The legacy fixture checkpoint adapter, the GENESIS demo cursor, and the
in-memory checkpoint envelope below are separate formats and are not
interchangeable.

### Transfer a portable in-memory checkpoint envelope

The installed Core compatibility package can encode and verify a frozen V1
checkpoint manifest and canonical JSON bundle. The five components are opaque
caller-provided byte payloads. The example uses only synthetic fixture strings.

```python
from mojum_compat.checkpoint_bundle import NAMES, pack, dumps, loads, unpack
from mojum_compat.checkpoint_manifest import verify_manifest

parts = {name: ("fixture-" + name).encode("ascii") for name in NAMES}
bundle = pack("synthetic-fixture", 7, parts)
assert verify_manifest(bundle["manifest"], parts, expected_revision=7)
wire = dumps(bundle)
received = loads(wire, expected_revision=7, expected_organism_id="synthetic-fixture")
assert unpack(received, expected_revision=7, expected_organism_id="synthetic-fixture") == parts
```

Supply the expected identity and revision at the receiving boundary. The
manifest checks every component digest and the bundle requires the canonical
wire format. The envelope is an in-memory integrity check without durable
storage or authentication guarantees.

### Admit an offline synthetic episode trace

The installed Core compatibility package accepts caller-supplied
`PUBLIC_SYNTHETIC` numeric episode records through the frozen PettingZoo
episode schema. The admission function validates the complete record and
returns a detached, immutable receipt with a SHA-256 consistency digest.

```python
from mojum_compat.pettingzoo_episode import SCHEMA, PROVENANCE, admit_episode

record = {
    "schema": SCHEMA, "provenance": PROVENANCE, "seed": 7,
    "agents": ["b", "a"],
    "steps": [{
        "tick": 0,
        "observations": {"a": [0, 1], "b": [1, 0]},
        "actions": {"a": 0, "b": 1},
        "rewards": {"a": 0.5, "b": 0.5},
        "terminations": {"a": False, "b": False},
        "truncations": {"a": False, "b": False},
    }],
}
receipt = admit_episode(record)
assert receipt.agents == ("a", "b") and receipt.step_count == 1
record["steps"][0]["observations"]["a"][0] = 9
assert receipt.steps[0][1][0][1] == (0, 1)
print(receipt.digest)
```

The boundary performs no filesystem or network access and requires no
PettingZoo installation or environment execution. It accepts synthetic data
only; the digest detects content changes and does not authenticate provenance.

### Select runnable QA work offline

Pass a task snapshot and a logical tick to the installed Core API. A task
waiting for CI defers its dependents until it reaches `MERGED`. Independent
tasks remain eligible, ordered by priority, then sequence and task ID.
The result describes this snapshot only. Claiming work requires a separate
operation by the caller.

```python
from mojum_compat.qa_runnable_selection import select_runnable_tasks

tasks = [
    {"task_id": "core", "state": "WAITING_CI", "priority": 9, "sequence": 0},
    {"task_id": "package", "state": "DISCOVERED", "priority": 8,
     "sequence": 1, "dependencies": ["core"]},
    {"task_id": "room", "state": "DISCOVERED", "priority": 3, "sequence": 2},
]
result = select_runnable_tasks(tasks, now_tick=10, limit=1)
assert result.selected == ("room",)
assert dict(result.deferred)["package"] == "DEPENDENCY_NOT_MERGED"
```

### Claim local QA jobs across processes

Workers sharing a local SQLite database can enqueue a job once, claim it for
a bounded lease, renew it while working, and complete it with the current
lease token. An expired lease makes the job eligible for another worker while
attempts remain. The queue persists metadata and payloads across restarts.
The caller runs the job and supplies a stable idempotency key for retries.

```python
from mojum_compat.qa_work_queue import QAWorkQueue

with QAWorkQueue("review-jobs.sqlite3") as queue:
    job, inserted = queue.enqueue("fixture:rev1", "review", {"revision": 1})
    lease = queue.claim("worker-a", lease_seconds=60)
    if lease is not None:
        # Perform the work for lease.job before recording success.
        queue.complete(lease.job.id, lease.token)
```

### Admit a public pull-request snapshot offline

The installed Core boundary validates bounded caller-supplied GitHub metadata
and returns a detached record with a deterministic consistency digest. The
caller remains responsible for fetching and authenticating the metadata.

```python
from mojum_compat.qa_pr_snapshot import admit_pr_snapshot

snapshot = admit_pr_snapshot({
    "repository": "Garyu-tt/mojum", "number": 1765, "state": "open",
    "draft": False, "merged": False, "mergeable": True,
    "base_ref": "integration/v2-cutover", "base_sha": "a" * 40,
    "head_ref": "feature/example", "head_sha": "b" * 40,
    "created_at": "2026-12-02T12:00:00Z",
    "updated_at": "2026-12-02T12:01:00Z",
    "dependencies": [1764],
})
assert snapshot.repository == "garyu-tt/mojum"
assert snapshot.dependencies == (1764,)
assert len(snapshot.digest) == 64
```

The admission function performs no filesystem, network, claim or merge action.
Its digest detects content changes within the admitted record.


### Triage a bounded pull-request queue offline

The installed Core command evaluates a caller-supplied JSON queue snapshot
against exact CI job labels. It sorts entries by pull-request number and marks
each one as a candidate, deferred, blocked or invalid. A candidate still needs
authenticated current evidence, exact-head acceptance and an independent
review before any merge.

```sh
mojum-pr-queue-triage --input queue.json \
  --require 'Core / py311' \
  --require 'Core / py312' \
  --require 'Core / py313'
```

The input contains an independently pinned full `base_sha` and at most 500
GitHub-shaped objects under `pull_requests`. The command reads no network or
credentials, performs no claim, approval or merge, and always emits
`merge_authorized: false` and `merge_performed: false`.

### Inspect a CI evidence snapshot offline

The Core compatibility wheel checks that caller-supplied results cover the
entire stated test matrix and refer to the same commit. This example uses a
made-up commit, check and run:

```python
from mojum_compat.qa_ci_evidence import SCHEMA, evaluate_ci_evidence

head = "a" * 40
snapshot = {
    "schema": SCHEMA, "complete": True, "pr_head_sha": head,
    "observed_at": "2026-01-02T03:04:00Z",
    "required_checks": ["unit / fixture"],
    "checks": [{
        "name": "unit / fixture", "head_sha": head, "run_id": 1,
        "status": "completed", "conclusion": "success",
        "completed_at": "2026-01-02T03:03:00Z",
    }],
}
report = evaluate_ci_evidence(snapshot, now="2026-01-02T03:05:00Z")
assert report.decision == "PASS" and report.successful_checks == 1
```

A passing report is not an approval. The evaluator does not fetch or
authenticate GitHub results, determine branch rules, or authorize a merge.

### Validate a hypothetical QA state transition offline

This Core compatibility check validates the shape and order of a
caller-proposed state transition. It does not check GitHub, run CI, approve
changes or authorize a merge. The example creates no real claim.

```python
from mojum_compat.qa_lifecycle import propose_transition

transition = propose_transition(
    "DISCOVERED", "CLAIMED", reason="fixture worker selected",
    evidence={"worker_id": "fixture-worker"},
)
assert transition.current == "CLAIMED"
assert len(transition.digest) == 64
```

### Evaluate independent review evidence offline

The installed Core compatibility package can evaluate a caller-supplied
snapshot of review identity, exact head and base revisions, unresolved threads,
and required job outcomes. This example uses synthetic metadata:

```python
from mojum_compat.independent_review_gate import evaluate_review_evidence

head = "a" * 40
base = "b" * 40
result = evaluate_review_evidence({
    "pr_number": 42,
    "target_branch": "main",
    "draft": False,
    "author_login": "author",
    "last_pusher_login": "author",
    "reviewer_login": "reviewer",
    "review_state": "APPROVED",
    "reviewed_head_sha": head,
    "current_head_sha": head,
    "reviewed_base_sha": base,
    "current_base_sha": base,
    "required_jobs": ["unit / fixture"],
    "job_runs": [{
        "name": "unit / fixture",
        "head_sha": head,
        "status": "completed",
        "conclusion": "success",
    }],
    "unresolved_threads": 0,
})
assert result.decision == "REVIEW_READY"
```

The caller remains responsible for authenticated and current GitHub evidence.
The result is an advisory receipt and grants no review or merge authority.

### Preflight an exact-head merge snapshot

The installed `mojum-merge-gate` command produces a deterministic
`ready`, `defer`, or `reject` receipt. The Python API can evaluate an offline
GitHub-shaped snapshot without network access:

```python
from mojum_core.merge_gate import CheckOutcome, PullRequestFacts, evaluate

head = "a" * 40
base = "b" * 40
facts = PullRequestFacts(
    head_sha=head, base_ref="integration/v2-cutover", base_sha=base,
    current_base_sha=base, checks=(
        CheckOutcome(
            name="fixture", workflow="unit", status="COMPLETED",
            conclusion="SUCCESS",
        ),
    ), number=42, is_draft=False, mergeable="MERGEABLE",
    merge_state_status="CLEAN",
)
result = evaluate(
    facts, expected_head_sha=head, expected_base="integration/v2-cutover",
    expected_base_sha=base, required=("unit / fixture",), waivers={},
)
assert result.verdict == "ready"
```

Using `--pr` invokes the caller-provided `gh` executable for read-only PR and
base snapshots. The command never submits a review, changes protection, or
calls a merge endpoint. The caller must still authenticate the evidence and
merge the same head under repository protection.

### Inspect a synthetic delivery plan offline

The Core compatibility wheel validates mock NATS delivery metadata and returns
an advisory decision. It does not connect to a broker, send a message,
acknowledge a delivery, or persist a cursor.

```python
from mojum_compat.nats_delivery_contract import SCHEMA, PROVENANCE, admit_envelope, plan_delivery

envelope = admit_envelope({
    "schema": SCHEMA, "provenance": PROVENANCE, "node_id": "fixture",
    "stream": "FIXTURE", "subject": "fixture.mock",
    "event_id": "event-0001", "delivery_id": "delivery-0001",
    "sequence": 1, "tick": 10, "payload_sha256": "a" * 64, "causation_id": None,
})
first = plan_delivery(envelope, last_sequence=0)
assert first.state == "ACCEPT_CANDIDATE"
repeated = plan_delivery(envelope, seen_delivery_keys=[first.delivery_key])
assert repeated.state == "DUPLICATE"
```

A candidate is not an authenticated or committed delivery. This example uses a
placeholder payload digest and has no payload or credentials.

### Roll back the bundled GENESIS provider offline

The downloaded kit includes `mojum-genesis-rollback.pyz`. It packages the
same Core and CLI with the previous pinned GENESIS provider, commit
`5b1ba837969eb8bbafd9714ed46701d23bfec130`. To rerun a compatible ledger
from tick zero with that provider:

```sh
sha256sum -c SHA256SUMS
python mojum-genesis-rollback.pyz --episodes --ledger slowdown.ledger.json --ticks 36
```

Each archive has its own cursors. This cold rollback starts a fresh run and
leaves the input ledger intact.

## Prepare public episode records for indexing

For an in-memory collection of synthetic episodes, select the allowed sources,
project their public observations, and stage the resulting records with stable
index keys. Conflicting records with the same ID raise an error even when one
copy is private. Staging verifies the projection checksum; the caller supplies
the trusted source and visibility labels.

```python
from mojum_compat.dataset_view import project_episodes
from mojum_compat.public_index_staging import stage_public_index

episodes = [
    dict(id="e1", source="room", visibility="PRIVATE", tick=1, observation="draft"),
    dict(id="e2", source="room", visibility="PUBLIC", tick=2, observation="bell"),
]
view = project_episodes(episodes, allowed_sources={"room"})
index = stage_public_index(view)
assert [entry["event_id"] for entry in index["entries"]] == ["e2"]
```

## Run the standalone Noosphere persistence demo

With Core installed, run `mojum-noosphere-demo` to append 12 synthetic public
records to a temporary SQLite journal. The command closes the journal, reopens
it read-only, verifies the saved head and dataset, and removes all temporary
files. It prints a deterministic receipt with the record count and both SHA-256
digests. The command takes no input journal or records; its hashes verify this
local synthetic fixture, without authenticating it.

## Reopen a segmented Noosphere journal

The Core wheel includes the historical `mojum.noosphere.segmented-sqlite/1`
format for applications that store events in linked logical segments inside a
single SQLite file. Open an existing journal with its original owner and
segment size. Supply a previously saved head to verify the history.

```python
from mojum_compat.segmented_noosphere import SegmentedNoosphere

with SegmentedNoosphere(path, owner, segment_size=4096, read_only=True) as journal:
    report = journal.verify_chain(external_expected_head=saved_head)
    print(report["count"], report["segments"])
```

Aquarium habitat journals use the separate `LocalNoosphere` format.

### Recover a segmented journal from sealed archive files

With Core installed, export full segments to an owner-only directory. Supply
the current source head and original segment size. The receipt reports the
`sealed_head` and how many events remain in the unfinished segment. Those
events still require the source database. Archive files contain plaintext.

```sh
mkdir -m 700 sealed
mojum-noosphere-archive export --db journal.sqlite \
  --agent-id "$OWNER" --segment-size 4096 --archive-dir sealed \
  --expected-source-head "$SOURCE_HEAD" --include-private
```

Save the receipt's `sealed_head` separately. With the archive and that
trusted value, verify the sealed history and restore it into a new SQLite file:

```sh
mojum-noosphere-archive verify --archive-dir sealed \
  --expected-sealed-head "$SEALED_HEAD"
mojum-noosphere-archive restore --archive-dir sealed \
  --expected-sealed-head "$SEALED_HEAD" --new-db recovered.sqlite
```

The installed launcher is `mojum-noosphere-archive` in the virtual
environment's executable directory. For example, with the trusted head in
`$SEALED_HEAD`, run the verification on Windows in PowerShell:

```powershell
& .\.venv-habitat\Scripts\mojum-noosphere-archive.exe verify --archive-dir sealed --expected-sealed-head $SEALED_HEAD
```

The equivalent `python -m mojum_compat.segment_archive_cli` module commands
remain available. Receipt JSON escapes Unicode identities so redirected
output also works on ASCII and legacy consoles.

### Inspect storage metadata offline

The installed Core compatibility package offers a metadata-only SQLite schema
fingerprint for stable local databases in trusted directories, and a separate
advisory retention planner for caller-supplied synthetic sealed segment metadata.
The fingerprint includes only a schema identifier, entry count and digest.

```python
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from mojum_compat.sqlite_schema_fingerprint import fingerprint
from mojum_compat.archive_retention import SCHEMA, plan_retention

with tempfile.TemporaryDirectory() as work:
    path = Path(work) / "fixture.sqlite3"
    with closing(sqlite3.connect(path)) as db:
        with db:
            db.execute("CREATE TABLE fixture(value TEXT)")
    report = fingerprint(path)
    assert report["entries"] == 1
    assert len(report["sha256"]) == 64

heads = [str(i) * 64 for i in range(4)]
segments = [{
    "segment_id": f"segment-{i}", "start_sequence": 10 * i - 9,
    "end_sequence": 10 * i, "sealed_tick": 10 * i,
    "content_sha256": "a" * 64, "previous_head_sha256": heads[i - 1],
    "head_sha256": heads[i], "failure_domains": ["fixture-a", "fixture-b"],
    "verified": True,
} for i in range(1, 4)]
plan = plan_retention({
    "schema": SCHEMA, "consent": "PUBLIC_SYNTHETIC", "current_tick": 100,
    "minimum_age_ticks": 20, "minimum_retained_segments": 2,
    "minimum_failure_domains": 2, "restore_anchor": {"sequence": 20, "head_sha256": heads[2]},
    "restore_head": heads[3], "segments": segments,
})
assert plan.eligible_segment_ids == ("segment-1",)
assert [item.action for item in plan.decisions] == ["ELIGIBLE_FOR_OPERATOR_REVIEW", "KEEP", "KEEP"]
```

Use the installed command to inspect the schema fingerprint:

```sh
mojum-sqlite-schema-fingerprint fixture.sqlite3
```

The isolated module invocation remains available with the same argument:

```sh
python -I -m mojum_compat.sqlite_schema_fingerprint fixture.sqlite3
```

Supply trusted, stable snapshots and independently verified archive metadata.
Retention results are candidates for operator review. The planner performs no
file operations or deletion.

### Check an archive member manifest without opening files

The installed Core compatibility package can check a list of relative member
names and return them in order. It rejects ambiguous names and collisions
before any caller performs filesystem operations.

```python
from mojum_compat.archive_path_admission import admit_member_paths

members = ["segments/0001.jsonl", "metadata/manifest.json"]
assert admit_member_paths(members) == tuple(members)
```

This checks names only. It does not read or extract an archive, inspect
symlinks, or guarantee that a member remains inside an extraction root.

### Check a private archive encryption declaration

The Core compatibility wheel validates a declaration, not an archive or its
encryption. This example uses a made-up key reference and placeholder digests;
it never supplies key material or opens a file.

```python
from mojum_compat.archive_encryption_profile import SCHEMA, admit_profile, verify_profile

profile = admit_profile({
    "schema": SCHEMA, "classification": "PRIVATE", "enabled": True,
    "cipher": "AES-256-GCM", "key_ref": "example-key-reference", "key_version": 1,
    "nonce_bytes": 12, "tag_bytes": 16, "segment_id": "example-segment",
    "plaintext_sha256": "a" * 64, "ciphertext_sha256": "b" * 64,
    "aad_schema": "mojum.archive-aad/1",
}, private_opt_in=True)
assert verify_profile(profile)
```

The digest checks consistency of the declaration only. It does not authenticate
the source, check key access, verify an archive, or encrypt or decrypt data.

### Inspect archive export-key metadata offline

Validate a list of caller-supplied export-key declarations without reading
any keys. This example uses a made-up identifier and timestamps:

```python
from mojum_compat.noosphere_key_lifecycle import validate_keyring

report = validate_keyring([{
    "key_id": "example-export-key", "purpose": "noosphere-export",
    "algorithm": "AES-256-GCM", "created_at": 10, "activated_at": 20,
    "retired_at": None, "revoked_at": None, "material_available": True,
}], now=30)
assert len(report["digest"]) == 64
```

This checks declarations only. It does not retrieve material, operate a
keyring, encrypt or decrypt data, or grant access.

### Plan and verify a local synthetic CPU placement

The installed Core advisory assigns or defers caller-supplied stateless jobs
against explicitly stated free budgets. The separate verifier checks the plan
without executing it.

```python
from mojum_compat.placement import NodeBudget, StatelessJob, plan
from mojum_compat.placement_verify import verify_placement

nodes = [NodeBudget("local-fixture", 2, 1024, ("cpu",))]
jobs = [
    StatelessJob("preview", 1, 128, ("cpu",)),
    StatelessJob("too-large", 3, 128, ("cpu",)),
]
proposal = plan(jobs, nodes, local_node_id="local-fixture")
assert proposal.deferred == ("too-large",)
assert verify_placement(proposal, jobs, nodes, local_node_id="local-fixture")
```

These budgets are synthetic inputs, not measured capacity. Neither API
discovers peers, establishes trust, allocates resources, or runs jobs.

### Bound attempts from an authenticated local source

The installed Core limiter applies a fixed window to source IDs that the
caller has already authenticated. Time comes from the caller's monotonic
clock.

```python
from mojum_compat.external_agent_ingress_limit import IngressRateLimiter

limiter = IngressRateLimiter(limit=2, window_ns=10, max_sources=4)
assert limiter.admit("worker-01", 0).allowed
assert limiter.admit("worker-01", 1).allowed
denied = limiter.admit("worker-01", 2)
assert denied.reason == "rate_limited"
assert denied.retry_after_ns == 8
```

The limiter keeps bounded process-local counters. It does not authenticate a
source, open a server, persist decisions, or grant access.

### Estimate a local worker budget

The installed Core advisory can estimate how many workers fit within stated
CPU and RAM limits while keeping a reserve. This example uses synthetic
figures and never starts a worker.

```python
from mojum_compat.cpu_legion_capacity import plan

budget = plan(
    {"cpu_millicores": 4000, "available_memory_mib": 8192},
    target=10, worker_mib=512, worker_millicores=650,
    reserve_mib=2048, reserve_millicores=1000,
)
assert budget["safe_budget_slots"] == 4
```

The installed command reads the current Linux process's cgroup-v2 limits and
prints a conservative advisory. For example:

```sh
mojum-local-capacity \
  --target 10 \
  --worker-mib 512 \
  --worker-millicores 650 \
  --reserve-mib 2048 \
  --reserve-millicores 1000
```

Run `mojum-local-capacity --help` for all options. The command does not change
cgroup files or start workers. It fails closed with status 2 when the current
Linux cgroup-v2 membership and all enclosing CPU and memory limits cannot be
read reliably. This is not a scheduler or a measure of model or service
capacity.

### Plan bounded capacity across synthetic host inventories

The installed `mojum-multihost-capacity` command validates a caller-supplied
inventory and computes deterministic, fair admissions across heterogeneous
hosts. CPU, RAM, per-node worker ceilings and host reserves all constrain the
plan. The command performs no discovery, provisioning, process launch or
resource enforcement.

```sh
mojum-multihost-capacity \
  --inventory examples/cpu_legion_inventory.example.json \
  --target 16 --require-full
```

The example inventory is synthetic. A successful plan proves only that the
declared arithmetic admits the requested workers. See
`docs/CPU_LEGION_MULTIHOST_CAPACITY_R01.md` for the schema, exit codes and
operational boundary.

### Plan an offline GPU model placement

The installed `mojum-gpu-placement` command validates a supplied GPU inventory
or reads a local `nvidia-smi` snapshot, then computes deterministic disjoint
GPU groups for model replicas. For fleets of up to twelve supported devices it
uses exact capped set-packing. Larger fleets receive an explicitly labeled
bounded greedy estimate.

```sh
mojum-gpu-placement \
  --inventory examples/gpu_legion_7xp106.synthetic.json \
  --require-replicas 2
```

The included P106 inventory is synthetic. Output contains launch arguments and
loopback endpoints as an operational plan while leaving `deploy_performed` and
`live_replicas` at their inactive values. See
`docs/GPU_LEGION_CAPPED_PLACEMENT_R01.md` for the optimization contract.

### Verify a pinned offline GGUF artifact

The installed `mojum-gpu-artifact-check` command checks a regular file against
an expected byte count, SHA-256 digest and GGUF magic using bounded read-only
file I/O on Linux and native Windows. Try it on a disposable synthetic fixture
in a POSIX shell:

```sh
fixture_dir="$(mktemp -d)"
printf 'GGUFsynthetic-fixture' > "$fixture_dir/fixture.gguf"
mojum-gpu-artifact-check --file "$fixture_dir/fixture.gguf" --bytes 21 \
  --sha256 7484afb54c9bbf332e0e486d2f8794436116aa641fc0d646ece37ecc27973f4a
```

Provide independently obtained expected sizes and digests for actual artifacts.
The successful receipt sets `launch_performed`, `runtime_compatible` and
`independent_source_authenticated` to false. Windows verification requires an
ordinary file on a local drive without reparse points along the path. On POSIX,
the checker still refuses verification when secure descriptor flags are
unavailable. The separate GPU placement command's supported inputs are unchanged.

### Probe an already running local model server

The installed `mojum-gpu-canary` command sends a fixed prompt to explicitly
supplied numeric loopback endpoints and emits a redacted JSON receipt. It
disables environment proxies and redirects, limits request counts and response
sizes, and omits generated content.

```sh
mojum-gpu-canary \
  --endpoint http://127.0.0.1:18880/v1/chat/completions \
  --model gpt-oss-20b --samples 2 --parallel 2
```

The receipt measures HTTP response overlap and keeps GPU compute concurrency,
model identity, artifact integrity, and deployment claims false. See
`docs/GPU_LEGION_LOOPBACK_CANARY_R01.md` for limits and the evidence boundary.

### Fan out bounded work across two local model replicas

The installed `mojum-gpu-fanout` command reads live `/health` and `/slots`
responses from the fixed loopback ports `18180` and `18181`, then plans or
dispatches a bounded JSON workload. Planning is the default. Inference requires
both `--execute` and a new output path. On Windows, choose a directory
with access already restricted to the intended users: the command does not
set or audit Windows access-control lists.

```sh
mojum-gpu-fanout --status
mojum-gpu-fanout --tasks tasks.json
mojum-gpu-fanout --tasks tasks.json --execute --output replies.json
```

Two-clone tasks are admitted only when both physical backends have a free
slot. The command never launches a model server, retries an uncertain request,
uses generated text as a command, or prints generated content during execution.
See `docs/GPU_LEGION_FANOUT_R01.md` for task limits, output guarantees and the
partial-failure contract.

### Authenticate an offline agent heartbeat envelope

The installed Core compatibility package can sign and verify bounded,
caller-supplied lifecycle metadata without contacting an agent or service.

```python
from mojum_compat.agent_heartbeat import sign_heartbeat, verify_heartbeat

key = b"example-local-fixture-key-32bytes!"
envelope = sign_heartbeat(
    agent_id="worker-01", run_id="run-01", sequence=1, event="heartbeat",
    issued_at_ns=1_000_000_000, expires_at_ns=11_000_000_000, key=key,
)
receipt = verify_heartbeat(envelope, key=key, now_ns=2_000_000_000)
assert receipt.agent_id == "worker-01"
assert receipt.sequence == 1
```

Verification authenticates one canonical envelope and returns metadata without
the key or signature. It does not prove process liveness, contact a worker,
persist replay state, or admit a sequence atomically. Callers must store and
compare `(agent_id, run_id, sequence)` under their own transaction if they need
replay protection.

### Inspect heartbeat key lifecycle metadata offline

Given caller-supplied activation and retention times, the Core compatibility
package returns only a key identifier. It never accepts secret key bytes,
signs an envelope, verifies a signature or manages a live key store.

```python
from mojum_compat.agent_key_lifecycle import build_keyring, signing_key_id, verification_key_id

ring = build_keyring([
    {"key_id": "fixture-old", "created_at": 1, "activates_at": 2,
     "retires_at": 10, "verify_until": 30},
    {"key_id": "fixture-new", "created_at": 9, "activates_at": 10},
])
assert signing_key_id(ring, 10) == "fixture-new"
assert verification_key_id(ring, "fixture-old", event_time=9, now=20) == "fixture-old"
```

All identifiers and times in this example are synthetic. A matching identifier
does not authenticate a key, envelope or agent.

### Validate a simulated writer handoff

The installed Core compatibility package validates a caller-supplied epoch and
revision transition for a synthetic writer lease.

```python
from mojum_compat.fencing import Lease, authorize

current = Lease(epoch=3, writer="worker-a", revision=7)
next_lease = authorize(current, Lease(epoch=3, writer="worker-a", revision=8))
handoff = authorize(next_lease, Lease(epoch=4, writer="worker-b", revision=0))
assert handoff.writer == "worker-b"
```

The function is deterministic and keeps no state. Callers must authenticate
writers and atomically compare and persist the returned lease. It does not
perform election, quorum, scheduling or network communication.

## Run the V2 Aquarium habitat

For an offline installation, download the `mojum-aquarium-wheels-<commit>`
artifact from a successful **V2 installed Aquarium habitat** run in GitHub
Actions. Extract it and open a terminal in the directory containing
`requirements.txt`. The archive includes Core, the pinned GENESIS provider
and Aquarium. Use Python 3.11, 3.12 or 3.13.

```sh
python -m venv .venv-habitat
.venv-habitat/bin/python -m pip install --no-index --require-hashes -r requirements.txt
.venv-habitat/bin/mojum-aquarium --db habitat.sqlite --ticks 3
.venv-habitat/bin/mojum-aquarium --db habitat.sqlite --ticks 1
```

The second invocation resumes the same journal at tick 4.

### Windows: install and resume from the downloaded wheels

Use a successful integration run that includes the installed
`mojum-aquarium-inspect` command. In PowerShell, open the extracted artifact
folder that contains `requirements.txt` and the three `.whl` files. Use a
fresh folder for this example. The commands use the virtual environment
directly, so there is no need to activate it or change PowerShell policy.

```powershell
py -3.12 -m venv .venv-habitat
if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment.' }
& .\.venv-habitat\Scripts\python.exe -m pip install --no-index --require-hashes -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Offline wheel installation failed.' }

$journal = 'paced-demo.sqlite'
if (Test-Path -LiteralPath $journal) { throw 'Choose a new demo journal path.' }
$firstJson = & .\.venv-habitat\Scripts\mojum-host.exe --db $journal --ticks 2 --interval-ms 20
if ($LASTEXITCODE -ne 0) { throw 'Could not start the demo.' }
$head = ($firstJson | ConvertFrom-Json).journal_head
& .\.venv-habitat\Scripts\mojum-aquarium-inspect.exe --db $journal --expected-head $head
if ($LASTEXITCODE -ne 0) { throw 'The journal did not match the saved head.' }
& .\.venv-habitat\Scripts\mojum-host.exe --db $journal --ticks 3 --interval-ms 20 --expected-head $head
if ($LASTEXITCODE -ne 0) { throw 'Could not resume the demo.' }
```

If the Windows Python launcher (`py`) is unavailable, use
`python -m venv .venv-habitat` with an installed Python 3.11, 3.12, or 3.13.
The read-only inspection reports two frames. The final host receipt reports
`start_tick: 2` and `end_tick: 5`. Keep that receipt's new `journal_head`
for the next resume.

### Build and install from source

From this checkout, build the Core, the pinned GENESIS provider and the
Aquarium plugin into one wheel directory, then install them in a fresh
environment. The example uses a new journal and resumes it in a second process.

```sh
git fetch origin 5d8848103f3e3f11ea6735afb70209b4bce83212
git worktree add --detach ../mojum-genesis-provider 5d8848103f3e3f11ea6735afb70209b4bce83212
python -m pip wheel --no-deps -w wheels . ../mojum-genesis-provider ./plugins/aquarium
python -m venv .venv-habitat
.venv-habitat/bin/python -m pip install --no-index --find-links wheels mojum-aquarium
.venv-habitat/bin/mojum-aquarium --db habitat.sqlite --ticks 120
.venv-habitat/bin/mojum-aquarium --db habitat.sqlite --ticks 30
```

The installed command uses packaged fixtures, the V2 graph executor and the
SQLite journal. Each invocation prints a JSON checkpoint with the tick,
journal head, world revision and shadow learner state.

### Create a custom habitat room

Write the bundled editor to a new local file. Open it in your browser, place
the start point and obstacles, then save the draft as `room.json`.

```sh
.venv-habitat/bin/mojum-room-designer --output designer.html
```

Validate the draft and start a journal with the installed tools. To resume
that journal later, pass the same room geometry and runtime profile.

```sh
.venv-habitat/bin/mojum-room-check room.json --format json
.venv-habitat/bin/mojum-aquarium --db habitat.sqlite --room-file room.json --ticks 3
```

On Windows, the same room tools are installed as
`.venv-habitat\Scripts\mojum-room-designer.exe` and
`.venv-habitat\Scripts\mojum-room-check.exe`. The existing Python module
invocations remain available.

### Audit offline room geometry

The installed Aquarium package also provides deterministic integer-millimetre
geometry diagnostics. They can be used to calculate distances from authored
points to room boundaries and to detect positive-area obstacle overlaps before
constructing a simulation. Run the following in the installed habitat Python
interpreter (a 4 m by 4 m example):

```python
from mojum_aquarium.room_wall_clearance import audit_wall_clearance
from mojum_aquarium.obstacle_geometry_audit import audit_obstacles

clearance = audit_wall_clearance((0, 0, 4000, 4000), [("start", 1000, 2000)])
obstacles = audit_obstacles([
    {"id": "wall", "x_min": 2000, "y_min": 1000, "x_max": 2100, "y_max": 3000},
])
print(clearance["points"], obstacles["metrics"], obstacles["overlaps"])
```

Both reports include a SHA-256 digest of their deterministic geometry metrics.
The functions operate on explicitly supplied integer millimetres. Room-draft
validation and runtime coordinates continue to use their existing metre-based
contracts.

### Inspect synthetic surface and temperature metadata

The standalone surface map looks up a patch by integer millimetre coordinates
and checks its fixture room revision. The temperature report samples explicit
synthetic sources at a virtual tick. Neither API changes movement, physical
contact, simulated body state or the Aquarium journal.

```python
from mojum_aquarium.world_surface import SurfaceMap, SurfacePatch, observe_surface
from mojum_aquarium.world_temperature import observe_temperature

revision = "a" * 64  # synthetic fixture revision
patch = SurfacePatch("tile", "wood", 0, 0, 1000, 1000, 720, 80, 0)
surface = SurfaceMap(revision, 4000, 4000, (patch,))
observed = observe_surface(surface, x_mm=100, y_mm=200, tick=0,
                           expected_room_revision=revision)
assert observed["material_id"] == "wood" and observed["observation_only"]

report = observe_temperature(
    sources=[{"id": "source", "x_mm": 0, "y_mm": 0, "delta_milli_c": 20_000,
              "decay_milli_c_per_tick": 0, "observed_tick": 0}],
    points=[{"id": "sample", "x_mm": 1000, "y_mm": 0}],
    baseline_milli_c=20_000, tick=0, consent=True,
)
assert report.observations[0].temperature_milli_c == 30_000
```

### Validate a synthetic virtual-body observation

The installed validator checks and detaches an explicitly synthetic report.
The `backend` label is part of the report format; validation does not start
MuJoCo, verify where the data came from, or drive any hardware.

```python
from mojum_aquarium.physics_observation import validate_virtual_physics_observation

sample = {
    "schema": "mojum.virtual-physics-observation/1",
    "tick": 2, "time_ns": 20_000_000, "backend": "mujoco",
    "synthetic": True, "physical_contact": False, "physical_actuation": False,
    "joints": [{"id": "hip.yaw", "position_rad": 0.5, "velocity_rad_s": 0.0}],
    "virtual_contacts": [],
}
validated = validate_virtual_physics_observation(sample)
assert validated == sample and validated is not sample
```

### Compare learned actions in two rooms

With Aquarium installed, run `python -I -m mojum_aquarium.affordance_witness`.
The witness starts the same untrained action model in two synthetic rooms.
Both models first try moving along positive X. In the clear room that movement
succeeds and is repeated. In the obstructed room the model records the blockage
and tries negative X on its next tick. The JSON report includes each action and
its measured outcome. Use `AffordanceMemory.snapshot()` and `from_snapshot()`
from `mojum_aquarium.goal_free_affordance` to save and resume the learned counts.

### Resume an infant-play session

With the Aquarium wheel installed, run `mojum-infant-play --db infant.sqlite --ticks 25`
twice. The second run replays the private SQLite history and continues the
same synthetic motor experiments through tick 50. The final JSON line carries
the checkpoint and event count. Use a dedicated database for this fixture.

For a new local session with an observer trace, run both commands from a new
working directory:

```sh
mojum-infant-play --db infant.sqlite --ticks 25 --watch > infant-private.jsonl
mojum-infant-play --db infant.sqlite --ticks 25 --watch >> infant-private.jsonl
```

The JSONL file is private. The packaged offline observer accepts consecutive
frames from both invocations and their checkpoint summaries. Copy the page
using the installed Aquarium environment's Python interpreter:

```python
from importlib.resources import files

page = files("mojum_aquarium").joinpath("data", "infant_observer.html")
with open("infant_observer.html", "xb") as output:
    output.write(page.read_bytes())
```

Open the copied HTML in a browser and select `infant-private.jsonl` to inspect
and replay the synthetic observations locally without network access.

### Resume a standalone sensory-curiosity session

Run these commands with the installed Aquarium environment's Python interpreter
in a new local directory. The dedicated synthetic fixture replays its private
SQLite journal and continues the same bounded numeric observations:

```sh
python -I -m mojum_aquarium.sensory_curiosity_lab --db sensory.sqlite --ticks 60 --watch > sensory-private.jsonl
python -I -m mojum_aquarium.sensory_curiosity_lab --db sensory.sqlite --ticks 60 --watch >> sensory-private.jsonl
```

Each invocation emits its checkpoint and matching event count. Without
`--watch`, stdout includes only that summary. The optional JSONL trace is private.
To view the observations locally, copy the packaged offline observer into a
new file:

```python
from importlib.resources import files

page = files("mojum_aquarium").joinpath("data", "sensory_observer.html")
with open("sensory_observer.html", "xb") as output:
    output.write(page.read_bytes())
```

Open the copied HTML in a browser and select `sensory-private.jsonl`. It displays
numeric cues, measured virtual contact and the pinned spectator scene without
network access. This standalone synthetic fixture does not change Aquarium's
live policy or journal formats.

### Run a deterministic point-room episode

Use the Aquarium environment's Python interpreter to evaluate displacement
actions against an authored room. Each step reports its position, collision
status and world revision. A goal ends the episode, and a step limit bounds it.

```python
from mojum_aquarium.point_room_episode import PointRoomEpisode
from mojum_aquarium.room_draft_runtime import load_runtime_room

room, start = load_runtime_room("room.json")
episode = PointRoomEpisode(room, max_steps=100)
observation, info = episode.reset(seed=17, start=start)
observation, reward, terminated, truncated, info = episode.step((0.1, 0.0))
```

### Run zone-local motor play in the point room

With Aquarium installed, run `python -I examples/run_zoned_motor_play.py`
from the checkout. The example drives the frozen V1 `ZonedEscapePlay`
policy for 400 simulated ticks. It records blocked moves in half-metre
zones and periodically retries directions. The JSON report includes the
number of distinct positions, longest rest streak and final state digests.
The run takes place in memory.

### Evaluate the isolated bounded-rest motor-play profile

Run the archived deterministic profile on five fixed synthetic point-room
fixtures with the Aquarium environment's installed `mojum-motor-play-v2`
command:

```bash
mojum-motor-play-v2 --ticks 240
```

The equivalent module invocation is
`python -I -m mojum_aquarium.motor_play_v2_eval --ticks 240`.

The JSON report includes attempts, measured blocked outcomes, successful moves,
longest consecutive rest streak and trace digests. To select a single fixture,
add `--fixture canonical` (repeatable); the default evaluates all five. The
profile's own snapshot uses `mojum.developmental.motor-play/2` and is limited
to 9,999 logical observations. This is a standalone toy-room evaluation;
it leaves the live Aquarium's v1 policy, journal and replay path separate
and controls no device.

### Read synthetic point-room observations

The installed Aquarium package also provides four cardinal range readings and
first-order wall echo observations for the deterministic point-room fixture.
Both use the exact current room revision and return deterministic report hashes
without advancing the room state or writing a journal. Run this example in
the installed habitat Python interpreter:

```python
from mojum_compat.world_room import Room, initial_state
from mojum_aquarium.world_range_sensor import read_range_frame
from mojum_aquarium.world_echoes import EVENT_SCHEMA, observe_first_order_echoes

room = Room(4, 4)
state = initial_state(room, 1, 2)
ranges = read_range_frame(room, state, expected_revision=state.revision)
event = {"schema": EVENT_SCHEMA, "event_id": "fixture", "source_tick": 0,
         "x": 3, "y": 1, "source_level_milli": 1000}
echoes = observe_first_order_echoes(
    room, state, [event], expected_revision=state.revision,
)
print(ranges["rays"], echoes["events"])
```

Coordinates use metres; echo path lengths are reported in millimetres. These
are standalone synthetic geometry reports, separate from Aquarium's existing
recorded sensor profile and without waveform or physical contact simulation.

### Inspect offline synthetic cloth fixtures

Aquarium includes solver-independent cloth fixture contracts for bounded
contact aggregates, geometric stretch audits, update planning, conservative
triangle AABB candidates, and canonical snapshot replay. These APIs consume
caller-provided synthetic values and do not require a physics engine or device.

```python
import hashlib
from mojum_aquarium.cloth_contact_telemetry import reduce_contacts
from mojum_aquarium.cloth_damage import SCHEMA, audit_damage
from mojum_aquarium.cloth_schedule import PROFILES, plan_step
from mojum_aquarium.cloth_self_intersection import audit_self_intersection_candidates
from mojum_aquarium.cloth_snapshot import encode_snapshot, decode_snapshot, verify_replay

contact = reduce_contacts([{
    "tick": 1, "contact": "world", "normal_force_mn": 100, "strain_ue": 25,
}])
assert contact.sample_count == 1
assert plan_step(PROFILES["LOW"], 4).run
report = audit_damage({
    "schema": SCHEMA, "provenance": "PUBLIC_SYNTHETIC", "consent": True,
    "profile_revision": "fabric-r1", "threshold": 1.25,
    "samples": [{"tick": 1, "edge_id": "e1", "stretch_ratio": 1.3}],
})
assert report.exceeded_count == 1
vertices = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
assert audit_self_intersection_candidates(
    vertices, [(0, 1, 2)], provenance="PUBLIC_SYNTHETIC",
).candidate_pairs == ()
state = {
    "tick": 0, "time_ns": 0, "dt_ns": 10_000_000,
    "mesh_sha256": hashlib.sha256(b"synthetic-mesh").hexdigest(),
    "rig_revision": "rig-r1", "profile_revision": "fabric-r1",
    "solver_id": "synthetic-proxy/1", "provenance": "PUBLIC_SYNTHETIC",
    "consent": True, "positions": [[0, 0, 0]], "velocities": [[0, 0, 0]],
}
encoded = encode_snapshot(state)
assert decode_snapshot(encoded).tick == 0
assert len(verify_replay([encoded])) == 1
```

The reports retain the frozen synthetic fixture and digest semantics. The
AABB candidates are broadphase results for offline geometric inspection.

The installed rigid and cloth benchmark reporter summarizes caller-supplied
observations of a synthetic fixture. Save the following made-up observations
as `measurements.json` in a temporary directory:

```json
{
  "schema": "mojum.rigid-cloth-benchmark/1",
  "provenance": "PUBLIC_SYNTHETIC",
  "consent": true,
  "rig": {"asset_id": "fixture-rig", "revision": "r1", "dof": 1,
          "vertices": 3, "constraints": 1},
  "engine": {"name": "pbd-xpbd", "version": "fixture/1", "threads": 1,
             "platform": "synthetic"},
  "runs": [
    {"cpu_ms": 2.0, "rss_mib": 8.0, "ik_residual": null,
     "limit_violations": 0, "contact_penetration_mm": 0.1},
    {"cpu_ms": 4.0, "rss_mib": 12.0, "ik_residual": 0.25,
     "limit_violations": 1, "contact_penetration_mm": 0.2}
  ]
}
```

With the Aquarium wheel installed, run:

```sh
mojum-rigid-cloth-benchmark measurements.json
```

The report includes a sample count of two, a median CPU time of 3.0 ms,
nearest-rank p95 of 4.0 ms and a deterministic SHA-256 consistency receipt.
The bounded input contract accepts only `PUBLIC_SYNTHETIC` observations with
explicit consent. The tool uses the supplied engine label without importing or
executing any engine, and reports `externally_measured_input_not_verified_by_this_tool`.

### Run a private synthetic creative-school activity

The installed Aquarium includes the original proposed school catalog and a
bounded deterministic fixture runner for its visual arts and music starters.
Use the installed habitat Python interpreter with caller-provided scripts.
This rhythm example compares two separate scripted trials and explicitly
requests a redacted public summary.

```python
from importlib.resources import as_file, files
from mojum_aquarium.school_activity import (
    compare_trials, load_catalog, redacted_summary, run_activity,
)

resource = files("mojum_aquarium").joinpath("data", "school_catalog_r01.json")
with as_file(resource) as catalog_path:
    catalog = load_catalog(catalog_path)
script = {
    "observe": "four beats", "experiment": "try a pause",
    "make": {"pulses": [0, 4, 8, 12]},
    "revise": {"pulses": [0, 4, 8, 13]},
    "reflect": "the final beat moved",
}
baseline = run_activity(catalog, "music.starter", script, sim_tick=0)
repeat = run_activity(catalog, "music.starter", script, sim_tick=5)
assert baseline["visibility"] == "PRIVATE"
assert baseline["feedback"]["revision_changed"]
assert compare_trials(baseline, repeat)["difference_from_baseline"] is False
print(redacted_summary(repeat))
```

The fixture produces five virtual events and two deterministic artifacts for
each scripted trial. The returned data is private. The explicit summary
contains aggregate counts without the learner reference, notes, content or
artifact hashes. This example does not model learning or transfer and the
runner performs no persistence, rendering or audio playback.

### Write a private scripted school fixture

The R0.2 scripted runner generates deterministic visual-art or rhythm revisions
and a five-event private manifest for each independent run. Copy the packaged
catalog using the installed Aquarium environment's Python interpreter:

```python
from importlib.resources import files

catalog = files("mojum_aquarium").joinpath("data", "school_catalog_r01.json")
with open("school_catalog_r01.json", "xb") as output:
    output.write(catalog.read_bytes())
```

Then run the installed producer and verifier commands with a new output
directory for each fixture:

```sh
mojum-school --catalog school_catalog_r01.json --section visual_arts --out art-fixture
mojum-school --catalog school_catalog_r01.json --section music --mode frozen_control --out rhythm-control
mojum-school-verify --catalog school_catalog_r01.json --fixture art-fixture
mojum-school-verify --catalog school_catalog_r01.json --fixture rhythm-control
```

The producer is also available as `python -I -m mojum_aquarium.school` with
the same arguments.

The first directory contains baseline and revised PPM images. The second
contains two rhythm JSON files from an independent no-change control. Each
directory also contains `events.json`, recording logical ticks, scripted
measurements, artifact hashes and private provenance. The command emits one
summary receipt and refuses an existing output directory. Both modes are
synthetic fixtures; their artifacts and manifest remain local and private.
The verifier opens the cold fixture read-only, regenerates the expected PRIVATE
manifest and artifacts from the trusted catalog, and emits only a local
integrity summary. Its result is not an authenticated signature or evidence of
human learning.

### Run the synthetic twin lab

From an installed Aquarium environment, create two fresh journals in an
existing directory. Both start from the packaged GENESIS template and graph.
The second command advances only the left twin. A zero-tick command reads
the current state of the right twin.

```sh
python -I -m mojum_aquarium.twin_lab pair --left-db left.sqlite3 --left-id twin-a --right-db right.sqlite3 --right-id twin-b
python -I -m mojum_aquarium.twin_lab mentor --db left.sqlite3 --agent-id twin-a --ticks 8 --dx 0.05 --dy 0
python -I -m mojum_aquarium.twin_lab mentor --db right.sqlite3 --agent-id twin-b --ticks 0
```

Each command prints a JSON receipt. The two mentor receipts report ticks 8
and 0 respectively. Creation reserves each journal name separately. If
creation is interrupted, inspect both paths before retrying with fresh names.

### Run a paced foreground habitat

Use a separate new journal for the developmental fixture profile:

```sh
.venv-habitat/bin/mojum-host --db paced.sqlite --ticks 5 --interval-ms 20
.venv-habitat/bin/mojum-host --db paced.sqlite --ticks 5 --interval-ms 20
```

The host commits each virtual tick to its local journal, reports the validated
journal head and stops between ticks on SIGTERM. Wall pacing is independent of
`--dt-ns` (10 ms by default). Keep the same virtual clock and original profile
on restart; pass `--expected-head` from the last receipt to anchor continuation.

### Replay synthetic room objects

The installed object fixture models explicit `pick`, `place` and `wait` actions
in the deterministic point-room world. Each transition advances the room and
object state together using their previous revisions. A snapshot can restore
the object state against the corresponding room state.

```python
from mojum_compat.world_room import Room, initial_state
from mojum_aquarium.world_objects import (
    initial_objects, advance_objects, snapshot_objects, restore_objects,
)

room = Room(4, 4)
point = initial_state(room, 1.0, 2.0)
items = initial_objects(room, point, [("token", 1.2, 2.0)])
point, items, event = advance_objects(
    room, point, items, tick=1, dx=0, dy=0, action="pick", object_id="token",
    expected_room_revision=point.revision, expected_objects_revision=items.revision,
)
point, items, event = advance_objects(
    room, point, items, tick=2, dx=0, dy=0, action="place", object_id="token",
    place=(1.1, 2.1), expected_room_revision=point.revision,
    expected_objects_revision=items.revision,
)
saved = snapshot_objects(room, items)
assert restore_objects(room, point, saved) == items
```

This standalone synthetic fixture uses metre coordinates and does not add
object events to Aquarium's persistent journal.

### Sample an ambient thermal field in a synthetic room

This standalone diagnostic samples a virtual room gradient at integer
millimetre coordinates. It checks the current room revision and, if configured,
uses the room's logical tick for a periodic offset. It does not read a physical
sensor or change movement, simulated body state, or the Aquarium journal.

```python
from mojum_compat.world_room import Room, initial_state
from mojum_aquarium.world_thermal import ThermalProfile, observe_thermal_field

room = Room(4, 3)
state = initial_state(room, 0.5, 0.5)
report = observe_thermal_field(
    room, state, tick=state.tick, expected_revision=state.revision,
    profile=ThermalProfile(base_millic=20_000, gradient_x_millic_per_m=1500),
    points_mm=[(0, 0), (1000, 500)],
)
assert report["samples"][1]["temperature_millic"] == 21_500
assert not report["physical_sensor"]
```

### Inspect a journal before resuming

If the host is interrupted or reports a storage error, inspect the existing
journal after the writer has released it. The installed read-only inspector
reports the committed frame count, event count, policy and journal head without
requiring the original graph or seed files.

```sh
.venv-habitat/bin/mojum-aquarium-inspect --db paced.sqlite
.venv-habitat/bin/mojum-aquarium-inspect --db paced.sqlite --expected-head "$JOURNAL_HEAD"
.venv-habitat/bin/mojum-aquarium-inspect --list-policies
```

The second command verifies an independently saved head. An inspection without
that argument checks the stored chain but cannot establish independent history
authenticity. After reviewing the latest committed local head, retain the original
runtime profile and use the head as the anchor for deterministic continuation:

```sh
.venv-habitat/bin/mojum-host --db paced.sqlite --ticks 5 --interval-ms 20 --expected-head "$JOURNAL_HEAD"
```

If an interrupted session committed a prefix without returning a receipt,
its current frame count may be higher than the last successful receipt. The
host still replays the full journal against the original profile before appending.
On Windows, the same inspector is `.venv-habitat\Scripts\mojum-aquarium-inspect.exe`.
The historical `mojum-aquarium-wire` command is also installed and accepts the
same inspection arguments as `mojum-aquarium-inspect`.

### Audit committed point-room mobility

For an existing `developmental_fixture` journal, the read-only mobility audit
reports measured moves, blocked attempts, rest streaks, distinct positions and
path length. It verifies the stored chain and, when provided, an independently
saved head from the journal's checkpoint.

```sh
.venv-habitat/bin/mojum-aquarium --db motor.sqlite --motor-mode developmental_fixture --ticks 40
.venv-habitat/bin/mojum-aquarium-mobility --db motor.sqlite --expected-head "$MOTOR_HEAD"
```

Set `MOTOR_HEAD` to the `journal_head` returned by the first command. The audit
checks measured position transitions and emits only aggregate mobility metrics.
It is a synthetic point-room diagnostic, with full deterministic replay still
performed by Aquarium when reopening the journal. On Windows the installed
tool is `.venv-habitat\Scripts\mojum-aquarium-mobility.exe`.
The historical `mojum-motor-mobility` command is also installed and accepts the
same audit arguments as `mojum-aquarium-mobility`.

### Resume synthetic posture and load regulation

The Core wheel includes two opt-in CPU simulations. `mojum_compat.cerebellar_coordination`
computes a bounded posture correction from synthetic posture, velocity, and support
errors. `mojum_compat.autonomic_homeostasis` computes arousal, rest drive, and
internal rhythm from synthetic energy, load, and thermal deviation. Each advances
on logical ticks and saves its own state. The example resumes the posture simulation
from a JSON snapshot at tick 1:

```python
import json
from mojum_compat import cerebellar_coordination as coord

profile = coord.default_profile(enabled=True)
state = coord.initial_state(revision=7)
sample = coord.CoordinationObservation(
    schema=coord.OBSERVATION_SCHEMA, classification=coord.CLASSIFICATION,
    tick=0, revision=7, posture_error_milli=1000, velocity_error_milli=0,
    support_error_milli=0, fault=False,
)
state, result = coord.step(profile, state, sample, tick=0)
assert result.correction_milli == -50
saved = json.dumps(coord.snapshot(profile, state))
assert coord.restore(profile, json.loads(saved), minimum_next_tick=1) == state
```

### Replay delayed synthetic contact signals

With the Core wheel installed, run `python -I examples/replay_sensory_routes.py`
from the checkout. The example maps one synthetic arm contact onto two logical
routes and takes a snapshot while both deliveries are pending. The resumed queue
delivers C5 at tick 2 and C6 at tick 4, matching the uninterrupted run.
The example profile supplies the route delays in simulation ticks.

### Validate a synthetic neural proposal

The installed Core accepts the frozen `mojum.neural-proposal/1` packet format.
Use `shadow` mode for sensory samples alone, or `proposal` for an optional
two-dimensional displacement of magnitude at most 0.25. Validation returns
a detached copy and leaves the simulation state untouched.

```python
from mojum_compat.neural_proposal import validate_neural_proposal

packet = {
    "schema": "mojum.neural-proposal/1", "tick": 11, "observed_at_ns": 110_000_000,
    "backend": "fixture", "mode": "proposal", "learning_revision": "a" * 64,
    "sensory": [{"port": "interoception.pulse", "value": 0.3}],
    "motor_proposal": {"dx": 0.1, "dy": 0.0},
}
accepted = validate_neural_proposal(packet)
assert accepted == packet and accepted["sensory"] is not packet["sensory"]
```

### Replay a bilateral waveform as virtual joint targets

With the Core wheel installed, the following example advances a synthetic oscillator
by one 10 ms tick. The adapter checks the frame against its post-step snapshot
and validates both virtual hip targets against the limits in `MotorGate`.

```python
from mojum_compat.motor_gate import MotorGate
from mojum_compat.spinal_cpg import BilateralCPG, CPGProfile, SensoryFeedback
from mojum_compat.spinal_cpg_bridge import JointChannel, intents_from_frame

profile = CPGProfile(
    revision=1, tick_us=10_000, minimum_frequency_millihz=500,
    base_frequency_millihz=1000, maximum_frequency_millihz=1500,
    amplitude_milli=1000, coupling_gain_milli=100, sensory_phase_gain=50,
    maximum_phase_correction=100,
)
oscillator = BilateralCPG(profile)
frame = oscillator.step(SensoryFeedback(tick=1, profile_revision=1))
gate = MotorGate({"left_hip": (-1.0, 1.0), "right_hip": (-1.0, 1.0)}, revision=1)
channels = (JointChannel("left_hip", "left", 0, 500),
            JointChannel("right_hip", "right", 0, 500))
intents = intents_from_frame(frame, channels, gate, profile=profile,
                            snapshot=oscillator.snapshot())
print([(intent.joint, intent.target) for intent in intents])
```

Targets are expressed in radians. To resume at tick 2, pass the same profile and
snapshot to `BilateralCPG.from_snapshot`.

### Solve a planar two-link fixture

After installing the Core wheel, run
`mojum-planar-kinematics --link1-m 0.7 --link2-m 0.4 --x-m 0.8 --y-m 0.5`.
The JSON report gives the elbow-up and elbow-down solutions in radians, their
achieved positions, and their residuals in metres. An unreachable target
returns an empty solution list with `reachable` set to `false`. The Python API
in `mojum_compat.planar_kinematics_reference` also accepts joint limits.

### Audit offline synthetic joint samples

The installed Aquarium library includes two standalone checks for caller-supplied
synthetic scalar joint samples. The limit audit checks absolute bounds and
returns the observed extrema. The continuity audit checks adjacent samples
against declared per-tick angular-step limits and reports any violations. Both
retain the fixture revision and deterministic report digest.

```python
from mojum_aquarium.joint_limits import audit_joint_limits
from mojum_aquarium.joint_continuity import audit_joint_continuity

samples = [(0, "fixture-r1", {"joint_a": 0.0}),
           (1, "fixture-r1", {"joint_a": 0.2})]
absolute = audit_joint_limits([("joint_a", -1.0, 1.0)], samples,
                              rig_revision="fixture-r1")
continuity = audit_joint_continuity(
    [{"tick": tick, "revision": revision, "positions": positions}
     for tick, revision, positions in samples],
    {"joint_a": 0.25}, expected_revision="fixture-r1",
)
assert absolute.sample_count == 2 and continuity["ok"]
```

These offline synthetic-data reports do not send commands to devices or
modify the Aquarium journal. The continuity audit expresses positions and
step limits in radians and treats wraparound only when explicitly declared.

### Compare synthetic twins at a chosen tick

With the Aquarium wheel and its dependencies installed, run the example from
this checkout:

```sh
python -I examples/twin_study_demo.py
```

The example creates two independent GENESIS ledgers from one template, records
observer-supplied art scores of 420 and 350 at tick 1, and marks a meeting at
tick 2. Its JSON comparison reports a score difference of 70 and identical
gene values at tick 2. The study lives in memory. To resume it, serialize the
study object as JSON and pass the decoded snapshot to
`mojum_aquarium.twin_study.validate_study`. Updates take the study's current
revision and return the next snapshot.

### Inspect and update the simulated GENESIS ledger

For an existing scripted habitat, read the ledger status with the Aquarium
environment's interpreter. To change a parameter, supply the journal head
from the checkpoint you intend to update. A concurrent write invalidates that
head. The receipt reports the new head and the number of pending acquisitions.

```sh
.venv-habitat/bin/python -m mojum_aquarium.aquarium_genesis status --db habitat.sqlite
.venv-habitat/bin/python -m mojum_aquarium.aquarium_genesis acquire \
  --db habitat.sqlite --expected-head "$JOURNAL_HEAD" --event-id tempo-1 \
  --gene heartbeat_bpm --delta 5 --source operator --evidence synthetic-demo
```

By default the change takes effect at the current tick. Supply
`--valid-from-tick` to schedule it for a later tick.

### Inspect a synthetic GENESIS timeline offline

Pass a simulation ledger snapshot to the installed Aquarium helper. The report
contains the virtual parameter values at tick zero and at each recorded change.
It does not modify the ledger, simulate biology, or read a journal.

```python
import json
from importlib.resources import files

from mojum.genesis import GenomeLedger
from mojum_aquarium.genesis_timeline import audit_timeline

seed = json.loads(files("mojum_aquarium").joinpath(
    "data", "genesis_seed.json").read_text(encoding="utf-8"))
ledger = GenomeLedger(seed)
report = audit_timeline(ledger.snapshot())
assert [row["tick"] for row in report["boundaries"]] == [0]
assert report["boundaries"][0]["parameters"]["heartbeat_bpm"] == 60
```

### Inspect and advance synthetic development

Read the current development age and journal head using the original habitat
profile, including any custom `--dt-ns`. In scripted and developmental fixture
motor modes, `advance` records one lifecycle event at the current tick. Supply
the `journal_head` returned by `status` to guard against concurrent writes.

```sh
.venv-habitat/bin/python -m mojum_aquarium.aquarium_development status --db habitat.sqlite
.venv-habitat/bin/python -m mojum_aquarium.aquarium_development advance \
  --db habitat.sqlite --expected-head "$JOURNAL_HEAD" --months 1 --reason "fixture maturation"
```

### Replay standalone synthetic lifecycle counters

These two historical fixture APIs use distinct snapshot formats. Neither is
connected to the live Aquarium clock or journal.

```python
from mojum_aquarium.lifecycle import DevelopmentClock, REGIONS
from mojum_aquarium.lifecycle_event_ledger import Lifecycle, PROFILE_SCHEMA

clock = DevelopmentClock("fixture", "a" * 64)
clock.advance({region: 1 for region in REGIONS})
assert DevelopmentClock.from_snapshot(clock.snapshot()).snapshot() == clock.snapshot()

region = {
    "initial_mature": 0, "initial_immature": 2, "newborn_cap": 0,
    "birth_per_evidence": 0, "mature_per_evidence": 1,
    "synapses_initial": 0, "synapses_cap": 8, "synapses_per_learning": 1,
    "prune_per_evidence": 0, "prune_cap": 0,
}
ledger = Lifecycle({
    "schema": PROFILE_SCHEMA, "organism_id": "fixture",
    "senescence_enabled": False, "regions": {"fixture": region},
})
ledger.advance(10, expected_revision=ledger.revision)
ledger.experience("fixture", development_units=1, expected_revision=ledger.revision)
assert Lifecycle.from_snapshot(ledger.snapshot()).snapshot() == ledger.snapshot()
```

All counts and signals are caller-supplied fixture numbers. These APIs do not
model biological development or control a device.

### Step historical lifecycle counters offline

This standalone V1 fixture updates small integer counters from an explicit
per-region 0/1 input. It has its own snapshot format, distinct from the two
historical counter APIs above and the Aquarium clock. It does not simulate
real biology, run a neural system or write a journal.

```python
from mojum_aquarium.development import (
    REGIONS, advance, initial_state, restore, snapshot, synthetic_program,
)

program = synthetic_program()
state = initial_state(program, "fixture", "synthetic-revision")
next_state = advance(state, program, {region: 0 for region in REGIONS})
assert next_state["elapsed_ticks"] == 1
assert next_state["regions"] == state["regions"]
assert restore(snapshot(next_state, program), program) == next_state
```

### Audit standalone virtual timing fixtures

For offline synthetic experiments, the fixed-point development projection
maintains separate elapsed, maturation and learning-event counters. The
observation timing audit summarizes one explicitly `PUBLIC_SYNTHETIC` stream
against caller-supplied sequence and time budgets. Run these examples in the
installed habitat Python interpreter:

```python
from mojum_aquarium.development_clock import initial_state, advance, project
from mojum_aquarium.body_observation_liveness import (
    OBSERVATION_SCHEMA, audit_observation_liveness,
)

state = advance(initial_state(), elapsed_ticks=100, development_ticks=50,
                learning_events=3)
print(project(state))

frames = [
    {"schema": OBSERVATION_SCHEMA, "visibility": "PUBLIC_SYNTHETIC",
     "consent": "explicit", "stream_id": "fixture", "source_id": "synthetic",
     "sequence": i, "sample_time_ns": i * 10}
    for i in (1, 2, 3)
]
report = audit_observation_liveness(frames, evaluated_at_ns=35,
                                    max_age_ns=10, max_sample_gap_ns=20)
assert report.is_live
```

These are standalone synthetic timing contracts. The existing journal-backed
Aquarium development command retains its month-based semantics, and the
reported observation status describes timestamp/sequence consistency of the
supplied fixture data.

### Inspect virtual epoch timing and capacity

The installed Core compatibility package exposes the historical synthetic
proprioception `/4` record and a separate, arithmetic-only capacity witness
for the pinned Local Cell v4 journal format.

```python
from mojum_compat.epoch_sense import EpochProprioception, split_tick, observed_at_ns
from mojum_compat.epoch_capacity_witness import plan_epoch_capacity

assert split_tick(9999) == (1, 0)
assert observed_at_ns(10000) > observed_at_ns(9999)
frame = EpochProprioception.at(10000, "a" * 64, 1, 2, False).public()
assert frame["absolute_tick"] == 10000 and frame["local_tick"] == 1

pending = plan_epoch_capacity(absolute_tick=9999, epoch_index=0,
                              stored_events=10000, steps=1)
durable = plan_epoch_capacity(absolute_tick=9999, epoch_index=1,
                              stored_events=10001, steps=1)
assert pending["marker_absolute_ticks"] == [9999]
assert durable["marker_absolute_ticks"] == []
assert pending["stored_events_after"] == durable["stored_events_after"] == 10002
```

The capacity witness is available as an installed module command:

```sh
python -I -m mojum_compat.epoch_capacity_witness --absolute-tick 9999 --epoch-index 0 --stored-events 10000 --steps 1
```

These are standalone historical fixture contracts. The witness calculates
capacity from caller-supplied counts and does not authenticate a journal or
permit writes. Actual replay and admission remain with Aquarium.

### Evaluate synthetic contact and temporal range learning

These standalone benchmarks compare measured toy-contact observations and
range-bucket transitions against frozen untrained controls. Both construct
their own deterministic point-room fixtures and emit finite JSON reports.
Run them in the installed habitat Python interpreter:

```sh
.venv-habitat/bin/python -I -m mojum_aquarium.sensory_benchmark
.venv-habitat/bin/python -I -m mojum_aquarium.temporal_range_benchmark
```

The reports distinguish prediction coverage from squared error, including
contradictory cue and unseen-range cases. They are evaluation-only synthetic
fixtures, with no change to the running Aquarium controller or its journal.

### Back up and verify a running Aquarium

Use the habitat environment to export a consistent SQLite copy, including
committed WAL pages. Choose a new output filename. Save the JSON receipt
separately so you can check the copied file before resuming it.

```sh
.venv-habitat/bin/mojum-aquarium-backup export \
  --db habitat.sqlite --output habitat-backup.sqlite
.venv-habitat/bin/mojum-aquarium-backup verify \
  --db habitat-backup.sqlite --expected-head "$JOURNAL_HEAD" \
  --expected-sha256 "$DB_SHA256" --expected-tick "$TICK"
```

Use the receipt's `journal_head`, `db_sha256` and `tick` for those three
values. For habitats with custom room, motor or sensory settings, pass the
original profile options to both commands.

For a custom virtual timestep, pass the same `--dt-ns` value to habitat creation,
resume, backup export and verification. For example, `--dt-ns 20000000`
selects 20 ms per tick. The default is 10 ms.

### Audit the optional-integration catalog

The Core wheel ships a static catalog of planned optional integrations. The
audit command validates its size, schema, complete issue map, HTTPS package
origins and license gates without importing or installing any candidate
package.

```sh
mojum-optional-integrations
mojum-optional-integrations --json > optional-integrations.json
```

Every entry remains optional and the bundled catalog keeps default activation
disabled. Advancing an entry beyond `planned` requires an explicitly approved
license review in the input catalog.

### Run the deterministic offline visual-navigation fixture

The installed Core wheel includes a stdlib-only synthetic grid-navigation
fixture. It produces reproducible observations and traces without loading a
game engine, opening a display or contacting a service.

```sh
mojum-vizdoom-offline --seed 42 --max-steps 32 --policy frozen
mojum-vizdoom-offline --seed 9 --max-steps 3 --policy wait
```

The frozen policy follows a deterministic shortest path. The wait policy is a
bounded stationary control. Reports identify their source as
`PUBLIC_SYNTHETIC` and their engine as `stdlib-grid-fixture`. Applications that
explicitly call `require_vizdoom()` must install the optional `vizdoom` package
separately.

### Export the visual-only VRM pose projector

The installed Core wheel carries the frozen V1 JavaScript projection boundary.
Export its exact bytes to a new local module before importing it into an
application that already loaded a VRM avatar and `three-vrm`:

```sh
mojum-vrm-projector-export --output ./vrm_pose_projector.mjs
```

The receipt identifies the frozen baseline, byte count and SHA-256. The module
validates complete monotonic measured-pose snapshots before changing avatar
bone rotations, rolls back a failed renderer assignment, and resets replay to
the avatar pose captured during setup. It performs no network request, avatar
download, simulation mutation or actuator control. See
`docs/VRM_POSE_PROJECTOR_R01.md` for the binding and evidence boundary.

### Replay optional synthetic sensory experiences

The installed Aquarium library includes an opt-in fixture diary for scripted
taste and water-sip observations. It preserves event order, snapshot integrity
and revision checks without modeling metabolism or requiring maintenance.

```python
from mojum_aquarium.optional_consumption import EVENT_SCHEMA, OptionalConsumptionLedger

ledger = OptionalConsumptionLedger("synthetic-fixture")
ledger.append({
    "schema": EVENT_SCHEMA, "event_id": "sample-1",
    "organism_id": "synthetic-fixture", "tick": 1,
    "kind": "water_sip", "stimulus_id": "water",
    "flavor": "neutral", "temperature": "cool", "texture": "liquid",
    "opt_in": True, "source": "scripted_fixture",
}, ledger.revision)
restored = OptionalConsumptionLedger.from_snapshot(ledger.snapshot())
assert restored.frame(1) == ledger.frame(1)
assert restored.frame(2)["events_this_tick"] == []
assert restored.frame(2)["deprivation_effect"] is None
```

All inputs here are synthetic metadata and the diary stays in memory.

### Use the experimental windowed contact model

Offline fixtures can import the historical experimental contact model without
changing the canonical Aquarium contact model. The two snapshot formats are
distinct and must not be interchanged.

```python
from mojum_aquarium.contact_associations_v2 import ContactAssociationsV2, MODEL_SCHEMA_V2

model = ContactAssociationsV2()
snapshot = model.snapshot()
assert snapshot["schema"] == MODEL_SCHEMA_V2
assert ContactAssociationsV2.from_snapshot(snapshot).snapshot() == snapshot
```

The model uses caller-supplied synthetic contacts, caps the cue table, and
switches to exponential smoothing after 64 observations per cue. It does not
read devices or start a habitat.

### Measure synthetic PCM frame energy

The installed Aquarium library exposes a bounded, scalar energy measurement
for explicitly supplied mono 16 kHz PCM16LE frames (320 samples, 20 ms).
For example, measure a synthetic silent frame and a synthetic alternating tone:

```python
import struct
from mojum_aquarium.audio_energy import PCM_BYTES, measure_pcm16_frame

silence = measure_pcm16_frame(bytes(PCM_BYTES), observed_at_ns=0)
tone = measure_pcm16_frame(
    struct.pack("<320h", *([16384, -16384] * 160)),
    observed_at_ns=20_000_000,
)
assert silence["rms_normalized"] == 0.0
assert tone["rms_normalized"] == 0.5
assert not silence["energy_gate_open"] and tone["energy_gate_open"]
assert not tone["raw_audio_retained"]
```

The result describes frame energy, time and provenance only. It includes no
recording or speech transcript and requires no audio device or external service.

### Export a private trace for offline inspection

Use the habitat's original profile and tick duration. The exporter replays a
consistent SQLite snapshot, verifies the expected journal head when supplied,
and writes the selected frames and a checksum footer to a new local JSONL file.
Use the receipt's `next_tick` for the next segment when `has_more` is true.

```sh
.venv-habitat/bin/mojum-aquarium-trace-export \
  --db habitat.sqlite --expected-head "$JOURNAL_HEAD" --output segment.jsonl \
  --start-tick 0 --frame-limit 100 --allow-private-export
```

The output contains unencrypted private simulation data. Without a range the
command exports the entire history, up to 5,000 frames and 24 MiB.

To inspect the export locally, write the bundled viewer to a new file:

```sh
.venv-habitat/bin/mojum-aquarium-viewer --output viewer.html
```

Open `viewer.html` in a browser and select the exported JSONL file. The viewer
checks the frame checksum before enabling playback and runs offline.

On Windows, the same three commands are installed as `.exe` files under
`.venv-habitat\Scripts`. Existing Python module invocations remain available.

### Inspect offline visual asset metadata and interpolate poses

The installed library provides the character GLB manifest and file verifier,
VRM metadata admission policy, and deterministic interpolation of measured
visual poses. The following example uses a disposable, synthetic GLB fixture
and two synthetic pose frames.

```python
import hashlib
import struct
import tempfile
from pathlib import Path
from mojum_aquarium.character_assets import (
    CREDIT_TEXT, CREDIT_URL, SCHEMA as CHARACTER_SCHEMA, select_form, verify_files,
)
from mojum_aquarium.vrm_asset_policy import SCHEMA as VRM_SCHEMA, validate_manifest
from mojum_aquarium.vrm_pose_interpolation import (
    interpolate_measured_poses, verify_interpolated_pose,
)

payload = b'{"asset":{"version":"2.0"},"scenes":[{}]}'
payload += b" " * (-len(payload) % 4)
chunk = struct.pack("<I4s", len(payload), b"JSON") + payload
glb = struct.pack("<4sII", b"glTF", 2, 12 + len(chunk)) + chunk
digest = hashlib.sha256(glb).hexdigest()
manifest = {
    "schema": CHARACTER_SCHEMA, "organism_id": "visual-fixture",
    "origin": "manual-bassy-export", "credits": {"text": CREDIT_TEXT, "url": CREDIT_URL},
    "forms": [{"age_years": 9, "glb_path": "fixture.glb", "sha256": digest,
               "bytes": len(glb), "height_mm": 1200, "skeleton_version": "rig-r1", "lod": 0}],
}
with tempfile.TemporaryDirectory() as work:
    (Path(work) / "fixture.glb").write_bytes(glb)
    assert verify_files(manifest, work)
assert select_form(manifest, 10)["age_years"] == 9
asset = {
    "schema": VRM_SCHEMA, "provenance": "PUBLIC_SYNTHETIC",
    "asset": {"path": "fixture.vrm", "sha256": digest, "size_bytes": len(glb),
              "media_type": "model/gltf-binary", "source": "local-import", "license": "CC0-1.0"},
    "dependencies": [],
}
policy = {"allowed_dependencies": [], "allowed_licenses": ["CC0-1.0"],
          "allowed_media_types": ["model/gltf-binary"],
          "max_asset_bytes": 1000, "max_dependencies": 8}
assert validate_manifest(asset, policy)["accepted"]

def frame(identity, timestamp, x):
    return {"schema": "mojum.vrm-measured-pose/1", "classification": "PUBLIC_SYNTHETIC",
            "frame_id": identity, "body_epoch": "body-1", "rig_revision": 1,
            "coordinate_system": "METER_RIGHT_HANDED_Y_UP", "timestamp_ns": timestamp,
            "joints": {"root": (x, 0.0, 0.0)}}

pose = interpolate_measured_poses(frame("a", 100, 0.0), frame("b", 200, 1.0),
                                  target_timestamp_ns=150)
assert pose.coordinates == ((0.5, 0.0, 0.0),)
assert verify_interpolated_pose(pose)
```

The manifest checks describe local immutable assets and are intended for
locally controlled directories. VRM policy evaluates metadata, and the pose
interpolator is a read-only visualization helper.

### Find the offline VRM pose projector

The Aquarium wheel includes the standalone `data/vrm_pose_projector.mjs`
module. Locate the installed resource with the Aquarium interpreter:

```python
from importlib.resources import files

projector = files("mojum_aquarium").joinpath("data", "vrm_pose_projector.mjs")
assert projector.is_file()
```

The module projects recorded synthetic joint angles onto a caller's
already-loaded avatar, with explicit bindings. It changes visual bone
rotations only, and can reset the avatar's original rest pose for replay.
It loads no assets, imports no dependencies, and is not wired into the live
viewer or any device.

### Name a habitat resident

Read the current identity with the installed Aquarium interpreter. To assign a
display name once, use the head from the checkpoint or status receipt you
reviewed. Another journal write invalidates that head.

```sh
.venv-habitat/bin/python -m mojum_aquarium.aquarium_identity status --db habitat.sqlite
.venv-habitat/bin/python -m mojum_aquarium.aquarium_identity assign \
  --db habitat.sqlite --expected-head "$JOURNAL_HEAD" \
  --display-name "Mira" --actor-id operator
```

Use the original habitat profile, including `--dt-ns` for a custom clock.
Scripted and developmental-fixture habitats accept naming events. Local-cell
habitats support read-only identity status.

Naming, development advancement and GENESIS acquisition can be used on the
same supported habitat. After each mutation, replace `JOURNAL_HEAD` with
the new receipt’s `journal_head` before the next mutation or anchored resume.
These lifecycle events do not advance physics ticks and are replayed together
with frames when reopening the journal.

### Transfer a historical local-cell journal

This transfer supports the historical default point-room geometry and frame-only
histories. The v2A to v2B conversion accepts up to 1,000 ticks.
Use the original genome, graph and independently saved journal head. The
converter checks supported history by replaying it, compares the generated
frames and cold-opens the new database before publishing it. Choose a fresh
destination. The source journal remains available for rollback.

```sh
.venv-habitat/bin/python -m mojum_aquarium.migration_v2b_v3 \
  --source v2b.sqlite --destination v3.sqlite --expected-source-head "$SOURCE_HEAD" \
  --genome genome.json --graph graph.json --create-new-journal
```

For an archived v2A journal, use `mojum_aquarium.migration_v2a_v2b` first.
Use its receipt's `destination_head` as the anchor for the second transfer.

### Audit completed model-call concurrency from local telemetry

The installed Core command reads a bounded JSONL snapshot from a trusted
provider-boundary collector and reports only matched start/finish intervals.
It distinguishes concurrent requests from distinct workers, excludes failed
calls from the successful peak, and totals the declared tokens and decimal
cost without contacting a provider.

```sh
mojum-spartan-inflight-audit --input collector.jsonl --target 300 --require-target
```

The command accepts at most the configured event count, limits every input
line, rejects duplicate identities, nonmonotonic clocks and non-regular files,
and leaves the source unchanged. It rejects final-component symbolic links on
platforms with `O_NOFOLLOW`; use an ordinary, trusted local file on native
Windows, where that flag is unavailable. A passing receipt describes only
what the supplied collector log states. Independent provider-side collection
and authentication remain the caller's responsibility.

### Preflight a bounded agent patch

The installed Core command lexically checks a Git unified diff from standard
input before a trusted executor considers it for an isolated worktree:

```sh
mojum-spartan-patch-preflight --allow src/mojum/ --checkout ./scratch < candidate.patch
```

The preflight requires explicit directory prefixes, canonical unquoted paths,
bounded file, hunk and changed-line counts, strict UTF-8 and ordinary checkout
files. It rejects rename, copy, executable-mode and ambiguous metadata. A
successful receipt reports a SHA-256 and the admitted paths while leaving the
checkout unchanged. The receipt marks only a lexical candidate. Apply, inspect
and test it later in a credential-free isolated worktree.

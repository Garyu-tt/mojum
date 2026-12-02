# GPU Legion Fanout R0.1: 300 agent identities, bounded GPU slots

The installed `mojum-gpu-fanout` command is a small **CPU-first**
admission and dispatch layer that routes model requests to **two already
running** GPT-OSS-20B backends using their actual llama.cpp
`/health` and `/slots` output. No server process, GPU model,
VM, GitHub worker or sandbox is created by this script.

**Separation of quantities is mandatory:**

- **300 logical agent IDs**: addressable work identities, not model copies.
- **Two physical GPT-OSS-20B model replicas**: two independently running
  loopback services on the fixed ports `18180` and `18181`.
- **Observed inference slots**: queried from each service before every
  plan or batch. The command does not infer capacity from GPU counts.

## Agent duplication

For each task, `clones: 2` sends two independent text-only inference
requests to the **two distinct physical replicas**. They share the same
model weights *within* each server but have separate invocation
contexts and clone IDs. Unlike loading a new 12 GB GGUF on GPU,
the incremental memory cost is predominantly KV cache and request
buffers. This is not model diversity or independent validation of
model correctness because both replicas have identical weights.

A one-clone task is assigned to the backend with the lowest
`assigned_requests/free_slots` ratio for the current batch.
Each backend has its own bounded thread pool of size equal to
its currently free slots; execution can never exceed the actual
reported per-backend slot count at admission time. The llama.cpp
server remains the final authority on actual runtime capacity.
If a backend is down, duplicated tasks **fail closed** instead of
silently running both clones against the same process.

All URLs are a fixed allowlist:
`http://127.0.0.1:18180` and `http://127.0.0.1:18181`.
Proxies and redirects are disabled. The implementation does not
carry API credentials, execute generated code, merge PRs,
claim SQLite task leases or open public network listeners.

## Example workload

```json
[
  {
    "id": "spartan-001-review",
    "agent_id": 1,
    "clones": 2,
    "system": "You examine a provided code fragment and report risks.",
    "prompt": "Review this supplied fragment without running it.",
    "max_tokens": 128
  },
  {
    "id": "spartan-002-plan",
    "agent_id": 2,
    "clones": 1,
    "prompt": "Outline a bounded test plan.",
    "max_tokens": 128
  }
]
```

## Commands

```sh
# Read-only capacity discovery
mojum-gpu-fanout --status

# Plan only (default). No generated prompts sent to models.
mojum-gpu-fanout --tasks tasks.json

# Explicit inference; new output file, no overwrite.
# POSIX mode is 0600. Default cap is 32 expanded requests per batch.
mojum-gpu-fanout --tasks tasks.json \
  --execute --output /srv/alt/gpu-legion-stage/agent-replies.json

# To permit 300 unique requests, raise the explicit budget:
mojum-gpu-fanout --tasks tasks-300.json \
  --max-jobs 300 --execute --output /srv/alt/gpu-legion-stage/agents-300.json
```

## Private output directory preflight

Before `--execute`, the POSIX output directory must be owned by the operator,
not writable by group/others, and must have no symlink or non-sticky writable
ancestor. Sticky shared directories such as `/tmp` are allowed only above a
private owner-controlled output directory. Unsafe paths are refused before
model inference; the output itself is exclusively created with mode `0600`.
This is not a sandbox against same-UID filesystem mutation or hostile root.
On Windows, the command still refuses to overwrite an existing file, but it
does not apply this POSIX directory preflight or set or audit Windows access
control lists (ACLs). Choose an existing output directory whose permissions
already restrict access to the intended users before executing sensitive work.

Agent outputs may contain sensitive task content, so they are not
printed to stdout in execution mode. This prototype writes local
output with exclusive-create semantics, retains no persistent chat
history, and does not give models shell or tool privileges.
For durable agent memory, attach the agent-specific Noosphere context
through a separately permissioned application.

## Partial result preservation and retry boundary

When a model request raises an exception but other requests in the same
batch succeed, execution records a sanitized per-request failure containing
the task, logical agent, clone, physical port and exception **class** only.
No exception message, generated prompt or failed response content is logged.
Completed peer proposals are still committed to the exclusive-create
JSON output (mode `0600` on POSIX); the report distinguishes `inference_requests_completed`,
`inference_requests_failed`, and `partial_batch`. The CLI returns exit
status **2** for a partially failed batch even though the private report is
available for recovery and independent review.

A failure receipt does **not** prove zero upstream token spend: a server may
have generated tokens before the timeout. There is no automatic retry and no
claim of exactly-once model execution. A caller must inspect the private report,
reconcile the uncertain request cost and explicitly resubmit only selected
tasks. An infrastructure failure outside individual calls can still abort
the batch and delete the incomplete reservation, so this is not a crash-durable
inference journal or an executor sandbox.

Offline CPU tests:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_gpu_legion_fanout.py' -v
```

## Evidence boundary

`/slots` is an admission snapshot. It does not prove available VRAM, model
identity, artifact integrity, sustained throughput or exactly-once execution.
The server remains authoritative after admission. Operators must establish
those properties independently and keep their own durable task and retry
ledger when they require recovery across process or host failures.

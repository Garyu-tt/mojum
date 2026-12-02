# GPU Legion loopback canary R01

`mojum-gpu-canary` sends a fixed harmless prompt to one or more explicitly
supplied OpenAI-compatible endpoints and emits a redacted JSON receipt. It is a
bounded operator diagnostic for model servers that are already running on the
same host.

## Invocation

```sh
mojum-gpu-canary \
  --endpoint http://127.0.0.1:18880/v1/chat/completions \
  --model gpt-oss-20b --samples 2 --parallel 2 --timeout 30
```

Each endpoint must use plain HTTP, the numeric address `127.0.0.1`, an explicit
unprivileged port, and the exact `/v1/chat/completions` path. Redirects and
environment proxies are disabled. The command accepts at most eight unique
endpoints, 64 total requests, 16 worker threads, a 60-second timeout, and
65,536 bytes per response.

The request uses a constant prompt, `temperature=0`, `stream=false`, and at
most 256 output tokens. Generated text and server-reported model identifiers
are omitted from receipts. Failures contain only a bounded exception class and
message.

## Receipt boundary

The receipt counts successful and failed HTTP responses, reported token totals,
latency, and overlapping measured request intervals. It always leaves these
claims false.

- `gpu_compute_concurrency_verified`
- `model_artifact_verified`
- `model_identity_attested`
- `deployment_performed`
- `alt_modified`

HTTP overlap provides transport evidence only. The command does not start a
server, discover GPUs, download artifacts, provision replicas, modify ALT, or
authenticate a model. Pair it with `mojum-gpu-artifact-check` for local artifact
integrity and `mojum-gpu-placement` for an offline placement plan.

Exit code `0` means every request produced a structurally valid response. Exit
code `2` means configuration validation failed or at least one request failed.

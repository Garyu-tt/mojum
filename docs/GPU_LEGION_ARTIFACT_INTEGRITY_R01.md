# Local GPU model artifact integrity

`mojum-gpu-artifact` verifies one local GGUF file against an exact byte count
and lowercase SHA-256 digest supplied by the operator. The command opens the
path with Linux no-follow, close-on-exec and nonblocking descriptor flags,
admits regular files only, checks the `GGUF` magic, streams a bounded digest,
and rejects metadata changes observed during the read.

```sh
mojum-gpu-artifact \
  --file /srv/models/model.gguf \
  --bytes 123456789 \
  --sha256 0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

A successful JSON receipt has schema `mojum.gpu-legion-artifact.v1` and
records the observed digest and byte count. It also explicitly records that no
launch occurred, runtime compatibility was not established, and the source of
the operator's expected values was not authenticated.

The verifier never downloads a model, contacts a registry, probes a GPU,
starts a runtime, benchmarks inference, or changes a service. Obtain the
expected digest and length through an independent trusted channel. Platforms
without the required descriptor flags fail closed.

Exit status is `0` for an exact match and `2` for failed admission or a
mismatch. Failure details are emitted as one JSON object on standard error.

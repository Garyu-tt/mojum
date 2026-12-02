# GENESIS integration R01
Cross-branch migration proof under #1543. Core candidate does not vendor any GENESIS implementation. CI checks out independently proposed plugin #1550 at 5b1ba837969eb8bbafd9714ed46701d23bfec130, verifies exact four Git blob IDs, constructs the bundle from the unchanged ledger source and its adapter, and then loads it through the existing SDK. Legacy is separately pinned for differential comparison. The lock is built from verified candidate bytes in CI, not a signed production release. Tests verify acquisition history, unchanged ledger snapshot, and rejection of a forged revision without advancing the clock. No new feature, real learning, stateful persistence or deployment. Both candidate chains remain unmerged and must be reviewed before release.
## Current candidate smoke (#1559)

From the task branch based on Core `4b11bcf65b762893ea86ce0b50c8b7deb032703a`:

```sh
git fetch origin 2c01544f3271e38a47eac0ca1fcb4ababd285f3b
PYTHONPATH=src python -m unittest discover -s integration_tests -p test_core_genesis_smoke.py -v
```

The test reads GENESIS bundle inputs directly from the pinned Git objects.
Two fresh executors project the same ledger for four ticks. The heartbeat
changes from 60 to 67 on tick 2. The loader also rejects a descriptor with
API major 2 even when its digest matches. The checkpoint case reports a skip
while this Core executor lacks both public checkpoint methods. It exercises
the serialized checkpoint and compares subsequent outputs once both exist.

The portable `mojum-genesis.pyz` added later has a narrower resume contract:
its heartbeat and episode cursors are bound to the exact archive, trace mode,
and any external ledger revision. This demonstrates fresh-process continuation
for those pinned, pure traces only. A matching graph, registry inventory, or
observed prefix is not an executable identity for arbitrary registered Python
handlers; generic Core snapshot and restore remain outside this contract
(#1578).

## Drive a second node with the projected phenotype

From the Core checkout, run:

```sh
git fetch origin 7aa64e26569c621aac117d3d982ec1fe802a8f07
PYTHONPATH=src python examples/run_genesis_heartbeat.py
```

This source example connects the GENESIS phenotype and acquisition ledger to
a local SDK heartbeat adapter. An acquisition at tick k sets the rate for
the interval from k to k+1. Each step lasts 250 ms. At tick 2 the rate rises
from 60 to 67 bpm at phase 500 (half a beat). At tick 3 the phase is 779.
At tick 4 the adapter reports one elapsed beat and phase 58. All five records
are synthetic. The adapter computes phase from integer simulated time and
the ledger, so it needs no mutable per-executor counter.

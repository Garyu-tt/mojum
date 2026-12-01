# GENESIS ledger pilot

The standalone Python package exposes the GENESIS ledger and developmental timeline from the V1 extraction. Both use only the standard library. The Core SDK projection uses the separately pinned provider bundle.

## Install and verify

From this checkout, install into a fresh virtual environment. The distribution provides the same `mojum` import package as the V1 application, so give the standalone package its own environment.

```sh
python -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/python -I -c 'from mojum.genesis import GenomeLedger; from mojum.genesis_timeline import audit_timeline'
```

For the timeline report and its limits, see [the timeline contract](docs/GENESIS_TIMELINE_R01.md). Run the full source suite with `PYTHONPATH=src python -m unittest discover -s tests -v`.

## SDK projection configuration
The `genesis-ledger.project` node requires `config.ledger`, a complete snapshot produced by `GenomeLedger.snapshot()`. The adapter validates the presence and object shape before invoking `from_snapshot`; legacy snapshot validation remains authoritative. Missing or malformed configuration raises GenesisError. The manifest v1 schema cannot express configuration fields; this contract is documented at the adapter boundary without extending the frozen SDK schema. Other configuration keys remain ignored for compatibility. The adapter is a pure projection; the original legacy GENESIS implementation and fixtures remain unchanged. No release is authorized.

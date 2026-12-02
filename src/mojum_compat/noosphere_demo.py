"""Offline standalone Noosphere R0.1 smoke demo using a temporary SQLite file."""

import argparse
import json
import tempfile
from pathlib import Path

from .noosphere import EVENT_SCHEMA, LocalNoosphere


def fixture(i):
    return {
        "schema": EVENT_SCHEMA,
        "event_id": f"fixture-{i:03d}",
        "agent_id": "dante-fixture",
        "topic": "interoception.synthetic",
        "observed_at_ns": i * 100_000_000,
        "recorded_at_ns": i * 100_000_000,
        "valid_from_ns": i * 100_000_000,
        "valid_to_ns": None,
        "visibility": "PUBLIC",
        "source": "mojum.fixture.heartbeat",
        "source_revision": "fixture/1",
        "payload": {"pulse": i % 10 == 0, "tick": i, "classification": "synthetic-not-physiology"},
    }


def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "dante-noosphere.sqlite"
        with LocalNoosphere(db, "dante-fixture") as store:
            for i in range(12):
                store.append(fixture(i), expected_head=store.head())
            anchor = store.head()
            check = store.verify_chain(external_expected_head=anchor)
            dataset = store.dataset(topic="interoception.synthetic", limit=12)
        before = db.read_bytes()
        with LocalNoosphere(db, "dante-fixture", read_only=True) as reopened:
            if (check["count"] != 12 or reopened.count() != 12
                    or reopened.head() != anchor
                    or reopened.verify_chain(external_expected_head=anchor)["count"] != 12
                    or reopened.dataset(topic="interoception.synthetic", limit=12) != dataset):
                raise RuntimeError("Persisted Noosphere fixture disagrees with saved state")
        if db.read_bytes() != before:
            raise RuntimeError("Read-only Noosphere reopen changed journal bytes")
        report = {
            "status": "MOJUM_NOOSPHERE_R01_SYNTHETIC_FIXTURE",
            "persistent_reopen": True,
            "record_count": check["count"],
            "head_sha256": anchor,
            "dataset_sha256": dataset["sha256"],
            "offline": True,
            "neural_model_connected": False,
            "encrypted": False,
            "replicated": False,
        }
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

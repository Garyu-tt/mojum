"""Cross-component CPU-first tests; all data are synthetic fixtures."""

from contextlib import closing, redirect_stdout
import copy
import io
import json
import os
from importlib.resources import files
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mojum_aquarium.aquarium import Aquarium, AquariumError, main
from mojum.genesis import ACQUISITION_SCHEMA
from mojum_compat.noosphere import LocalNoosphere, NoosphereError
from mojum_compat.world_room import Room


DATA = files("mojum_aquarium").joinpath("data")
SEED = json.loads((DATA / "genesis_seed.json").read_text(encoding="utf-8"))
GRAPH = json.loads((DATA / "first_loop.json").read_text(encoding="utf-8"))


def gene_event(eid, tick, now_ns, delta=30):
    return {
        "schema": ACQUISITION_SCHEMA,
        "event_id": eid, "genome_id": SEED["genome_id"],
        "gene": "heartbeat_bpm", "delta": delta,
        "valid_from_tick": tick, "observed_at_ns": 0,
        "recorded_at_ns": now_ns,
        "source": "synthetic-unit-test", "evidence": "not real learning",
    }


class AquariumIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "events.sqlite3"

    def aquarium(self, **kwargs):
        return Aquarium(self.db, SEED, GRAPH, **kwargs)

    def test_one_bootstrap_event_and_real_disk_file(self):
        with self.aquarium() as q:
            self.assertTrue(self.db.is_file())
            self.assertEqual(q.store.count(), 1)
            self.assertEqual(q.checkpoint()["tick"], 0)
        self.assertGreater(self.db.stat().st_size, 0)

    def test_single_step_synchronized_clock_and_world(self):
        with self.aquarium() as q:
            frame = q.step(dx=0.02)
            self.assertEqual(frame["tick"], 0)
            self.assertEqual(frame["time_ns"], 0)
            self.assertEqual(frame["world"]["tick"], 1)
            self.assertEqual(q.world.tick, 1)
            self.assertEqual(q.tick, 1)
            self.assertEqual(frame["interoception"]["observed_at_ns"], 0)
            self.assertEqual(q.store.count(), 2)

    def test_admitted_clock_cannot_change_mid_journal(self):
        dt_ns = 25_000_000
        control_path = self.db.with_name("control.sqlite3")
        with Aquarium(control_path, SEED, GRAPH, dt_ns=dt_ns) as control, \
                self.aquarium(dt_ns=dt_ns) as aquarium:
            self.assertEqual(aquarium.step(), control.step())
            before = aquarium.checkpoint()
            self.assertEqual(aquarium.dt_ns, dt_ns)
            with self.assertRaises(AttributeError):
                aquarium.dt_ns = 50_000_000
            self.assertEqual(aquarium.dt_ns, dt_ns)
            self.assertEqual(aquarium.checkpoint(), before)
            self.assertEqual(aquarium.manifest["dt_ns"], dt_ns)
            acquired = gene_event("clock-acquisition", 1, dt_ns)
            self.assertEqual(aquarium.acquire(acquired), control.acquire(acquired))
            frame = aquarium.step()
            self.assertEqual(frame, control.step())
            self.assertEqual(frame["time_ns"], dt_ns)
            expected = aquarium.checkpoint()
            self.assertEqual(expected, control.checkpoint())
            self.assertEqual(expected["sim_time_ns"], 2 * dt_ns)
            continuation = control.step()
            continued = control.checkpoint()
        with self.aquarium(dt_ns=dt_ns,
                           external_expected_head=expected["journal_head"]) as reopened:
            self.assertEqual(reopened.checkpoint(), expected)
            self.assertEqual(reopened.step(), continuation)
            self.assertEqual(reopened.checkpoint(), continued)

    def test_admitted_runtime_selectors_cannot_change_mid_journal(self):
        options = dict(motor_mode="developmental_fixture",
                       brain_mode="developmental_controller", sensory_mode="toy_probe",
                       temporal_mode="range_guided", neural_mode="shadow",
                       room=Room(4, 4, ((2, 1, .1, 2),)), start=(1.1, 2.1))
        control_path = self.db.with_name("runtime-control.sqlite3")
        changes = {
            "agent_id": "other-synthetic-fixture",
            "room": Room(5, 4), "start": (3.0, 3.0),
            "motor_mode": "scripted", "brain_mode": "placeholder",
            "sensory_mode": "none", "temporal_mode": "none", "neural_mode": "disabled",
        }
        with Aquarium(control_path, SEED, GRAPH, **options) as control, \
                self.aquarium(**options) as aquarium:
            self.assertEqual(aquarium.step(), control.step())
            manifest = aquarium.manifest
            before = aquarium.checkpoint()
            for field, replacement in changes.items():
                original = getattr(control, field)
                self.assertEqual(getattr(aquarium, field), original)
                with self.subTest(field=field), self.assertRaises(AttributeError):
                    setattr(aquarium, field, replacement)
                self.assertEqual(getattr(aquarium, field), original)
            self.assertEqual(aquarium.manifest, manifest)
            self.assertEqual(aquarium.checkpoint(), before)
            self.assertEqual(aquarium.step(), control.step())
            expected = aquarium.checkpoint()
            self.assertEqual(expected, control.checkpoint())
            continuation = control.step()
            continued = control.checkpoint()
        with self.aquarium(**options,
                           external_expected_head=expected["journal_head"]) as reopened:
            self.assertEqual(reopened.checkpoint(), expected)
            self.assertEqual(reopened.step(), continuation)
            self.assertEqual(reopened.checkpoint(), continued)

    def test_real_reopen_and_deterministic_replay(self):
        with self.aquarium() as q:
            for _ in range(42):
                q.step(dx=.025)
            expected = q.checkpoint()
        with self.aquarium() as new:
            self.assertEqual(new.checkpoint(), expected)
            self.assertEqual(new.tick, 42)
            self.assertLessEqual(new.world.x, 2.0)  # swept wall blocks the 41st crossing
            self.assertGreater(new.world.x, 1.9)
            frame = new.step(dx=.025)
            self.assertTrue(frame["world"]["blocked"])
            self.assertEqual(new.world.x, frame["world"]["position"][0])
            self.assertEqual(new.store.count(), 44)
            self.assertEqual(new.store.verify_chain()["count"], 44)

    def test_fresh_rerun_adds_events_not_duplicate_boot(self):
        with self.aquarium() as first:
            for _ in range(5):
                first.step()
        with self.aquarium() as second:
            for _ in range(5):
                second.step()
            self.assertEqual(second.tick, 10)
            self.assertEqual(second.store.count(), 11)

    def test_changes_in_heartbeat_without_external_input(self):
        with self.aquarium() as q:
            pulses = [q.step(dx=0)["interoception"]["heartbeat"]["pulse"] for _ in range(120)]
        self.assertIn(True, pulses)
        self.assertIn(False, pulses)

    def test_brain_is_explicitly_unimplemented(self):
        with self.aquarium() as q:
            frame = q.step()
            self.assertEqual(frame["brain"]["status"], "UNIMPLEMENTED")
            self.assertIsNone(frame["brain"]["action"])
            self.assertEqual(frame["physical_model"], "NONE_FIXTURE_ONLY")

    def test_world_contact_barrier_prevents_tunneling(self):
        with self.aquarium() as q:
            event = q.step(dx=2.0)
            self.assertTrue(event["world"]["blocked"])
            self.assertEqual(event["world"]["position"], [1.0, 2.0])
            self.assertFalse(event["world"]["physical_contact"])

    def test_sim_time_monotone_and_exact(self):
        with self.aquarium() as q:
            times = [q.step(dx=0)["time_ns"] for _ in range(20)]
            self.assertEqual(times, [i * 10_000_000 for i in range(20)])
            self.assertEqual(q.checkpoint()["sim_time_ns"], 200_000_000)

    def test_private_memory_not_in_default_dataset_export(self):
        with self.aquarium() as q:
            q.step()
            normal = q.store.dataset()
            full = q.store.dataset(include_nonpublic=True)
            self.assertEqual(len(normal["projection"]["items"]), 0)
            self.assertEqual(len(full["projection"]["items"]), 2)
            self.assertTrue(all(item["event"]["visibility"] == "PRIVATE" for item in full["projection"]["items"]))

    def test_corrupt_sqlite_event_payload_refused_on_reopen(self):
        with self.aquarium() as q:
            q.step()
        with closing(sqlite3.connect(self.db)) as db:
            with db:
                db.execute("DROP TRIGGER noosphere_no_update")
                db.execute("UPDATE events SET topic='tampered' WHERE seq=2")
        with self.assertRaises(NoosphereError):
            self.aquarium()

    def test_mismatched_seed_rejected_on_reopen(self):
        with self.aquarium() as q: q.step()
        changed = copy.deepcopy(SEED)
        changed["inherited"]["heartbeat_bpm"] = 70
        with self.assertRaises(AquariumError):
            Aquarium(self.db, changed, GRAPH)

    def test_mismatched_room_rejected_on_reopen(self):
        with self.aquarium() as q: q.step()
        with self.assertRaises(AquariumError):
            self.aquarium(room=Room(5, 5))

    def test_mismatched_dt_rejected_on_reopen(self):
        with self.aquarium() as q: q.step()
        with self.assertRaises(AquariumError):
            self.aquarium(dt_ns=20_000_000)

    def test_mismatched_graph_rejected_on_reopen(self):
        with self.aquarium() as q: q.step()
        graph = copy.deepcopy(GRAPH)
        graph["revision"] = "unreviewed"
        with self.assertRaises(AquariumError):
            Aquarium(self.db, SEED, graph)

    def test_valid_acquired_gene_modifies_following_frames_and_survives_reopen(self):
        with self.aquarium() as q:
            q.step(dx=0)
            q.step(dx=0)
            old = q.genome.revision
            updated = q.acquire(gene_event("gain", 2, 20_000_000))
            self.assertNotEqual(updated, old)
            frame = q.step(dx=0)
            self.assertEqual(frame["phenotype"]["parameters"]["heartbeat_bpm"], 90)
            state = q.checkpoint()
            self.assertEqual(q.store.count(), 5)
        with self.aquarium() as restored:
            self.assertEqual(restored.checkpoint(), state)
            self.assertEqual(restored.genome.phenotype(2)["parameters"]["heartbeat_bpm"], 90)
            self.assertEqual(restored.tick, 3)

    def test_later_acquisition_not_applied_to_current_tick(self):
        with self.aquarium() as q:
            q.acquire(gene_event("later", 3, 0, 15))
            early = q.step(dx=0)
            self.assertEqual(early["phenotype"]["parameters"]["heartbeat_bpm"], 60)
            q.step(dx=0)
            q.step(dx=0)
            later = q.step(dx=0)
            self.assertEqual(later["phenotype"]["parameters"]["heartbeat_bpm"], 75)

    def test_acquisition_cannot_retroactively_change_committed_history(self):
        with self.aquarium() as q:
            q.step()
            before = q.store.head()
            with self.assertRaises(AquariumError):
                q.acquire(gene_event("past", 0, 10_000_000))
            self.assertEqual(q.store.head(), before)

    def test_bad_acquisition_does_not_append(self):
        with self.aquarium() as q:
            previous = q.checkpoint()
            bad = gene_event("bad", 0, 0, delta=2000)
            with self.assertRaises(ValueError):
                q.acquire(bad)
            self.assertEqual(q.checkpoint(), previous)

    def test_bad_movement_does_not_advance_or_append(self):
        with self.aquarium() as q:
            before = q.checkpoint()
            for movement in (True, float("nan"), 10**5000):
                with self.assertRaises(AquariumError):
                    q.step(dx=movement)
            self.assertEqual(q.checkpoint(), before)

    def test_two_processes_stale_head_fails_closed(self):
        with self.aquarium() as stale:
            previous = stale.checkpoint()
            output = subprocess.check_output(
                [sys.executable, "-I", "-m", "mojum_aquarium.aquarium", "--db", str(self.db), "--ticks", "1"],
                text=True,
            )
            with self.assertRaises(AquariumError):
                stale.checkpoint()
            with self.assertRaisesRegex(NoosphereError, "stale event head"):
                stale.step()
            with self.assertRaisesRegex(NoosphereError, "stale event head"):
                stale.acquire(gene_event("distinct", 0, 0))
            self.assertEqual(stale.tick, previous["tick"])
            self.assertEqual(stale.world.revision, previous["world_revision"])
            self.assertEqual(stale.genome.revision, previous["genome_revision"])
            self.assertEqual(stale.store.count(), 2)
        with self.aquarium(external_expected_head=json.loads(output)["journal_head"]) as resumed:
            self.assertEqual(resumed.tick, 1)
            self.assertEqual(resumed.step()["tick"], 1)

    def test_acquisition_invalidates_other_writer_at_the_same_tick(self):
        with self.aquarium() as writer, self.aquarium() as stale:
            writer.acquire(gene_event("pulse", 0, 0))
            expected = writer.checkpoint()
            with self.assertRaisesRegex(NoosphereError, "stale event head"):
                stale.step()
            self.assertEqual(stale.tick, 0)
            self.assertEqual(writer.store.count(), 2)
            self.assertEqual(writer.checkpoint(), expected)
        with self.aquarium() as resumed:
            self.assertEqual(resumed.checkpoint(), expected)
            self.assertEqual(resumed.step()["phenotype"]["parameters"]["heartbeat_bpm"], 90)

    def test_anchored_reopen_rejects_write_during_replay(self):
        for stage in ("verify_chain", "iter_events"):
            with self.subTest(stage=stage), self.aquarium() as writer:
                anchor = writer.checkpoint()["journal_head"]
                read = getattr(LocalNoosphere, stage)

                def read_then_advance(store, **kwargs):
                    result = read(store, **kwargs)
                    writer.step()
                    return result

                with patch.object(LocalNoosphere, stage, read_then_advance):
                    with self.assertRaises(AquariumError):
                        with self.aquarium(external_expected_head=anchor):
                            pass
                expected = writer.checkpoint()
                with self.aquarium(external_expected_head=expected["journal_head"]) as resumed:
                    self.assertEqual(resumed.checkpoint(), expected)

    def test_cli_reports_count_for_the_checkpoint_it_sampled(self):
        with self.aquarium() as writer:
            expected = writer.checkpoint()
            checkpoint = Aquarium.checkpoint

            def checkpoint_then_advance(reader):
                result = checkpoint(reader)
                writer.step()
                return result

            argv = ["aquarium", "--db", str(self.db), "--ticks", "0"]
            output = io.StringIO()
            with patch.object(Aquarium, "checkpoint", checkpoint_then_advance):
                with patch.object(sys, "argv", argv), redirect_stdout(output):
                    main()
            report = json.loads(output.getvalue())
            self.assertEqual(report["journal_head"], expected["journal_head"])
            self.assertEqual((report["tick"], report["stored_events"]), (0, 1))
            self.assertEqual(writer.store.count(), 2)

    def test_chain_anchor_detects_divergent_database(self):
        with self.aquarium() as q:
            q.step()
            anchor = q.store.head()
        with self.aquarium(external_expected_head=anchor) as good:
            self.assertEqual(good.tick, 1)
            good.step()
        with self.assertRaises(NoosphereError):
            self.aquarium(external_expected_head=anchor)

    def test_unknown_record_type_rejected_on_reopen(self):
        with self.aquarium() as q:
            q._append_record("unrecognized.topic", "rogue", {}, 0, q.graph_sha256)
        with self.assertRaises(AquariumError):
            self.aquarium()

    def test_checkpoint_not_a_security_signature(self):
        with self.aquarium() as q:
            self.assertEqual(q.checkpoint()["trust"], "checksum_only_not_authenticated")

    def test_event_budget_is_fail_closed_before_appending(self):
        with patch("mojum_aquarium.aquarium.MAX_REPLAY_EVENTS", 2):
            with self.aquarium() as q:
                q.step()  # bootstrap + one frame = exactly two events
                prior = q.checkpoint()
                with self.assertRaises(AquariumError):
                    q.step()
                self.assertEqual(q.checkpoint(), prior)
                self.assertEqual(q.store.count(), 2)

    def test_cli_restarts_same_database(self):
        env = dict(os.environ)
        cmd = [
            sys.executable, "-I", "-m", "mojum_aquarium.aquarium",
            "--db", str(self.db), "--ticks", "5", "--dx", "0.02",
        ]
        first = json.loads(subprocess.check_output(cmd, env=env, text=True))
        second = json.loads(subprocess.check_output(cmd, env=env, text=True))
        self.assertEqual(first["tick"], 5)
        self.assertEqual(second["tick"], 10)
        self.assertEqual(second["stored_events"], 11)


if __name__ == "__main__":
    unittest.main()

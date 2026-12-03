"""Bounded foreground host tests against the current Aquarium ABI."""

from contextlib import closing, redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from importlib.resources import files
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from unittest.mock import patch

from mojum_aquarium.aquarium import Aquarium, V4_MODE
from mojum_aquarium.portable_host import (
    PortableHostError, main as host_main, run_paced, validate_plan,
)


DATA = files("mojum_aquarium").joinpath("data")
SEED = json.loads(DATA.joinpath("genesis_seed.json").read_text(encoding="utf-8"))
GRAPH = json.loads(DATA.joinpath("first_loop.json").read_text(encoding="utf-8"))


class Clock:
    def __init__(self):
        self.now = 0.0
        self.waits = []

    def read(self):
        return self.now

    def sleep(self, delay):
        self.waits.append(delay)
        self.now += delay


class SyntheticRunner:
    motor_mode = "developmental_fixture"
    sensory_mode = "toy_probe"

    def __init__(self, clock, simulated_work=0.0):
        self.clock = clock
        self.simulated_work = simulated_work
        self.starts = []
        self.store = self
        self.motor = object()
        self.sensory_bridge = object()

    def count(self):
        return 1 + len(self.starts)

    def step(self):
        self.starts.append(self.clock.now)
        self.clock.now += self.simulated_work


class PortableHostTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.db = self.root / "private.sqlite3"

    def command(self, *options):
        return [
            sys.executable, "-I", "-m", "mojum_aquarium.portable_host",
            "--db", str(self.db), "--ticks", "4", "--interval-ms", "20",
            *options,
        ]

    def invoke(self, *options):
        return subprocess.run(self.command(*options), cwd=self.db.parent,
                              text=True, capture_output=True,
                              timeout=30)

    def open_aquarium(self, **options):
        return Aquarium(
            self.db, SEED, GRAPH,
            motor_mode="developmental_fixture", sensory_mode="toy_probe",
            temporal_mode="range_guided", **options,
        )

    def open_v4_aquarium(self, sensory_mode="none"):
        return Aquarium(
            self.db, SEED, GRAPH,
            motor_mode=V4_MODE, neural_mode="shadow", sensory_mode=sensory_mode,
        )

    def test_packaged_zip_inputs_support_birth_and_anchored_restart(self):
        archive = self.root / "resources.zip"
        with zipfile.ZipFile(archive, "w") as bundle:
            for name in ("genesis_seed.json", "first_loop.json"):
                bundle.writestr("data/" + name, DATA.joinpath(name).read_bytes())
        args = ["--db", str(self.db), "--ticks", "1"]
        with zipfile.ZipFile(archive) as bundle, patch(
            "mojum_aquarium.portable_host.files", return_value=zipfile.Path(bundle)
        ), redirect_stdout(StringIO()):
            born = host_main(args)
            resumed = host_main([*args, "--expected-head", born["journal_head"]])
        self.assertEqual((born["end_tick"], resumed["end_tick"]), (1, 2))
        self.assertEqual(resumed["journal_events"], 3)

    def test_clock_paces_without_backlog_or_busy_loop(self):
        fake = Clock()
        runner = SyntheticRunner(fake)
        count = run_paced(runner, ticks=4, interval_ms=100,
                          stop_event=threading.Event(),
                          monotonic=fake.read, wait=fake.sleep)
        self.assertEqual(count, 4)
        self.assertEqual([round(x, 4) for x in runner.starts], [0, .1, .2, .3])
        self.assertEqual([round(x, 4) for x in fake.waits], [.1, .1, .1])

        late = Clock()
        slow = SyntheticRunner(late, simulated_work=.24)
        run_paced(slow, ticks=3, interval_ms=100,
                  stop_event=threading.Event(),
                  monotonic=late.read, wait=late.sleep)
        self.assertEqual([round(x, 4) for x in slow.starts], [0, .34, .68])
        self.assertEqual([round(x, 4) for x in late.waits], [.1, .1])

    def test_early_wait_return_never_commits_before_deadline(self):
        fake = Clock()
        runner = SyntheticRunner(fake)
        waits = []

        def wake_early(remaining):
            waits.append(round(remaining, 4))
            fake.now += .025 if len(waits) == 1 else remaining

        committed = run_paced(
            runner, ticks=2, interval_ms=100,
            stop_event=threading.Event(),
            monotonic=fake.read, wait=wake_early,
        )
        self.assertEqual(committed, 2)
        self.assertEqual([round(t, 4) for t in runner.starts], [0, .1])
        self.assertEqual(waits, [.1, .075])

    def test_stop_during_wait_does_not_append_an_extra_tick(self):
        fake = Clock()
        runner = SyntheticRunner(fake)
        stop = threading.Event()

        def interrupt_wait(_remaining):
            fake.now += .025
            stop.set()

        committed = run_paced(
            runner, ticks=3, interval_ms=100,
            stop_event=stop, monotonic=fake.read, wait=interrupt_wait,
        )
        self.assertEqual(committed, 1)
        self.assertEqual([round(t, 4) for t in runner.starts], [0])

    def test_cli_handles_sigterm_during_wait_without_appending_another_tick(self):
        def interrupt_sleep(_delay):
            signal.raise_signal(signal.SIGTERM)

        with (
            patch("mojum_aquarium.portable_host.time.sleep", side_effect=interrupt_sleep) as sleep,
            redirect_stdout(StringIO()),
        ):
            status = host_main([
                "--db", str(self.db), "--ticks", "2", "--interval-ms", "500",
            ])

        self.assertEqual(status["stop_reason"], "signal")
        self.assertEqual(status["committed_ticks"], 1)
        self.assertEqual(sleep.call_count, 1)
        self.assertGreater(sleep.call_args.args[0], 0)
        self.assertLessEqual(sleep.call_args.args[0], .1)
        with self.open_aquarium() as reopened:
            self.assertEqual(reopened.tick, 1)
            self.assertEqual(reopened.checkpoint()["journal_head"], status["journal_head"])

    def test_cancel_before_first_tick_does_not_write_frame(self):
        event = threading.Event()
        event.set()
        with self.open_aquarium() as aquarium:
            count = aquarium.store.count()
            self.assertEqual(run_paced(
                aquarium, ticks=20, interval_ms=1000,
                stop_event=event,
            ), 0)
            self.assertEqual(aquarium.store.count(), count)
            self.assertEqual(aquarium.tick, 0)

    def test_budget_rejection_does_not_append_partial_history(self):
        with self.open_aquarium() as aquarium:
            before = aquarium.checkpoint()
            with patch("mojum_aquarium.portable_host.MAX_REPLAY_EVENTS", 3):
                with self.assertRaisesRegex(PortableHostError, "3-event"):
                    run_paced(aquarium, ticks=3, interval_ms=20,
                              stop_event=threading.Event())
            self.assertEqual(aquarium.checkpoint(), before)
            self.assertEqual(aquarium.store.count(), 1)

    def test_v4_host_accepts_sensorless_bounded_run(self):
        fake = Clock()
        with self.open_v4_aquarium() as aquarium:
            committed = run_paced(
                aquarium, ticks=2, interval_ms=20,
                stop_event=threading.Event(),
                monotonic=fake.read, wait=fake.sleep,
            )
            self.assertEqual(committed, 2)
            self.assertEqual((aquarium.motor_mode, aquarium.sensory_mode),
                             (V4_MODE, "none"))
            self.assertEqual((aquarium.tick, aquarium.store.count()), (2, 3))

    def test_v4_host_accepts_versioned_sensory_bounded_run(self):
        fake = Clock()
        with self.open_v4_aquarium("toy_probe_v2") as aquarium:
            committed = run_paced(
                aquarium, ticks=2, interval_ms=20,
                stop_event=threading.Event(),
                monotonic=fake.read, wait=fake.sleep,
            )
            self.assertEqual(committed, 2)
            self.assertEqual((aquarium.motor_mode, aquarium.sensory_mode),
                             (V4_MODE, "toy_probe_v2"))
            self.assertEqual((aquarium.tick, aquarium.store.count()), (2, 3))

    def test_v4_host_accounts_for_epoch_markers_before_writing(self):
        with self.open_v4_aquarium() as aquarium:
            before = aquarium.checkpoint()
            with patch("mojum_aquarium.aquarium.MAX_REPLAY_EVENTS", 3):
                with self.assertRaisesRegex(PortableHostError, "3-event"):
                    run_paced(
                        aquarium, ticks=3, interval_ms=20,
                        stop_event=threading.Event(),
                    )
            self.assertEqual(aquarium.checkpoint(), before)
            self.assertEqual(aquarium.store.count(), 1)

    def test_v4_pacer_rejects_mismatched_sensor_or_temporal_profile(self):
        for sensory_mode, temporal_mode, message in (
            ("toy_probe", "none", "sensory_mode=none"),
            ("none", "range_guided", "temporal_mode=none"),
        ):
            with self.subTest(sensory_mode=sensory_mode,
                              temporal_mode=temporal_mode):
                fake = Clock()
                runner = SyntheticRunner(fake)
                runner.motor_mode = V4_MODE
                runner.sensory_mode = sensory_mode
                runner.temporal_mode = temporal_mode
                runner.sensory_bridge = object() if sensory_mode != "none" else None
                with self.assertRaisesRegex(PortableHostError, message):
                    run_paced(
                        runner, ticks=1, interval_ms=20,
                        stop_event=threading.Event(),
                        monotonic=fake.read, wait=fake.sleep,
                    )
                self.assertEqual(runner.starts, [])

    def test_strict_plan_typing_and_resource_limits(self):
        for ticks, interval in (
            (0, 100), (1001, 100), (True, 100), ("100", 100),
            (1, 0), (1, 19), (1, 3600001), (1, float("nan")),
            (1, True), (1, "20"),
        ):
            with self.subTest(ticks=ticks, interval=interval):
                with self.assertRaises(PortableHostError):
                    validate_plan(ticks, interval)
        self.assertEqual(validate_plan(1, 20), .02)

    def test_cli_invalid_plan_does_not_birth_an_organism(self):
        for opts in (("--ticks", "0"), ("--ticks", "1001"),
                     ("--interval-ms", "0"), ("--interval-ms", "3600001")):
            with self.subTest(opts=opts):
                run = self.invoke(*opts)
                self.assertNotEqual(run.returncode, 0)
                self.assertFalse(self.db.exists(), run.stdout + run.stderr)

    def test_graph_admission_reports_usage_error_without_touching_journal(self):
        graph = dict(deepcopy(GRAPH), revision="host-graph-preflight-fixture")
        invalid_endpoint = deepcopy(graph)
        invalid_endpoint["edges"][0]["from"]["node"] = "missing"
        invalid_light = deepcopy(graph)
        next(node for node in invalid_light["nodes"]
             if node["kind"] == "world.room")["config"]["light"] = "invalid"
        cases = (
            ("wrong-schema", dict(graph, schema="wrong-schema"),
             "invalid genome or graph input: Unsupported or absent graph schema"),
            ("non-object", [],
             "invalid genome or graph input: Graph v1 requires a native root object"),
            ("unknown-endpoint", invalid_endpoint,
             "invalid genome or graph input: Edge references absent node"),
            ("invalid-execution-config", invalid_light, "graph cannot execute"),
        )
        graph_path = self.root / "graph.json"
        options = ("--graph", str(graph_path))

        def snapshot_files():
            return {path.name: path.read_bytes() for path in self.root.iterdir()}

        def reject_cases(*extra):
            for name, value, diagnostic in cases:
                with self.subTest(case=name, existing=self.db.exists()):
                    graph_path.write_text(json.dumps(value), encoding="utf-8")
                    before = snapshot_files()
                    rejected = self.invoke("--ticks", "1", *options, *extra)
                    self.assertEqual(rejected.returncode, 2, rejected.stderr)
                    self.assertEqual(rejected.stdout, "")
                    self.assertIn(diagnostic, rejected.stderr)
                    self.assertNotIn("Traceback", rejected.stderr)
                    self.assertEqual(snapshot_files(), before)

        reject_cases()
        self.assertFalse(self.db.exists())
        graph_path.write_text(json.dumps(graph), encoding="utf-8")
        started = self.invoke("--ticks", "1", *options)
        self.assertEqual(started.returncode, 0, started.stderr)
        first = json.loads(started.stdout)
        self.assertEqual((first["start_tick"], first["end_tick"], first["journal_events"]), (0, 1, 2))
        anchor = ("--expected-head", first["journal_head"])

        reject_cases(*anchor)
        graph_path.write_text(json.dumps(graph), encoding="utf-8")
        resumed = self.invoke("--ticks", "1", *options, *anchor)
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        continued = json.loads(resumed.stdout)
        self.assertEqual((continued["start_tick"], continued["end_tick"],
                          continued["journal_events"]), (1, 2, 3))

        control = self.invoke("--db", str(self.root / "control.sqlite3"),
                              "--ticks", "2", *options)
        self.assertEqual(control.returncode, 0, control.stderr)
        self.assertEqual(json.loads(control.stdout)["journal_head"], continued["journal_head"])

    def test_existing_journal_missing_events_cannot_restart_as_new(self):
        first = self.invoke("--ticks", "1")
        self.assertEqual(first.returncode, 0, first.stderr)
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("PRAGMA journal_mode=DELETE")
            db.execute("DROP TABLE events")
            db.commit()
        before = self.db.read_bytes()
        rejected = self.invoke("--ticks", "1")
        self.assertEqual(rejected.returncode, 2, rejected.stderr)
        self.assertIn("events table is missing", rejected.stderr)
        self.assertEqual(rejected.stdout, "")
        self.assertEqual(self.db.read_bytes(), before)
        self.assertEqual(set(self.root.iterdir()), {self.db})

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires a named pipe")
    def test_named_pipe_is_rejected_as_a_database_path(self):
        os.mkfifo(self.db)
        rejected = self.invoke("--ticks", "1")
        self.assertEqual(rejected.returncode, 2, rejected.stderr)
        self.assertIn("regular file", rejected.stderr)
        self.assertEqual(rejected.stdout, "")
        self.assertTrue(self.db.is_fifo())
        self.assertEqual(set(self.root.iterdir()), {self.db})

    def test_locked_journal_reports_storage_error_and_resumes(self):
        first = self.invoke("--ticks", "1")
        self.assertEqual(first.returncode, 0, first.stderr)
        before = json.loads(first.stdout)
        anchor = ("--expected-head", before["journal_head"])

        for locking_mode, transaction in (("NORMAL", "IMMEDIATE"), ("EXCLUSIVE", "EXCLUSIVE")):
            with self.subTest(locking_mode=locking_mode):
                with closing(sqlite3.connect(self.db)) as writer:
                    writer.execute(f"PRAGMA locking_mode={locking_mode}")
                    writer.execute(f"BEGIN {transaction}")
                    blocked = self.invoke("--ticks", "1", *anchor)
                self.assertEqual(blocked.returncode, 1, blocked.stderr)
                self.assertEqual(blocked.stdout, "")
                self.assertIn("cannot access --db SQLite journal: database is locked", blocked.stderr)
                self.assertNotIn("Traceback", blocked.stderr)
                with self.open_aquarium() as reopened:
                    self.assertEqual((reopened.tick, reopened.store.count()), (1, 2))
                    self.assertEqual(reopened.checkpoint()["journal_head"], before["journal_head"])

        resumed = self.invoke("--ticks", "1", *anchor)
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        status = json.loads(resumed.stdout)
        self.assertEqual((status["start_tick"], status["end_tick"], status["journal_events"]), (1, 2, 3))

    def test_storage_failure_during_pacing_preserves_committed_prefix(self):
        def finish_one_tick_then_fail(aquarium, **_options):
            aquarium.step()
            raise sqlite3.OperationalError("database is locked")

        output, errors = StringIO(), StringIO()
        args = ["--db", str(self.db), "--ticks", "2", "--interval-ms", "20"]
        with (
            patch("mojum_aquarium.portable_host.run_paced", side_effect=finish_one_tick_then_fail),
            redirect_stdout(output), redirect_stderr(errors), self.assertRaises(SystemExit) as failure,
        ):
            host_main(args)
        self.assertEqual(failure.exception.code, 1)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("cannot access --db SQLite journal: database is locked", errors.getvalue())
        with self.open_aquarium() as reopened:
            self.assertEqual((reopened.tick, reopened.store.count()), (1, 2))
            prefix = reopened.checkpoint()
        resumed = self.invoke("--ticks", "1", "--expected-head", prefix["journal_head"])
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        status = json.loads(resumed.stdout)
        self.assertEqual((status["start_tick"], status["end_tick"], status["journal_events"]), (1, 2, 3))

    def test_real_cli_restart_replays_same_journal_and_keeps_private_stdout(self):
        first = self.invoke()
        self.assertEqual(first.returncode, 0, first.stderr)
        one = json.loads(first.stdout)
        self.assertEqual(one["start_tick"], 0)
        self.assertEqual(one["end_tick"], 4)
        self.assertEqual(one["committed_ticks"], 4)
        self.assertEqual(one["journal_events"], 5)
        self.assertEqual(one["stop_reason"], "completed")
        self.assertNotIn("measured_contact", first.stdout)
        self.assertNotIn("genome", first.stdout)
        self.assertNotIn("neural_state", first.stdout)
        self.assertEqual(one["classification"],
                         "PRIVATE_SYNTHETIC_FOREGROUND_NOT_FULL_BRAIN")
        with self.open_aquarium() as reopened:
            self.assertEqual(reopened.tick, 4)
            self.assertGreaterEqual(reopened.contact_model.snapshot()["updates"], 1)
            head = reopened.checkpoint()["journal_head"]
        second = self.invoke()
        self.assertEqual(second.returncode, 0, second.stderr)
        two = json.loads(second.stdout)
        self.assertEqual(two["start_tick"], 4)
        self.assertEqual(two["end_tick"], 8)
        self.assertEqual(two["journal_events"], 9)
        self.assertNotEqual(two["journal_head"], head)
        with self.open_aquarium() as reopened:
            self.assertEqual(reopened.tick, 8)
            self.assertEqual(reopened.checkpoint()["journal_head"],
                             two["journal_head"])

    def test_cli_uses_custom_genome_identity_on_birth_and_anchored_restart(self):
        agent_id = "dante-foreground-fixture"
        seed_path = self.root / "genesis.json"
        seed_path.write_text(
            json.dumps(dict(SEED, genome_id=agent_id)), encoding="utf-8",
        )
        genome_options = ("--genome", str(seed_path))

        first = self.invoke(*genome_options)
        self.assertEqual(first.returncode, 0, first.stderr)
        born = json.loads(first.stdout)
        self.assertEqual(born["agent_id"], agent_id)
        self.assertEqual((born["start_tick"], born["end_tick"],
                          born["journal_events"]), (0, 4, 5))
        anchor_options = ("--expected-head", born["journal_head"])

        before = self.db.read_bytes()
        wrong_genome = self.invoke(*anchor_options)
        self.assertEqual(wrong_genome.returncode, 2)
        self.assertIn("agent owner does not match", wrong_genome.stderr)
        self.assertEqual(wrong_genome.stdout, "")
        self.assertEqual(self.db.read_bytes(), before)

        second = self.invoke(*genome_options, *anchor_options)
        self.assertEqual(second.returncode, 0, second.stderr)
        resumed = json.loads(second.stdout)
        self.assertEqual(resumed["agent_id"], agent_id)
        self.assertEqual((resumed["start_tick"], resumed["end_tick"],
                          resumed["journal_events"]), (4, 8, 9))
        self.assertNotEqual(resumed["journal_head"], born["journal_head"])

    def test_wrong_mode_or_head_refuses_extra_events(self):
        self.assertEqual(self.invoke().returncode, 0)
        with self.open_aquarium() as q:
            initial_head = q.checkpoint()["journal_head"]
            initial_events = q.store.count()
        for opts in (
            ("--temporal-mode", "none"),
            ("--expected-head", "0" * 64),
        ):
            with self.subTest(opts=opts):
                process = self.invoke(*opts)
                self.assertNotEqual(process.returncode, 0)
                self.assertEqual(process.stdout, "")
                with self.open_aquarium() as q:
                    self.assertEqual(q.store.count(), initial_events)
                    self.assertEqual(q.checkpoint()["journal_head"], initial_head)

    def test_explicit_controller_cli_pins_mode_and_replays(self):
        first = self.invoke("--brain-mode", "developmental_controller")
        self.assertEqual(first.returncode, 0, first.stderr)
        result = json.loads(first.stdout)
        self.assertEqual(result["brain_mode"], "developmental_controller")
        with self.open_aquarium(brain_mode="developmental_controller") as aquarium:
            self.assertEqual(aquarium.tick, 4)
            frame = aquarium.store.dataset(include_nonpublic=True, limit=10)["projection"]["items"][-1]["event"]["payload"]
            self.assertEqual(frame["brain"]["status"], "SYNTHETIC_DEVELOPMENTAL_CONTROLLER")
            first_head = aquarium.checkpoint()["journal_head"]
        wrong_mode = self.invoke()
        self.assertNotEqual(wrong_mode.returncode, 0)
        self.assertEqual(wrong_mode.stdout, "")
        with self.open_aquarium(brain_mode="developmental_controller") as aquarium:
            self.assertEqual(aquarium.tick, 4)
            self.assertEqual(aquarium.checkpoint()["journal_head"], first_head)
        second = self.invoke("--brain-mode", "developmental_controller")
        self.assertEqual(second.returncode, 0, second.stderr)
        resumed = json.loads(second.stdout)
        self.assertEqual(resumed["start_tick"], 4)
        self.assertEqual(resumed["end_tick"], 8)
        with self.open_aquarium(brain_mode="developmental_controller") as aquarium:
            self.assertEqual(aquarium.tick, 8)
            self.assertEqual(aquarium.checkpoint()["journal_head"], resumed["journal_head"])
            self.assertNotEqual(aquarium.checkpoint()["journal_head"], first_head)

    def test_real_cli_can_start_opt_in_v4_host(self):
        options = (
            "--motor-mode", V4_MODE,
            "--sensory-mode", "none",
            "--temporal-mode", "none",
        )
        first = self.invoke(*options)
        self.assertEqual(first.returncode, 0, first.stderr)
        result = json.loads(first.stdout)
        self.assertEqual(result["motor_mode"], V4_MODE)
        self.assertEqual(result["sensory_mode"], "none")
        self.assertEqual((result["end_tick"], result["journal_events"]), (4, 5))
        with self.open_v4_aquarium() as aquarium:
            self.assertEqual((aquarium.tick, aquarium.store.count()), (4, 5))
        second = self.invoke(*options)
        self.assertEqual(second.returncode, 0, second.stderr)
        resumed = json.loads(second.stdout)
        self.assertEqual((resumed["start_tick"], resumed["end_tick"]), (4, 8))
        self.assertEqual(resumed["journal_events"], 9)

    def test_real_cli_can_start_opt_in_v4_versioned_sensory_host(self):
        options = (
            "--motor-mode", V4_MODE,
            "--sensory-mode", "toy_probe_v2",
            "--temporal-mode", "none",
        )
        first = self.invoke(*options)
        self.assertEqual(first.returncode, 0, first.stderr)
        result = json.loads(first.stdout)
        self.assertEqual(result["motor_mode"], V4_MODE)
        self.assertEqual(result["sensory_mode"], "toy_probe_v2")
        self.assertEqual((result["end_tick"], result["journal_events"]), (4, 5))
        with self.open_v4_aquarium("toy_probe_v2") as aquarium:
            self.assertEqual((aquarium.tick, aquarium.store.count()), (4, 5))

    def test_v4_cli_rejects_implicit_sensory_or_temporal_modes_before_birth(self):
        for options in (
            ("--motor-mode", V4_MODE),
            ("--motor-mode", V4_MODE, "--sensory-mode", "none"),
        ):
            with self.subTest(options=options):
                run = self.invoke(*options)
                self.assertNotEqual(run.returncode, 0)
                self.assertEqual(run.stdout, "")
                self.assertFalse(self.db.exists(), run.stderr)

    def test_v4_cli_rejects_incompatible_profile_before_birth(self):
        for options in (
            ("--motor-mode", V4_MODE),
            ("--motor-mode", V4_MODE, "--sensory-mode", "none"),
            ("--motor-mode", "developmental_fixture", "--sensory-mode", "none",
             "--temporal-mode", "none"),
            ("--motor-mode", V4_MODE, "--sensory-mode", "none",
             "--temporal-mode", "none", "--brain-mode", "developmental_controller"),
        ):
            with self.subTest(options=options):
                run = self.invoke(*options)
                self.assertNotEqual(run.returncode, 0)
                self.assertEqual(run.stdout, "")
                self.assertFalse(self.db.exists(), run.stdout + run.stderr)

    def test_custom_virtual_clock_is_pinned_across_anchored_restart(self):
        first = self.invoke("--ticks", "2", "--dt-ns", "25000000")
        self.assertEqual(first.returncode, 0, first.stderr)
        status = json.loads(first.stdout)
        self.assertEqual((status["end_tick"], status["virtual_dt_ns"]), (2, 25_000_000))
        with Aquarium(self.db, SEED, GRAPH, motor_mode="developmental_fixture",
                      sensory_mode="toy_probe", temporal_mode="range_guided", dt_ns=25_000_000) as a:
            self.assertEqual(a.checkpoint()["journal_head"], status["journal_head"])
        wrong = self.invoke("--ticks", "1", "--expected-head", status["journal_head"])
        self.assertEqual(wrong.returncode, 2, wrong.stderr)
        self.assertEqual(wrong.stdout, "")
        later = self.invoke("--ticks", "1", "--dt-ns", "25000000", "--expected-head", status["journal_head"])
        self.assertEqual(later.returncode, 0, later.stderr)
        self.assertEqual((json.loads(later.stdout)["start_tick"], json.loads(later.stdout)["end_tick"]), (2, 3))

    def test_default_host_stdout_contract_is_unchanged(self):
        run = subprocess.run(
            [sys.executable, "-I", "-m", "mojum_aquarium.portable_host",
             "--db", str(self.db), "--ticks", "2", "--interval-ms", "20",
             "--neural-mode", "disabled"],
            cwd=self.db.parent, text=True, capture_output=True, timeout=30,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        status = json.loads(run.stdout)
        self.assertEqual(status["schema"], "mojum.portable-host.run/2")
        self.assertNotIn("motor_mode", status)
        self.assertNotIn("sensory_mode", status)
        self.assertEqual(status["journal_events"], 3)

    @unittest.skipUnless(os.name == "posix" and hasattr(signal, "SIGTERM"),
                         "POSIX process signal required")
    def test_sigterm_stops_between_commits_and_reopens_exactly(self):
        command = [
            sys.executable, "-I", "-m", "mojum_aquarium.portable_host", "--db", str(self.db),
            "--ticks", "500", "--interval-ms", "1000",
        ]
        process = subprocess.Popen(command, cwd=self.db.parent,                                    stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 8
            found = False
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    break
                if self.db.exists():
                    try:
                        uri = self.db.resolve().as_uri() + "?mode=ro"
                        with closing(sqlite3.connect(uri, uri=True)) as db:
                            if db.execute("SELECT COUNT(*) FROM events").fetchone()[0] >= 2:
                                found = True
                                break
                    except sqlite3.DatabaseError:
                        pass
                time.sleep(.02)
            self.assertTrue(found, "portable host failed to commit first tick")
            process.send_signal(signal.SIGTERM)
            stdout, stderr = process.communicate(timeout=8)
            self.assertEqual(process.returncode, 0, stderr)
            result = json.loads(stdout)
            self.assertEqual(result["stop_reason"], "signal")
            self.assertGreaterEqual(result["committed_ticks"], 1)
            self.assertLess(result["committed_ticks"], 500)
            with self.open_aquarium() as q:
                self.assertEqual(q.tick, result["end_tick"])
                self.assertEqual(q.store.count(), result["journal_events"])
                self.assertEqual(q.checkpoint()["journal_head"],
                                 result["journal_head"])
            again = self.invoke()
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertEqual(json.loads(again.stdout)["start_tick"],
                             result["end_tick"])
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=5)


if __name__ == "__main__":
    unittest.main()

"""Bounded CPU-first foreground host for the canonical synthetic Aquarium.

The host is deliberately small: the Aquarium remains the only owner of the
organism state and commits each tick to its PRIVATE SQLite journal.  This
module supplies wall-clock pacing and clean stop handling around the existing
bounded sensorimotor fixtures.  It is not a service manager, a physical device
adapter, a neural brain, or a 24/7 execution guarantee.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
from importlib.resources import files
from pathlib import Path
import signal
import sqlite3
import time

from .aquarium import Aquarium, AquariumError, V4_MODE
from .aquarium import MAX_REPLAY_EVENTS as AQUARIUM_REPLAY_EVENTS
from .aquarium import MAX_MOTOR_REPLAY_EVENTS as MAX_REPLAY_EVENTS
from mojum_core.graph import load_graph
from mojum_core.graph import validate as validate_graph
from .cli_seed import load_seed_file
from mojum_compat.legacy_sim import PORTS
from mojum_compat.noosphere import NoosphereError
from .room_draft_runtime import load_runtime_room
from .room_spec import RoomSpecError
from .sensory_play import ToyScene


SCHEMA = "mojum.portable-host.run/2"
MIN_INTERVAL_MS = 20
MAX_INTERVAL_MS = 60 * 60 * 1000
MAX_TICKS = 1000


class PortableHostError(ValueError):
    """Invalid host plan or unsupported Aquarium mode."""


class _SignalStop:
    """Stop flag shared by the foreground loop and its Python signal handler."""

    def __init__(self):
        self._requested = False

    def set(self):
        # A signal can interrupt the main thread while it holds a wait lock.
        self._requested = True

    def is_set(self):
        return self._requested

    def wait(self, timeout):
        # Sleep may resume after a signal handler returns. Bound each sleep so
        # run_paced rechecks the flag promptly even for long pacing intervals.
        time.sleep(min(timeout, 0.1))


def validate_plan(ticks, interval_ms):
    """Validate resource bounds before opening or creating a journal."""
    if type(ticks) is not int or not 1 <= ticks <= MAX_TICKS:
        raise PortableHostError("ticks must be an integer in 1..1000")
    if type(interval_ms) is not int or not MIN_INTERVAL_MS <= interval_ms <= MAX_INTERVAL_MS:
        raise PortableHostError("interval_ms must be an integer in 20..3600000")
    return interval_ms / 1000.0


def _require_sensorimotor_fixture(aquarium):
    """Reject an unsupported or under-specified foreground profile."""
    motor_mode = getattr(aquarium, "motor_mode", None)
    if motor_mode not in ("developmental_fixture", V4_MODE):
        raise PortableHostError(
            "portable host requires a supported internal motor mode"
        )
    if getattr(aquarium, "motor", None) is None:
        raise PortableHostError("developmental motor controller is unavailable")
    if motor_mode == V4_MODE:
        sensory_mode = getattr(aquarium, "sensory_mode", None)
        bridge = getattr(aquarium, "sensory_bridge", None)
        if (sensory_mode not in ("none", "toy_probe_v2")
                or (sensory_mode == "none") != (bridge is None)
                or getattr(aquarium, "temporal_mode", None) != "none"):
            raise PortableHostError(
                "local_cell_v4 portable host requires sensory_mode=none or toy_probe_v2, "
                "with temporal_mode=none"
            )
        return
    if getattr(aquarium, "sensory_bridge", None) is None:
        raise PortableHostError("portable host requires sensory_mode=toy_probe")


@contextmanager
def termination_signals(stop_event):
    """Request a stop between ticks and restore process-global handlers."""
    previous = {}

    def request_stop(_signum, _frame):
        stop_event.set()

    # Registration can fail after a previous signal was installed. Keep the
    # installation loop inside the cleanup guard so partial changes are always
    # rolled back before returning an error to the caller.
    try:
        for name in ("SIGINT", "SIGTERM"):
            signum = getattr(signal, name, None)
            if signum is None:
                continue
            try:
                handler = signal.getsignal(signum)
                signal.signal(signum, request_stop)
            except ValueError as exc:
                raise PortableHostError("signal handlers require the main thread") from exc
            # Only restore signals whose temporary handler was installed.
            previous[signum] = handler
        yield
    finally:
        # Reverse installation order, including if the body raises.
        for signum, handler in reversed(tuple(previous.items())):
            signal.signal(signum, handler)


def run_paced(aquarium, *, ticks, interval_ms, stop_event,
              monotonic=None, wait=None):
    """Run at most ``ticks`` committed steps without catch-up bursts.

    ``interval_ms`` controls wall time only; Aquarium's virtual ``dt_ns`` is
    unchanged.  The clock is checked after every interruptible wait, so a
    spurious/early wake cannot authorize an early journal append.  A stop
    signal is observed before the next tick, while a tick already in progress
    is allowed to finish its SQLite CAS append.
    """
    interval_s = validate_plan(ticks, interval_ms)
    if stop_event is None or not callable(getattr(stop_event, "is_set", None)):
        raise PortableHostError("stop_event must support is_set()")
    if not callable(getattr(stop_event, "wait", None)):
        raise PortableHostError("stop_event must support wait(timeout)")
    _require_sensorimotor_fixture(aquarium)
    is_v4 = getattr(aquarium, "motor_mode", None) == V4_MODE
    if is_v4:
        try:
            events_needed = aquarium.required_events_for_steps(ticks)
        except AquariumError as exc:
            raise PortableHostError(str(exc)) from exc
        configured_budget = getattr(
            aquarium, "journal_event_budget", AQUARIUM_REPLAY_EVENTS
        )
        event_budget = min(AQUARIUM_REPLAY_EVENTS, configured_budget)
    else:
        events_needed = ticks
        event_budget = MAX_REPLAY_EVENTS
    if aquarium.store.count() + events_needed > event_budget:
        raise PortableHostError(
            f"requested ticks exceed fixed {event_budget}-event replay budget; "
            "use a smaller bounded run"
        )

    clock = time.monotonic if monotonic is None else monotonic
    sleep_interruptible = stop_event.wait if wait is None else wait
    deadline = clock()
    completed = 0
    while completed < ticks and not stop_event.is_set():
        while not stop_event.is_set():
            remaining = deadline - clock()
            if remaining <= 0:
                break
            sleep_interruptible(remaining)
        if stop_event.is_set():
            break

        # No external dx/dy is injected.  The developmental controller derives
        # the virtual intent from previously committed measured outcomes.
        aquarium.step()
        completed += 1
        # Delayed scheduling must not produce a burst of imaginary catch-up
        # ticks after the process wakes.
        deadline = max(deadline + interval_s, clock() + interval_s)
    return completed


def _load_inputs(genome_path, graph_path):
    try:
        seed = load_seed_file(genome_path)
        graph = load_graph(graph_path)
        validate_graph(graph, ports=PORTS)
    except (OSError, ValueError, RecursionError) as exc:
        raise PortableHostError(f"invalid genome or graph input: {exc}") from exc
    return seed, graph


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Mojum bounded CPU-only local Aquarium host"
    )
    packaged = files(__package__).joinpath("data")
    parser.add_argument("--db", type=Path, required=True,
                        help="PRIVATE local SQLite path; no network access")
    parser.add_argument("--genome", type=Path,
                        default=packaged.joinpath("genesis_seed.json"))
    parser.add_argument("--graph", type=Path,
                        default=packaged.joinpath("first_loop.json"))
    parser.add_argument("--dt-ns", type=int, default=10_000_000,
                        help="virtual timestep in nanoseconds, fixed at journal creation")
    parser.add_argument("--ticks", type=int, default=120,
                        help="bounded 1..1000-tick foreground session")
    parser.add_argument("--interval-ms", type=int, default=1000,
                        help="wall-clock delay 20..3600000 ms, not virtual dt")
    parser.add_argument("--neural-mode", choices=("shadow", "disabled"),
                        default="shadow")
    parser.add_argument("--brain-mode", choices=("placeholder", "developmental_controller"),
                        default="placeholder",
                        help="opt-in synthetic controller; placeholder is the legacy default")
    parser.add_argument("--motor-mode", choices=("developmental_fixture", V4_MODE),
                        default="developmental_fixture",
                        help="opt-in synthetic motor policy")
    parser.add_argument("--sensory-mode", choices=("toy_probe", "toy_probe_v2", "none"),
                        default="toy_probe",
                        help="synthetic sensory policy; v4 accepts none or toy_probe_v2")
    parser.add_argument("--temporal-mode", choices=("none", "range_guided"),
                        default="range_guided",
                        help="whether measured range outcomes guide later actions")
    parser.add_argument("--room-file", type=Path,
                        help="optional strict offline point-room draft; pinned on restart")
    parser.add_argument("--expected-head",
                        help="optional independently pinned journal head SHA-256")
    args = parser.parse_args(argv)
    try:
        validate_plan(args.ticks, args.interval_ms)
        seed, graph = _load_inputs(args.genome, args.graph)
    except PortableHostError as exc:
        parser.error(str(exc))
    if args.motor_mode == V4_MODE:
        if (args.sensory_mode not in ("none", "toy_probe_v2")
                or args.temporal_mode != "none"):
            parser.error(
                "local_cell_v4 requires --sensory-mode none or toy_probe_v2 and "
                "--temporal-mode none"
            )
        if args.brain_mode != "placeholder":
            parser.error("local_cell_v4 requires --brain-mode placeholder")
    elif args.sensory_mode == "none":
        parser.error(
            "developmental_fixture requires --sensory-mode toy_probe or toy_probe_v2"
        )
    elif args.temporal_mode == "range_guided" and args.sensory_mode != "toy_probe":
        parser.error("--temporal-mode range_guided requires --sensory-mode toy_probe")

    # Run the same admission path as the Aquarium CLI *before* opening the
    # PRIVATE journal. Legacy local-cell policies pin exact built-in geometry.
    room_options = {}
    if args.room_file is not None:
        if args.motor_mode == V4_MODE:
            parser.error("--room-file is unsupported for local_cell_v4 compatibility journals")
        try:
            room, start = load_runtime_room(args.room_file)
        except RoomSpecError as exc:
            parser.error(f"invalid --room-file: {exc}")
        # Room drafts contain geometry, not virtual toy definitions. Supply a
        # dimension-matched empty scene instead of silently adding the fixed
        # 4x4 built-in toys (which may lie inside authored walls).
        room_options = {
            "room": room, "start": start,
            "sensory_scene": ToyScene(width=room.width, height=room.height, toys=()),
        }

    stopped = _SignalStop()
    started = time.monotonic()
    with termination_signals(stopped):
        try:
            with Aquarium(
                args.db, seed, graph, agent_id=seed["genome_id"],
                neural_mode=args.neural_mode,
                motor_mode=args.motor_mode,
                brain_mode=args.brain_mode,
                sensory_mode=args.sensory_mode,
                temporal_mode=args.temporal_mode,
                dt_ns=args.dt_ns, external_expected_head=args.expected_head,
                **room_options,
            ) as aquarium:
                begin_tick = aquarium.tick
                committed = run_paced(
                    aquarium, ticks=args.ticks, interval_ms=args.interval_ms,
                    stop_event=stopped,
                )
                checkpoint = aquarium.checkpoint()
                status = {
                    "schema": SCHEMA,
                    "agent_id": aquarium.agent_id,
                    "start_tick": begin_tick,
                    "end_tick": aquarium.tick,
                    "committed_ticks": committed,
                    "journal_head": checkpoint["journal_head"],
                    # Bind the count to this process's verified/committed
                    # prefix; another WAL writer may append after checkpoint.
                    "journal_events": aquarium.stored_events,
                    "virtual_dt_ns": aquarium.dt_ns,
                    "wall_interval_ms": args.interval_ms,
                    "brain_mode": args.brain_mode,
                    "temporal_mode": args.temporal_mode,
                    "wall_elapsed_seconds": round(time.monotonic() - started, 3),
                    "stop_reason": "signal" if stopped.is_set() else "completed",
                    "classification": "PRIVATE_SYNTHETIC_FOREGROUND_NOT_FULL_BRAIN",
                    "journal_trust": "checksum_only_not_authenticated",
                }
                if args.motor_mode == V4_MODE:
                    # Keep the legacy run/2 stdout contract byte-compatible;
                    # only the explicit v4 profile gets versioned fields.
                    status.update({
                        "schema": "mojum.portable-host.run/3",
                        "motor_mode": aquarium.motor_mode,
                        "sensory_mode": aquarium.sensory_mode,
                    })
        except (AquariumError, NoosphereError, PortableHostError, sqlite3.OperationalError) as exc:
            storage_error = exc.__cause__ if isinstance(exc, NoosphereError) else exc
            if isinstance(storage_error, sqlite3.OperationalError):
                parser.exit(1, f"{parser.prog}: cannot access --db SQLite journal: {storage_error}\n")
            parser.error(str(exc))
    # Stdout contains metadata only, never private frames, genome, sensor
    # measurements or learner state.
    # Escape Unicode so a legacy redirected console can report committed ticks
    # and the resume anchor even when it cannot encode the organism ID.
    print(json.dumps(status, sort_keys=True, allow_nan=False))
    return status


def cli():
    """Run the console command without returning status metadata to sys.exit."""
    main()


if __name__ == "__main__":
    cli()

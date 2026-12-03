"""Standalone CPU-only numeric sensory curiosity journal and local CLI.

This isolated synthetic point-room fixture uses the same bounded numeric
sensing and contact associations as Aquarium. Its existing wire format
and private deterministic journal replay remain separate from that runtime.
"""

from __future__ import annotations

from contextlib import closing
import argparse
import copy
import json
import sqlite3
from importlib.resources import as_file, files
from pathlib import Path

from mojum_core.executor import detached
from mojum_core.graph import GraphError, load_graph, validate as validate_graph
from mojum_compat.fixture_tick import evaluate_fixture_tick
from mojum_compat.legacy_sim import PORTS, canonical, digest
from mojum_compat.noosphere import (
    EMPTY_HEAD, EVENT_SCHEMA, LocalNoosphere, NoosphereError, _read_first_event,
)
from mojum_compat.world_room import advance, initial_state
from .cli_storage import journal_is_locked
from .sensory_play import (
    ContactAssociations, CuriosityError, DEFAULT_TOYS, MAX_CUES, MAX_EVENTS,
    MODEL_SCHEMA, SENSE_SCHEMA, Toy, ToyScene,
)


SCHEMA = "mojum.sensory-curiosity.frame/1"
ACTIONS = ("rest", "x+", "x-", "y+", "y-", "probe")
SEED = 2029


class SensoryPlay:
    """Synthetic object discovery with private committed and replayed events."""

    def __init__(self, db_path, graph, *, scene=None, start=(1.0, 2.0),
                 agent_id="dante-sensory-fixture-001", rng_seed=SEED,
                 dt_ns=10_000_000):
        if not isinstance(agent_id, str) or not agent_id.strip():
            raise CuriosityError("invalid agent")
        if type(rng_seed) is not int or not 0 <= rng_seed < 2**32:
            raise CuriosityError("invalid exploration seed")
        if type(dt_ns) is not int or not 1000 <= dt_ns <= 1_000_000_000:
            raise CuriosityError("invalid virtual clock")
        validate_graph(graph, ports=PORTS)
        self._graph = detached(graph)
        validate_graph(self._graph, ports=PORTS)
        kinds = {n["kind"]: n["id"] for n in self._graph["nodes"]}
        if "sensory.interoception" not in kinds:
            raise CuriosityError("heartbeat sensory graph required")
        self.graph_hash = digest(self._graph)
        self.sensory_id = kinds["sensory.interoception"]
        self.scene = scene if scene is not None else ToyScene()
        if not isinstance(self.scene, ToyScene) or len(start) != 2:
            raise CuriosityError("invalid scene or initial position")
        self.start = tuple(float(x) for x in start)
        self.world = initial_state(self.scene.room, *self.start)
        self.agent_id = agent_id
        self._dt_ns = dt_ns
        self.model = ContactAssociations()
        self.rng = rng_seed
        self.tick = 0
        self._manifest = {
            "schema": SCHEMA, "agent_id": self.agent_id,
            "graph_sha256": self.graph_hash, "scene": self.scene.manifest(),
            "start": list(self.start), "dt_ns": dt_ns, "rng_seed": rng_seed,
            "model_schema": MODEL_SCHEMA,
            "scope": "synthetic_near_field_motor_and_contact_only",
            "goal": None, "imported_object_knowledge": None,
        }
        # Existing files are history, not an invitation to create or repair
        # SQLite metadata. Inspect before the first writable connection.
        existing = Path(db_path)
        first = _read_first_event(db_path, self.agent_id)
        if existing.exists() or existing.is_symlink():
            if first is None:
                raise CuriosityError("existing sensory journal lacks bootstrap")
            expected = self._event("sensory.bootstrap", "sensory-bootstrap", self._manifest, 0)
            if canonical(first) != canonical(expected):
                raise CuriosityError("incompatible sensory play bootstrap")
        # A new bootstrap is authorized only at the empty head. Existing
        # sessions adopt the verified replay head, never a later writable read.
        self._committed_head = EMPTY_HEAD
        self.store = LocalNoosphere(db_path, self.agent_id)
        try:
            if self.store.count() == 0:
                self._append("sensory.bootstrap", "sensory-bootstrap", self._manifest, 0)
            self._replay()
        except BaseException:
            self.store.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    @property
    def manifest(self):
        """Return a detached view of the journal bootstrap manifest."""
        return copy.deepcopy(self._manifest)

    @property
    def graph(self):
        """Return a detached view of the graph pinned to this journal."""
        return copy.deepcopy(self._graph)

    def close(self):
        self.store.close()

    def _event(self, topic, eid, payload, clock_ns):
        return {
            "schema": EVENT_SCHEMA, "event_id": eid, "agent_id": self.agent_id,
            "topic": topic, "observed_at_ns": clock_ns, "recorded_at_ns": clock_ns,
            "valid_from_ns": clock_ns, "valid_to_ns": None,
            "visibility": "PRIVATE", "source": "mojum.sensory-play.fixture",
            "source_revision": SCHEMA, "payload": payload,
        }

    @property
    def dt_ns(self):
        """Virtual tick duration committed in the journal bootstrap."""
        return self._dt_ns

    def _append(self, topic, eid, payload, clock_ns):
        if self.store.count() >= MAX_EVENTS:
            raise CuriosityError("synthetic sensory journal budget exhausted")
        new_head = self.store.append(self._event(topic, eid, payload, clock_ns),
                                     expected_head=self._committed_head)
        self._committed_head = new_head

    def _calculate(self):
        heartbeat = evaluate_fixture_tick(
            self._graph, self.tick, self.dt_ns,
        )[self.sensory_id]["sensory"]
        if heartbeat["observed_at_ns"] != self.tick * self.dt_ns:
            raise CuriosityError("inconsistent virtual heartbeat")
        sense = self.scene.sense(self.world)
        clone = ContactAssociations.from_snapshot(self.model.snapshot())
        prediction = clone.predict(sense)
        next_rng = (1664525 * self.rng + 1013904223) & 0xffffffff
        # Basic innate exploration repertoire, not a target-conditioned planner.
        options = ACTIONS if sense["visible"] else ACTIONS[:-1]
        action = options[next_rng % len(options)]
        amount = 0.02 if heartbeat["heartbeat"]["pulse"] else 0.04
        dx = amount if action == "x+" else -amount if action == "x-" else 0.0
        dy = amount if action == "y+" else -amount if action == "y-" else 0.0
        updated, world = advance(
            self.scene.room, self.world, tick=self.tick + 1,
            dx=dx, dy=dy, expected_revision=self.world.revision,
        )
        touch = self.scene.probe(self.world, sense) if action == "probe" else None
        learned = clone.learn(sense, touch, prediction) if touch is not None else {
            "learned": False, "observed_deflection": None,
            "prediction_error": None,
            "new_prediction": prediction["predicted_deflection"],
            "evidence_count": prediction["observations"],
            "updates": clone.updates,
            "status": "not_probed",
        }
        payload = {
            "schema": SCHEMA, "tick": self.tick,
            "synthetic_heartbeat": heartbeat,
            "sensor": sense,
            "experiment": {
                "action": action, "dx": dx, "dy": dy,
                "motor_command": None, "capability": "SYNTHETIC_POINT_ROOM_ONLY",
                "goal": None,
            },
            "prediction_before": prediction, "contact_result": touch,
            "world": world, "learning": learned,
            "spectator_scene": self.scene.manifest(),
            "inference_scope": "observed_numeric_cue_contact_association_only",
            "brain_status": "NOT_A_NEURAL_BRAIN",
        }
        return payload, updated, clone, next_rng

    def step(self):
        payload, next_world, next_model, next_rng = self._calculate()
        self._append("sensory.frame", f"sensory-frame-{self.tick:012d}",
                     payload, self.tick * self.dt_ns)
        self.world, self.model, self.rng = next_world, next_model, next_rng
        self.tick += 1
        return copy.deepcopy(payload)

    def _replay(self):
        verified = self.store.verify_chain()
        n = verified["count"]
        if n > MAX_EVENTS:
            raise CuriosityError("oversized sensory replay journal")
        with closing(self.store.iter_events(include_nonpublic=True)) as rows:
            first = next(rows, None)
            if first is None:
                raise CuriosityError("incomplete sensory journal")
            if canonical(first["event"]) != canonical(self._event(
                "sensory.bootstrap", "sensory-bootstrap", self._manifest, 0,
            )):
                raise CuriosityError("incompatible sensory play bootstrap")
            last_hash = first["event_hash"]
            for row in rows:
                if self.tick + 1 >= n:
                    raise CuriosityError("sensory journal advanced during replay; reopen")
                payload, world, model, rng = self._calculate()
                expected = self._event(
                    "sensory.frame", f"sensory-frame-{self.tick:012d}",
                    payload, self.tick * self.dt_ns,
                )
                if canonical(row["event"]) != canonical(expected):
                    raise CuriosityError("sensory experience replay mismatch")
                self.world, self.model, self.rng = world, model, rng
                self.tick += 1
                last_hash = row["event_hash"]
        if (self.tick + 1 != n or last_hash != verified["head"]
                or self.store.head() != verified["head"]):
            raise CuriosityError("sensory journal advanced during replay; reopen")
        self._committed_head = verified["head"]

    def checkpoint(self):
        state = {
            "schema": "mojum.sensory-curiosity.checkpoint/1",
            "agent_id": self.agent_id, "tick": self.tick,
            "world_revision": self.world.revision,
            "association_model": self.model.snapshot(),
            "rng": self.rng, "head": self._committed_head,
            "integrity": "local_checksum_not_authenticated",
        }
        if self.store.head() != self._committed_head:
            raise CuriosityError("stale sensory checkpoint: journal head advanced")
        return state


def main():
    p = argparse.ArgumentParser(description="CPU-only numeric sensory curiosity fixture")
    packaged = files("mojum_aquarium").joinpath("data")
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--graph", type=Path, default=packaged.joinpath("first_loop.json"))
    p.add_argument("--ticks", type=int, default=120)
    p.add_argument("--watch", action="store_true",
                   help="emit synthetic PRIVATE numeric evidence to local stdout")
    args = p.parse_args()
    if not 0 <= args.ticks <= 1000:
        p.error("--ticks must be within 0..1000")
    try:
        with as_file(args.graph) as graph_path:
            graph = load_graph(graph_path)
        validate_graph(graph, ports=PORTS)
    except GraphError as exc:
        p.error(f"invalid graph input: {exc}")
    try:
        with SensoryPlay(args.db, graph) as baby:
            if baby.tick + 1 + args.ticks > MAX_EVENTS:
                p.error("requested ticks exceed remaining journal event budget")
            for _ in range(args.ticks):
                row = baby.step()
                if args.watch:
                    print(json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False),
                          flush=True)
            checkpoint = baby.checkpoint()
            # One bootstrap plus one frame per tick, from this same checkpoint.
            # A separate live count could include another writer's later append.
            print(json.dumps({"checkpoint": checkpoint,
                              "private_events": checkpoint["tick"] + 1},
                             ensure_ascii=False, sort_keys=True, allow_nan=False))
    except (CuriosityError, NoosphereError, GraphError, sqlite3.Error) as exc:
        if journal_is_locked(exc):
            p.exit(1, f"{p.prog}: cannot access --db SQLite journal: database is busy or locked\n")
        if isinstance(exc, sqlite3.Error):
            p.exit(1, f"{p.prog}: cannot access --db SQLite journal: {exc}\n")
        p.error(str(exc))


if __name__ == "__main__":
    main()

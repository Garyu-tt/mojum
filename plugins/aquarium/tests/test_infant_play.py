"""R0.7 CPU-only goal-free motor learning and observer-trace tests."""

import copy
from contextlib import closing
import json
from importlib.resources import as_file, files
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mojum_aquarium.infant_play import InfantError, InfantPlay, MotorExperience
from mojum_compat.noosphere import NoosphereError
from mojum_compat.world_room import Room, initial_state


DATA = files("mojum_aquarium").joinpath("data")
GRAPH = json.loads(DATA.joinpath("first_loop.json").read_text(encoding="utf-8"))
INFANT_OBSERVER = DATA.joinpath("infant_observer.html")


# Execute the actual observer script with a disposable DOM/canvas and a local
# file supplied by the test. No browser, npm package or network is needed.
NODE_INFANT_OBSERVER = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs"), vm = require("node:vm");
const html = fs.readFileSync(process.argv[1], "utf8");
const wire = fs.readFileSync(process.argv[2], "utf8");
const script = html.match(/<script>([\s\S]*?)<\/script>/);
assert.ok(script, "missing actual observer script");

const dom = new Map();
const make = () => ({
  disabled:true, textContent:"", value:"0", max:"0", className:"",
  style:{}, children:[], listeners:{},
  addEventListener(type, fn){this.listeners[type]=fn;},
  replaceChildren(){this.children=[];},
  append(...items){this.children.push(...items);},
  querySelector(selector){
    assert.equal(selector, ".selected");
    return this.children.find(el=>el.className.split(" ").includes("selected"));
  },
  scrollIntoView(){}
});
let rendered = 0;
function get(id){
  if(!dom.has(id)){
    const el = make();
    if(id==="scene"){
      el.width=960; el.height=600;
      el.getContext=()=>({
        clearRect(){}, fillRect(){}, strokeRect(){}, beginPath(){},
        moveTo(){}, lineTo(){}, stroke(){}, fill(){}, arc(){rendered++;}
      });
    }
    dom.set(id,el);
  }
  return dom.get(id);
}
const document = {getElementById:get, createElement:make, documentElement:{}};
let timer = null;
vm.runInNewContext(script[1],{
  document, window:{},
  getComputedStyle:()=>({getPropertyValue:()=>"#000"}),
  setInterval(fn,ms){assert.equal(ms,240);timer=fn;return 1;},
  clearInterval(){timer=null;},
  fetch(){throw Error("observer must not fetch network data");},
  WebSocket(){throw Error("observer must not open a socket");},
  XMLHttpRequest(){throw Error("observer must not request remote data");}
},{timeout:3000});

(async()=>{
  const name="infant-private.jsonl";
  await get("trace").listeners.change({target:{files:[{
    name, size:Buffer.byteLength(wire), text:async()=>wire
  }]}});
  assert.ok(get("status").textContent.includes(name),"local trace not loaded");
  assert.equal(get("seek").max,"4");
  assert.equal(get("ticks").textContent,"0");
  assert.equal(get("tries").textContent,"1");
  assert.equal(get("play").disabled,false);
  assert.ok(rendered>0,"scene not rendered");

  get("play").listeners.click();
  assert.ok(timer,"playback did not start");
  timer();
  assert.equal(get("ticks").textContent,"1");
  get("play").listeners.click();
  assert.equal(timer,null,"playback did not pause");

  get("seek").value="4";
  get("seek").listeners.input({target:get("seek")});
  assert.equal(get("ticks").textContent,"4");
  assert.equal(get("tries").textContent,"5");
  assert.equal(get("history").querySelector(".selected").children[0].textContent,"#0004");
  get("prev").listeners.click();
  assert.equal(get("ticks").textContent,"3");
  get("next").listeners.click();
  assert.equal(get("ticks").textContent,"4");
  assert.ok(get("experience").children.length>0,"observation fields not rendered");
})().catch(error=>{console.error(error);process.exitCode=1;});
"""


class InfantTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "infant.sqlite3"

    def open(self, **kw):
        return InfantPlay(self.db, GRAPH, **kw)

    def test_first_experiment_is_untrained_and_not_goal_directed(self):
        with self.open() as infant:
            frame = infant.step()
            self.assertEqual(infant.tick, 1)
            self.assertEqual(infant.model.updates, 1)
            self.assertNotIn("goal", frame["experiment"])
            self.assertIsNone(infant.manifest["goal"])
            self.assertEqual(frame["experiment"]["prior_visits"], 0)
            self.assertTrue(frame["viewer"]["experiment"]["novel_attempt"])
            self.assertEqual(frame["viewer"]["inference"]["kind"], "local_empirical_action_effect")
            self.assertFalse(frame["viewer"]["spectator_scene"]["available_to_agent"])
            self.assertEqual(frame["viewer"]["spectator_scene"]["obstacles"],
                             [[2, 1, .1, 2]])
            self.assertEqual(frame["viewer"]["source"],
                             "DETERMINISTIC_SYNTHETIC_TRACE_NOT_CONSCIOUS_EXPERIENCE")
            self.assertIn("single_action_result_not_the_organism",
                          frame["viewer"]["assessment"]["grade_of"])
            self.assertIsNone(frame["experiment"]["motor_command"])
            self.assertEqual(frame["brain_status"], "NOT_A_NEURAL_BRAIN")
            self.assertEqual(frame["physical_model"], "SYNTHETIC_POINT_ROOM_ONLY")

    def test_observer_trace_directly_matches_committed_event(self):
        with self.open() as infant:
            results = [infant.step() for _ in range(25)]
            view = infant.store.dataset(include_nonpublic=True)["projection"]["items"]
            self.assertEqual(len(view), 26)
            for frame, item in zip(results, view[1:]):
                self.assertEqual(frame, item["event"]["payload"])
                self.assertEqual(frame["viewer"]["outcome"]["position"],
                                 frame["world"]["position"])
                self.assertEqual(frame["viewer"]["memory"]["times_tried"],
                                 frame["experience"]["times_tried"])
                self.assertEqual(frame["viewer"]["assessment"]["grade_of"],
                                 "single_action_result_not_the_organism")
                self.assertEqual(item["event"]["visibility"], "PRIVATE")
            self.assertEqual(len(infant.store.dataset()["projection"]["items"]), 0)

    def test_50_tick_reopen_and_exact_model_replay(self):
        with self.open() as infant:
            for _ in range(25):
                infant.step()
            initial = infant.checkpoint()
        with self.open() as infant:
            self.assertEqual(infant.checkpoint(), initial)
            for _ in range(25):
                infant.step()
            final = infant.checkpoint()
        with self.open() as infant:
            self.assertEqual(infant.checkpoint(), final)
            self.assertEqual(infant.model.updates, 50)

    def test_two_independent_runs_identical(self):
        alternate = self.db.with_name("other.sqlite3")
        with self.open() as left, InfantPlay(alternate, GRAPH) as right:
            for _ in range(100):
                self.assertEqual(left.step(), right.step())
            self.assertEqual(left.checkpoint(), right.checkpoint())

    def test_loss_of_cas_never_mutates_local_motor_memory(self):
        with self.open() as a, self.open() as b:
            old_model = b.model.snapshot()
            old_world, old_tick = b.world, b.tick
            a.step()
            with self.assertRaises(NoosphereError):
                b.step()
            self.assertEqual(b.model.snapshot(), old_model)
            self.assertEqual(b.world, old_world)
            self.assertEqual(b.tick, old_tick)

    def test_valid_motor_babbling_does_not_cross_world_only_gate(self):
        with self.open() as infant:
            for _ in range(100):
                payload = infant.step()
                p = payload["experiment"]
                self.assertIn(p["action"], ("rest", "x+", "x-", "y+", "y-"))
                self.assertLessEqual(abs(p["dx"]) + abs(p["dy"]), .040000001)
                self.assertIsNone(p["motor_command"])
                self.assertEqual(p["capability"], "SYNTHETIC_POINT_ROOM_ONLY")
                rating = payload["viewer"]["assessment"]["score_0_to_5"]
                if p["action"] == "rest":
                    self.assertIsNone(rating)
                else:
                    self.assertGreaterEqual(rating, 0)
                    self.assertLessEqual(rating, 5)

    def test_blocked_motion_creates_observable_failure_evidence(self):
        wall = Room(4, 4, ((1.04, 1.0, .1, 2),))
        with self.open(room=wall, start=(1, 2)) as infant:
            saw = False
            for _ in range(250):
                frame = infant.step()
                if frame["world"]["blocked"]:
                    self.assertEqual(frame["viewer"]["outcome"]["actual_effect"], 0.0)
                    self.assertEqual(frame["viewer"]["inference"]["text"],
                                     "this_action_did_not_move_me")
                    self.assertEqual(frame["viewer"]["assessment"]["score_0_to_5"], 0.0)
                    saw = True
                    break
            self.assertTrue(saw)

    def test_corrupt_journal_cannot_reopen(self):
        with self.open() as infant:
            infant.step()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("DROP TRIGGER noosphere_no_update")
            db.execute("UPDATE events SET topic='tampered' WHERE seq=2")
        with self.assertRaises(NoosphereError):
            self.open()

    def test_mismatched_world_or_seed_requires_new_journal(self):
        with self.open() as infant:
            infant.step()
        with self.assertRaises(InfantError):
            self.open(seed=999)
        with self.assertRaises(InfantError):
            self.open(room=Room(3, 3))

    def test_invalid_and_forged_motor_memory_fail_closed(self):
        motor = MotorExperience()
        baseline = motor.snapshot()
        for edited in (
            dict(baseline, updates=1),
            dict(baseline, rng=True),
            dict(baseline, seed=False),
            dict(baseline, cells={"0:0": {}}),
            dict(baseline, cells={"a:b": {}}),
            dict(baseline, cells={"0:0": {"rest": {"visits": 1,
                                                       "mean_effect": float("nan")}}}),
        ):
            with self.subTest(state=str(edited)[:70]):
                with self.assertRaises(InfantError):
                    MotorExperience.from_snapshot(edited)
        with self.assertRaises(InfantError):
            MotorExperience(seed=True)
        self.assertEqual(motor.snapshot(), baseline)

    def test_forged_motor_action_never_commits(self):
        original = MotorExperience.propose
        with self.open() as infant:
            before = infant.checkpoint()
            for edit in (
                {"motor_command": {"joint": "real", "target": 1}},
                {"capability": "HARDWARE"},
                {"dx": 50.0},
                {"action": "robot.arm"},
            ):
                def tamper(motor, *args, **kwargs):
                    proposal = original(motor, *args, **kwargs)
                    proposal.update(edit)
                    return proposal
                with patch.object(MotorExperience, "propose", tamper):
                    with self.subTest(edit=edit):
                        with self.assertRaises(InfantError):
                            infant.step()
                self.assertEqual(infant.checkpoint(), before)
                self.assertEqual(infant.store.count(), 1)

    def test_cli_private_watch_jsonl_and_restart(self):
        cmd = [
            sys.executable, "-m", "mojum_aquarium.infant_play",
            "--db", str(self.db), "--ticks", "8", "--watch",
        ]
        a = [json.loads(line) for line in subprocess.check_output(cmd, text=True).splitlines()]
        b = [json.loads(line) for line in subprocess.check_output(cmd, text=True).splitlines()]
        self.assertEqual(len(a), 9)
        self.assertEqual(len(b), 9)
        self.assertEqual(a[0]["tick"], 0)
        self.assertEqual(b[0]["tick"], 8)
        self.assertIn("checkpoint", a[-1])
        self.assertEqual(a[-1]["checkpoint"]["tick"], 8)
        self.assertEqual(b[-1]["checkpoint"]["tick"], 16)
        self.assertEqual(b[-1]["events"], 17)

    def test_offline_browser_observer_is_file_only_without_remote_dependencies(self):
        page = INFANT_OBSERVER.read_text(encoding="utf-8")
        self.assertIn('mojum.observation.trace/1', page)
        self.assertIn('id="scene"', page)
        self.assertIn('id="history"', page)
        self.assertIn('spectator_scene', page)
        self.assertIn('file.text()', page)
        self.assertNotIn('fetch(', page)
        self.assertNotIn('https://', page)
        self.assertNotIn('<script src=', page)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for observer playback")
    def test_packaged_observer_loads_real_split_cli_trace(self):
        command = [sys.executable]
        if sys.flags.isolated:
            command.append("-I")
        command.extend(["-m", "mojum_aquarium.infant_play", "--db", str(self.db), "--watch"])
        wire = b"".join(subprocess.check_output(
            [*command, "--ticks", str(ticks)], cwd=self.db.parent, timeout=60,
        ) for ticks in (2, 3))
        records = [json.loads(row) for row in wire.splitlines()]
        self.assertEqual(len(records), 7)
        self.assertEqual(records[2]["checkpoint"]["tick"], 2)
        self.assertEqual(records[-1]["checkpoint"]["tick"], 5)
        self.assertEqual([row["tick"] for row in records if "tick" in row], list(range(5)))
        trace = self.db.parent / "infant-private.jsonl"
        trace.write_bytes(wire)
        with as_file(INFANT_OBSERVER) as page:
            result = subprocess.run(
                [shutil.which("node"), "-e", NODE_INFANT_OBSERVER, str(page), str(trace)],
                cwd=self.db.parent, capture_output=True, text=True, encoding="utf-8", timeout=60,
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_no_network_or_public_viewer_server_by_default(self):
        with self.open() as infant:
            infant.step()
            self.assertEqual(infant.manifest["provenance"],
                             "synthetic-fixture-no-real-world-observation")
            self.assertTrue(all(
                item["event"]["visibility"] == "PRIVATE"
                for item in infant.store.dataset(include_nonpublic=True)["projection"]["items"]
            ))


if __name__ == "__main__":
    unittest.main()

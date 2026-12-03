import json
import unittest
from importlib.resources import files
from pathlib import Path

from mojum_compat.legacy_sim import LegacySimulation, PORTS
from mojum_core.executor import Executor, detached
from unittest.mock import patch
from threading import Event, Thread
from mojum_core.graph import GraphError

LEGACY_CHECKOUT = Path(__file__).resolve().parents[1] / "legacy" / "src"
if LEGACY_CHECKOUT.is_dir():
    from mojum.sim import Simulation
else:
    Simulation = None

FIXTURE = json.loads(
    files("mojum_compat.data").joinpath("first_loop.json").read_text(encoding="utf-8")
)

# Legacy domain handlers are test-side composition, never core imports.
def seed(i,c,t,ns):
    bpm=c.get("bpm",60)
    if type(bpm) is not int or not 30 <= bpm <= 180:
        raise GraphError("bad bpm")
    return {"genome":{"fixture":True,"heartbeat_bpm":bpm,"genotype_status":"SEED_ONLY"}},[]
def heartbeat(i,c,t,ns):
    period=60_000_000_000//i["genome"]["heartbeat_bpm"]
    phase=ns%period
    return {"pulse":{"beat_index":ns//period,"phase_milli":1000*phase//period,"pulse":phase<period//8,"synthetic":True}},[]
def sense(i,c,t,ns):
    return {"sensory":{"kind":"interoception","heartbeat":i["pulse"],"observed_at_ns":ns}},[]
def room(i,c,t,ns):
    level=c.get("light","dim")
    if level not in ("dark","dim","bright"): raise GraphError("bad light")
    return {"world":{"kind":"static-room-fixture","light":level,"observed_at_ns":ns}},[]
def brain(i,c,t,ns):
    return {"observation":{"status":"UNIMPLEMENTED","sensory_kind":i["sensory"]["kind"],"world_light":i["world"]["light"],"action":None}},[]
def memory(i,c,t,ns):
    e={"tick":t,"observed_at_ns":ns,"sensory":i["sensory"],"brain_observation":i["observation"],"provenance":"in-memory-fixture-not-Noosphere"}
    return {"episode":e},[e]
HANDLERS={"genesis.seed":seed,"body.heartbeat":heartbeat,"sensory.interoception":sense,
          "world.room":room,"brain.placeholder":brain,"memory.episode":memory}

def generic():
    return {"schema":"mechanicus.universal-graph/1","id":"g","revision":"1",
            "nodes":[{"id":"a","kind":"demo.source","config":{},"notes":{"purpose":"source"}},
                     {"id":"z","kind":"demo.sink","config":{},"notes":{"purpose":"sink"}}],
            "edges":[{"from":{"node":"a","port":"x"},"to":{"node":"z","port":"x"}}]}
GENERIC_PORTS={"demo.source":({},{"x":"value/1"}),"demo.sink":({"x":"value/1"},{})}

class ExecutorTests(unittest.TestCase):
    def test_compatibility_adapter_contract(self):
        old=LegacySimulation(FIXTURE)
        new=Executor(FIXTURE,ports=PORTS,handlers=HANDLERS)
        events=[]
        for _ in range(120):
            result=new.step()
            self.assertEqual(result["outputs"],old.step())
            events.extend(result["effects"])
        self.assertEqual(events,old.episodes)
        self.assertEqual(new.tick,old.tick)

    @unittest.skipUnless(Simulation, "frozen V1 reference checkout unavailable")
    def test_frozen_v1_differential(self):
        old=Simulation(FIXTURE)
        new=Executor(FIXTURE,ports=PORTS,handlers=HANDLERS)
        events=[]
        for _ in range(120):
            result=new.step()
            self.assertEqual(result["outputs"],old.step())
            events.extend(result["effects"])
        self.assertEqual(events,old.episodes)
        self.assertEqual(new.tick,old.tick)
    def test_atomic_failure_and_retry(self):
        broken=[True]
        def source(i,c,t,ns): return {"x":{"v":t}},[{"t":t}]
        def sink(i,c,t,ns):
            if broken[0]: raise RuntimeError("late failure")
            return {},[]
        ex=Executor(generic(),ports=GENERIC_PORTS,handlers={"demo.source":source,"demo.sink":sink})
        with self.assertRaises(RuntimeError): ex.step()
        self.assertEqual(ex.tick,0)
        broken[0]=False
        self.assertEqual(ex.step()["effects"],[{"t":0}])
        self.assertEqual(ex.tick,1)
    def test_input_mutation_cannot_change_prior_output(self):
        def source(i,c,t,ns): return {"x":{"v":1}},[]
        def sink(i,c,t,ns):
            i["x"]["v"]=9
            return {},[]
        ex=Executor(generic(),ports=GENERIC_PORTS,handlers={"demo.source":source,"demo.sink":sink})
        self.assertEqual(ex.step()["outputs"]["a"]["x"],{"v":1})
    def test_invalid_ports_fail_without_advancing(self):
        ex=Executor(generic(),ports=GENERIC_PORTS,handlers={"demo.source":lambda *a:({},[]),"demo.sink":lambda *a:({},[])})
        with self.assertRaises(GraphError): ex.step()
        self.assertEqual(ex.tick,0)

    def test_oversized_rejected_before_serialization(self):
        for value in (["x"]*50001, {"x":"a"*262145}, {"x":"é"*140000},
                      [0]*25000+[1]*25001, 1 << 900000):
            with patch("mojum_core.executor.json.dumps") as dumps:
                with self.assertRaises(GraphError):
                    detached(value)
                dumps.assert_not_called()

    def test_accumulated_response_budget_and_retry(self):
        big=[True]
        def source(i,c,t,ns):
            return {"x":"a"*140000 if big[0] else "a"}, []
        def sink(i,c,t,ns):
            return {}, [{"data":"b"*140000 if big[0] else "b"}]
        ex=Executor(generic(),ports=GENERIC_PORTS,handlers={"demo.source":source,"demo.sink":sink})
        with self.assertRaises(GraphError): ex.step()
        self.assertEqual(ex.tick,0)
        big[0]=False
        self.assertEqual(ex.step()["effects"],[{"data":"b"}])
        self.assertEqual(ex.tick,1)

    def test_complete_response_at_utf8_limit_and_one_byte_over(self):
        # Include a multibyte character and an escaped control in the response.
        def expected(value, tick):
            return {"outputs": {"a": {"x": value}, "z": {}}, "effects": [{"tick": tick}]}

        def wire_size(response):
            wire = json.dumps(response, ensure_ascii=False, separators=(",", ":"))
            return len(wire.encode("utf-8"))

        limit = 256 * 1024
        prefix = "é\n"
        at_limit = prefix + "a" * (limit - wire_size(expected(prefix, 1)))
        self.assertEqual(wire_size(expected(at_limit, 1)), limit)

        value = "warmup"
        handlers = {
            "demo.source": lambda inputs, config, tick, ns: ({"x": value}, []),
            "demo.sink": lambda inputs, config, tick, ns: ({}, [{"tick": tick}]),
        }
        executor = Executor(generic(), ports=GENERIC_PORTS, handlers=handlers)
        self.assertEqual(executor.step(), expected(value, 0))
        value = at_limit + "!"
        self.assertEqual(wire_size(expected(value, 1)), limit + 1)
        with self.assertRaisesRegex(GraphError, "wire budget"):
            executor.step()
        self.assertEqual(executor.tick, 1)

        value = at_limit
        self.assertEqual(executor.step(), expected(value, 1))
        self.assertEqual(executor.tick, 2)

    def test_concurrent_step_rejected(self):
        entered, release = Event(), Event()
        errors=[]
        def source(i,c,t,ns):
            entered.set()
            if not release.wait(3): raise RuntimeError("test timeout")
            return {"x":t},[]
        ex=Executor(generic(),ports=GENERIC_PORTS,handlers={"demo.source":source,"demo.sink":lambda *a:({},[])})
        def worker():
            try: ex.step()
            except Exception as exc: errors.append(exc)
        thread=Thread(target=worker)
        thread.start()
        try:
            self.assertTrue(entered.wait(3))
            with self.assertRaisesRegex(GraphError,"already in progress"):
                ex.step()
            self.assertEqual(ex.tick,0)
        finally:
            release.set()
            thread.join(4)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors,[])
        self.assertEqual(ex.tick,1)

    def test_interrupted_admission_allows_retry(self):
        import sys
        ex = Executor(generic(), ports=GENERIC_PORTS, handlers={
            "demo.source": lambda i,c,t,ns: ({"x":t}, []),
            "demo.sink": lambda *a: ({}, [])})
        for phase in ("lock_acquired", "token_published"):
            with self.subTest(phase=phase):
                before = ex.tick
                def trace(frame, event, arg):
                    if frame.f_code is Executor.step.__code__ and event == "line":
                        locked = ex._step_lock.locked()
                        published = getattr(ex, "_active_step", None) is not None
                        if ((phase == "lock_acquired" and locked) or
                                (phase == "token_published" and published and not locked)):
                            raise KeyboardInterrupt("synthetic admission interruption")
                    return trace
                previous_trace = sys.gettrace()
                sys.settrace(trace)
                try:
                    with self.assertRaises(KeyboardInterrupt):
                        ex.step()
                finally:
                    sys.settrace(previous_trace)
                self.assertEqual(ex.tick, before)
                self.assertFalse(ex._step_lock.locked())
                self.assertIsNone(ex._active_step)
                self.assertEqual(ex.step()["outputs"]["a"]["x"], before)

    def test_reentrant_rejection_preserves_outer_step(self):
        def source(i,c,t,ns):
            with self.assertRaisesRegex(GraphError, "already in progress"):
                ex.step()
            return {"x":t}, []
        ex = Executor(generic(), ports=GENERIC_PORTS, handlers={
            "demo.source": source, "demo.sink": lambda *a: ({}, [])})
        self.assertEqual(ex.step()["outputs"]["a"]["x"], 0)
        self.assertEqual(ex.step()["outputs"]["a"]["x"], 1)

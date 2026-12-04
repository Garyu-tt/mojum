"""PRIVATE JSONL SHA-256 byte-integrity is checked by the real viewer JS.

Source frames originate in actual R0.13 Aquarium + SQLite, not a fabricated
web animation. Test only synthetic local files; never attach to CI artifacts.
"""
from html.parser import HTMLParser
import copy
import hashlib
import json
import os
from pathlib import Path
from importlib.resources import files
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mojum_aquarium.aquarium import Aquarium
from mojum_aquarium.aquarium_trace_export import export_private_trace


DATA = files("mojum_aquarium").joinpath("data")
SEED = json.loads(DATA.joinpath("genesis_seed.json").read_text(encoding="utf-8"))
GRAPH = json.loads(DATA.joinpath("first_loop.json").read_text(encoding="utf-8"))
VIEWER = DATA.joinpath("aquarium_trace_viewer.html")


NODE_HARNESS = r"""
"use strict";
const fs=require("node:fs"),vm=require("node:vm");
const html=fs.readFileSync(process.argv[1],"utf8");
const wire=fs.readFileSync(process.argv[2],"utf8");
const script=html.match(/<script>([\s\S]*?)<\/script>/);
if(!script)throw Error("missing viewer script");
const {TextDecoder,TextEncoder}=require("node:util");
function openDOM(){
 const registry=new Map();
 const make=id=>({
   id,disabled:false,checked:false,value:"0",max:"0",textContent:"",
   children:[],listeners:{},files:[],classList:{toggle(){}},
   addEventListener(event,fn){this.listeners[event]=fn;},
   replaceChildren(){this.children=[];},
   append(...items){this.children.push(...items);},
   appendChild(item){this.children.push(item);}
 });
 const get=id=>{
   if(!registry.has(id)){
      const e=make(id);
      if(id==="room"){
        e.width=960;e.height=600;
        e.getContext=()=>new Proxy({},{
          get(obj,p){return ["fillRect","strokeRect","beginPath","moveTo",
            "lineTo","stroke","arc","fill","fillText"].includes(p)?()=>{}:obj[p];},
          set(obj,p,v){obj[p]=v;return true}
        });
      }
      registry.set(id,e);
   }
   return registry.get(id);
 };
 const document={
   getElementById:get,
   createElement:()=>make("created"),
   addEventListener(){},
   hidden:false
 };
 vm.runInNewContext(script[1],{
    document,Number,Math,JSON,Array,String,Promise,Set,
    crypto:require("node:crypto").webcrypto,TextEncoder,TextDecoder,
    clearInterval(){},setInterval(){throw Error("unexpected timer")},
    fetch(){throw Error("forbidden fetch")},
    WebSocket(){throw Error("forbidden websocket")}
 },{timeout:3000});
 return get;
}
async function attempt(source, allowLegacy=false, size=Buffer.byteLength(source)){
 const get=openDOM(),input=get("file");
 get("allow-legacy").checked=allowLegacy;
 input.files=[{name:"recorded.private.jsonl",
   size,arrayBuffer:async()=>Uint8Array.from(Buffer.from(source)).buffer}];
 await input.listeners.change.call(input);
 return {
   enabled:!get("play").disabled,
   status:get("status").textContent,
   tick:get("tick").textContent,
   probe:get("probe").textContent,
   pred:get("prediction").textContent,
   brain:get("brain").textContent,
   rows:get("events").children.length,
   reusableInput:input.value
 };
}
function replaceFooter(source,transform){
 const lines=source.trimEnd().split("\n");
 const last=JSON.parse(lines[lines.length-1]);
 transform(last);
 lines[lines.length-1]=JSON.stringify(last);
 return lines.join("\n")+"\n";
}
function replaceFrames(source,transform){
 const lines=source.trimEnd().split("\n");
 for(let i=0;i<lines.length-1;i++){
   const frame=JSON.parse(lines[i]);
   transform(frame,i);
   lines[i]=JSON.stringify(frame);
 }
 return lines.join("\n")+"\n";
}
function legacyVariant(source,transform){
 return replaceFrames(replaceFooter(source,
   f=>{delete f.trace_integrity;delete f.export_status;delete f.trace_range;
       delete f.trace_room}),transform);
}
// Build a legacy frame whose serialized line is exactly `lineLength`
// Unicode code points long, matching the Python exporter's string budget.
// Padding is one code point that does not need JSON escaping.
function exactFrame(tick,lineLength,padding="x"){
 const frame={schema:"mojum.aquarium.frame/1",tick,
   world:{position:[0,0],blocked:false},
   interoception:{heartbeat:{pulse:false}}};
 if(lineLength){
   frame.brain={status:""};
   const missing=lineLength-JSON.stringify(frame).length;
   if(missing<0)throw Error("line target too small");
   frame.brain.status=padding.repeat(missing);
   if(Array.from(JSON.stringify(frame)).length!==lineLength)
     throw Error("unexpected line length "+JSON.stringify(frame).length);
 }
 return JSON.stringify(frame);
}
function syntheticLegacyTrace(count,lineLength,padding="x"){
 const rows=[];
 for(let i=0;i<count;i++)rows.push(exactFrame(i,lineLength,padding));
 rows.push(JSON.stringify({schema:"mojum.aquarium.checkpoint/1",
   stored_events:count+1}));
 return rows.join("\n")+"\n";
}
async function race(source){
 const get=openDOM(),input=get("file");
 get("allow-legacy").checked=true;
 let resolveOld;
 input.files=[{name:"old.jsonl",size:1024,
   arrayBuffer:()=>new Promise(resolve=>{resolveOld=resolve;})}];
 const oldImport=input.listeners.change.call(input);
 input.files=[{name:"current.jsonl",size:Buffer.byteLength(source),
   arrayBuffer:async()=>Uint8Array.from(Buffer.from(source)).buffer}];
 await input.listeners.change.call(input);
 resolveOld(Uint8Array.from(Buffer.from(legacyVariant(source,
   f=>{f.brain.status="old"}))).buffer);
 await oldImport;
 return {
   enabled:!get("play").disabled,
   status:get("status").textContent,
   tick:get("tick").textContent,
   reusableInput:input.value
 };
}
(async()=>{
 const valid=await attempt(wire);
 const altered=await attempt(wire.replace('"measured_deflection":0.75',
                                         '"measured_deflection":0.15'));
 const truncated=await attempt(wire.trimEnd().split("\n").slice(0,-1).join("\n")+"\n");
 const mismatch=await attempt(replaceFooter(wire,
   f=>{f.trace_range.next_tick+=1}));
 const brokenProof=await attempt(replaceFooter(wire,
   f=>{f.trace_integrity.sha256="0".repeat(64)}));
 const missingProof=await attempt(replaceFooter(wire, f=>{delete f.trace_integrity}));
 const strippedModern=await attempt(replaceFooter(wire,
   f=>{delete f.trace_integrity;delete f.export_status}), true);
 const strippedRange=await attempt(replaceFooter(wire,
   f=>{delete f.trace_integrity;delete f.export_status;delete f.trace_range}), true);
 const missingStatus=await attempt(replaceFooter(wire,
   f=>{delete f.export_status}), true);
 const missingRange=await attempt(replaceFooter(wire,
   f=>{delete f.trace_range}), true);
 // A present-but-forged status is not "legacy": it must fail closed even
 // when the operator explicitly opts into unverified historical traces.
 const wrongStatus=await attempt(replaceFooter(wire,
   f=>{f.export_status="LEGACY_UNVERIFIED"}), true);
 const frameCountMismatch=await attempt(replaceFooter(wire,
   f=>{f.trace_integrity.frame_count+=1}));
 const byteLengthMismatch=await attempt(replaceFooter(wire,
   f=>{f.trace_integrity.byte_length+=1}));
 // Frames after the single terminal checkpoint would otherwise extend the
 // replay past the byte range the proof actually covers.
 const afterCheckpoint=await attempt(wire.trimEnd()+"\n"+
   JSON.stringify({schema:"mojum.aquarium.frame/1",tick:99,
     world:{position:[0,0],blocked:false},
     interoception:{heartbeat:{pulse:false}}})+"\n", true);
 const legacy=replaceFooter(wire,
   f=>{delete f.trace_integrity;delete f.export_status;delete f.trace_range;
       delete f.trace_room});
 const legacyDefault=await attempt(legacy);
 const legacyOptIn=await attempt(legacy, true);
 const safe=await attempt(legacyVariant(wire,
   f=>{f.brain.status="<img src=x onerror=alert(1)>"}), true);
 const gap=await attempt(legacyVariant(wire,
   (f,i)=>{if(i===1)f.tick+=1}), true);
 const oversized=await attempt(legacyVariant(wire, ()=>{}), true, 25*1024*1024);
 const longLine=await attempt(legacyVariant(wire,
   f=>{f.brain.status="x".repeat(70000)}), true);
 const firstFrame=JSON.parse(wire.split("\n")[0]);
 const manyRows=[];
 for(let i=0;i<5001;i++){firstFrame.tick=i;manyRows.push(JSON.stringify(firstFrame));}
 manyRows.push(JSON.stringify({schema:"mojum.aquarium.checkpoint/1",
   stored_events:5002}));
 const manyFrames=await attempt(manyRows.join("\n")+"\n", true);
 // Exact boundaries must be inclusive: the documented maxima are usable
 // limits, and only one unit beyond each maximum is rejected.
 const lineAtLimit=await attempt(syntheticLegacyTrace(1,64000), true);
 const lineOverLimit=await attempt(syntheticLegacyTrace(1,64001), true);
 const unicodeLineAtLimit=await attempt(syntheticLegacyTrace(1,64000,"\u{1f31f}"), true);
 const unicodeLineOverLimit=await attempt(syntheticLegacyTrace(1,64001,"\u{1f31f}"), true);
 const framesAtLimit=await attempt(syntheticLegacyTrace(5000,0), true);
 const framesOverLimit=await attempt(syntheticLegacyTrace(5001,0), true);
 const bytesAtLimit=await attempt(legacyVariant(wire, ()=>{}), true, 24*1024*1024);
 const bytesOverLimit=await attempt(legacyVariant(wire, ()=>{}), true,
                                     24*1024*1024+1);
 const raced=await race(legacyVariant(wire, f=>{f.brain.status="current"}));
 const blankLine=await attempt(wire.replace("\n", "\n\n"));
 const whitespaceLine=await attempt(wire.replace("\n", "\n \n"));
 const trailingBlank=await attempt(wire + "\n");
 const encoding=await attempt(Buffer.concat([Buffer.from(wire),Buffer.from([255])]));
 process.stdout.write(JSON.stringify({valid,altered,truncated,mismatch,
                                      brokenProof,missingProof,strippedModern,
                                      strippedRange,missingStatus,missingRange,
                                      wrongStatus,frameCountMismatch,
                                      byteLengthMismatch,afterCheckpoint,
                                      legacyDefault,legacyOptIn,
                                      safe,gap,oversized,longLine,manyFrames,
                                      lineAtLimit,lineOverLimit,framesAtLimit,
                                      unicodeLineAtLimit,unicodeLineOverLimit,
                                      framesOverLimit,bytesAtLimit,bytesOverLimit,
                                      raced,
                                      blankLine,whitespaceLine,trailingBlank,
                                      encoding})+"\n");
})().catch(err=>{process.stderr.write(String(err.stack||err));process.exit(1)});
"""


class _ViewerMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.external_scripts = []
        self.csp = ""

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if "id" in attributes:
            self.ids.add(attributes["id"])
        if tag == "script" and "src" in attributes:
            self.external_scripts.append(attributes["src"])
        if tag == "meta" and attributes.get("http-equiv") == "Content-Security-Policy":
            self.csp = attributes.get("content", "")


class PrivateTraceIntegrityQA(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "synthetic.sqlite3"
        self.output = Path(tmp.name) / "private.jsonl"
        with Aquarium(self.db, SEED, GRAPH,
                      motor_mode="developmental_fixture",
                      sensory_mode="toy_probe") as q:
            self.recorded = [q.step() for _ in range(3)]
        self.report = export_private_trace(
            self.db, self.output, SEED, GRAPH,
            allow_private_export=True, motor_mode="developmental_fixture",
            sensory_mode="toy_probe",
        )

    def test_producer_digest_matches_exact_exported_frame_bytes(self):
        wire = self.output.read_bytes()
        lines = wire.splitlines(keepends=True)
        self.assertTrue(all(line.endswith(b"\n") for line in lines))
        footer = json.loads(lines[-1])
        proof = footer["trace_integrity"]
        payload = b"".join(lines[:-1])
        self.assertEqual(proof["schema"], "mojum.aquarium.trace-frames-sha256/1")
        self.assertEqual(proof["byte_length"], len(payload))
        self.assertEqual(proof["frame_count"], len(self.recorded))
        self.assertEqual(proof["sha256"], hashlib.sha256(payload).hexdigest())
        self.assertEqual(self.report["trace_sha256"], hashlib.sha256(wire).hexdigest())
        self.assertEqual(
            [json.loads(line) for line in lines[:-1]], self.recorded
        )

    def test_slice_digest_covers_only_exported_but_replayed_frames(self):
        later = self.output.with_name("partial.jsonl")
        report = export_private_trace(
            self.db, later, SEED, GRAPH, allow_private_export=True,
            motor_mode="developmental_fixture", sensory_mode="toy_probe",
            start_tick=1, frame_limit=2,
        )
        lines = later.read_bytes().splitlines(keepends=True)
        footer = json.loads(lines[-1])
        self.assertEqual([json.loads(x) for x in lines[:-1]], self.recorded[1:])
        self.assertEqual(footer["trace_range"]["start_tick"], 1)
        self.assertEqual(footer["trace_integrity"]["frame_count"], 2)
        self.assertEqual(footer["trace_integrity"]["sha256"],
                         hashlib.sha256(b"".join(lines[:-1])).hexdigest())
        self.assertFalse(report["has_more"])

    @unittest.skipUnless(shutil.which("node"), "Node unavailable; browser CI mandatory")
    def test_actual_unicode_export_matches_viewer_line_budget(self):
        # Use a smaller shared line limit to exercise the exact producer /
        # viewer boundary with a real journal, without hundreds of expensive
        # acquired-gene events just to grow a frame to the production limit.
        seed = copy.deepcopy(SEED)
        seed["genome_id"] = "unicode-trace-\U0001f31f"
        database = self.db.with_name("unicode.sqlite3")
        output = self.output.with_name("unicode.jsonl")
        with Aquarium(database, seed, GRAPH, agent_id=seed["genome_id"],
                      neural_mode="disabled") as aquarium:
            frame = aquarium.step()
            head = aquarium.checkpoint()["journal_head"]
        line = json.dumps(frame, sort_keys=True, ensure_ascii=False,
                          allow_nan=False, separators=(",", ":"))
        limit = len(line)
        self.assertGreater(len(line.encode("utf-16-le")) // 2, limit)
        with patch("mojum_aquarium.aquarium_trace_export.MAX_JSONL_CHARS", limit):
            export_private_trace(
                database, output, seed, GRAPH,
                agent_id=seed["genome_id"], neural_mode="disabled",
                allow_private_export=True, expected_journal_head=head,
            )
        self.assertEqual(output.read_bytes().split(b"\n", 1)[0], line.encode("utf-8"))

        # Reuse the actual viewer's DOM harness, without running its large
        # unrelated boundary fixtures for this one-frame export.
        harness = NODE_HARNESS.split("(async()=>{", 1)[0] + r"""
(async()=>{process.stdout.write(JSON.stringify(await attempt(wire))+"\n")})()
 .catch(err=>{process.stderr.write(String(err.stack||err));process.exit(1)});
"""
        html = VIEWER.read_text(encoding="utf-8")
        self.assertEqual(html.count("MAX_LINE = 64000"), 1)
        page = self.output.with_name("unicode.viewer.html")
        for viewer_limit, accepted in ((limit, True), (limit - 1, False)):
            with self.subTest(viewer_limit=viewer_limit):
                page.write_text(html.replace("MAX_LINE = 64000",
                                             f"MAX_LINE = {viewer_limit}"),
                                encoding="utf-8")
                run = subprocess.run(
                    [shutil.which("node"), "-e", harness, str(page), str(output)],
                    cwd=self.output.parent, encoding="utf-8", capture_output=True,
                    check=False, timeout=10,
                )
                self.assertEqual(run.returncode, 0, run.stderr)
                result = json.loads(run.stdout)
                self.assertEqual(result["enabled"], accepted, result["status"])
                if accepted:
                    self.assertIn("SHA-256 кадров совпадает", result["status"])
                else:
                    self.assertIn("Слишком длинная", result["status"])

    @unittest.skipUnless(shutil.which("node"), "Node unavailable; browser CI mandatory")
    def test_actual_viewer_js_verifies_hash_and_rejects_corrupt_truncated_files(self):
        env = dict(os.environ)
        run = subprocess.run(
            [shutil.which("node"), "-e", NODE_HARNESS,
             str(VIEWER), str(self.output)],
            cwd=self.output.parent, env=env, encoding="utf-8", capture_output=True,
            check=False, timeout=30,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        values = json.loads(run.stdout)
        self.assertTrue(values["valid"]["enabled"])
        self.assertEqual(values["valid"]["tick"], "0")
        self.assertIn("SHA-256 кадров совпадает", values["valid"]["status"])
        self.assertEqual(values["valid"]["probe"], "Запрошена")
        self.assertFalse(values["altered"]["enabled"])
        self.assertIn("SHA-256", values["altered"]["status"])
        self.assertFalse(values["truncated"]["enabled"])
        self.assertIn("checkpoint", values["truncated"]["status"])
        self.assertFalse(values["mismatch"]["enabled"])
        self.assertIn("диапазоном", values["mismatch"]["status"])
        self.assertFalse(values["brokenProof"]["enabled"])
        self.assertIn("SHA-256", values["brokenProof"]["status"])
        self.assertFalse(values["missingProof"]["enabled"])
        self.assertIn("SHA-256", values["missingProof"]["status"])
        for name in ("missingStatus", "missingRange"):
            self.assertFalse(values[name]["enabled"], name)
            self.assertIn("SHA-256", values[name]["status"], name)
        for name in ("blankLine", "whitespaceLine", "trailingBlank"):
            self.assertFalse(values[name]["enabled"], name)
            self.assertIn("Пустая JSONL-строка", values[name]["status"], name)
        self.assertFalse(values["encoding"]["enabled"])
        self.assertFalse(values["strippedModern"]["enabled"])
        self.assertIn("SHA-256", values["strippedModern"]["status"])
        self.assertFalse(values["strippedRange"]["enabled"])
        self.assertIn("SHA-256", values["strippedRange"]["status"])
        for name in ("missingStatus", "missingRange"):
            self.assertFalse(values[name]["enabled"], name)
            self.assertIn("SHA-256", values[name]["status"], name)
        # A forged status value must not impersonate the explicit legacy path.
        self.assertFalse(values["wrongStatus"]["enabled"])
        self.assertIn("SHA-256", values["wrongStatus"]["status"])
        # The proof binds both the frame count and the exact byte length.
        self.assertFalse(values["frameCountMismatch"]["enabled"])
        self.assertIn("метаданные SHA-256", values["frameCountMismatch"]["status"])
        self.assertFalse(values["byteLengthMismatch"]["enabled"])
        self.assertIn("Размер записанных кадров",
                      values["byteLengthMismatch"]["status"])
        # Nothing may follow the single terminal checkpoint, even with the
        # legacy opt-in enabled.
        self.assertFalse(values["afterCheckpoint"]["enabled"])
        self.assertIn("checkpoint", values["afterCheckpoint"]["status"])
        self.assertFalse(values["legacyDefault"]["enabled"])
        self.assertIn("legacy", values["legacyDefault"]["status"])
        self.assertTrue(values["legacyOptIn"]["enabled"])
        self.assertIn("не проверен", values["legacyOptIn"]["status"])
        # Legacy traces still render untrusted values as literal text, reject
        # tick gaps and oversized files, and keep the newest async import.
        self.assertTrue(values["safe"]["enabled"])
        self.assertEqual(values["safe"]["tick"], "0")
        self.assertEqual(values["safe"]["brain"], "<img src=x onerror=alert(1)>")
        self.assertEqual(values["safe"]["rows"], 3)
        self.assertEqual(values["safe"]["reusableInput"], "")
        self.assertFalse(values["gap"]["enabled"])
        self.assertIn("Пропуск", values["gap"]["status"])
        self.assertFalse(values["oversized"]["enabled"])
        self.assertIn("24 МиБ", values["oversized"]["status"])
        self.assertFalse(values["longLine"]["enabled"])
        self.assertIn("Слишком длинная", values["longLine"]["status"])
        self.assertFalse(values["manyFrames"]["enabled"])
        self.assertIn("Слишком много кадров", values["manyFrames"]["status"])
        # Exact documented maxima are inclusive; one unit beyond fails closed.
        self.assertTrue(values["lineAtLimit"]["enabled"],
                        values["lineAtLimit"]["status"])
        self.assertIn("не проверен", values["lineAtLimit"]["status"])
        self.assertFalse(values["lineOverLimit"]["enabled"])
        self.assertIn("Слишком длинная", values["lineOverLimit"]["status"])
        self.assertTrue(values["unicodeLineAtLimit"]["enabled"],
                        values["unicodeLineAtLimit"]["status"])
        self.assertFalse(values["unicodeLineOverLimit"]["enabled"])
        self.assertIn("Слишком длинная", values["unicodeLineOverLimit"]["status"])
        self.assertTrue(values["framesAtLimit"]["enabled"],
                        values["framesAtLimit"]["status"])
        self.assertFalse(values["framesOverLimit"]["enabled"])
        self.assertIn("Слишком много кадров", values["framesOverLimit"]["status"])
        self.assertTrue(values["bytesAtLimit"]["enabled"],
                        values["bytesAtLimit"]["status"])
        self.assertFalse(values["bytesOverLimit"]["enabled"])
        self.assertIn("24 МиБ", values["bytesOverLimit"]["status"])
        self.assertTrue(values["raced"]["enabled"])
        self.assertEqual(values["raced"]["tick"], "0")
        self.assertIn("current.jsonl", values["raced"]["status"])
        self.assertEqual(values["raced"]["reusableInput"], "")


class OfflineViewerRegressionQA(unittest.TestCase):
    def test_markup_remains_local_only_and_uses_safe_text_rendering(self):
        parsed = _ViewerMarkup()
        html = VIEWER.read_text(encoding="utf-8")
        parsed.feed(html)
        for required in (
            "file", "allow-legacy", "room", "seek", "play", "prev", "next",
            "start", "end", "tick", "position", "pulse", "action", "blocked",
            "range", "probe", "deflection", "prediction", "learned", "brain",
            "events", "status",
        ):
            with self.subTest(required=required):
                self.assertIn(required, parsed.ids)
        self.assertEqual(parsed.external_scripts, [])
        self.assertIn("default-src 'none'", parsed.csp)
        self.assertIn("connect-src 'none'", parsed.csp)
        self.assertIn("img-src 'none'", parsed.csp)
        self.assertNotIn("innerHTML", html)
        self.assertNotIn("localStorage", html)
        self.assertNotIn("sessionStorage", html)
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)

if __name__ == "__main__":
    unittest.main()

"""Compare the browser's toy point-motion preview against actual Python Room.advance.

This is fixture-only CPU maths, not MuJoCo, not learning, not replay or SQLite.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from mojum_aquarium.room_designer import export_designer
from mojum_compat.world_room import Room, advance, initial_state


# Exercise the exact standalone script exported from the installed wheel.
PROGRAM = (
    "const fs=require('fs');"
    "const vm=require('node:vm');"
    "const html=fs.readFileSync(process.argv[1],'utf8');"
    r"const scripts=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];"
    "const walk=scripts.filter(s=>s[1].includes('root.MojumWalkPreview = api;'));"
    "if(walk.length!==1)throw new Error('Expected one bundled walk preview');"
    "const context=vm.createContext({});"
    "vm.runInContext(walk[0][1],context,{timeout:3000});"
    "const W=context.MojumWalkPreview;"
    "const vectors=JSON.parse(fs.readFileSync(0,'utf8'));"
    "const result=vectors.map(({room,start,moves})=>{"
    "const source={width:room.width,height:room.height,"
    "obstacles:room.obstacles.map(([x,y,w,h])=>({x,y,w,h})),"
    "start:{x:start[0],y:start[1]}};"
    "let state=W.begin(source),rows=[];"
    "for(const [dx,dy] of moves){state=W.step(source,state,dx,dy);"
    "rows.push(state.last)}return rows;});"
    "process.stdout.write(JSON.stringify(result));"
)


class PythonPointRoomParity(unittest.TestCase):
    def test_swept_collisions_and_wall_paths_identical(self):
        scenarios = [
            {
                "room": {"width": 4.5, "height": 4,
                         "obstacles": [[2.0,1,.125,2.0]]},
                "start": [1.25,2.5],
                "moves": [[.25,0],[.5,0],[0,-.25],[0,.25],
                          [0,-.5],[.5,0],[0,1]],
            },
            {
                "room": {"width": 4, "height": 4,
                         "obstacles": [[2.0,1,.001,2.0]]},
                "start": [1,2],
                "moves": [[2,0],[0,-1.1],[2,0],[0,1.5],
                          [0,.6],[-2,0]],
            },
            {
                "room": {"width": 4, "height": 4, "obstacles": []},
                "start": [1,1],
                "moves": [[2,1],[2,0],[-3,-2],[-.01,0],
                          [0,4], [.001,0], [0,-5]],
            },
            {
                "room": {"width": 3, "height": 3,
                         "obstacles": [[1,1,1,1]]},
                "start": [.5,.5],
                "moves": [[.5,.5],[2,2],[.5,0],[0,.5],[.5,0]],
            },
        ]
        node = shutil.which("node")
        if node is None:
            if os.environ.get("CI"):
                self.fail("Node is required for installed room walk parity in CI")
            self.skipTest("Node required for independent JS point-motion")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "designer.html"
            export_designer(output)
            result = subprocess.run(
                [node, "-e", PROGRAM, str(output)],
                input=json.dumps(scenarios), text=True, cwd=directory,
                capture_output=True, timeout=25, check=True,
            )
        js = json.loads(result.stdout)
        self.assertEqual(len(js), len(scenarios))
        for i, scenario in enumerate(scenarios):
            definition = scenario["room"]
            room = Room(
                definition["width"], definition["height"],
                tuple(tuple(rect) for rect in definition["obstacles"]),
            )
            state = initial_state(room, *scenario["start"])
            for j, (dx,dy) in enumerate(scenario["moves"]):
                next_state, frame = advance(
                    room, state, tick=state.tick + 1,
                    dx=dx, dy=dy, expected_revision=state.revision,
                )
                self.assertEqual(
                    js[i][j],
                    {
                        "tick":frame["tick"],
                        "position":frame["position"],
                        "blocked":frame["blocked"],
                        "provenance":frame["provenance"],
                        "physical_contact":frame["physical_contact"],
                    },
                    (i,j),
                )
                state = next_state


if __name__ == "__main__":
    unittest.main()

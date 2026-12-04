import copy
import json
import unittest
from importlib.resources import files
from pathlib import Path

from mojum_compat.legacy_sim import PORTS
from mojum_core.graph import GraphError, validate

LEGACY_CHECKOUT = Path(__file__).resolve().parents[1] / "legacy" / "src"
if LEGACY_CHECKOUT.is_dir():
    from mojum.graph import GraphError as LegacyError
    from mojum.graph import validate as legacy_validate
else:
    LegacyError = None
    legacy_validate = None

FIXTURE = json.loads(
    files("mojum_compat.data").joinpath("first_loop.json").read_text(encoding="utf-8")
)

class GraphExtractionTests(unittest.TestCase):
    def test_fixture_contract_and_topology(self):
        nodes, incoming, order = validate(FIXTURE, ports=PORTS)
        self.assertEqual(
            order,
            ["genome", "heart", "room", "sense", "brain", "episode"],
        )
        self.assertEqual(set(nodes), set(order))
        self.assertEqual(
            dict(incoming["brain"]),
            {"sensory": ("sense", "sensory"), "world": ("room", "world")},
        )
        self.assertEqual(
            dict(incoming["episode"]),
            {
                "sensory": ("sense", "sensory"),
                "observation": ("brain", "observation"),
            },
        )

    @unittest.skipUnless(legacy_validate, "frozen V1 reference checkout unavailable")
    def test_frozen_v1_contract_and_topology(self):
        self.assertEqual(validate(FIXTURE, ports=PORTS), legacy_validate(FIXTURE))

    def test_registry_independent_of_domain(self):
        graph = {"schema":"mechanicus.universal-graph/1","id":"demo","revision":"1",
                 "nodes":[{"id":"z","kind":"custom.source","config":{},"notes":{"purpose":"source"}},
                          {"id":"b","kind":"custom.sink","config":{},"notes":{"purpose":"sink"}}],
                 "edges":[{"from":{"node":"z","port":"out"},"to":{"node":"b","port":"in"}}]}
        registry = {"custom.source":({},{"out":"sample/1"}),"custom.sink":({"in":"sample/1"},{})}
        self.assertEqual(validate(graph,ports=registry)[2],["z","b"])
        with self.assertRaises(GraphError):
            validate(graph,ports={})
        registry["custom.sink"][0]["in"]="wrong/1"
        with self.assertRaises(GraphError):
            validate(graph,ports=registry)

    def test_validated_nodes_are_detached(self):
        graph=copy.deepcopy(FIXTURE)
        nodes, incoming, order=validate(graph,ports=PORTS)
        before=copy.deepcopy(nodes)
        graph["nodes"][0]["config"]["later"]=True
        graph["edges"].clear()
        self.assertEqual(nodes,before)
        self.assertEqual(len(order),len(nodes))

    def test_fixture_rejections(self):
        cases=[]
        x=copy.deepcopy(FIXTURE); x["extra"]=True; cases.append(x)
        x=copy.deepcopy(FIXTURE); x["nodes"][0]["kind"]="unknown"; cases.append(x)
        x=copy.deepcopy(FIXTURE); x["nodes"][0]["config"]["bad"]=float("nan"); cases.append(x)
        x=copy.deepcopy(FIXTURE); x["edges"][0]["to"]["port"]="invalid"; cases.append(x)
        x=copy.deepcopy(FIXTURE); x["nodes"].append(copy.deepcopy(x["nodes"][0])); cases.append(x)
        for graph in cases:
            with self.assertRaises(GraphError):
                validate(graph,ports=PORTS)

    @unittest.skipUnless(legacy_validate, "frozen V1 reference checkout unavailable")
    def test_frozen_v1_rejections(self):
        cases=[]
        x=copy.deepcopy(FIXTURE); x["extra"]=True; cases.append(x)
        x=copy.deepcopy(FIXTURE); x["nodes"][0]["kind"]="unknown"; cases.append(x)
        x=copy.deepcopy(FIXTURE); x["nodes"][0]["config"]["bad"]=float("nan"); cases.append(x)
        x=copy.deepcopy(FIXTURE); x["edges"][0]["to"]["port"]="invalid"; cases.append(x)
        x=copy.deepcopy(FIXTURE); x["nodes"].append(copy.deepcopy(x["nodes"][0])); cases.append(x)
        for graph in cases:
            with self.assertRaises(LegacyError):
                legacy_validate(graph)
            with self.assertRaises(GraphError):
                validate(graph,ports=PORTS)

    def test_malformed_registry(self):
        for registry, message in ((None,"Invalid node registry"),([],"Invalid node registry"),
                                  ({"x":None},"Invalid registry port pair"),
                                  ({"x":({},{"p":5})},"Invalid registry port declaration"),
                                  ({"x":({},{"p":"\ud800"})},"Invalid registry UTF-8")):
            with self.assertRaisesRegex(GraphError,message):
                validate(FIXTURE,ports=registry)

if __name__ == "__main__":
    unittest.main()

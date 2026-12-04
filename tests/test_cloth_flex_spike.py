"""CPU-only structural tests; MuJoCo physical behavior is an opt-in check."""
import contextlib
import importlib.util
import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import xml.etree.ElementTree as ET

from mojum_compat.cloth_flex_spike import (
    GRID,
    _percentile_ms,
    _vertex_penetrations,
    benchmark,
    main,
    make_mjcf,
)


class ClothFlexSpikeTests(unittest.TestCase):
    def test_pinned_edge_uses_articulated_servo_anchor(self):
        root = ET.fromstring(make_mjcf())
        anchor = root.find("./worldbody/body[@name='cloth_anchor']")
        self.assertIsNotNone(anchor)
        self.assertIsNone(anchor.get("mocap"))
        self.assertEqual(anchor.find("joint").get("type"), "slide")
        self.assertEqual(root.find("./actuator/position").get("joint"), "anchor_slide")
        flex = anchor.find("flexcomp")
        self.assertEqual(flex.get("dim"), "2")
        self.assertEqual(flex.get("count"), f"{GRID[0]} {GRID[1]} 1")
        self.assertEqual(flex.find("pin").get("gridrange"), "0 0 0 5")
        self.assertIsNotNone(root.find("./worldbody/geom[@name='floor']"))
        self.assertIsNotNone(root.find("./worldbody/geom[@name='collision_ball']"))

    def test_contact_options_explicit_and_separate(self):
        a = ET.fromstring(make_mjcf(selfcollide="auto", passive=True))
        b = ET.fromstring(make_mjcf(selfcollide="none", passive=False))
        aa = a.find(".//flexcomp/contact")
        bb = b.find(".//flexcomp/contact")
        self.assertEqual((aa.get("selfcollide"), aa.get("passive")), ("auto", "true"))
        self.assertEqual((bb.get("selfcollide"), bb.get("passive")), ("none", "false"))

    def test_invalid_modes_do_not_generate_xml(self):
        for value in ("all", "true", "Auto", ""):
            with self.assertRaises(ValueError):
                make_mjcf(selfcollide=value)
        with self.assertRaises(ValueError):
            make_mjcf(passive="false")

    def test_percentiles_nearest_rank_and_empty_fail(self):
        self.assertEqual(_percentile_ms([1_000_000, 2_000_000, 3_000_000, 4_000_000], .95), 4)
        with self.assertRaises(ValueError):
            _percentile_ms([], .95)

    def test_vertex_proximity_is_only_approximation(self):
        class NoVertices:
            pass
        class Vertices:
            flexvert_xpos = [(0.0, 0.0, -.01), (0.23, 0.0, .53)]
        self.assertEqual(_vertex_penetrations(NoVertices()), (None, None))
        floor, sphere = _vertex_penetrations(Vertices())
        self.assertAlmostEqual(floor, .014)
        self.assertAlmostEqual(sphere, .134)

    def test_empty_vertex_sample_has_no_penetration_measurement(self):
        class Empty:
            flexvert_xpos = []
        self.assertEqual(_vertex_penetrations(Empty()), (None, None))

    def test_partial_vertex_sample_cannot_report_a_mesh_maximum(self):
        class Partial:
            flexvert_xpos = [(0.0, 0.0, 1.0)]
        with self.assertRaisesRegex(RuntimeError, "vertex count"):
            _vertex_penetrations(Partial(), expected_vertices=2)

    def test_nonfinite_solver_vertex_positions_fail_closed(self):
        # max(0, nan) otherwise reports a false zero penetration.
        for bad in (float("nan"), float("inf"), -float("inf")):
            for axis in range(3):
                with self.subTest(bad=str(bad), axis=axis):
                    coords = [0.0, 0.0, 0.0]
                    coords[axis] = bad
                    class Vertices:
                        flexvert_xpos = [coords]
                    with self.assertRaisesRegex(
                        RuntimeError, "nonfinite flex vertex coordinate"
                    ):
                        _vertex_penetrations(Vertices())

    def test_extreme_finite_vertices_are_controlled_failures(self):
        # Even finite vertices can overflow squared-distance arithmetic.
        for bad in (1e155, 1e308, 10 ** 1000):
            for axis in range(3):
                with self.subTest(bad=str(bad)[:24], axis=axis):
                    coords = [0.0, 0.0, 0.0]
                    coords[axis] = bad
                    class Vertices:
                        flexvert_xpos = [coords]
                    with self.assertRaisesRegex(
                        RuntimeError, "nonfinite flex vertex coordinate"
                    ):
                        _vertex_penetrations(Vertices())

    def test_benchmark_rejects_clock_reset_during_warmup_or_measurement(self):
        model = SimpleNamespace(nmocap=0, nu=1, nflex=1, nflexvert=1,
                                opt=SimpleNamespace(timestep=0.002))
        for warmup in (0, 2):
            with self.subTest(warmup=warmup):
                data = SimpleNamespace(time=0.0, ctrl=[0.0], flexvert_xpos=[(0, 0, 1)])
                times = iter([0.002, 0.002, 0.004, 0.006])

                def step(model, data):
                    data.time = next(times)

                engine = SimpleNamespace(
                    MjModel=SimpleNamespace(from_xml_string=lambda xml: model),
                    MjData=lambda model: data, mj_step=step, __version__="test",
                )
                with patch.dict("sys.modules", mujoco=engine):
                    with self.assertRaisesRegex(RuntimeError, "simulation time.*step 2"):
                        benchmark(make_mjcf(), steps=2, warmup=warmup)

    def test_print_xml_offline_no_dependency(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main(["--print-mjcf", "--steps", "1"]), 0)
        self.assertEqual(ET.fromstring(output.getvalue()).tag, "mujoco")

    def test_bounded_work_and_optional_runtime(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                main(["--steps", "20001", "--print-mjcf"])
        self.assertNotEqual(ctx.exception.code, 0)
        if importlib.util.find_spec("mujoco") is None:
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["--steps", "1"]), 2)


if __name__ == "__main__":
    unittest.main()

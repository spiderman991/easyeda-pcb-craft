import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "channel_plan.py"


def sample():
    return {
        "units": "mm", "axis": "x", "layer": 1, "width": 0.2, "clearance": 0.2,
        "bounds": [-30, -30, 30, 30],
        "nets": [{"net": name, "start": [1, y], "end": [15, y+4]}
                 for name, y in (("D2", 2), ("D0", 1), ("D1", 1.5))],
    }


class ChannelTests(unittest.TestCase):
    def run_spec(self, spec, code=0):
        raw = spec if isinstance(spec, str) else json.dumps(spec)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root, "request.json")
            path.write_text(raw, encoding="utf-8-sig")
            snapshot = path.read_bytes()
            proc = subprocess.run([sys.executable, "-B", str(SCRIPT), str(path)],
                                  cwd=root, capture_output=True, timeout=10)
            self.assertEqual(proc.returncode, code, proc.stderr + proc.stdout)
            self.assertEqual([path], list(Path(root).iterdir()))
            self.assertEqual(snapshot, path.read_bytes())
            return json.loads(proc.stderr if code == 2 else proc.stdout)

    def test_all_quadrants_and_axes(self):
        for axis in ("x", "y"):
            for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                spec = sample()
                spec.update(axis=axis, layer=2, units="mil")
                for row in spec["nets"]:
                    for key in ("start", "end"):
                        x, y = row[key]
                        row[key] = [sx*x, sy*y] if axis == "x" else [sy*y, sx*x]
                output = self.run_spec(spec)
                self.assertEqual(output["layer"], 2)
                self.assertEqual(output["units"], "mil")
                self.assertAlmostEqual(output["min_clearance"], 0.3, places=5)
                self.assertEqual(len(output["routes"]), 3)
                for net, route in zip(spec["nets"], output["routes"]):
                    self.assertEqual(net["net"], route["net"])
                    a, b, c, d = route["points"]
                    self.assertEqual([a, d], [net["start"], net["end"]])
                    self.assertAlmostEqual(abs(c[0]-b[0]), abs(c[1]-b[1]))

    def test_normal_pitch_and_narrow_channel(self):
        spec = sample()
        self.assertLess(0.5/math.sqrt(2), 0.4)
        for row in spec["nets"]:
            row["end"][0] = 5.2
        result = self.run_spec(spec)
        self.assertGreaterEqual(result["min_center_distance"], 0.4)
        self.assertLess(result["min_center_distance"], 0.5)
        for row in spec["nets"]:
            row["end"][0] = 5.1
        self.assertEqual(self.run_spec(spec, 1)["status"], "no_plan")

    def test_no_swapping_reversed_endpoints(self):
        spec = sample()
        a, b = spec["nets"][:2]
        a["end"], b["end"] = b["end"], a["end"]
        self.assertIn("order", self.run_spec(spec, 1)["reason"])

    def test_straight_and_boundary_radius(self):
        spec = sample()
        for row in spec["nets"]:
            row["end"][1] = row["start"][1]
        spec["bounds"][0] = 0.9
        self.assertTrue(all(len(r["points"]) == 2 for r in self.run_spec(spec)["routes"]))
        spec["bounds"][0] = 0.900001
        self.run_spec(spec, 1)

    def test_invalid(self):
        for update in ({"units": "inch"}, {"layer": True}, {"width": 0}, {"clearance": -1},
                       {"obstacles": []}, {"width": float("nan")}, {"axis": "z"}):
            self.assertEqual(self.run_spec(dict(sample(), **update), 2)["status"], "invalid")
        spec = sample()
        spec["nets"][0]["net"] = "D1"
        self.run_spec(spec, 2)
        self.run_spec('{"layer": 1,"layer": 2}', 2)

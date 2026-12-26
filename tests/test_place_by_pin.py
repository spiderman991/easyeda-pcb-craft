import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "place_by_pin.py"


def part(name, x, pins, angle=0):
    return {
        "designator": name, "layer": 1, "rotation": angle, "x": x, "y": 100,
        "bbox": {"minX": x-6, "maxX": x+8, "minY": 95, "maxY": 105},
        "pads": [{"padNumber": str(i), "net": net, "x": x+dx, "y": 100, "layer": 1}
                 for i, (net, dx) in enumerate(pins, 1)],
    }


class PlaceTest(unittest.TestCase):
    def setUp(self):
        self.c = part("C1", 150, [("VDD", 5), ("GND", -3)])
        self.board = {"components": [part("U1", 100, [("VDD", 5)]), self.c]}
        self.plan = {
            "units": "mil", "layer": 1, "window": [90, 70, 180, 150], "minBoxGap": 4,
            "distances": [8, 20], "movable": ["C1"],
            "pairs": [{"source": "U1.1", "target": "C1.1", "net": "VDD",
                       "out": "right", "turns": [0, 90, 180, 270]}],
        }

    def run_trial(self, expected):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = [Path(tmp, k) for k in ("原始.json", "方案.json")]
            a.write_bytes(json.dumps(self.board).encode())
            b.write_bytes(json.dumps(self.plan).encode())
            original = [a.read_bytes(), b.read_bytes()]
            proc = subprocess.run([sys.executable, "-B", str(SCRIPT), str(a), str(b)],
                                  capture_output=True, cwd=tmp, timeout=10)
            self.assertEqual(proc.returncode, expected, proc.stderr)
            self.assertEqual(original, [a.read_bytes(), b.read_bytes()])
            self.assertEqual(set(Path(tmp).iterdir()), {a, b})
            return json.loads(proc.stderr if expected == 2 else proc.stdout)

    def test_anchor_not_pad_and_locked_source(self):
        self.board["components"][0]["locked"] = True
        r = self.run_trial(0)
        self.assertEqual(len(r["rejected"]), 1)
        c, = r["candidates"]
        pose, = c["poses"]
        self.assertEqual(pose["anchor"], [130, 100])
        self.assertEqual(pose["targetXY"], [125, 100])
        self.assertEqual(pose["otherXY"], [133, 100])
        self.assertEqual(pose["rotation"], 180)
        self.assertEqual(pose["box"], [122, 95, 136, 105])

    def test_quarter_turn_and_local_offset(self):
        self.plan["pairs"][0]["out"] = "up"
        self.plan["shifts"] = [-4]
        pose = self.run_trial(0)["candidates"][0]["poses"][0]
        self.assertEqual(pose["anchor"], [109, 125])
        self.assertEqual(pose["rotation"], 270)

    def test_blocking_neighbor(self):
        self.board["components"].append(part("J1", 130, []))
        r = self.run_trial(1)
        self.assertEqual(r["rejected"][1]["closest"], ["C1", "J1"])
        self.assertEqual(r["candidates"], [])

    def test_moving_pair_collision(self):
        self.board["components"].append(part("C2", 160, [("VDD", 5), ("GND", -3)]))
        self.plan["movable"].append("C2")
        self.plan["pairs"].append(dict(self.plan["pairs"][0], target="C2.1"))
        self.assertEqual(self.run_trial(1)["rejected"][1]["closest"], ["C2", "C1"])

    def test_outside_window(self):
        self.plan["window"] = [0, 0, 135, 200]
        self.assertEqual(self.run_trial(1)["rejected"][1]["outside"], ["C1"])

    def test_reject_unsafe(self):
        for key, value in (("locked", True), ("layer", 2),
                           ("pads", self.c["pads"] * 2), ("x", float("nan"))):
            with self.subTest(key=key):
                old = self.c.get(key)
                self.c[key] = value
                self.run_trial(2)
                self.c[key] = old if old is not None else False

    def test_refuse_net_unit_or_scope_mismatch(self):
        self.plan["pairs"][0]["net"] = "GND"
        self.run_trial(2)
        self.plan["pairs"][0]["net"] = "VDD"
        self.plan["movable"] = ["J2"]
        self.run_trial(2)
        self.plan["movable"] = ["C1"]
        self.plan["units"] = "mm"
        self.run_trial(2)

    def test_inconsistent_dump(self):
        self.c["padFailures"] = ["pad3"]
        self.run_trial(2)
        del self.c["padFailures"]
        self.board["y"] = "down"
        self.run_trial(2)
        self.board["y"] = "up"
        self.c["primitiveLock"] = True
        self.run_trial(2)
        self.c["primitiveLock"] = False
        self.c["primitiveId"] = self.board["components"][0]["primitiveId"] = "duplicate"
        self.run_trial(2)
        self.c["primitiveId"] = "distinct"
        self.c["pads"][1]["x"] = -300
        self.run_trial(2)


if __name__ == "__main__":
    unittest.main()

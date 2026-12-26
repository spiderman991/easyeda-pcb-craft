import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_channel.py"


def line(key, net, y, a=10, b=100):
    return dict(primitiveId=key, net=net, layer=1, startX=a, endX=b,
                startY=y, endY=y, lineWidth=6)


class CheckChannelTests(unittest.TestCase):
    def setUp(self):
        self.request = dict(units="mil", layer=1, axis="x", width=6, clearance=5,
                            bounds=[0,0,120,60], nets=[
                                dict(net="A",start=[10,10],end=[100,10]),
                                dict(net="B",start=[10,30],end=[100,30])])
        self.before = dict(capture=dict(projectUuid="a", documentUuid="b", identityVerified=True,
                                       documentType="pcb"),copper=dict(
            availability=dict(routing="available",vias="available"),
            arcsAvailable=True, arcs=[],vias=[],lines=[line("old","A",50)]))
        self.after = copy.deepcopy(self.before)
        self.lines = self.after["copper"]["lines"]
        self.lines.extend([line("a1","A",10,50,10),line("a2","A",10,50,100),line("b","B",30)])

    def verify(self, expected, tolerance="0.00001"):
        with tempfile.TemporaryDirectory() as d:
            files = []
            for i, data in enumerate((self.request, self.before, self.after)):
                p = Path(d, str(i)+".json")
                p.write_bytes(json.dumps(data).encode())
                files.append(p)
            raw = [p.read_bytes() for p in files]
            proc = subprocess.run([sys.executable,"-B",SCRIPT,*files,"--tolerance-mil",tolerance],
                                  capture_output=True, cwd=d,timeout=10)
            self.assertEqual(proc.returncode,expected,proc.stdout+proc.stderr)
            self.assertEqual(raw,[p.read_bytes() for p in files])
            return json.loads(proc.stderr if expected==2 else proc.stdout)

    def test_split_reverse(self):
        self.assertEqual(self.verify(0)["status"],"line_records_match")

    def test_scope(self):
        self.lines[0]["lineWidth"] = 5
        self.after["copper"]["arcs"].append(dict(primitiveId="new"))
        self.assertEqual(len(self.verify(1)["issues"]), 2)

    def test_gap_and_duplicate(self):
        self.lines[2]["startX"] = 51
        self.assertEqual(self.verify(1)["issues"][0]["issue"],"gap")
        self.lines[2]["startX"] = 49
        self.assertEqual(self.verify(1)["issues"][0]["issue"],"overlap")

    def test_wrong_layer_and_extra_same_net(self):
        self.lines[1]["layer"] = 2
        self.lines.append(line("extra","B",30))
        self.assertGreaterEqual(len(self.verify(1)["issues"]), 3)

    def test_reject_missing_or_stale(self):
        self.verify(2,"3")
        self.after["capture"]["documentUuid"]="c"
        self.verify(2)
        self.after["capture"]["documentUuid"]="b"
        self.after["copper"]["arcsAvailable"]=False
        self.verify(2)

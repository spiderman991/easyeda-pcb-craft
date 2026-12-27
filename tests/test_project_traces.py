import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "project_traces.py"


def line(key, net, layer, start, end, width=4):
    return dict(primitiveId=key, net=net, layer=layer, startX=start[0], startY=start[1],
                endX=end[0], endY=end[1], lineWidth=width)


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        self.lines = [line("first", "EN", 2, (10, 20), (40, 20)),
                      line("second", "EN", 2, (50, 30), (40, 20))]
        self.board = dict(capture=dict(projectUuid="p", documentUuid="b", identityVerified=True,
                                       documentType="pcb"), copper=dict(
            availability=dict(routing="available", vias="available"), arcsAvailable=True,
            vias=[], arcs=[], lines=self.lines))

    def project(self, code, *keys, gap="2"):
        with tempfile.TemporaryDirectory() as tmp:
            snap = Path(tmp) / "测试板.json"
            raw = json.dumps(self.board).encode("utf-8-sig")
            snap.write_bytes(raw)
            args = [sys.executable, "-B", SCRIPT, snap, "--onto", "1", "--clearance-mil", gap]
            for key in keys:
                args.extend(["--line", key])
            proc = subprocess.run(args, capture_output=True, cwd=tmp, timeout=10)
            self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
            self.assertEqual(snap.read_bytes(), raw)
            self.assertEqual(list(Path(tmp).iterdir()), [snap])
            return json.loads(proc.stderr if code == 2 else proc.stdout)

    def test_only_projected_layer_and_different_nets(self):
        self.lines.extend([line("near", "EN", 1, (22, 20), (24, 20)),
                           line("other", "CLK", 2, (20, 10), (20, 30)),
                           line("cross", "DQ3", 1, (25, 10), (25, 30)),
                           line("diagonal", "DQ4", 1, (44, 24), (48, 28))])
        r = self.project(1, "first", "second")
        self.assertEqual(r["affected_nets"], ["DQ3", "DQ4"])
        # The diagonal also approaches the first segment's end cap within 6 mil.
        self.assertEqual([(h["line"], h["obstacle"], h["kind"]) for h in r["hits"]], [
            ("first", "cross", "centerline_contact"),
            ("first", "diagonal", "clearance"),
            ("second", "diagonal", "centerline_contact"),
        ])
        self.assertEqual(r["other_lines_checked"], 2)
        self.assertAlmostEqual(r["selected_length_mil"], 30 + 200**0.5)

    def test_width_caps_and_exact_clearance(self):
        self.lines.extend([line("touch", "B", 1, (40, 25), (60, 25), 6),
                           line("near", "C", 1, (5, 23), (0, 26)),
                           line("limit", "D", 1, (10, 14), (40, 14))])
        r = self.project(1, "first")
        self.assertEqual([h["kind"] for h in r["hits"]], ["copper_contact", "clearance"])
        self.assertAlmostEqual(r["hits"][1]["signed_gap_mil"], 34**0.5 - 4)

    def test_partial_coverage_is_visible(self):
        self.board["partial"] = ["unknown pads"]
        self.board["copper"]["arcs"] = [{"primitiveId": "curve"}]
        r = self.project(0, "first")
        self.assertEqual(r["status"], "no_line_conflict_found")
        self.assertEqual(r["partial"], self.board["partial"])
        self.assertEqual(r["untested_arcs"], 1)

    def test_refuse_ambiguous_and_invalid(self):
        self.lines.append(line("other", "C", 2, (5, 30), (4, 29)))
        for keys in [("absent",), ("first", "first"), ("first", "other")]:
            self.project(2, *keys)
        self.project(2, "first", gap="NaN")
        self.lines[0]["layer"] = 1
        self.project(2, "first")
        self.lines[0]["layer"] = 2
        self.board["staleRisk"] = True
        self.project(2, "first")
        self.board["staleRisk"] = False
        self.board["copper"]["availability"]["routing"] = "unknown"
        self.project(2, "first")

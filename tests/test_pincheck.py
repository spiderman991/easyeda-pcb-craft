import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "pincheck.py"
HEADER = "ref,pin,net\n"


class PinCheckTests(unittest.TestCase):
    def check_tables(self, sch, pcb, code):
        with tempfile.TemporaryDirectory() as tmp:
            files = [Path(tmp, name) for name in ("sch.csv", "pcb.csv")]
            for path, text in zip(files, (sch, pcb)):
                path.write_text(text, encoding="utf-8")
            originals = [path.read_bytes() for path in files]
            proc = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), *files], cwd=tmp, capture_output=True,
                encoding="utf-8", timeout=15
            )
            self.assertEqual(proc.returncode, code, proc.stderr + proc.stdout)
            self.assertEqual([path.read_bytes() for path in files], originals)
            self.assertEqual(set(Path(tmp).iterdir()), set(files))
            return json.loads(proc.stderr if code == 2 else proc.stdout)

    def test_bom_quoted_utf8_and_explicit_nc(self):
        source = '\ufeffnet,pin,ref,state\n"通道,正",01,U1,CONNECTED\n,1,U1,nc\n'
        target = 'ref,pin,net,state\nU1,1,,NC\n U1 ,01,"通道,正",\n'
        result = self.check_tables(source, target, 0)
        self.assertEqual(result["matched_keys"], 2)
        self.assertEqual(result["issues"], [])

    def test_empty_and_unknown_are_not_verified_nc(self):
        source = "ref,pin,net,state\nU1,1,,nc\nU1,2,,\nU1,3,GND,unknown\nU1,4,,nc\n"
        target = HEADER + "U1,1,\nU1,2,\nU1,3,GND\nU1,4,NC\n"
        result = self.check_tables(source, target, 1)
        self.assertEqual(result["reason_counts"],
                         {"unknown_pcb": 2, "unknown_sch": 2, "conflicting_mapping": 1})
        self.assertEqual(result["matched_keys"], 0)

    def test_padded_numbers_case_and_missing_keys(self):
        result = self.check_tables(HEADER + "J1,01,A\nJ1,2,CANH\n", HEADER + "J1,1,A\nJ1,2,canh\n", 1)
        reasons = {i["pin"]: i["reasons"] for i in result["issues"]}
        self.assertEqual(reasons, {"01": ["missing_pcb"], "1": ["missing_sch"],
                                   "2": ["conflicting_mapping"]})

    def test_repeated_pads_and_conflict_retain_line_numbers(self):
        source = HEADER + "U1,A,GND\nU1,B,X\nU1,B,X\n"
        target = HEADER + "U1,A,GND\nU1,A,VDD\nU1,B,X\nU1,B,X\n"
        result = self.check_tables(source, target, 1)
        self.assertEqual(result["pcb_rows"], 4)
        first, second = result["issues"]
        self.assertEqual(first["reasons"], ["repeated_pcb", "conflicting_mapping"])
        self.assertEqual([row["line"] for row in first["pcb"]], [2, 3])
        self.assertEqual(second["reasons"], ["repeated_sch", "repeated_pcb"])

    def test_invalid_input_never_passes(self):
        for text in ("", HEADER, "ref,pin,pin,net\nU1,1,1,GND\n", HEADER + "U1,,GND\n",
                     HEADER + "U1,1\n", HEADER + 'U1,1,"GND\n',
                     "ref,pin,net,state\nU1,1,GND,nc\n", "ref,pin,net,state\nU1,1,,connected\n",
                     "ref,pin,net,state\nU1,1,,bogus\n"):
            with self.subTest(text=text):
                result = self.check_tables(HEADER + "U1,1,GND\n", text, 2)
                self.assertEqual(result["input"], "pcb")
                self.assertTrue(result["error"])

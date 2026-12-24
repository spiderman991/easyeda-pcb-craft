"""Artificial records only. Exercise the two actual command-line entry points."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def row(kind, key, body):
    header = {"type": kind, "id": key}
    return json.dumps(header) + "||" + ("" if body is None else json.dumps(body)) + "|\n"


def sample(board="demo", uid="p", net="VCC", width=8):
    return "".join([
        row("DOCHEAD", "header", {"docType": "PCB", "uuid": uid}),
        row("META", "meta", {"title": "Demo", "board": board}),
        row("COMPONENT", "c", {"x": 10, "y": 25}),
        row("ATTR", "a", {"key": "Designator", "parentId": "c", "value": "U1"}),
        row("PAD_NET", json.dumps(["PAD_NET", "c", "01", "pad1"]), {"padNet": net}),
        row("LINE", "l", {"layerId": 2, "netName": net, "width": width}),
        row("STRING", "txt", {"text": "contains || inside a string"}),
        row("FILL", "old", None),
    ])


class OfflineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.write("pins.csv", "ref,pin,net\nU1,01,VCC\n")
        self.write("a.epru", sample())

    def write(self, name, data):
        (self.root / name).write_text(data, encoding="utf-8")

    def call(self, code, *args, tool="pcb_diff.py"):
        def snapshot():
            return {p.name: p.read_bytes() for p in self.root.iterdir()}
        before = snapshot()
        run = subprocess.run([sys.executable, "-B", str(SCRIPTS / tool), *args],
                             capture_output=True, cwd=self.root, encoding="utf-8", timeout=15)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        self.assertEqual(before, snapshot())
        return json.loads(run.stderr if code == 2 else run.stdout)

    def test_archive_multiple_pages(self):
        text = (row("DOCHEAD", "h", {"docType": "FOOTPRINT"}) +
                row("LINE", "l", {"width": 7}) + sample() + sample(uid="q", width=12))
        with zipfile.ZipFile(self.root / "多板.epro2", "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("nested/demo.epru", text.encode("utf-8-sig"))
            archive.writestr("thumbnail.webp", b"dummy")
        pages = self.call(0, "list", "多板.epro2")["pcbs"]
        self.assertEqual([page["pcb"] for page in pages], ["p", "q"])
        self.assertEqual(pages[0]["counts"]["LINE"], 1)
        self.assertEqual(pages[0]["tombstones"], 1)
        result = self.call(0, "diff", "a.epru", "多板.epro2", "--pcb", "p")
        self.assertEqual(result["changes"], 0)
        self.call(0, "pins.csv", "多板.epro2", "--pcb", "p", tool="pincheck.py")

    def test_protected_changes_and_omitted_rows(self):
        self.write("b.epru", sample(width=10) + row("VIA", "v", {"centerX": 18}))
        args = ("diff", "a.epru", "b.epru", "--pcb", "p", "--expect", "LINE:l")
        r = self.call(1, *args, "--limit", "1")
        self.assertEqual([r["changes"], r["unlisted"], r["omitted"]], [2, 1, 1])
        self.assertEqual(r["details"][0]["key"], "VIA:v")
        r = self.call(0, *args, "--expect", "VIA:v", "--limit", "0")
        self.assertEqual(r["details"][0]["changed_fields"], ["width"])
        self.assertEqual(r["details"][0]["before"]["width"], 8)
        r = self.call(1, *args, "--expect", "VIA:v", "--expect", "ARC:arc1")
        self.assertEqual(r["expected_but_unchanged"], ["ARC:arc1"])

    def test_renumbering_and_compound_ids(self):
        self.write("b.epru", sample().replace('"id": "l"', '"id": "renamed"'))
        r = self.call(1, "diff", "a.epru", "b.epru", "--pcb", "p")
        self.assertEqual({x["change"] for x in r["details"]}, {"added", "removed"})
        self.write("b.epru", sample(net="GND"))
        r = self.call(1, "diff", "a.epru", "b.epru", "--pcb", "p")
        self.assertEqual(r["changes"], 2)

    def test_number_precision_and_boolean(self):
        for number, code in (("8.0", 0), ("8.000000000000000001", 1)):
            self.write("b.epru", sample().replace('"width": 8', '"width": ' + number))
            self.call(code, "diff", "a.epru", "b.epru", "--pcb", "p")
        self.write("a.epru", sample() + row("VIA", "v", {"locked": True}))
        self.write("b.epru", sample() + row("VIA", "v", {"locked": 1}))
        self.call(1, "diff", "a.epru", "b.epru", "--pcb", "p")

    def test_missing_identity_rejected(self):
        for text in (sample(board="other"), sample(uid="q"), sample(board=""),
                     sample().splitlines(True)[0], "".join(sample().splitlines(True)[:2])):
            with self.subTest(text=text[:60]):
                self.write("b.epru", text)
                self.call(2, "diff", "a.epru", "b.epru", "--pcb", "p")
        self.assertTrue(self.call(0, "list", "b.epru")["pcbs"][0]["comparison_blockers"])

    def test_malformed_and_log_conflicts(self):
        for text in ("", "[]||{}|", sample() + "truncated", sample() + sample(),
                     sample() + row("LINE", "l", {"width": 5}),
                     sample() + row("DELETE_DOC", "d", {"isDelete": True}),
                     sample() + '{"type":"VIA","id":"v"}||',
                     sample() + '{"type":"VIA","id":"v"}||{"n":1,"n":2}|'):
            with self.subTest(tail=text[-48:]):
                self.write("bad.epru", text)
                self.call(2, "list", "bad.epru")
        with zipfile.ZipFile(self.root / "bad.epro2", "w") as archive:
            archive.writestr("first.epru", sample())
            archive.writestr("second.epru", sample())
        self.call(2, "list", "bad.epro2")

    def test_native_unknown_or_unmapped(self):
        def check(source, status):
            self.write("b.epru", source)
            return self.call(status, "pins.csv", "b.epru", "--pcb", "p", tool="pincheck.py")

        self.assertEqual(check(sample(net=""), 1)["issues"][0]["reasons"], ["unknown_pcb"])
        self.assertEqual(check(sample(net="GND"), 1)["issues"][0]["reasons"], ["conflicting_mapping"])
        repeated = row("PAD_NET", json.dumps(["PAD_NET", "c", "01", "pad2"]), {"padNet": "VCC"})
        self.assertEqual(check(sample() + repeated, 1)["reason_counts"], {"repeated_pcb": 1})
        check(sample() + row("PAD_NET", "invalid", {}), 2)
        check(sample().replace('"parentId": "c"', '"parentId": "missing"'), 2)
        extra = (row("COMPONENT", "d", {"x": 0}) +
                 row("ATTR", "b", {"key": "Designator", "parentId": "d", "value": "J9"}))
        self.assertEqual(check(sample() + extra, 1)["native"]["components_without_pad_net"], ["J9"])
        pad = row("PAD", "standalone", {"netName": "VCC"})
        self.assertEqual(check(sample() + pad, 1)["native"]["standalone_pad_records"], 1)


if __name__ == "__main__":
    unittest.main()

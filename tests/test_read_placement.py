"""Exercise the desktop function body with a local mock, never an EDA session."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
MOCK = r"""
const source = require("fs").readFileSync(0, "utf8")
const AsyncFunction = Object.getPrototypeOf(async () => {}).constructor
const args = {project:"p", pcb:"b", tab:"t", refs:["U1","C1"]}
const mode = process.argv[1]
const calls = [], boxes = []
let reads = 0, lists = 0
function obj(id,x,extra) {
  const fields = {PrimitiveId:id,X:x,Y:0,Layer:1,Rotation:0,...extra}
  return Object.fromEntries(Object.entries(fields).map(([k,v])=>["getState_"+k,()=>v]))
}
const eda = {
  dmt_Project:{ getCurrentProjectInfo:async()=>({uuid:mode==="project"?"q":"p"}) },
  dmt_SelectControl:{getCurrentDocumentInfo:async()=>({
    uuid:mode==="pcb"?"other":"b",parentProjectUuid:"p",documentType:3,
    tabId:++reads>1 && mode==="tab"?"switched":"t"
  })},
  pcb_PrimitiveComponent:{
    getAll:async()=>{
      lists++
      return ["U1","C1","J1"].map((ref,i)=>obj(ref,i*100+(mode==="move"?lists:0),
        {Designator:ref,PrimitiveLock:mode==="locked" && ref==="C1"}))
    },
    getAllPinsByPrimitiveId:async id=>{
      calls.push(id)
      const pin=(n,x,net)=>obj(id+n,x,{ParentComponentPrimitiveId:mode==="parent"?"wrong":id,
        PadNumber:n,Net:net})
      return id==="U1"?[pin(3,10,"VDD")]:[pin(1,95,"VDD"),pin(2,105,"GND")]
    }
  },
  pcb_Primitive:{getPrimitivesBBox:async ids=>{
    if (!Array.isArray(ids)||ids.length!==1) throw Error("wrong bbox request")
    boxes.push(ids[0])
    if(mode==="missing" && ids[0]==="J1")return undefined
    const x={U1:0,C1:100,J1:200}[ids[0]]
    return {minX:x-10,maxX:x+10,minY:-10,maxY:10}
  }}
}
new AsyncFunction("eda","__CLI__",source)(eda,{args})
  .then(value=>console.log(JSON.stringify({value,calls,boxes})))
  .catch(e=>console.log(JSON.stringify({error:String(e)})))
"""


@unittest.skipUnless(NODE, "Optional Node runtime unavailable")
class TestDesktopPlacement(unittest.TestCase):
    def probe(self, mode):
        run = subprocess.run(
            [NODE, "-e", MOCK, mode], capture_output=True, check=True, timeout=10,
            input=(ROOT / "scripts/read_placement.js").read_bytes(),
        )
        return json.loads(run.stdout)

    def test_selected_pads_and_all_boxes_feed_offline_planner(self):
        response = self.probe("ok")
        self.assertCountEqual(response["calls"], ["U1", "C1"])
        self.assertCountEqual(response["boxes"], ["U1", "C1", "J1"])
        board = response["value"]
        self.assertEqual(board["units"], "mil")
        self.assertTrue(board["partial"])
        self.assertTrue(board["capture"]["identityVerified"])
        parts = {c["designator"]: c for c in board["components"]}
        self.assertNotIn("pads", parts["J1"])
        self.assertEqual(parts["J1"]["availability"]["pads"], "not_requested")
        req = dict(units="mil", layer=1, window=[-50, -50, 250, 50], minBoxGap=5,
                   distances=[30, 185], movable=["C1"], pairs=[
                       dict(source="U1.3", target="C1.1", net="VDD", out="right", turns=[0])])
        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder) / name for name in ("input.json", "request.json")]
            for path, data in zip(paths, (board, req)):
                path.write_text(json.dumps(data), encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", ROOT / "scripts/place_by_pin.py", *paths],
                                 capture_output=True, check=True, timeout=10)
            result = json.loads(run.stdout)
        self.assertEqual(result["candidates"][0]["poses"][0]["anchor"], [45, 0])
        self.assertIn("J1", result["rejected"][0]["closest"])

    def test_fail_closed(self):
        for mode in ("project", "pcb", "tab", "parent", "move", "missing"):
            with self.subTest(mode=mode):
                self.assertIn("error", self.probe(mode))

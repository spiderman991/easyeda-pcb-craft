import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "pdn_budget.py"


class BudgetTests(unittest.TestCase):
    def estimate(self, code=0, **changes):
        values = dict(allow_mv=60, reserve_mv=15, dc_a=2, supply_mohm=4,
                      return_mohm=3.5, step_a=1.5)
        values.update(changes)
        args = [sys.executable, "-B", SCRIPT]
        for name, value in values.items():
            if value is not None:
                args.append("--" + name.replace("_", "-") + "=" + str(value))
        proc = subprocess.run(args, capture_output=True, timeout=10)
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        if code == 2:
            self.assertFalse(proc.stdout)
            self.assertNotIn(b"Traceback", proc.stderr)
        else:
            return json.loads(proc.stdout)

    def test_both_paths_and_units(self):
        r = self.estimate(hold_us=2, edge_mv=10)
        self.assertEqual((r["supply_drop_mv"], r["return_rise_mv"]), (8, 7))
        self.assertEqual((r["dynamic_margin_mv"], r["target_mohm"]), (30, 20))
        self.assertEqual((r["charge_margin_mv"], r["effective_cap_uf"]), (20, 150))

    def test_no_assumed_hold_time(self):
        r = self.estimate()
        self.assertIsNone(r["effective_cap_uf"])
        self.assertIsNone(r["charge_margin_mv"])

    def test_no_margin(self):
        r = self.estimate(1, allow_mv=29)
        self.assertEqual(r["dynamic_margin_mv"], -1)
        self.assertIsNone(r["target_mohm"])
        r = self.estimate(1, hold_us=2, edge_mv=30)
        self.assertEqual(r["status"], "no_charge_margin")
        self.assertEqual(r["target_mohm"], 20)
        self.assertIsNone(r["effective_cap_uf"])

    def test_decimal_boundary(self):
        r = self.estimate(1, allow_mv="0.3", reserve_mv="0.1", supply_mohm="0.05",
                          return_mohm="0.05")
        self.assertEqual(r["dynamic_margin_mv"], 0)
        self.assertIsNone(r["target_mohm"])

    def test_bad_inputs(self):
        for values in [dict(step_a=0), dict(step_a=3), dict(reserve_mv=-1), dict(hold_us=3),
                       dict(edge_mv=0), dict(return_mohm=None), dict(dc_a="nan"),
                       dict(allow_mv="1e500"), dict(supply_mohm="1m")]:
            with self.subTest(values=values):
                self.estimate(2, **values)

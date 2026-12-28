"""Offline fixtures. No editor, package downloads, network or user profiles."""
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "scripts"), *sys.path]):
    import eda


class CliTests(unittest.TestCase):
    def test_install_menu_targets(self):
        for choice, expected in (("5", "codex"), ("7", "deepseek"), ("8", "claude")):
            with patch("builtins.input", return_value=choice), patch("builtins.print"), \
                    patch.object(eda, "install") as install:
                eda.execute(eda.menu())
                install.assert_called_once_with(expected, dry_run=False)

    def test_install_dsh_preview(self):
        with patch.object(eda, "install") as install:
            eda.execute(["install", "--target", "dsh", "--dry-run"])
            install.assert_called_once_with("dsh", dry_run=True)

    def setUp(self):
        self.active = {"documentType": "pcb", "projectUuid": "project", "documentUuid": "board",
                       "tabId": "tab"}
        self.browser = {"windowId": "browser-1", "host": {"kind": "browser"},
                        "context": self.active, "connectorVersion": "1.27.1"}
        self.health = {"status": "found", "found": {"raw": {
            "version": "v1.27.0", "windows": [self.browser]}}}
        self.ready = {"active": self.active, "ready": True, "componentCount": 12}
        self.sessions = [{"sessionId": 5, "status": "alive", "origin": "user"}]
        self.cli = self.mock("find_cli", return_value=Path("mock-cli"))
        self.call = self.mock("call")

    def mock(self, name, **kwargs):
        ctx = patch.object(eda, name, **kwargs)
        self.addCleanup(ctx.stop)
        return ctx.start()

    def native(self, *values):
        self.call.side_effect = [(0, {"ok": True, "value": v}) for v in values]

    def test_desktop_counts_empty_board_without_drc(self):
        self.native({"connected": True}, self.sessions, {**self.active, "componentCount": 0})
        result = eda.execute(["desktop"])
        self.assertEqual(result["componentCount"], 0)
        self.assertIn("5", self.call.call_args.args)
        source = self.call.call_args.kwargs["source"]
        for action in ("pcb_Drc", "openDocument(", "save(", "rebuild"):
            self.assertNotIn(action, source)

    def test_native_failure_and_non_pcb(self):
        self.native({"connected": False})
        with self.assertRaises(eda.Problem):
            eda.desktop()
        self.native({"connected": True}, self.sessions, {**self.active, "documentType": "sch"})
        with self.assertRaises(eda.Problem):
            eda.desktop()
        self.native({"connected": True}, self.sessions, {"issue": "switched"})
        with self.assertRaises(eda.Problem):
            eda.desktop()

    def test_multiple_sessions_need_selection(self):
        self.native({"connected": True}, self.sessions + [{"sessionId": 6, "status": "alive"}])
        with self.assertRaises(eda.Problem):
            eda.desktop()
        self.assertEqual(self.call.call_count, 2)

    def test_bound_desktop_drc(self):
        info = dict(self.active, componentCount=4)
        summary = {"state": "passed", "totalCount": 0, "failedItems": 0, "violations": 0}
        for changes, expected in [({}, True), ({"state": "failed"}, False),
                                  ({"failedItems": 1}, False), ({"violations": 2}, False)]:
            self.native({"connected": True}, self.sessions, dict(info, drc={**summary, **changes}))
            result = eda.execute(["desktop", "--session", "5", "--pcb", "board", "--drc"])
            self.assertIs(result["drc"]["passed"], expected)
            self.assertIn("checkDetailed", self.call.call_args.kwargs["source"])
        self.native({"connected": True}, self.sessions, dict(info, drc=dict(summary, state="notChecked")))
        with self.assertRaises(eda.Problem):
            eda.desktop("5", "board", True)

    def test_web_switch_or_wrong_host(self):
        self.call.side_effect = [(0, self.health), (0, dict(self.ready, active=dict(self.active, tabId="new")))]
        with self.assertRaises(eda.Problem):
            eda.web()
        self.browser["host"] = {"kind": "electron"}
        self.call.side_effect = [(0, self.health)]
        with self.assertRaises(eda.Problem):
            eda.web()

    def test_explicit_browser(self):
        self.health["found"]["raw"]["windows"].append(dict(self.browser, windowId="browser-2"))
        self.call.side_effect = [(0, self.health), (0, self.health), (0, self.ready)]
        with self.assertRaises(eda.Problem):
            eda.web()
        result = eda.execute(["web", "--window", "browser-2", "--pcb", "board"])
        self.assertEqual(result["componentCount"], 12)
        self.assertEqual(self.call.call_args.args[1:],
                         ("doc", "ready", "board", "--window", "browser-2", "--json"))

    def test_web_mismatch_and_missing_service(self):
        self.call.side_effect = [(1, {"status": "not_found"}), (0, self.health), (0, self.health)]
        with self.assertRaises(eda.Problem):
            eda.web()
        with self.assertRaises(eda.Problem):
            eda.web(pcb="other")
        self.browser["connectorVersion"] = "1.23.2"
        with self.assertRaises(eda.Problem):
            eda.web()

    def test_existing_service_not_restarted(self):
        self.call.return_value = (0, self.health)
        with patch.object(subprocess, "run", side_effect=AssertionError):
            self.assertFalse(eda.start_web(Path("mock-cli"))["started"])

    def test_prepare_only(self):
        with patch.object(eda.web_runtime, "prepare", return_value=(Path("cli"), Path("connector"))):
            self.assertTrue(eda.execute(["setup-web", "--prepare-only"])["verified"])
        self.call.assert_not_called()

    def test_cross_backend_diagnostics(self):
        self.call.side_effect = [(0, {"ok": True, "value": {"connected": False}}), (0, self.health)]
        result = eda.doctor()
        self.assertFalse(result["desktop"]["connected"])
        self.assertTrue(result["web"]["connected"])

    def test_interactive_window_selection(self):
        self.native({"connected": True}, self.sessions + [{"sessionId": 7, "status": "alive"}],
                    {"connected": True}, self.sessions + [{"sessionId": 7, "status": "alive"}],
                    {**self.active, "componentCount": 2})
        with patch("builtins.input", side_effect=["1", "2", "0"]), patch("builtins.print"):
            self.assertEqual(eda.interactive(), 0)
        self.assertIn("7", self.call.call_args.args)

    def test_interactive_file_path_printed_literally(self):
        filename = str(Path("demo folder") / "connector.eext")
        self.mock("execute", return_value={"extension": filename})
        with patch("builtins.input", side_effect=["2", "0"]), patch("builtins.print") as output:
            self.assertEqual(eda.interactive(), 0)
        output.assert_any_call(filename)


if __name__ == "__main__":
    unittest.main()

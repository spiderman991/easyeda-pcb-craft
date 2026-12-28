"""All source packages, homes and project directories in these tests are temporary."""

import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlsplit


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "install_skill.py"
SPEC = importlib.util.spec_from_file_location("install_skill", SCRIPT)
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


class PackageTests(unittest.TestCase):
    def test_installed_references_resolve_inside_package(self):
        root = SCRIPT.parents[1]
        manifest = set(installer.FILES)
        self.assertEqual(len(manifest), len(installer.FILES))
        for name in manifest:
            path = root / name
            self.assertTrue(path.is_file(), name)
            if not name.endswith(".md"):
                continue
            for link in re.findall(r"\]\(([^)\s]+)\)", path.read_text(encoding="utf-8")):
                target = urlsplit(link)
                if target.scheme or not target.path:
                    continue
                local = (path.parent / unquote(target.path)).resolve().relative_to(root)
                self.assertIn(local.as_posix(), manifest, f"{name} -> {link}")


class InstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.home = root / "user"
        self.home.mkdir()
        self.source = root / "技能 main"
        self.custom = root / "custom"
        self.default = self.home / ".agents" / "skills" / installer.NAME
        for name in installer.FILES:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(SCRIPT.read_bytes() if name == "scripts/install_skill.py"
                             else name.encode("utf-8"))
        for context in (patch.object(installer, "SOURCE", self.source),
                        patch.object(Path, "home", return_value=self.home),
                        patch.dict(os.environ, {"CODEX_HOME": str(self.custom)})):
            context.start()
            self.addCleanup(context.stop)

    def test_dsh_coexists_with_codex_and_claude(self):
        with patch.dict(os.environ, {"DSH_HOME": ""}):
            target = self.home / ".dsh" / "skills" / installer.NAME
            self.assertEqual(installer.install("deepseek", True)["status"], "would_install")
            self.assertFalse(target.exists())
            for name, path in (("codex", self.default),
                               ("claude", self.home / ".claude" / "skills" / installer.NAME),
                               ("deepseek", target)):
                result = installer.install(name)
                self.assertEqual(result["path"], str(path))
                self.assertEqual(result["status"], "installed")
                self.assertTrue((path / "scripts/channel_plan.py").is_file())
            self.assertEqual(installer.install("dsh")["status"], "unchanged")
            (target / "SKILL.md").write_bytes(b"custom")
            with self.assertRaises(RuntimeError):
                installer.install("deepseek")
            self.assertEqual((target / "SKILL.md").read_bytes(), b"custom")
            self.assertEqual(installer.install()["status"], "unchanged")
            self.assertEqual(installer.install("claude")["status"], "unchanged")

    def test_dsh_home_override(self):
        with patch.dict(os.environ, {"DSH_HOME": str(self.custom)}):
            r = installer.install("dsh")
            self.assertEqual(Path(r["path"]), self.custom / "skills" / installer.NAME)
        with patch.dict(os.environ, {"DSH_HOME": "relative"}):
            with self.assertRaises(ValueError):
                installer.install("deepseek")

    def test_dry_run_does_not_create_directories(self):
        result = installer.install(dry_run=True)
        self.assertEqual(result["status"], "would_install")
        self.assertEqual(result["path"], str(self.default))
        self.assertFalse(self.custom.exists())
        self.assertFalse(list(self.home.iterdir()))
        with self.assertRaises(ValueError):
            installer.install("invalid")

    def test_allowlist_and_idempotence(self):
        for name in ["scripts/debug.py", "backups/board.epro2", "references/notes.md", ".env"]:
            extra = self.source / name
            extra.parent.mkdir(exist_ok=True)
            extra.write_bytes(b"private")
        result = installer.install()
        self.assertEqual(result["status"], "installed")
        actual = {p.relative_to(self.default).as_posix() for p in self.default.rglob("*") if p.is_file()}
        self.assertEqual(actual, set(installer.FILES))
        skill = self.default / "SKILL.md"
        os.utime(skill, (1600000000, 1600000000))
        before = skill.stat().st_mtime_ns
        self.assertEqual(installer.install()["status"], "unchanged")
        self.assertEqual(before, skill.stat().st_mtime_ns)

    def test_legacy_locations_are_reused_without_overwriting_changes(self):
        for location in (self.custom, self.home / ".codex"):
            with self.subTest(location=location):
                installer.install()
                existing = location / "skills" / installer.NAME
                existing.parent.mkdir(parents=True)
                self.default.rename(existing)
                self.assertEqual(installer.install()["path"], str(existing))
                skill = existing / "SKILL.md"
                skill.write_bytes(b"my version")
                for dry in (True, False):
                    with self.assertRaisesRegex(RuntimeError, "备份"):
                        installer.install(dry_run=dry)
                self.assertEqual(skill.read_bytes(), b"my version")
                self.assertFalse(self.default.exists())
                existing.rename(location / "saved")

    def test_multiple_installations_are_not_resolved_by_guessing(self):
        for directory in (self.custom, self.home / ".codex"):
            (directory / "skills" / installer.NAME).mkdir(parents=True)
        with self.assertRaisesRegex(RuntimeError, "多份"):
            installer.install()
        self.assertFalse(self.default.exists())

    def test_claude_missing_file_and_partial_target(self):
        destination = self.home / ".claude" / "skills" / installer.NAME
        self.assertEqual(installer.install("claude")["path"], str(destination))
        (destination / "scripts/eda.py").unlink()
        with self.assertRaisesRegex(RuntimeError, "备份"):
            installer.install("claude")
        self.assertFalse((destination / "scripts/eda.py").exists())
        (self.source / "SKILL.md").unlink()
        with self.assertRaisesRegex(ValueError, "SKILL.md"):
            installer.install()
        self.assertFalse(self.default.exists())

    def test_failed_copy_leaves_no_partial_package(self):
        with patch.object(Path, "write_bytes", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                installer.install()
        self.assertFalse(list(self.default.parent.iterdir()))

    def test_project_command_uses_working_directory(self):
        project = self.home / "workspace"
        project.mkdir()
        command = [sys.executable, "-B", str(self.source / "scripts/install_skill.py"),
                   "--target", "project"]
        # Isolate the home for this subprocess too.
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        for args, expected in [(["--dry-run"], "would_install"), ([], "installed"), ([], "unchanged")]:
            proc = subprocess.run(command + args, cwd=project, env=env,
                                  capture_output=True, timeout=15)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(result["status"], expected)
            self.assertEqual(Path(result["path"]), project / ".agents" / "skills" / installer.NAME)
        self.assertFalse(self.default.exists())
        skill = Path(result["path"]) / "SKILL.md"
        skill.write_bytes(b"my project")
        proc = subprocess.run(command, cwd=project, env=env, capture_output=True, timeout=15)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("备份", json.loads(proc.stderr)["error"])
        self.assertEqual(skill.read_bytes(), b"my project")


if __name__ == "__main__":
    unittest.main()

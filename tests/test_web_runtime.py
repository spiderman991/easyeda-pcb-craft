import hashlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "scripts"), *sys.path]):
    import web_runtime as runtime


class Response(io.BytesIO):
    status = 200

    def __init__(self, data, size=None):
        super().__init__(data)
        self.headers = {} if size is None else {"Content-Length": str(size)}

    def geturl(self):
        return "https://release-assets.githubusercontent.com/download"


class WebRuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "cache"
        self.source = Path(tmp.name) / "offline"
        self.source.mkdir()
        self.start(patch.dict(os.environ, EDA_CRAFT_HOME=str(self.home)))
        self.network = self.start(patch.object(runtime.urllib.request, "build_opener"))
        self.network.side_effect = AssertionError("unexpected network access")
        self.cli, self.ext = runtime.paths()
        self.asset = runtime._cli_asset()
        self.data = {self.asset: b"fake cli", self.ext.name: b"fake connector"}
        for name, data in self.data.items():
            (self.source / name).write_bytes(data)
        self.start(patch.dict(runtime._SHA256, {
            name: hashlib.sha256(data).hexdigest() for name, data in self.data.items()
        }))

    def start(self, mock_patch):
        self.addCleanup(mock_patch.stop)
        return mock_patch.start()

    def test_platforms(self):
        for system, arch, filename in [
            ("Windows", "AMD64", "easyeda_windows_amd64.exe"),
            ("Darwin", "x86_64", "easyeda_darwin_amd64"),
            ("Darwin", "arm64", "easyeda_darwin_arm64"),
            ("Linux", "x86_64", "easyeda_linux_amd64"),
            ("Linux", "aarch64", "easyeda_linux_arm64"),
        ]:
            with self.subTest(system=system, arch=arch), patch.object(
                runtime.platform, "system", return_value=system
            ), patch.object(runtime.platform, "machine", return_value=arch):
                self.assertEqual(runtime._cli_asset(), filename)
                self.assertEqual(runtime.paths()[0].parent, self.home / "1.27.0")
        with patch.object(runtime.platform, "machine", return_value="mips"):
            with self.assertRaises(RuntimeError):
                runtime.prepare()
        self.assertFalse(self.home.exists())

    def test_offline_and_cached(self):
        expected = (self.cli, self.ext)
        self.assertEqual(runtime.prepare(self.source), expected)
        self.assertEqual(self.cli.read_bytes(), self.data[self.asset])
        self.assertEqual(self.ext.read_bytes(), self.data[self.ext.name])
        if os.name != "nt":
            self.assertTrue(os.access(self.cli, os.X_OK))
        runtime.verify_cli(self.cli)
        self.assertEqual(runtime.prepare(), expected)
        self.network.assert_not_called()

    def test_reject_corrupt_cached_files_without_replacing(self):
        runtime.prepare(self.source)
        for target in (self.cli, self.ext):
            original = target.read_bytes()
            target.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                runtime.prepare(self.source)
            if target == self.cli:
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    runtime.verify_cli(self.cli)
            self.assertEqual(target.read_bytes(), b"corrupt")
            target.write_bytes(original)
        runtime.verify_cli(self.source / "external-cli")

    def test_missing_offline_file_never_falls_back_to_network(self):
        (self.source / self.ext.name).unlink()
        with self.assertRaises(FileNotFoundError):
            runtime.prepare(self.source)
        self.assertFalse(self.cli.exists())
        self.network.assert_not_called()

    def test_bad_offline_connector_leaves_no_cli(self):
        (self.source / self.ext.name).write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            runtime.prepare(self.source)
        self.assertEqual(list(self.cli.parent.iterdir()), [])

    def test_concurrent_file_is_not_replaced(self):
        verify = runtime._verify_stream

        def concurrent_install(stream, asset, output=None):
            verify(stream, asset, output)
            if asset == self.ext.name and output is not None:
                self.cli.write_bytes(b"concurrent file")

        with patch.object(runtime, "_verify_stream", side_effect=concurrent_install):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                runtime.prepare(self.source)
        self.assertEqual(self.cli.read_bytes(), b"concurrent file")
        self.assertEqual(list(self.cli.parent.iterdir()), [self.cli])

    def test_download(self):
        self.network.side_effect = None
        request = self.network.return_value.open
        request.side_effect = [Response(data, len(data)) for data in self.data.values()]
        self.assertEqual(runtime.prepare(), (self.cli, self.ext))
        self.assertEqual([call.args[0] for call in request.call_args_list],
                         [runtime._BASE + name for name in self.data])
        self.assertEqual(self.cli.read_bytes(), self.data[self.asset])
        self.assertEqual(self.ext.read_bytes(), self.data[self.ext.name])

    def test_reject_bad_download_or_excess_size(self):
        self.network.side_effect = None
        for response, reason in [(Response(b"bad"), "SHA-256"),
                                 (Response(b"x", 100), "大小"),
                                 (Response(b"x" * 20), "大小")]:
            self.network.return_value.open.return_value = response
            with self.subTest(reason=reason), patch.object(runtime, "_limit", return_value=10):
                with self.assertRaisesRegex(ValueError, reason):
                    runtime.prepare()
                self.assertEqual(list(self.cli.parent.iterdir()), [])

    def test_block_downgrade_and_unrelated_redirects(self):
        for url in ("http://github.com/file", "https://example.com/file", "file:///tmp/test"):
            with self.assertRaisesRegex(ValueError, "HTTPS"):
                runtime._ReleaseRedirect().redirect_request(None, None, 302, "", {}, url)


if __name__ == "__main__":
    unittest.main()

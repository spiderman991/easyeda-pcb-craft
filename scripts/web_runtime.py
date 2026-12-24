"""Fetch and verify the pinned Web EDA bridge. This module never runs it."""

import hashlib
import os
import platform
import stat
import tempfile
import urllib.request
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlsplit


VERSION = "1.27.0"
_BASE = f"https://github.com/zhoushoujianwork/easyeda-agent/releases/download/v{VERSION}/"
_CONNECTOR = "easyeda-agent-connector.eext"
# https://github.com/zhoushoujianwork/easyeda-agent/releases/expanded_assets/v1.27.0
_SHA256 = {
    "easyeda_darwin_amd64": "3680f95a32a75cce7ac932b0a7c5ef6cdd8d49d3c0b9dbbe9328f86769e72662",
    "easyeda_darwin_arm64": "71346f610a556b72bc42a22630a3547569726035b9289e983945b95bd87185b2",
    "easyeda_linux_amd64": "4a23b7ca2d85a3f564babade9cd31ea93bf98e550c1a16a7d424602a30832a20",
    "easyeda_linux_arm64": "ff28c20c0f70fd3a60cd698be64a46b14b047d1b1a69044536eede9126029b05",
    "easyeda_windows_amd64.exe": "2dbc72947faeb59112684e17454a2ec6276afea7f23261dced40adab88b5325e",
    _CONNECTOR: "9e18f4da503400882102dbe59161b9526402b38db9ca7012d2fe62453a5382d4",
}


def _cli_asset():
    system = platform.system().lower()
    machine = platform.machine().lower()
    arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(machine, machine)
    name = f"easyeda_{system}_{arch}" + (".exe" if system == "windows" else "")
    if name not in _SHA256:
        raise RuntimeError(f"easyeda-agent v{VERSION} 没有适用于 {system}/{machine} 的 CLI")
    return name


def paths():
    """Return the managed CLI and connector locations without touching disk."""
    root = os.environ.get("EDA_CRAFT_HOME") or "~/.easyeda-pcb-craft"
    folder = Path(root).expanduser().absolute() / VERSION
    binary = "easyeda.exe" if platform.system() == "Windows" else "easyeda"
    return folder / binary, folder / _CONNECTOR


def _check_url(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc.lower() not in {
        "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"
    }:
        raise ValueError("仅允许从 GitHub Releases 通过 HTTPS 下载")


class _ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _limit(asset):
    return (8 if asset == _CONNECTOR else 48) * 1024 * 1024


def _verify_stream(stream, asset, output=None):
    digest = hashlib.sha256()
    remaining = _limit(asset)
    while True:
        block = stream.read(min(256 * 1024, remaining + 1))
        if not block:
            break
        remaining -= len(block)
        if remaining < 0:
            raise ValueError(f"{asset} 超过大小限制")
        digest.update(block)
        if output is not None:
            output.write(block)
    if digest.hexdigest() != _SHA256[asset]:
        raise ValueError(f"{asset} 的 SHA-256 与 v{VERSION} 发布值不符，请检查文件来源")


def _local_file(path):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"需要普通文件，不能使用目录或符号链接 {path}")
    return path.open("rb")


def _verify(path, asset):
    with _local_file(path) as stream:
        _verify_stream(stream, asset)


def verify_cli(path):
    """Verify the managed CLI only. Independently supplied executables are external."""
    cli, _ = paths()
    candidate = Path(path).expanduser().absolute()
    if candidate == cli or candidate.resolve() == cli.resolve():
        _verify(cli, _cli_asset())


def _download(asset, output):
    url = _BASE + asset
    _check_url(url)
    opener = urllib.request.build_opener(_ReleaseRedirect())
    try:
        with opener.open(url, timeout=45) as response:
            _check_url(response.geturl())
            size = response.headers.get("Content-Length")
            if response.status != 200:
                raise RuntimeError(f"下载 {asset} 失败，HTTP {response.status}")
            if size is not None and not 0 < int(size) <= _limit(asset):
                raise ValueError(f"{asset} 的下载大小无效或超过限制")
            _verify_stream(response, asset, output)
    except (HTTPException, OSError) as exc:
        raise RuntimeError(f"下载 {url} 失败，可改用离线目录 ({exc})") from exc


def prepare(source_dir=None):
    """Verify cached assets and install missing ones from GitHub or an offline directory."""
    cli, connector = paths()
    assets = {cli: _cli_asset(), connector: _CONNECTOR}
    missing = {}
    for target, asset in assets.items():
        try:
            _verify(target, asset)
        except FileNotFoundError:
            missing[target] = asset
    if not missing:
        return cli, connector

    cli.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cli.parent) as staging:
        for target, asset in missing.items():
            with (Path(staging) / asset).open("xb") as output:
                if source_dir is None:
                    _download(asset, output)
                else:
                    folder = Path(source_dir).expanduser()
                    source = folder / asset
                    if not source.exists() and (folder / target.name).exists():
                        source = folder / target.name
                    with _local_file(source) as stream:
                        _verify_stream(stream, asset, output)

        # Publish only after both digests match. Neither operation can replace
        # a target created by a concurrent installer.
        for target, asset in missing.items():
            staged = Path(staging) / asset
            if os.name != "nt":
                staged.chmod(0o700 if target == cli else 0o600)
            try:
                if os.name == "nt":
                    staged.rename(target)
                else:
                    os.link(staged, target)
            except FileExistsError:
                _verify(target, asset)
    return cli, connector

"""Install the bundled skill locally. Never download dependencies or replace an installation."""

import argparse
import json
import os
from pathlib import Path
import stat
import sys
import tempfile


NAME = "easyeda-pcb-craft"
SOURCE = Path(__file__).resolve().parents[1]
TARGETS = ("codex", "project", "claude", "deepseek", "dsh")
# Keep this list explicit. A working copy may also contain board data or local scripts.
FILES = (
    ".gitignore", "LICENSE", "README.md", "GALLERY.md", "SKILL.md", "START.cmd",
    "agents/openai.yaml", "pytest.ini",
    "assets/boards-preview.png", "assets/foc-front-3d.png", "assets/foc-back-3d.png",
    "assets/foc-top-layer.png", "assets/foc-inner-layer.png", "assets/dock-layout.png",
    "assets/dock-3d.png", "assets/mp6540-front-3d.png", "assets/mp6540-back-3d.png",
    "assets/mp6540-pcb.png", "assets/mp6540-schematic.png", "assets/foc-6-layer-pcb.png",
    "assets/stspin32g4-schematic.png", "assets/three-phase-bridge.png",
    "assets/dqs-projection.svg", "assets/fanout-pitch.svg",
    "references/editor-operations.md", "references/examples.md", "references/intake.md",
    "references/local-edits.md", "references/offline-tools.md",
    "references/placement-routing.md", "references/power-sensing.md",
    "references/emc.md", "references/power-integrity.md",
    "references/routing-aesthetics.md", "references/board-tradeoffs.md",
    "references/quickstart.md", "references/verification.md",
    "references/board-patterns.md", "references/editor-recipes.md",
    "references/floorplan.md", "references/visual-review.md",
    "references/precision-analog.md", "references/digital-memory.md",
    "references/rf-antennas.md", "references/motion-environment.md",
    "references/wired-interfaces.md", "references/audio-touch.md", "references/mixed-board.md",
    "references/pin-placement.md", "references/channel-plan.md", "references/route-feedback.md",
    "scripts/place_by_pin.py", "scripts/channel_plan.py", "scripts/check_channel.py",
    "scripts/read_placement.js", "scripts/pdn_budget.py", "scripts/project_traces.py",
    "scripts/eda.py", "scripts/install_skill.py", "scripts/pcb_diff.py",
    "scripts/pincheck.py", "scripts/web_runtime.py",
    "tests/test_eda.py", "tests/test_install_skill.py", "tests/test_pincheck.py",
    "tests/test_snapshots.py", "tests/test_web_runtime.py",
    "tests/test_channel_plan.py", "tests/test_place_by_pin.py",
    "tests/test_read_placement.py", "tests/test_check_channel.py",
    "tests/test_pdn_budget.py", "tests/test_project_traces.py",
)


def _destination(target):
    if target in ("deepseek", "dsh"):
        home = Path(os.environ.get("DSH_HOME") or Path.home() / ".dsh").expanduser()
        if not home.is_absolute():
            raise ValueError("DSH_HOME 必须为绝对路径")
        return home / "skills" / NAME
    if target == "project":
        return Path.cwd() / ".agents" / "skills" / NAME
    if target == "claude":
        return Path.home() / ".claude" / "skills" / NAME
    if target != "codex":
        raise ValueError(f"未知安装目标 {target}")

    home = Path.home()
    default = home / ".agents" / "skills" / NAME
    candidates = [default]
    if os.environ.get("CODEX_HOME"):
        candidates.append(Path(os.environ["CODEX_HOME"]).expanduser().absolute() / "skills" / NAME)
    candidates.append(home / ".codex" / "skills" / NAME)
    existing = [path for path in candidates if os.path.lexists(path)]
    if len({path.resolve() for path in existing}) > 1:
        raise RuntimeError("发现多份同名技能，请先备份并只保留一份。" + "、".join(map(str, existing)))
    return existing[0] if existing else default


def _regular(path):
    """Exclude linked files and linked subdirectories, including Windows junctions."""
    try:
        parent, item = path.parent.lstat(), path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    return (stat.S_ISDIR(parent.st_mode) and stat.S_ISREG(item.st_mode)
            and not any(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                        for info in (parent, item)))


def install(target="codex", dry_run=False):
    """Install a complete package or leave an identical installation untouched."""
    dest = _destination(target)
    contents = {}
    for name in FILES:
        source = SOURCE / name
        if not _regular(source):
            raise ValueError(f"技能包缺少常规文件 {name}，请重新获取完整的技能包。")
        contents[name] = source.read_bytes()

    if os.path.lexists(dest):
        for name, data in contents.items():
            current = dest / name
            if not _regular(current) or current.read_bytes() != data:
                raise RuntimeError(f"{dest} 已存在，{name} 缺失或内容不同。"
                                   "已拒绝覆盖，请先备份并移走原目录再安装。")
        status = "unchanged"
    elif dry_run:
        status = "would_install"
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        # Stage on the same filesystem. An interrupted copy cannot expose a partial skill.
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp) / NAME
            for name, data in contents.items():
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            if os.path.lexists(dest):
                raise RuntimeError(f"{dest} 在安装期间出现，请先备份并检查。")
            stage.rename(dest)
        status = "installed"
    return {"ok": True, "target": target, "path": str(dest), "status": status,
            "dry_run": dry_run, "files": len(contents)}


def main():
    parser = argparse.ArgumentParser(description="安装 easyeda-pcb-craft 技能，不下载其他软件。")
    parser.add_argument("--target", choices=TARGETS, default="codex",
                        help="codex、claude、deepseek（别名 dsh）按用户安装，project 安装到当前工作目录")
    parser.add_argument("--dry-run", action="store_true", help="检查目标和文件差异，不写入")
    args = parser.parse_args()
    try:
        result = install(args.target, args.dry_run)
    except (ValueError, RuntimeError, OSError) as exc:
        result = {"ok": False, "error": str(exc)}
    stream = sys.stdout if result["ok"] else sys.stderr
    stream.buffer.write((json.dumps(result, ensure_ascii=False) + "\n").encode("utf-8"))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())

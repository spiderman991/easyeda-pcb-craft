#!/usr/bin/env python3
"""嘉立创 EDA 专业版快速连接。默认仅查看当前画布，无保存、切页或重铺。"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import web_runtime
from install_skill import TARGETS, install


class Problem(RuntimeError):
    def __init__(self, message, **details):
        super().__init__(message)
        self.details = details


def check(condition, message, **details):
    if not condition:
        raise Problem(message, **details)


def call(path, *args, source=None, timeout=22):
    """Direct argv only. Never auto-start an easyeda daemon during a read."""
    env = dict(os.environ, EASYEDA_NO_AUTOSTART="1", EASYEDA_SKILL_PRESERVE="1")
    try:
        p = subprocess.run([str(path), *args], capture_output=True, timeout=timeout,
                           input=source.encode("utf-8") if source is not None else b"",
                           env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as exc:
        raise Problem("命令超时。可能仍在运行，先核实现场，勿自动重试。") from exc
    try:
        result = json.loads(p.stdout.decode("utf-8-sig"))
    except (UnicodeError, ValueError) as exc:
        raise Problem("未取得 CLI 的 UTF-8 JSON。请核实 CLI 类型、版本及对应命令帮助。",
                      exitCode=p.returncode) from exc
    check(isinstance(result, dict), "CLI 返回格式不兼容")
    return p.returncode, result


def native(path, *args, **kwargs):
    rc, report = call(path, *args, **kwargs)
    error = report.get("error")
    check(rc == 0 and report.get("ok") is True and "value" in report,
          "官方 CLI 调用未完成，请检查客户端、版本、会话和超时状态。",
          code=error.get("code") if isinstance(error, dict) else rc)
    return report["value"]


def candidate(path):
    if path:
        file = Path(path).expanduser()
        if file.is_file() and os.access(file, os.X_OK):
            return file.absolute()
    return None


def find_cli(mode):
    desktop = mode == "desktop"
    variable = "LCEDA_CLI" if desktop else "EASYEDA_CLI"
    path = os.getenv(variable)
    options = []
    if path:
        options.append(path)
    elif desktop:
        options.append(shutil.which("lceda-pro"))
        if sys.platform == "win32":
            for key in ("ProgramFiles", "LOCALAPPDATA"):
                if os.getenv(key):
                    root = Path(os.environ[key])
                    options += [root / "lceda-pro/lceda-pro.exe",
                                root / "Programs/lceda-pro/lceda-pro.exe"]
        elif sys.platform == "darwin":
            for root in (Path("/Applications"), Path.home() / "Applications"):
                for app in ("嘉立创EDA(专业版)", "LCEDA-Pro"):
                    options.append(root / (app + ".app") / "Contents/MacOS/LCEDA-Pro")
        else:
            options += ["/opt/lceda-pro/lceda-pro", "/usr/local/bin/lceda-pro"]
    else:
        options += [web_runtime.paths()[0], shutil.which("easyeda"),
                    Path.home() / ".local/bin" / ("easyeda.exe" if os.name == "nt" else "easyeda")]
    for option in options:
        found = candidate(option)
        if found:
            if not desktop:
                web_runtime.verify_cli(found)
            return found
    if path:
        raise Problem(variable + " 指定的可执行文件不可用，请核对完整路径。")
    if desktop:
        raise Problem("未找到 lceda-pro。请安装专业版桌面客户端或用 LCEDA_CLI 指定程序路径。")
    raise Problem("未找到 easyeda。请先运行 python scripts/eda.py setup-web。")


def choose(items, key, requested, flag):
    values = [row for row in items if requested is None or row[key] == requested]
    check(len(values) == 1, "请从候选列表中指定唯一的 " + flag + "，不要猜测目标。",
          candidates=items)
    return values[0]


def desktop_health(path):
    health = native(path, "doctor")
    check(isinstance(health, dict) and health.get("connected") is True,
          "桌面桥接尚未连接。请启动嘉立创 EDA 专业版客户端并打开目标工程。")
    check(health.get("versionMatch") is not False,
          "CLI 与运行中的客户端版本不匹配，请检查 LCEDA_CLI 及启动的客户端。")
    live = native(path, "session", "list")
    check(isinstance(live, list), "无法读取桌面会话列表")
    sessions = [{"session": str(s["sessionId"]), "title": s.get("title"),
                 "origin": s.get("origin"), "headless": s.get("headless")}
                for s in live if isinstance(s, dict) and s.get("sessionId")
                and s.get("status") == "alive"]
    return {"bridgeVersion": health.get("bridgeVersion"), "sessions": sessions}


# These two fixed snippets never evaluate text, names or scripts from the design.
READ_CURRENT = """
const p = await eda.dmt_Project.getCurrentProjectInfo();
const d = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!p?.uuid || !d?.uuid || !d.tabId) return {issue:"no_document"};
if (d.parentProjectUuid && p.uuid !== d.parentProjectUuid) return {issue:"switched"};
const isPCB = d.documentType === 3;
const b = isPCB ? await eda.dmt_Pcb.getPcbInfo(d.uuid) : null;
if (isPCB && (b?.uuid !== d.uuid || b?.parentProjectUuid !== p.uuid))
    return {issue:"wrong_pcb"};
const ids = isPCB ? await eda.pcb_PrimitiveComponent.getAllPrimitiveId() : null;
const boards = Array.isArray(p.data) ? p.data.filter(x=>x?.pcb?.uuid===d.uuid) : [];
const out = {projectUuid:p.uuid, projectName:p.friendlyName || p.name,
    documentUuid:d.uuid, documentType:isPCB ? "pcb" : d.documentType === 1 ? "sch" : "other",
    tabId:d.tabId, pcbName:b?.name, board:boards.length===1 ? boards[0].name : null,
    componentCount:Array.isArray(ids) ? ids.length : null};
"""
RUN_DRC = """
if (!isPCB || d.uuid !== __CLI__.args.pcb || !Array.isArray(ids)) return {issue:"wrong_pcb"};
const current = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (current?.uuid !== d.uuid || current?.tabId !== d.tabId) return {issue:"switched"};
const r = await eda.pcb_Drc.checkDetailed({includeGroups:false});
out.drc = {state:r?.state, totalCount:r?.totalCount, failedItems:r?.failedItems,
    violations:Array.isArray(r?.violations) ? r.violations.length : null};
"""
READ_END = """
const end = await eda.dmt_SelectControl.getCurrentDocumentInfo();
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (end?.uuid !== d.uuid || end?.tabId !== d.tabId || project?.uuid !== p.uuid ||
    end?.documentType !== d.documentType) return {issue:"switched"};
return out;
"""


def desktop(session=None, pcb=None, drc=False):
    path = find_cli("desktop")
    sessions = desktop_health(path)["sessions"]
    check(sessions, "没有活动桌面会话，请打开工程和 PCB 标签页。")
    sid = choose(sessions, "session", session, "--session")["session"]
    args = ["invoke", "--session", sid, "--code-file", "-"]
    if drc:
        check(pcb, "原生检查必须用 --pcb 指定核对过的文档 UUID")
        args += ["--args", json.dumps({"pcb": pcb}), "--timeout", "60000"]
    else:
        args += ["--timeout", "15000"]
    info = native(path, *args, source=READ_CURRENT + (RUN_DRC if drc else "") + READ_END,
                  timeout=68 if drc else 23)
    check(isinstance(info, dict) and not info.get("issue") and info.get("projectUuid")
          and info.get("documentUuid") and info.get("tabId"),
          "未打开工程文档、目标不符或读取中途切页。请确认前台 PCB 后重新读取。")
    info["session"] = sid
    if drc:
        summary = info.get("drc")
        check(isinstance(summary, dict) and summary.get("state") in ("passed", "failed")
              and all(type(summary.get(k)) is int and summary[k] >= 0
                      for k in ("failedItems", "totalCount", "violations")),
              "没有完整的原生 DRC 结论，请查看编辑器检查面板。")
        summary["passed"] = summary["state"] == "passed" and not any(
            summary[k] for k in ("failedItems", "totalCount", "violations"))
    return verified(info, pcb)


def verified(info, expected):
    check(info.get("documentType") == "pcb",
          "连接已建立，当前没有激活 PCB。请点开目标 PCB 标签后重试。", active=info)
    check(not expected or info.get("documentUuid") == expected,
          "当前 PCB 与 --pcb 指定的目标不同，请复核窗口。", active=info)
    count = info.get("componentCount")
    check(type(count) is int and count >= 0, "无法确认当前 PCB 的器件数。")
    return info


def web_health(path):
    rc, data = call(path, "health")
    if data.get("status") == "not_found" and not data.get("found"):
        return None
    found = data.get("found")
    value = found.get("raw") if isinstance(found, dict) else None
    check(rc == 0 and isinstance(value, dict) and isinstance(value.get("windows"), list),
          "连接器状态未知，请核实 easyeda health，不自动启动或替换已有服务。")
    return value


def web_status(raw):
    check(raw, "网页服务尚未启动，请先运行 python scripts/eda.py start-web。")
    items = []
    other = 0
    for win in raw["windows"]:
        check(isinstance(win, dict), "连接器窗口记录不完整。")
        host = win.get("host") or {}
        if not isinstance(host, dict) or host.get("kind") != "browser":
            other += 1
            continue
        ctx = win.get("context") or {}
        check(isinstance(ctx, dict) and win.get("windowId"), "浏览器窗口身份不完整。")
        items.append({"window": str(win["windowId"]), "connector": win.get("connectorVersion"),
                      "editor": win.get("easyedaVersion"), "projectName": ctx.get("projectName"),
                      "projectUuid": ctx.get("projectUuid"), "documentUuid": ctx.get("documentUuid"),
                      "documentType": ctx.get("documentType"), "tabId": ctx.get("tabId")})
    return {"daemonVersion": raw.get("version"), "browsers": items, "otherHosts": other}


def release_line(value):
    version = re.fullmatch(r"v?(\d+\.\d+)\.\d+", str(value or ""))
    return version.group(1) if version else None


def web(window=None, pcb=None):
    path = find_cli("web")
    status = web_status(web_health(path))
    check(status["browsers"], "本地服务已连接，未发现浏览器窗口。打开网页工程，启用 EDA Agent Connector 和“允许外部交互”，再打开 PCB。", **status)
    win = choose(status["browsers"], "window", window, "--window")
    version = release_line(status["daemonVersion"])
    check(version and version == release_line(win["connector"]),
          "服务和连接器版本未知或主次版本不一致，请核对匹配版本。", **status)
    check(win["projectUuid"] and win["documentUuid"] and win["documentType"] == "pcb",
          "浏览器已连接，请在对应页面打开目标 PCB 标签。", active=win)
    check(not pcb or win["documentUuid"] == pcb, "浏览器目标与 --pcb 不符。", active=win)
    rc, data = call(path, "doc", "ready", win["documentUuid"], "--window", win["window"], "--json")
    active = data.get("active")
    check(rc == 0 and data.get("ready") is True and isinstance(active, dict)
          and all(active.get(k) == win[k] for k in ("projectUuid", "documentUuid", "documentType"))
          and active.get("tabId") and (not win["tabId"] or active["tabId"] == win["tabId"]),
          "PCB 仍在加载、身份发生变化或无法读取，请保持正确页面在前台再核对。")
    return verified({**win, "tabId": active["tabId"], "componentCount": data.get("componentCount"),
                     "daemonVersion": status["daemonVersion"]}, pcb)


def start_web(path):
    raw = web_health(path)
    started = False
    if raw is None:
        # The upstream daemon may replace an existing process. Refuse an occupied port.
        import socket
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", 60832))
            except OSError as err:
                raise Problem("默认端口已占用或不可用，未尝试替换已有服务。") from err
        env = dict(os.environ, EASYEDA_SKILL_PRESERVE="1")
        proc = subprocess.run([str(path), "daemon", "start", "--background",
                               "--auto-update-skill=false", "--autosave-debounce", "0"],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=30, env=env,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        check(proc.returncode == 0, "网页服务启动未确认，请先用 doctor 核实，勿重复启动。")
        raw = web_health(path)
        started = True
    status = web_status(raw)
    if path == web_runtime.paths()[0]:
        check(str(raw.get("version", "")).lstrip("v") == web_runtime.VERSION,
              "已有不同版本的服务，本工具不会替换它。先核实正在使用的 CLI 和连接器版本。",
              **status)
    return {"cli": str(path), "started": started, **status,
            "next": "打开网页专业版和 PCB，启用匹配的连接器并允许外部交互。运行 python scripts/eda.py web 验证。"}


def setup_web(source_dir=None, prepare_only=False):
    cli, extension = web_runtime.prepare(source_dir)
    output = {"cli": str(cli), "extension": str(extension), "verified": True,
              "version": web_runtime.VERSION,
              "next": "文件已校验。运行 python scripts/eda.py start-web 启动本地服务。"}
    if not prepare_only:
        check(not os.getenv("EASYEDA_CLI") or find_cli("web").resolve() == cli.resolve(),
              "EASYEDA_CLI 指向另一套安装，未启动下载的版本。请先确定要使用哪一套。", **output)
        try:
            output.update(start_web(cli))
        except Problem as exc:
            raise Problem(str(exc), extension=str(extension), **exc.details) from exc
    return output


def doctor():
    result = {}
    for mode in ("desktop", "web"):
        try:
            path = find_cli(mode)
            status = desktop_health(path) if mode == "desktop" else web_status(web_health(path))
            result[mode] = {"connected": True, "cli": str(path), **status}
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            result[mode] = {"connected": False, "message": str(exc)}
    return {"scope": "环境诊断，connected 只表示服务应答。用 desktop 或 web 验证当前 PCB。", **result}


def menu():
    print("\n嘉立创 EDA 专业版  |  PCB 快速入门\n"
          "  1  查看桌面端当前 PCB\n"
          "  2  首次准备网页版（下载并校验社区 CLI 和扩展，启动本地服务）\n"
          "  3  查看网页端当前 PCB\n"
          "  4  诊断两个服务\n"
          "  5  把本技能安装到 Codex 用户目录\n"
          "  6  启动已安装的网页服务\n"
          "  7  把本技能安装到 DeepSeek Harness 用户目录\n"
          "  8  把本技能安装到 Claude Code 用户目录\n"
          "  0  退出")
    choice = input("请输入数字并按回车 > ").strip()
    options = {"1": "desktop", "2": "setup-web", "3": "web", "4": "doctor", "5": "install", "6": "start-web"}
    if choice in ("7", "8"):
        return ["install", "--target", {"7": "deepseek", "8": "claude"}[choice]]
    if choice in ("0", ""):
        return []
    check(choice in options, "没有这个选项。")
    return [options[choice]]


def interactive():
    while True:
        try:
            args = menu()
            if not args:
                return 0
            if args[0] == "setup-web":
                print("正在准备网页工具，首次下载可能需要一些时间…", flush=True)
            try:
                result = execute(args)
            except Problem as problem:
                choices = problem.details.get("candidates", [])
                if not choices or args[0] not in ("desktop", "web"):
                    raise
                key = "session" if args[0] == "desktop" else "window"
                for i, row in enumerate(choices, 1):
                    print(i, json.dumps(row, ensure_ascii=False))
                n = input("选一个窗口编号，直接回车返回 > ").strip()
                if not n:
                    continue
                check(n.isdecimal() and 1 <= int(n) <= len(choices), "编号无效。")
                result = execute([args[0], "--" + key, choices[int(n)-1][key]])
            if args[0] == "setup-web":
                print("文件已校验。请在网页编辑器的 高级 → 扩展管理器 中导入下面的文件。")
                print(result["extension"])
                print("启用 EDA Agent Connector，在配置里打开“允许外部交互”。")
                print("打开 https://pro.lceda.cn/editor 中的目标 PCB，再选 3。")
            elif args[0] == "install":
                print("技能已就绪，请在新会话中明确要求使用 easyeda-pcb-craft。")
                print(result["path"])
            else:
                if args[0] in ("desktop", "web"):
                    print("已只读确认当前 PCB，共", result["componentCount"], "个器件。")
                print(json.dumps(result, ensure_ascii=False, indent=2))
        except (EOFError, KeyboardInterrupt):
            return 0
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            print("本次操作未完成。", str(exc))
            print("详细步骤见 references/quickstart.md")


def execute(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="诊断桌面和网页服务，不启动网页服务")
    setup_skill = commands.add_parser("install", help="安装技能，默认 Codex")
    setup_skill.add_argument("--target", choices=TARGETS, default="codex")
    setup_skill.add_argument("--dry-run", action="store_true", help="仅检查，不写文件")
    setup = commands.add_parser("setup-web", help="下载并校验网页端配套工具，默认启动本地服务")
    setup.add_argument("--from-dir", type=Path, help="改用本地 Release 文件，不下载")
    setup.add_argument("--prepare-only", action="store_true", help="只备好文件，不启动服务")
    commands.add_parser("start-web", help="使用已有网页 CLI 启动本地服务")
    desk = commands.add_parser("desktop", help="查看桌面端活动 PCB")
    desk.add_argument("--session", help="doctor 列出的桌面会话 ID")
    desk.add_argument("--drc", action="store_true", help="仅在明确允许时对指定 PCB 运行原生检查")
    browser = commands.add_parser("web", help="通过社区连接器查看浏览器中的活动 PCB")
    browser.add_argument("--window", help="doctor 列出的浏览器窗口 ID")
    for mode in (desk, browser):
        mode.add_argument("--pcb", help="断言当前 PCB 文档的 UUID，不切页")
    args = parser.parse_args(argv)
    if args.command == "doctor":
        return doctor()
    if args.command == "install":
        return install(args.target, dry_run=args.dry_run)
    if args.command == "setup-web":
        return setup_web(args.from_dir, args.prepare_only)
    if args.command == "start-web":
        return start_web(find_cli("web"))
    if args.command == "desktop":
        if args.drc and not args.pcb:
            parser.error("--drc 需要 --pcb 和已核对的 PCB 文档 UUID")
        return desktop(args.session, args.pcb, args.drc)
    return web(args.window, args.pcb)


def main():
    if sys.argv[1:] == ["--menu"] or (len(sys.argv) == 1 and sys.stdin.isatty()):
        return interactive()
    try:
        argv = sys.argv[1:] or ["--help"]
        data = execute(argv)
        passed = data.get("drc", {}).get("passed", True)
        print(json.dumps({"ok": passed, **data}, ensure_ascii=False, indent=2))
        return 0 if passed else 1
    except (OSError, ValueError, RuntimeError, EOFError, subprocess.TimeoutExpired) as exc:
        message = "命令超时，请先检查服务状态。" if isinstance(exc, subprocess.TimeoutExpired) else str(exc)
        print(json.dumps({"ok": False, "message": message, **getattr(exc, "details", {})},
                         ensure_ascii=False, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.exit(main())

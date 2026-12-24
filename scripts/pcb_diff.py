#!/usr/bin/env python3
"""只读盘点和比较 EasyEDA Pro 的 DOCHEAD 分段快照。仅使用 Python 标准库。"""

import argparse
from collections import Counter
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from pathlib import Path
import sys
import zipfile
import zlib


MAX_SOURCE = 256 * 1024 * 1024
MAX_LINE = 32 * 1024 * 1024
LOCATORS = ("layerId", "netName", "padNet", "x", "y", "startX", "startY",
            "endX", "endY", "centerX", "centerY", "width", "angle", "locked",
            "viaDiameter", "holeDiameter", "parentId", "key")


@contextmanager
def source(path):
    if not path.is_file():
        raise ValueError("输入需要是普通文件")
    if path.suffix.lower() == ".epru":
        with path.open("rb") as stream:
            yield stream
    elif path.suffix.lower() == ".epro2":
        with zipfile.ZipFile(path) as archive:
            members = [m for m in archive.infolist()
                       if m.filename.lower().endswith(".epru") and not m.is_dir()]
            if len(members) != 1:
                raise ValueError("需要恰好一份 .epru，无法自动推定主数据")
            if members[0].file_size > MAX_SOURCE:
                raise ValueError("成员超过 256 MiB 上限")
            with archive.open(members[0]) as stream:
                yield stream
    else:
        raise ValueError("仅支持 .epro2 或 .epru")


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("JSON 键重复")
    return obj


def invalid_number(_):
    raise ValueError("JSON 数值非法")


decoder = json.JSONDecoder(object_pairs_hook=unique_object, parse_constant=invalid_number,
                           parse_float=Decimal)


def equivalent(a, b):
    """Compare JSON numbers exactly. In particular, true and 1 are different."""
    if type(a) in (int, Decimal) and type(b) in (int, Decimal):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(equivalent(v, b[k]) for k, v in a.items())
    if isinstance(a, list):
        return len(a) == len(b) and all(equivalent(x, y) for x, y in zip(a, b))
    return a == b


def record(line):
    head, end = decoder.raw_decode(line)
    if not isinstance(head, dict) or line[end:end + 2] != "||":
        raise ValueError("未识别的记录头或分隔符")
    kind = head.get("type")
    if not isinstance(kind, str) or not kind:
        raise ValueError("记录类型缺失")
    tail = line[end + 2:].strip()
    if tail.endswith("|"):
        tail = tail[:-1].strip()
    if tail == "":
        if not line.endswith("|||"):
            raise ValueError("记录可能截断")
        return head, None
    obj = decoder.decode(tail)
    if obj == "":
        return head, None
    if not isinstance(obj, dict):
        raise ValueError("记录体类型不支持")
    return head, obj


def read_snapshot(path):
    """只接受无歧义的单段 PCB 快照。遇到增量日志不自行推演合并顺序。"""
    digest = sha256()
    pages = {}
    page = None
    in_document = False
    total = 0
    with source(path) as stream:
        for number, raw in enumerate(iter(lambda: stream.readline(MAX_LINE + 1), b""), 1):
            total += len(raw)
            if len(raw) > MAX_LINE or total > MAX_SOURCE:
                raise ValueError("数据超限，单行 32 MiB，源 256 MiB")
            digest.update(raw)
            line = raw.decode("utf-8-sig" if number == 1 else "utf-8").strip()
            if not line:
                continue
            try:
                header, body = record(line)
                kind = header["type"]
                if kind == "DOCHEAD":
                    if not body or not isinstance(body.get("docType"), str) or not body["docType"]:
                        raise ValueError("DOCHEAD 缺少文档类型")
                    in_document = True
                    page = None
                    if body["docType"] == "PCB":
                        uid = body.get("uuid")
                        if not isinstance(uid, str) or not uid or uid in pages:
                            raise ValueError("PCB UUID 缺失或重复，需完整独立快照")
                        pages[uid] = page = {}
                    continue
                if not in_document:
                    raise ValueError("数据缺少首个 DOCHEAD")
                if page is None:
                    continue
                key = header.get("id")
                if kind == "DELETE_DOC" or not isinstance(key, str) or not key:
                    raise ValueError("存在文档删除标记或缺失对象 ID")
                if (kind, key) in page:
                    raise ValueError("同类 ID 重复，请先用编辑器导出合并后的快照")
                page[kind, key] = body
            except (ValueError, InvalidOperation) as exc:
                raise ValueError(f"第 {number} 行无法安全解析，{exc}") from exc
    if not pages:
        raise ValueError("没有可识别的 PCB 文档")
    return digest.hexdigest(), pages


def summary(uid, page):
    metas = [v for (t, _), v in page.items() if t == "META" and v is not None]
    meta = metas[0] if len(metas) == 1 else {}
    blockers = []
    if not isinstance(meta.get("board"), str) or not meta["board"].strip():
        blockers.append("无法唯一核对 META.board 绑定")
    if not any(t != "META" and v is not None for (t, _), v in page.items()):
        blockers.append("除 META 外没有有效记录")
    return {
        "pcb": uid, "title": meta.get("title"), "board": meta.get("board"),
        "comparison_blockers": blockers,
        "counts": dict(sorted(Counter(k for (k, _), v in page.items() if v is not None).items())),
        "tombstones": sum(v is None for v in page.values()),
    }


def require_page(pages, uid):
    if uid not in pages:
        raise ValueError("找不到指定 PCB UUID")
    info = summary(uid, pages[uid])
    if info["comparison_blockers"]:
        raise ValueError("，".join(info["comparison_blockers"]))
    return pages[uid], info["board"]


def locate(obj):
    if obj is None:
        return None
    return {k: obj[k] for k in LOCATORS if k in obj}


def compare(before, after, uid, expected, limit):
    left_sha, left = before
    right_sha, right = after
    a, board = require_page(left, uid)
    b, right_board = require_page(right, uid)
    if board != right_board:
        raise ValueError("Board 绑定发生变化，拒绝混比")
    delta = []
    for kind, oid in sorted(a.keys() | b.keys()):
        old, new = a.get((kind, oid)), b.get((kind, oid))
        if equivalent(old, new):
            continue
        tag = f"{kind}:{oid}"
        row = {"key": tag, "listed": tag in expected,
               "change": "added" if old is None else "removed" if new is None else "modified",
               "before": locate(old), "after": locate(new)}
        if old is not None and new is not None:
            fields = old.keys() | new.keys()
            row["changed_fields"] = sorted(k for k in fields if k not in old or k not in new
                                           or not equivalent(old[k], new[k]))
        delta.append(row)
    delta.sort(key=lambda r: r["listed"])
    unlisted = sum(not row["listed"] for row in delta)
    missing = sorted(expected.difference(row["key"] for row in delta))
    shown = delta[:limit] if limit else delta
    report = {
        "scope": "one PCB, live record bodies only, raw source coordinates, no DRC",
        "pcb": uid, "board": board, "source_sha256": [left_sha, right_sha],
        "changes": len(delta), "unlisted": unlisted, "expected_but_unchanged": missing,
        "omitted": len(delta) - len(shown), "details": shown,
    }
    return report, int(bool(unlisted or missing))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="列出 PCB 文档和对象数量").add_argument("file", type=Path)
    diff = sub.add_parser("diff", help="按指定的 PCB UUID 比较对象")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    diff.add_argument("--pcb", required=True, help="PCB 文档 UUID")
    diff.add_argument("--expect", action="append", default=[], metavar="TYPE:ID",
                      help="预期有变化的对象，逐个列出，可重复")
    diff.add_argument("--limit", type=int, default=30, help="最多列出多少条差异，0 表示全部")
    args = parser.parse_args()
    try:
        if args.command == "list":
            digest, pages = read_snapshot(args.file)
            report = {"source_sha256": digest,
                      "pcbs": [summary(uid, page) for uid, page in pages.items()]}
            status = 0
        else:
            if args.limit < 0 or any(not all(t.partition(":")) for t in args.expect):
                raise ValueError("检查 --limit 或 --expect TYPE:ID 的格式")
            report, status = compare(read_snapshot(args.before), read_snapshot(args.after),
                                     args.pcb, set(args.expect), args.limit)
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, EOFError, zlib.error) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    return status


if __name__ == "__main__":
    for out in (sys.stdout, sys.stderr):
        out.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.exit(main())

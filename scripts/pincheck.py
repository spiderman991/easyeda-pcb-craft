#!/usr/bin/env python3
"""Compare a schematic CSV with a PCB CSV or a supported PCB snapshot."""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import BadZipFile
import zlib

from pcb_diff import read_snapshot, require_page


def read_table(path):
    rows = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = [value.strip() for value in next(reader, [])]
        required = {"ref", "pin", "net"}
        if len(set(header)) != len(header) or set(header) not in (required, required | {"state"}):
            raise ValueError("表头应为 ref,pin,net 或 ref,pin,net,state，各列只出现一次")
        for fields in reader:
            if not fields:
                continue
            line = reader.line_num
            if len(fields) != len(header):
                raise ValueError(f"第 {line} 行列数不符")
            row = dict(zip(header, (part.strip() for part in fields)))
            key = row["ref"], row["pin"]
            if not all(key):
                raise ValueError(f"第 {line} 行缺少位号或引脚编号")
            net = row["net"]
            state = row.get("state", "").lower() or ("connected" if net else "unknown")
            if state not in {"connected", "nc", "unknown"}:
                raise ValueError(f"第 {line} 行 state 只接受 connected、nc、unknown 或空白")
            if (state == "connected" and not net) or (state == "nc" and net):
                raise ValueError(f"第 {line} 行 state 与 net 冲突")
            rows[key].append({"line": line, "state": state, "net": net})
    if not rows:
        raise ValueError("未找到引脚记录")
    return rows


def read_native(path, uid):
    digest, pages = read_snapshot(path)
    page, board = require_page(pages, uid)
    refs = {}
    parts = {key for (t, key), obj in page.items() if t == "COMPONENT" and obj is not None}
    for (kind, _), obj in page.items():
        if kind == "ATTR" and obj and obj.get("key") == "Designator":
            owner, ref = obj.get("parentId"), obj.get("value")
            if (not isinstance(owner, str) or owner not in parts or owner in refs
                    or not isinstance(ref, str) or not ref.strip()):
                raise ValueError("位号缺失、重复或无法对应器件")
            refs[owner] = ref.strip()
    if refs.keys() != parts or len(set(refs.values())) != len(parts):
        raise ValueError("请核对器件与位号是否一一对应")
    rows = defaultdict(list)
    covered = set()
    for (kind, oid), obj in page.items():
        if kind != "PAD_NET" or obj is None:
            continue
        key = json.loads(oid)
        if (not isinstance(key, list) or len(key) != 4 or key[0] != "PAD_NET"
                or not all(isinstance(x, str) and x.strip() for x in key)
                or key[1] not in refs or not isinstance(obj.get("padNet"), str)):
            raise ValueError("不支持的 PAD_NET 记录或无法定位父器件")
        _, owner, pin, pad = key
        covered.add(owner)
        net = obj["padNet"].strip()
        rows[refs[owner], pin.strip()].append({
            "pad": pad, "net": net, "state": "connected" if net else "unknown"
        })
    if not rows:
        raise ValueError("未找到有效的器件 PAD_NET 记录")
    return rows, {"source_sha256": digest, "pcb": uid, "board": board,
                  "components_without_pad_net": sorted(refs[k] for k in parts - covered),
                  "standalone_pad_records": sum(t == "PAD" and v is not None
                                                for (t, _), v in page.items())}


def compare(sch, pcb):
    keys = sch.keys() | pcb.keys()
    issues = []
    for ref, pin in sorted(keys):
        sides = {"sch": sch.get((ref, pin), []), "pcb": pcb.get((ref, pin), [])}
        reasons = []
        known = set()
        for side, records in sides.items():
            if not records:
                reasons.append(f"missing_{side}")
            if len(records) > 1:
                reasons.append(f"repeated_{side}")
            if any(item["state"] == "unknown" for item in records):
                reasons.append(f"unknown_{side}")
            known.update((r["state"], r["net"]) for r in records if r["state"] != "unknown")
        if len(known) > 1:
            reasons.append("conflicting_mapping")
        if reasons:
            issues.append({"ref": ref, "pin": pin, "reasons": reasons, **sides})

    return {
        "scope": "仅核对输入表中的网络映射，不验证实物封装、布线连通或 DRC",
        "sch_rows": sum(map(len, sch.values())),
        "pcb_rows": sum(map(len, pcb.values())),
        "unique_keys": len(keys),
        "matched_keys": len(keys) - len(issues),
        "review_keys": len(issues),
        "reason_counts": dict(Counter(reason for item in issues for reason in item["reasons"])),
        "issues": issues,
    }


def main():
    parser = argparse.ArgumentParser(description="对比原理图 CSV 和 PCB 的 CSV 或原生快照")
    parser.add_argument("sch", type=Path)
    parser.add_argument("pcb", type=Path, help="CSV 或已导出的 .epro2 / .epru")
    parser.add_argument("--pcb", dest="uid", help="使用原生快照时必须指定 PCB 文档 UUID")
    args = parser.parse_args()
    tables = {}
    native = None
    for side, path in (("sch", args.sch), ("pcb", args.pcb)):
        try:
            if side == "pcb" and args.uid is not None:
                tables[side], native = read_native(path, args.uid)
            elif path.suffix.lower() in (".epro2", ".epru"):
                raise ValueError("原理图输入只支持 CSV，PCB 快照请指定 --pcb UUID")
            else:
                tables[side] = read_table(path)
        except (OSError, ValueError, csv.Error, BadZipFile, RuntimeError, EOFError, zlib.error) as error:
            print(json.dumps({"input": side, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
            return 2
    result = compare(**tables)
    if native:
        result["native"] = native
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(result["issues"] or (native and (native["components_without_pad_net"]
                                                     or native["standalone_pad_records"]))))


if __name__ == "__main__":
    for output in (sys.stdout, sys.stderr):
        output.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.exit(main())

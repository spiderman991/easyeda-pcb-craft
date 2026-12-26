#!/usr/bin/env python3
"""在 easyeda-agent 快照上按真实焊盘成组试摆两脚器件，不调用编辑器。"""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys


AXES = {"right": (1, 0), "left": (-1, 0), "up": (0, 1), "down": (0, -1)}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def scalar(n):
    require(type(n) in (int, float) and math.isfinite(n), "需要有限数值")
    return n


def point(obj):
    return scalar(obj["x"]), scalar(obj["y"])


def rect(values):
    require(isinstance(values, list) and len(values) == 4, "边界需四个坐标")
    a, b, c, d = map(scalar, values)
    require(a < c and b < d, "边界必须是正面积矩形")
    return a, b, c, d


def bbox(c):
    require((c.get("availability") or {}).get("bbox", "available") == "available",
            "外包框读取不完整 " + c["designator"])
    return rect([c["bbox"][key] for key in ("minX", "minY", "maxX", "maxY")])


def pad_in_box(c, pad):
    x, y = point(pad)
    left, low, right, high = bbox(c)
    require(left <= x <= right and low <= y <= high,
            "焊盘中心在所属器件框外，检查坐标系及数据完整性 " + c["designator"])
    return x, y


def separation(a, b):
    # Positive Euclidean distance outside, negative penetration along the shallower axis.
    dx = max(a[0] - b[2], b[0] - a[2])
    dy = max(a[1] - b[3], b[1] - a[3])
    return max(dx, dy) if max(dx, dy) < 0 else math.hypot(max(dx, 0), max(dy, 0))


def rotate(v, angle):
    x, y = v
    return ((x, y), (-y, x), (-x, -y), (y, -x))[int(angle // 90) % 4]


def pin(parts, label, net):
    ref, num = label.rsplit(".", 1)
    c = parts[ref]
    require((c.get("availability") or {}).get("pads", "available") == "available",
            "焊盘清单不完整 " + ref)
    require(not c.get("padFailures") and not (c.get("captureErrors") or {}).get("pads"),
            "焊盘采集失败 " + ref)
    matches = [p for p in c["pads"] if p.get("padNumber") == num]
    require(num and len(matches) == 1, "焊盘不存在或重号 " + label)
    pad = matches[0]
    require(pad.get("net") == net and net.strip(), "网名不一致或为空 " + label)
    require(pad.get("geometryStatus") != "unknown" and pad["layer"] == c["layer"],
            "需要同面明确的贴片焊盘 " + label)
    return ref, pad_in_box(c, pad)


def prepare(parts, row, side, moving):
    require(set(row) == {"source", "target", "net", "out", "turns"}, "配对字段有误")
    src, start = pin(parts, row["source"], row["net"])
    ref, target = pin(parts, row["target"], row["net"])
    part = parts[ref]
    require(parts[src]["layer"] == side == part["layer"], "器件不在指定装配面")
    require(ref in moving and src not in moving, "目标必须属于可移动清单，源端必须固定")
    require(all(part.get(k, False) is False for k in ("locked", "primitiveLock")),
            "目标锁定或锁定信息冲突 " + ref)
    pads = part["pads"]
    require(len(pads) == 2 and all(p.get("layer") == side for p in pads),
            "仅支持两脚贴片器件 " + ref)
    other = next(p for p in pads if p["padNumber"] != row["target"].rsplit(".", 1)[1])
    require(other.get("geometryStatus") != "unknown", "另一脚位置未知")
    ox, oy = pad_in_box(part, other)
    ux, uy = AXES[row["out"]]
    turns = row["turns"]
    require(isinstance(turns, list) and 0 < len(turns) <= 4 and
            all(type(t) is int and t in (0, 90, 180, 270) for t in turns),
            "turns 为明确允许的相对逆时针转角数组")
    require(side == 1 or turns == [0], "底面暂只支持平移")
    # A rotated placement must keep the second pin pointing away from the owner.
    options = []
    for turn in sorted(set(turns)):
        dx, dy = rotate((ox - target[0], oy - target[1]), turn)
        if dx * ux + dy * uy > 0 and abs(dx * uy - dy * ux) <= 1e-6:
            options.append(turn)
    require(len(options) == 1, "未找到朝外的正交姿态 " + ref)
    turn = options[0]
    x, y = point(part)
    angle = scalar(part["rotation"])
    require(angle % 90 == 0, "仅支持正交初始姿态")
    left, low, right, high = bbox(part)

    def at(distance, shift):
        tx = start[0] + ux * distance - uy * shift
        ty = start[1] + uy * distance + ux * shift

        def project(a, b):
            du, dv = rotate((a - target[0], b - target[1]), turn)
            return tx + du, ty + dv

        corners = [project(a, b) for a in (left, right) for b in (low, high)]
        xs, ys = zip(*corners)
        return {
            "ref": ref, "source": row["source"], "target": row["target"], "net": row["net"],
            "anchor": project(x, y), "rotation": (angle + turn) % 360,
            "sourceXY": start, "targetXY": (tx, ty), "otherXY": project(ox, oy),
            "box": (min(xs), min(ys), max(xs), max(ys)),
            "beforeDistance": math.dist(start, target),
            "anchorMove": math.dist((x, y), project(x, y)),
        }
    return at


def plan(board, request):
    keys = {"units", "layer", "window", "minBoxGap", "distances", "movable", "pairs"}
    require(set(request) - {"shifts"} == keys, "请求字段缺失或未知")
    require(request["units"] == "mil" and all(board.get(k, "mil") == "mil"
            for k in ("unit", "units")) and "stackup" not in board, "仅接受 mil 快照和请求")
    require(board.get("y","up") == "up" and board.get("yAxis","up") == "up",
            "需要 Y 向上坐标")
    require(not board.get("staleRisk") and not (board.get("capture") or {}).get("staleRisk"),
            "快照可能过期，请重读")
    side = request["layer"]
    require(type(side) is int and side in (1, 2), "层号应为 1 或 2")
    window = rect(request["window"])
    gap = scalar(request["minBoxGap"])
    require(gap >= 0, "间距不能为负")
    distances = request["distances"]
    require(isinstance(distances, list) and 0 < len(distances) <= 64 and
            all(scalar(v) > 0 for v in distances), "请给出 1 到 64 个正的焊盘中心距")
    shifts = request.get("shifts", [0])
    require(isinstance(shifts, list) and 1 <= len(shifts) <= 9 and
            all(abs(scalar(v)) <= min(distances) for v in shifts),
            "请给出最多 9 个横向偏移，绝对值不超过最小轴向距离")
    refs = request["movable"]
    rows = request["pairs"]
    require(isinstance(refs, list) and 1 <= len(refs) <= 32 and len(set(refs)) == len(refs)
            and isinstance(rows, list) and len(rows) == len(refs), "配对与可移动清单不符")
    parts, ids = {}, set()
    for c in board["components"]:
        name = c["designator"]
        if c.get("primitiveId"):
            require(c["primitiveId"] not in ids, "器件 ID 重复 " + name)
            ids.add(c["primitiveId"])
        require(name.strip() and name not in parts and c["layer"] in (1, 2),
                "位号缺失、重复或层未知 " + name)
        parts[name] = c
    moving = set(refs)
    trials = [prepare(parts, row, side, moving) for row in rows]
    require({r["target"].rsplit(".", 1)[0] for r in rows} == moving, "每个可动器件须恰好配对一次")
    fixed = [(name, bbox(c)) for name, c in parts.items() if c["layer"] == side and name not in moving]
    candidates, rejected = [], []
    for distance, shift in [(d, s) for d in sorted(set(distances))
                            for s in sorted(set(shifts), key=lambda n: (abs(n), n))]:
        poses = [f(distance, shift) for f in trials]
        obstacles = fixed.copy()
        closest = (math.inf, "", "")
        outside = []
        for p in poses:
            a, b, c, d = p["box"]
            if a < window[0] or b < window[1] or c > window[2] or d > window[3]:
                outside.append(p["ref"])
            for name, obstacle in obstacles:
                closest = min(closest, (separation(p["box"], obstacle), p["ref"], name))
            obstacles.append((p["ref"], p["box"]))
        measurement, a, b = closest
        facts = {"axial": distance, "shift": shift, "padCenterDistance": math.hypot(distance, shift),
                 "minBoxGap": measurement,
                 "closest": [a, b], "outside": outside}
        if outside or measurement < gap:
            rejected.append(facts)
        else:
            candidates.append(dict(facts, poses=poses))
    capture = board.get("capture") or {}
    warnings = ["仅比较同面器件外包框及指定窗口。未检查真实铜、板边、通孔、禁布、回流、连通与 DRC。",
                "候选未经现场复核，禁止直接写回。核对物理锁定、手改范围、两脚方向及受影响的旧线。"]
    if capture.get("identityVerified") is not True or not all(
            capture.get(k) for k in ("projectUuid", "documentUuid")):
        warnings.append("快照身份待核实")
    if board.get("componentsAvailability") != "available" or board.get("partial"):
        warnings.append("器件或快照可能不完整")
    unknown = [r for r in refs if not ({"locked", "primitiveLock"} & set(parts[r]))]
    if unknown:
        warnings.append("缺少锁定字段，写入前须现场核实 " + ", ".join(unknown))
    return {"status": "candidate-unverified" if candidates else "no_candidate",
            "units": "mil", "y": "up", "layer": side, "candidates": candidates,
            "rejected": rejected, "warnings": warnings}


def unique(pairs):
    require(not any(n > 1 for n in Counter(k for k, _ in pairs).values()), "JSON 键重复")
    return dict(pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dump", type=Path)
    parser.add_argument("request", type=Path)
    args = parser.parse_args()
    try:
        raw = args.dump.read_bytes()
        data, req = [json.loads(b.decode("utf-8-sig"), object_pairs_hook=unique)
                     for b in (raw, args.request.read_bytes())]
        result = plan(data, req)
        result["source_sha256"] = hashlib.sha256(raw).hexdigest()
        sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False, allow_nan=False) + "\n").encode())
        return 0 if result["candidates"] else 1
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError, OSError, StopIteration, RecursionError) as e:
        sys.stderr.buffer.write((json.dumps({"error": str(e)}, ensure_ascii=False) + "\n").encode())
        return 2


if __name__ == "__main__":
    sys.exit(main())

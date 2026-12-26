#!/usr/bin/env python3
"""核对新加的一组直线与旧有线、弧和过孔记录。仅用于两次带铜的 Agent 快照。"""

import argparse
from decimal import Decimal
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

from channel_plan import plan, unique


def check(ok, text):
    if not ok:
        raise ValueError(text)


def identity(d):
    cap = d["capture"]
    pair = (cap["projectUuid"], cap["documentUuid"])
    check(cap.get("identityVerified") is True and
          all(isinstance(v, str) and v.strip() for v in pair) and
          cap["documentType"].lower() == "pcb", "快照工程或 PCB 身份未证实")
    check(not d.get("staleRisk") and not cap.get("staleRisk"), "快照有过期风险")
    check(all(d.get(k, "mil") == "mil" for k in ("units", "unit")), "快照必须是 mil")
    cu = d["copper"]
    check(cu["arcsAvailable"] is True and all(cu["availability"].get(k) == "available"
          for k in ("routing", "vias")), "线、弧、过孔未完整采集")
    return pair


def index(copper, kind):
    rows = copper[kind]
    check(isinstance(rows, list), "清单缺失 " + kind)
    result = {}
    for item in rows:
        key = item["primitiveId"]
        check(isinstance(key, str) and key and key not in result, "缺失或重复图元 ID")
        result[key] = item
    return result


def finite(value):
    check(type(value) in (int, float, Decimal) and math.isfinite(value), "图元数值异常")
    return float(value)


def interval(a, b, p, q, tol):
    # Perpendicular and longitudinal errors are each bounded by the input tolerance.
    length = math.dist(a, b)
    dx, dy = (b[0]-a[0])/length, (b[1]-a[1])/length
    ends = []
    for x, y in (p, q):
        x, y = x-a[0], y-a[1]
        if abs(dx*y - dy*x) > tol:
            return None
        ends.append(dx*x + dy*y)
    lo, hi = sorted(ends)
    if lo < -tol or hi > length + tol or hi-lo <= tol:
        return None
    return lo, hi


def audit(before, after, proposal, tolerance):
    check(identity(before) == identity(after), "前后不是同一工程和 PCB")
    factor = 1 if proposal["units"] == "mil" else 1/0.0254
    width = proposal["width"] * factor
    check(0 <= tolerance < min(width, proposal["clearance"]*factor)/4,
          "公差须小于线宽和净距的四分之一，且有实测依据")
    legs = []
    for row in proposal["routes"]:
        points = [(x*factor, y*factor) for x, y in row["points"]]
        for a, b in zip(points, points[1:]):
            check(math.dist(a,b) > 2*tolerance, "短段无法在给定公差下核对")
            legs.append((row["net"], a, b, []))

    problems = []
    for kind in ("arcs", "vias", "lines"):
        old, new = (index(d["copper"], kind) for d in (before, after))
        for key in sorted(old):
            if old[key] != new.get(key):
                problems.append({"issue":"old_record_changed_or_missing","kind":kind,"id":key})
        for key in sorted(new.keys() - old.keys()):
            s = new[key]
            if kind != "lines":
                problems.append({"issue":"unexpected_new","kind":kind,"id":key})
                continue
            p = (finite(s["startX"]), finite(s["startY"]))
            q = (finite(s["endX"]), finite(s["endY"]))
            matches = []
            if finite(s["layer"]) == proposal["layer"] and abs(finite(s["lineWidth"])-width) <= tolerance:
                for net, a, b, spans in legs:
                    if s["net"] == net:
                        span = interval(a,b,p,q,tolerance)
                        if span:
                            matches.append((spans,span))
            if len(matches) == 1:
                matches[0][0].append((*matches[0][1],key))
            else:
                problems.append({"issue":"unexpected_or_ambiguous_line","id":key,"net":s["net"]})

    for net, a, b, spans in legs:
        end = 0.0
        for start, stop, key in sorted(spans):
            if abs(start-end) > tolerance:
                problems.append({"issue":"gap" if start > end else "overlap",
                                 "net":net,"from":a,"to":b,"id":key,"deltaMil":start-end})
            end = max(end, stop)
        if math.dist(a,b) - end > tolerance:
            problems.append({"issue":"missing_tail","net":net,"from":a,"to":b,
                             "remainingMil":math.dist(a,b)-end})
    return {"status":"review_changes" if problems else "line_records_match",
            "issues":problems,"plannedSegments":len(legs),"units":"mil","toleranceMil":tolerance,
            "partial":[d.get("partial") for d in (before,after)],
            "scope":"仅比较所读线弧孔记录和新增直线区间。未验焊盘、铺铜、通断、保护区全貌或原生 DRC。"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("channel","before","after"):
        parser.add_argument(key,type=Path)
    parser.add_argument("--tolerance-mil",required=True,type=float)
    args = parser.parse_args()
    try:
        raw = [p.read_bytes() for p in (args.channel,args.before,args.after)]
        request, old, new = [json.loads(b.decode("utf-8-sig"),parse_float=Decimal,
                              object_pairs_hook=unique) for b in raw]
        result = audit(old,new,plan(request),args.tolerance_mil)
        result["sha256"] = dict(zip(("channel","before","after"),
                                    (sha256(b).hexdigest() for b in raw)))
        sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False, allow_nan=False)+"\n").encode())
        return int(bool(result["issues"]))
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError, AttributeError, RecursionError) as e:
        print(json.dumps({"error": str(e)}),file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

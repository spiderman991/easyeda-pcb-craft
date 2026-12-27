"""Screen an unchanged XY projection of selected Agent straight tracks against other nets."""

import argparse
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

from channel_plan import distance2, unique
from check_channel import check, identity, index


def dimension(value):
    check(type(value) in (int, Decimal), "expected a number in mil")
    d = Decimal(value)
    check(d.is_finite() and d.copy_abs() <= 10**7, "invalid dimension")
    check(len(d.as_tuple().digits) <= 32 and (not d or d.adjusted() >= -18),
          "unsupported precision")
    return Fraction(d) if d else Fraction(0)


def segment(row):
    a = dimension(row["startX"]), dimension(row["startY"])
    b = dimension(row["endX"]), dimension(row["endY"])
    width = dimension(row["lineWidth"])
    check(a != b and width > 0, "degenerate line " + row["primitiveId"])
    return a, b, width


def project(board, ids, onto, gap):
    project_id, board_id = identity(board)
    copper = board["copper"]
    rows = index(copper, "lines")
    check(isinstance(copper["arcs"], list) and isinstance(copper["vias"], list),
          "missing arc or via inventory")
    check(0 < len(ids) <= 128 and len(ids) == len(set(ids)), "select 1-128 distinct line IDs")
    check(gap > 0 and onto in (1, 2), "need a positive clearance and an outer layer")
    for item in rows.values():
        check(type(item["layer"]) is int and isinstance(item["net"], str),
              "bad line layer or net")
    net = rows[ids[0]]["net"]
    source = rows[ids[0]]["layer"]
    check(net.strip() and source in (1, 2) and source != onto,
          "select a named net on the opposite outer layer")
    selected = {}
    for key in ids:
        row = rows[key]
        check(row["layer"] == source and row["net"] == net,
              "all selected tracks must share a layer and net")
        selected[key] = segment(row)

    obstacles = {key: segment(row) for key, row in rows.items()
                 if row["layer"] == onto and row["net"] != net}
    hits = []
    for key, (a, b, width) in selected.items():
        for other, (c, d, other_width) in obstacles.items():
            radius = (width + other_width) / 2
            limit = radius + gap
            if any(max(min(a[i], b[i]), min(c[i], d[i])) -
                   min(max(a[i], b[i]), max(c[i], d[i])) >= limit for i in (0, 1)):
                continue
            squared = distance2(a, b, c, d)
            if squared < limit * limit:
                hits.append(dict(
                    line=key, obstacle=other, obstacle_net=rows[other]["net"],
                    kind=("centerline_contact" if not squared else
                          "copper_contact" if squared <= radius * radius else "clearance"),
                    signed_gap_mil=math.sqrt(squared) - float(radius),
                ))
    return dict(
        status="conflicts" if hits else "no_line_conflict_found",
        project=project_id, pcb=board_id, net=net, source_layer=source, onto=onto,
        selected_ids=ids, selected_length_mil=sum(math.dist(a, b) for a, b, _ in selected.values()),
        clearance_mil=float(gap), other_lines_checked=len(obstacles), hits=hits,
        affected_nets=sorted({h["obstacle_net"] for h in hits}),
        partial=board.get("partial"), untested_arcs=len(copper["arcs"]),
        untested_vias=len(copper["vias"]),
        scope="Straight line pairs only. Pads, vias, arcs, pours, branches, return paths, "
              "timing and native rules unchecked. Never authorizes moving tracks or removing vias.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--line", action="append", required=True, help="repeat for each primitiveId")
    parser.add_argument("--onto", type=int, choices=(1, 2), required=True)
    parser.add_argument("--clearance-mil", required=True)
    args = parser.parse_args()
    try:
        raw = args.snapshot.read_bytes()
        board = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique, parse_float=Decimal)
        result = project(board, args.line, args.onto, dimension(Decimal(args.clearance_mil)))
        result["sha256"] = sha256(raw).hexdigest()
        print(json.dumps(result, allow_nan=False))
        return int(bool(result["hits"]))
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError, AttributeError, RecursionError) as exc:
        print(json.dumps({"status": "invalid", "error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

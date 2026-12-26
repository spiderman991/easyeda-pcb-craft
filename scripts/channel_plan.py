"""Offline 45-degree fanout candidates. No board access or editor commands."""

import json
import math
import sys
from decimal import Decimal
from fractions import Fraction
from itertools import combinations
from pathlib import Path

SCALE = 10**6


class NoPlan(ValueError):
    pass


def number(value):
    if type(value) not in (int, Decimal, float):
        raise ValueError("expected a number")
    d = Decimal(str(value))
    if not d.is_finite() or d.copy_abs() > 10**7:
        raise ValueError("number outside supported range")
    if d and d.as_tuple().exponent < -6 and d != d.quantize(Decimal("0.000001")):
        raise ValueError("use at most six decimal places")
    return int(d * SCALE)


def coords(values, size):
    if not isinstance(values, list) or len(values) != size:
        raise ValueError("invalid coordinates")
    return tuple(map(number, values))


def cross(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def point_distance2(a, b, p):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length2 = dx * dx + dy * dy
    dot = dx * (p[0] - a[0]) + dy * (p[1] - a[1])
    if 0 < dot < length2:
        return Fraction(cross(a, b, p) ** 2, length2)
    q = a if dot <= 0 else b
    return (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2


def distance2(a, b, c, d):
    if cross(a, b, c) * cross(a, b, d) < 0 and cross(c, d, a) * cross(c, d, b) < 0:
        return 0
    return min(point_distance2(a, b, c), point_distance2(a, b, d),
               point_distance2(c, d, a), point_distance2(c, d, b))


def plan(spec):
    keys = {"units", "axis", "layer", "width", "clearance", "bounds", "nets"}
    if not isinstance(spec, dict) or set(spec) != keys:
        raise ValueError("expected " + ", ".join(sorted(keys)))
    layer, axis, nets = spec["layer"], spec["axis"], spec["nets"]
    if spec["units"] not in ("mm", "mil") or axis not in ("x", "y"):
        raise ValueError("expected mm or mil and axis x or y")
    if type(layer) is not int or layer not in (1, 2):
        raise ValueError("layer must be 1 or 2")
    if not isinstance(nets, list) or not 2 <= len(nets) <= 64:
        raise ValueError("expected 2 to 64 nets")
    width, gap = number(spec["width"]), number(spec["clearance"])
    x0, y0, x1, y1 = coords(spec["bounds"], 4)
    if min(width, gap, x1 - x0, y1 - y0) <= 0:
        raise ValueError("nonpositive width, clearance or channel span")

    # Reflect and/or swap axes so every path travels in +u and offsets in +v.
    pairs = {}
    for row in nets:
        if not isinstance(row, dict) or set(row) != {"net", "start", "end"}:
            raise ValueError("each net needs net, start and end")
        name = row["net"]
        if not isinstance(name, str) or not name.strip() or name in pairs:
            raise ValueError("missing or duplicate net name")
        pairs[name] = coords(row["start"], 2), coords(row["end"], 2)
    i = int(axis == "y")
    j = 1 - i
    a, b = next(iter(pairs.values()))
    su, sv = (1 if b[i] >= a[i] else -1), (1 if b[j] >= a[j] else -1)
    rows = []
    for name, (a, b) in pairs.items():
        for x, y in (a, b):
            if 2 * min(x - x0, x1 - x, y - y0, y1 - y) < width:
                raise NoPlan(f"{name}: copper outside channel")
        u, v, s, t = su * a[i], sv * a[j], su * b[i], sv * b[j]
        if s <= u or t < v or t - v > s - u:
            raise NoPlan(f"{name}: incompatible direction or insufficient run")
        rows.append((v, t, u, s, name))
    rows.sort()
    straight = [v == t for v, t, *_ in rows]
    if any(straight) and not all(straight):
        raise NoPlan("mixed straight and offset lanes")
    pitch = width + gap
    spacing = min(min(b[0]-a[0], b[1]-a[1]) for a, b in zip(rows, rows[1:]))
    if spacing < pitch:
        raise NoPlan("endpoint order reversed or transverse pitch too small")

    # Each diagonal has v = u + k. Feasible k lies in [t-s, v-u].
    # Tighten both ends and centre within the remaining intervals.
    def offsets(step):
        lo = [t - s for v, t, u, s, name in rows]
        hi = [v - u for v, t, u, s, name in rows]
        for n in range(1, len(rows)):
            lo[n] = max(lo[n], lo[n-1] + step)
        for n in range(len(rows)-2, -1, -1):
            hi[n] = min(hi[n], hi[n+1] - step)
        if all(l <= h for l, h in zip(lo, hi)):
            return [(l+h)//2 for l, h in zip(lo, hi)]
        return None

    ks = [0] * len(rows) if all(straight) else (
        offsets(math.isqrt(2 * spacing**2) + 1) or offsets(math.isqrt(2 * pitch**2) + 1)
    )
    if ks is None:
        raise NoPlan("not enough room to stagger 45-degree corners")
    paths = {}
    for (v, t, u, s, name), k in zip(rows, ks):
        points = [(u, v)]
        if t != v:
            points.extend([(v-k, v), (t-k, t)])
        points.append((s, t))
        native = [(sv*y, su*x) if i else (su*x, sv*y) for x, y in points]
        paths[name] = list(dict.fromkeys(native))  # Omit zero-length end trunks.
    best, closest = None, None
    for one, two in combinations(paths, 2):
        p, q = paths[one], paths[two]
        d2 = min(distance2(a, b, c, d) for a, b in zip(p, p[1:]) for c, d in zip(q, q[1:]))
        if d2 < pitch**2:
            raise NoPlan(f"clearance violation: {one}, {two}")
        if best is None or d2 < best:
            best, closest = d2, [one, two]
    result = {k: spec[k] for k in ("units", "axis", "layer")}
    return dict(result, status="candidate", width=width/SCALE, clearance=gap/SCALE,
                closest_nets=closest, min_center_distance=math.sqrt(best)/SCALE,
                min_clearance=(math.sqrt(best)-width)/SCALE,
                routes=[{"net": name, "points": [[x/SCALE, y/SCALE] for x, y in paths[name]]}
                        for name in pairs],
                scope="Only these traces in an empty channel. No pads, other copper or native DRC.")


def unique(items):
    if len(dict(items)) != len(items):
        raise ValueError("duplicate JSON field")
    return dict(items)


def main():
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage: python -B scripts/channel_plan.py channel.json")
        raw = Path(sys.argv[1]).read_text(encoding="utf-8-sig")
        result = plan(json.loads(raw, object_pairs_hook=unique, parse_float=Decimal))
        code = 0
    except NoPlan as exc:
        result, code = {"status": "no_plan", "reason": str(exc)}, 1
    except (OSError, ValueError, ArithmeticError, RecursionError) as exc:
        result, code = {"status": "invalid", "reason": str(exc)}, 2
    print(json.dumps(result, allow_nan=False), file=sys.stderr if code == 2 else sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(main())

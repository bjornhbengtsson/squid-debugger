"""Waypoints -> proposal file (design/ROUTING_RUN_PLAN.md stage 0).

A spec is a small JSON file written by whoever routes by hand (here: Claude, per net group):

    {"id": "P-101", "note": "buck SW + BST",
     "routes": [{"net": "NetC21_2", "layer": "Top", "w": 0.8,
                 "path": ["U13-5", "r:0,-20", [520.0, 3800.0], "via:power", "L1-1"]}],
     "vias":   [{"net": "GND", "at": "C19-2@0,-40", "kind": "power"}]}

Path items (mils, same frame as board_dump.json):
    "U13-5"          centre of pad 5 of U13 ("U17-1#2" = second pad with that name)
    "U13-5@dx,dy"    that centre plus an offset
    [x, y]           absolute point
    "r:dx,dy"        relative to the last point
    "x=520" "y=3800" keep the other coordinate of the last point
    "via" "via:power" "via:0.6/0.3"   a via at the last point; the route continues on the other layer
    "L:Bottom"       continue on that layer without a via (at a through-hole pad)
    "w:0.5"          width in mm from here on (neck-down)
    "dfirst" "sfirst"   how the next not-45-degree step is bent: diagonal first / straight first (default)

Every segment is horizontal, vertical or 45 degrees; any other step is bent into a straight run plus a diagonal.
Arcs are never produced. The result is an ordinary proposal (proposal.py): the copilot reviews it, the HUD shows
its ghost and Accept turns it into copper.

    python tools/route/waypoints.py build SPEC.json [--dry]     write proposals/<id>.json and print the checks
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import proposal  # noqa: E402

LAYERS = {"top": "Top Layer", "bottom": "Bottom Layer", "t": "Top Layer", "b": "Bottom Layer",
          "top layer": "Top Layer", "bottom layer": "Bottom Layer"}
EPS = 0.02          # mils


class SpecError(ValueError):
    pass


def _layer(name: str) -> str:
    try:
        return LAYERS[name.strip().lower()]
    except KeyError:
        raise SpecError(f"unknown layer {name!r}") from None


def pad_index(board: dict) -> dict[str, list[dict]]:
    """'U13-5' -> its pad records (obstacles carry the net too)."""
    out: dict[str, list[dict]] = {}
    for pad in board.get("obstacles") or []:
        if pad.get("des"):
            out.setdefault(f"{pad['des']}-{pad['pad']}", []).append(pad)
    return out


def pad_ref(ref: str, pads: dict[str, list[dict]]) -> tuple[dict, float, float]:
    """(pad record, x, y) for 'U13-5', 'U13-5#2' or 'U13-5@dx,dy'."""
    off = (0.0, 0.0)
    if "@" in ref:
        ref, tail = ref.split("@", 1)
        try:
            dx, dy = tail.split(",")
            off = (float(dx), float(dy))
        except ValueError:
            raise SpecError(f"bad offset in {ref}@{tail}") from None
    nth = 1
    if "#" in ref:
        ref, n = ref.split("#", 1)
        nth = int(n)
    found = pads.get(ref)
    if not found:
        raise SpecError(f"no pad {ref}")
    if nth > len(found):
        raise SpecError(f"{ref} has only {len(found)} pad(s)")
    pad = found[nth - 1]
    b = pad["box"]
    return pad, (b[0] + b[2]) / 2 + off[0], (b[1] + b[3]) / 2 + off[1]


def via_size(kind: str, constraints: dict) -> tuple[float, float]:
    """(diameter, hole) in mils for 'default', 'power' or 'D/H' in mm."""
    fab = constraints.get("fab") or {}
    if "/" in kind:
        d, h = kind.split("/")
        return round(float(d) / bridge.MIL, 2), round(float(h) / bridge.MIL, 2)
    v = fab.get("via_power" if kind == "power" else "via_default") or {}
    if not v:
        raise SpecError(f"no via size for {kind!r} in fab")
    return round(float(v["diameter"]) / bridge.MIL, 2), round(float(v["hole"]) / bridge.MIL, 2)


def bend(a, b, diagonal_first: bool = False) -> list[tuple]:
    """a -> b as one or two segments at multiples of 45 degrees."""
    (x1, y1), (x2, y2) = a, b
    dx, dy = x2 - x1, y2 - y1
    diag = min(abs(dx), abs(dy))
    if math.hypot(dx, dy) < EPS:
        return []
    if diag < EPS or abs(abs(dx) - abs(dy)) < EPS:
        return [(x1, y1, x2, y2)]
    if diagonal_first:
        mx, my = x1 + math.copysign(diag, dx), y1 + math.copysign(diag, dy)
    elif abs(dx) > abs(dy):
        mx, my = x2 - math.copysign(diag, dx), y1
    else:
        mx, my = x1, y2 - math.copysign(diag, dy)
    return [(x1, y1, mx, my), (mx, my, x2, y2)]


def build(spec: dict, board: dict, constraints: dict, net_class: dict[str, str]) -> dict:
    """The proposal for a spec. Raises SpecError on anything it cannot place exactly."""
    pads = pad_index(board)
    classes = constraints.get("net_classes") or {}
    tracks, vias = [], []
    for r in spec.get("routes") or []:
        net = r["net"]
        if net not in board["pads"]:
            raise SpecError(f"unknown net {net}")
        layer = _layer(r.get("layer", "Top"))
        cls = classes.get(net_class.get(net, "")) or {}
        width = float(r.get("w") or cls.get("width") or 0.2) / bridge.MIL
        via_kind = r.get("via") or ("power" if cls.get("via") == "power" else "default")
        cur = None
        dfirst = False
        for item in r["path"]:
            pt = None
            if isinstance(item, (list, tuple)):
                pt = (float(item[0]), float(item[1]))
            elif item in ("dfirst", "sfirst"):
                dfirst = item == "dfirst"
                continue
            elif item.startswith("w:"):
                width = float(item[2:]) / bridge.MIL
                continue
            elif item.startswith("L:"):
                layer = _layer(item[2:])
                continue
            elif item == "via" or item.startswith("via:"):
                if cur is None:
                    raise SpecError(f"{net}: via before the first point")
                d, h = via_size(item[4:] or via_kind if ":" in item else via_kind, constraints)
                vias.append({"n": net, "x": round(cur[0], 2), "y": round(cur[1], 2), "d": d, "h": h})
                layer = "Bottom Layer" if layer == "Top Layer" else "Top Layer"
                continue
            elif item.startswith("r:"):
                if cur is None:
                    raise SpecError(f"{net}: relative move before the first point")
                dx, dy = item[2:].split(",")
                pt = (cur[0] + float(dx), cur[1] + float(dy))
            elif item.startswith("x=") or item.startswith("y="):
                if cur is None:
                    raise SpecError(f"{net}: {item} before the first point")
                pt = (float(item[2:]), cur[1]) if item[0] == "x" else (cur[0], float(item[2:]))
            else:
                pad, x, y = pad_ref(item, pads)
                if pad["net"] != net:
                    raise SpecError(f"{net}: pad {item} is on net {pad['net'] or '(none)'}")
                if pad["layer"] not in (layer, "Multi Layer"):
                    raise SpecError(f"{net}: pad {item} is on {pad['layer']}, the route is on {layer} there")
                pt = (x, y)
            if cur is not None:
                for s in bend(cur, pt, dfirst):
                    tracks.append({"n": net, "l": layer, "x1": round(s[0], 2), "y1": round(s[1], 2),
                                   "x2": round(s[2], 2), "y2": round(s[3], 2), "w": round(width, 2)})
                dfirst = False
            cur = pt
    for v in spec.get("vias") or []:
        net = v["net"]
        if net not in board["pads"]:
            raise SpecError(f"unknown net {net}")
        at = v["at"]
        if isinstance(at, str):
            _, x, y = pad_ref(at, pads)
        else:
            x, y = float(at[0]), float(at[1])
        cls = classes.get(net_class.get(net, "")) or {}
        d, h = via_size(v.get("kind") or ("power" if cls.get("via") == "power" else "default"), constraints)
        vias.append({"n": net, "x": round(x, 2), "y": round(y, 2), "d": d, "h": h})
    return {"id": spec["id"], "source": spec.get("source", "waypoints"), "note": spec.get("note", ""),
            "nets": sorted({o["n"] for o in tracks + vias}), "tracks": tracks, "vias": vias}


# ---------------------------------------------------------------- checks a hand route needs before the ghost
def angle_errors(p: dict) -> list[str]:
    out = []
    for o in p["tracks"]:
        dx, dy = abs(o["x2"] - o["x1"]), abs(o["y2"] - o["y1"])
        if min(dx, dy) > 0.05 and abs(dx - dy) > 0.05:
            out.append(f"{o['n']}: segment ({o['x1']},{o['y1']})-({o['x2']},{o['y2']}) is not at 45 degrees")
    return out


def self_clearance(p: dict, constraints: dict) -> list[str]:
    """Different nets inside ONE proposal closer than fab.clearance_preferred (the review only checks the board)."""
    need = float((constraints.get("fab") or {}).get("clearance_preferred", 0.15)) / bridge.MIL
    shapes = [(o["n"], o["l"], (o["x1"], o["y1"], o["x2"], o["y2"]), o["w"] / 2) for o in p["tracks"]]
    shapes += [(v["n"], "Multi Layer", (v["x"], v["y"], v["x"], v["y"]), v["d"] / 2) for v in p["vias"]]
    worst: dict[tuple, float] = {}
    for i, (n1, l1, s1, h1) in enumerate(shapes):
        for n2, l2, s2, h2 in shapes[:i]:
            if n1 != n2 and bridge._same_layer(l1, l2):
                gap = bridge.seg_seg_dist(s1, s2) - h1 - h2
                if gap < need - 0.01:
                    key = tuple(sorted((n1, n2)))
                    worst[key] = min(worst.get(key, 1e9), gap)
    return [f"{a} to {b}: {max(g, 0) * bridge.MIL:.2f} mm inside the proposal" for (a, b), g in sorted(worst.items())]


def _find(parent: dict, k):
    while parent[k] != k:
        parent[k] = parent[parent[k]]
        k = parent[k]
    return k


def connectivity(p: dict, board: dict, dump: dict | None = None) -> dict[str, dict]:
    """Per net of the proposal: which of its pads end up joined by the proposal plus the copper already on the
    board. {net: {'pads': n, 'groups': k, 'islands': [[pad names], ..]}}; groups == 1 means the net is complete.
    A track joins a pad when an end lies inside the pad's box on a shared layer; tracks join end to end or end
    on segment (T); a via joins the two layers at its centre."""
    out = {}
    for net in p["nets"]:
        pads = board["pads"].get(net) or []
        tr = [o for o in p["tracks"] if o["n"] == net] + [o for o in (dump or {}).get("tracks") or [] if o.get("n") == net]
        vs = [v for v in p["vias"] if v["n"] == net] + [v for v in (dump or {}).get("vias") or [] if v.get("n") == net]
        parent = {}
        nodes = [("pad", i) for i in range(len(pads))] + [("trk", i) for i in range(len(tr))] + [("via", i) for i in range(len(vs))]
        for k in nodes:
            parent[k] = k

        def join(a, b):
            parent[_find(parent, a)] = _find(parent, b)

        def on_pad(x, y, layer, pad):
            b = pad["box"]
            return bridge._same_layer(layer, pad["layer"]) and b[0] - EPS <= x <= b[2] + EPS and b[1] - EPS <= y <= b[3] + EPS

        for i, o in enumerate(tr):
            seg = (o["x1"], o["y1"], o["x2"], o["y2"])
            for j, pad in enumerate(pads):
                if on_pad(o["x1"], o["y1"], o["l"], pad) or on_pad(o["x2"], o["y2"], o["l"], pad):
                    join(("trk", i), ("pad", j))
            for j, q in enumerate(tr[:i]):
                if q["l"] == o["l"] and bridge.seg_seg_dist(seg, (q["x1"], q["y1"], q["x2"], q["y2"])) < 0.5:
                    join(("trk", i), ("trk", j))
            for j, v in enumerate(vs):
                if bridge.seg_seg_dist(seg, (v["x"], v["y"], v["x"], v["y"])) < v["d"] / 2:
                    join(("trk", i), ("via", j))
        for j, v in enumerate(vs):
            for i, pad in enumerate(pads):
                if on_pad(v["x"], v["y"], "Multi Layer", pad):
                    join(("via", j), ("pad", i))
        groups: dict = {}
        for i, pad in enumerate(pads):
            groups.setdefault(_find(parent, ("pad", i)), []).append(f"{pad['des']}-{pad['pad']}")
        out[net] = {"pads": len(pads), "groups": len(groups), "islands": sorted(groups.values(), key=len, reverse=True)}
    return out


def net_lengths_mm(p: dict) -> dict[str, float]:
    out: dict[str, float] = {}
    for o in p["tracks"]:
        out[o["n"]] = out.get(o["n"], 0.0) + math.hypot(o["x2"] - o["x1"], o["y2"] - o["y1"]) * bridge.MIL
    return {k: round(v, 2) for k, v in out.items()}


def main(argv: list[str]) -> int:
    import copilot as cp
    if len(argv) < 2 or argv[0] != "build":
        print(__doc__)
        return 2
    session = cp.SESSION
    spec = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    board, constraints, _ = cp.load_inputs()
    dump = bridge.load_dump(session)
    board = (bridge.board_from_dump(dump) if dump else None) or bridge.load_pads_cache(session) or board
    classes = cp.net_classes(constraints, sorted(board["pads"]))
    try:
        p = build(spec, board, constraints, classes)
    except SpecError as exc:
        print(f"SPEC ERROR: {exc}")
        return 1
    proposal.apply_class_widths(p, constraints, classes)
    owners = {n: r.get("state", "") for n, r in bridge.load_owners(session).items()}
    r = proposal.review(p, set(board["pads"]), owners, constraints, classes, board.get("obstacles"), dump)
    extra = angle_errors(p) + self_clearance(p, constraints)
    conn = connectivity(p, board, dump)
    print(f"{p['id']}: {len(p['tracks'])} tracks, {len(p['vias'])} vias, status {r['status']}")
    for c in r["checks"]:
        print(f"  {c['id']:9} {c['status']:5} {c['text']}")
    for e in r["problems"]:
        print(f"  PROBLEM  {e}")
    for e in extra:
        print(f"  SELF     {e}")
    lengths = net_lengths_mm(p)
    for net, c in conn.items():
        state = "complete" if c["groups"] == 1 else f"{c['groups']} islands: " + " | ".join(",".join(g) for g in c["islands"])
        print(f"  NET      {net}: {lengths.get(net, 0):.2f} mm, {sum(1 for v in p['vias'] if v['n'] == net)} vias, {c['pads']} pads, {state}")
    ok = r["status"] == "pending" and not extra
    if "--dry" not in argv and ok:
        p.pop("widths", None)
        cp.write_atomic(session / "proposals" / f"{p['id']}.json", json.dumps(p, indent=1) + "\n")
        print(f"wrote proposals/{p['id']}.json")
    elif not ok:
        print("NOT written (fix the spec)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

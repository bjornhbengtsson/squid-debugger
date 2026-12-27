"""Vias in or clipping surface-mount pads: check the real board, and plan moving the offenders off their pads.

    python tools/route/viapad.py check [PcbDoc]     list every via whose hole is in / too close to a pad; exit 1 if any
    python tools/route/viapad.py plan  [PcbDoc]     plan a new position for each, write route_session/via_moves.txt
                                                    for tools/altium/board_setup.pas RunMoveVias

Why: the boards are reflowed with a stencil. A via hole in a pad, or clipping its edge, wicks the solder away.
The rule (design/routing_constraints.yaml): fab.via_hole_to_pad between the hole and any surface-mount pad;
exempt are thermal pads (via_in_pad.thermal_min_mm) and the parts in via_in_pad.allow_parts (TPS2121 muxes).
This is what the SquidSat EPS and OBC boards do (Dec 27 2026 comparison, design/V1_CHANGELOG.md #71).

Reads the .PcbDoc itself (tools/pcbdoc.py), so it needs no Altium and no dump, and it sees what is really saved.

The plan keeps every existing track. For each via it looks for the nearest free spot (rings of 0.05 mm, 32 directions)
where the hole keeps the rule to every pad and the via and its new stub(s) keep the clearance to all copper of other
nets, the hole distances to other vias and the board edge. The via is MOVED there, and on each outer layer where the
old via touched copper a stub track is added from the old spot to the new one, so nothing else has to change:
  - a track that ended on the old via now continues through the stub,
  - a pad the old via sat on (or overlapped) gets the stub from its own centre.
Stub width = the widest track that met the via on that layer, else the class width at pins, never more than the pad.
Not modelled: teardrops and polygons (remove teardrops before RunMoveVias, add them again after), arcs, component
bodies. Altium's DRC after the move is the real check."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import pcbdoc  # noqa: E402

ROOT = HERE.parent.parent
PCBDOC = ROOT / "hardware" / "DebugBoard.PcbDoc"
CONSTRAINTS = ROOT / "design" / "routing_constraints.yaml"
SESSION = ROOT / "route_session"
ORIGIN_MM = (11558.4886 * 0.0254, 3895.504 * 0.0254)     # board origin, as in proposal.ORIGIN_MILS
OUTER = (pcbdoc.TOP, pcbdoc.BOTTOM)
LAYER_NAME = {pcbdoc.TOP: "TOP", pcbdoc.BOTTOM: "BOTTOM"}
SAME_NET_HOLE_GAP = 0.25        # hole edge to hole edge, same net (drill spacing)
STEP_MM, MAX_MOVE_MM, DIRECTIONS = 0.05, 2.0, 32


# ------------------------------------------------------------------ geometry (mm)
def pt_seg(px, py, x1, y1, x2, y2) -> float:
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L))
    return math.hypot(px - x1 - t * dx, py - y1 - t * dy)


def _ccw(ax, ay, bx, by, cx, cy):
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def seg_seg(a, b) -> float:
    (x1, y1, x2, y2), (x3, y3, x4, y4) = a, b
    d1, d2 = _ccw(x3, y3, x4, y4, x1, y1), _ccw(x3, y3, x4, y4, x2, y2)
    d3, d4 = _ccw(x1, y1, x2, y2, x3, y3), _ccw(x1, y1, x2, y2, x4, y4)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 * d2 != 0 and d3 * d4 != 0:
        return 0.0
    return min(pt_seg(x1, y1, *b), pt_seg(x2, y2, *b), pt_seg(x3, y3, *a), pt_seg(x4, y4, *a))


def _local(pad: dict, x: float, y: float) -> tuple[float, float]:
    a = math.radians(-pad["rot"])
    dx, dy = x - pad["x"], y - pad["y"]
    return dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)


def pt_pad(pad: dict, x: float, y: float) -> float:
    """Distance from a point to the pad's copper edge; negative inside. Round pads with equal sides are circles,
    every other shape its (turned) rectangle."""
    if pad["shape"] == pcbdoc.ROUND and abs(pad["sx"] - pad["sy"]) < 1e-6:
        return math.hypot(x - pad["x"], y - pad["y"]) - pad["sx"] / 2
    u, w = _local(pad, x, y)
    u, w = abs(u) - pad["sx"] / 2, abs(w) - pad["sy"] / 2
    return math.hypot(max(u, 0), max(w, 0)) if (u > 0 or w > 0) else max(u, w)


def seg_pad(pad: dict, seg, samples_per_mm: float = 20.0) -> float:
    """Distance from a segment to the pad's copper edge (sampled along the segment; negative inside)."""
    x1, y1, x2, y2 = seg
    n = max(1, int(math.hypot(x2 - x1, y2 - y1) * samples_per_mm))
    return min(pt_pad(pad, x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n) for k in range(n + 1))


# ------------------------------------------------------------------ the rule
def rule(constraints: dict) -> dict:
    fab = constraints.get("fab") or {}
    vip = constraints.get("via_in_pad") or {}
    return {"hole_to_pad": float(fab.get("via_hole_to_pad", 0.10)), "thermal": float(vip.get("thermal_min_mm", 2.0)),
            "allow": set(vip.get("allow_parts") or []), "clearance": float(fab.get("clearance_preferred", 0.15)),
            "hole_to_hole": float(fab.get("hole_to_hole_diff_net", 0.50)), "edge": float(fab.get("copper_to_edge", 0.40))}


def is_smd(pad: dict) -> bool:
    return pad["hole"] == 0 and pad["layer"] in OUTER


def exempt(pad: dict, r: dict) -> bool:
    return min(pad["sx"], pad["sy"]) >= r["thermal"] or pad["des"] in r["allow"]


def offenders(board: dict, r: dict) -> tuple[list[dict], list[dict]]:
    """(vias that break the rule, vias in exempt pads). Each gets 'pad' (the closest pad it breaks on) and 'gap'."""
    smd = [p for p in board["pads"] if is_smd(p)]
    bad, allowed = [], []
    for v in board["vias"]:
        worst = worst_ex = None
        for p in smd:
            if abs(p["x"] - v["x"]) > 6 or abs(p["y"] - v["y"]) > 6:
                continue
            gap = pt_pad(p, v["x"], v["y"]) - v["h"] / 2
            if gap >= r["hole_to_pad"] - 1e-6:
                continue
            if exempt(p, r):
                if worst_ex is None or gap < worst_ex[0]:
                    worst_ex = (gap, p)
            elif worst is None or gap < worst[0]:
                worst = (gap, p)
        if worst:
            bad.append(dict(v, gap=worst[0], pad=worst[1]))
        elif worst_ex:
            allowed.append(dict(v, gap=worst_ex[0], pad=worst_ex[1]))
    return bad, allowed


def label(v: dict) -> str:
    p = v["pad"]
    where = "in the pad" if v["gap"] < -v["h"] / 2 else ("hole cuts the pad" if v["gap"] < 0 else f"hole {v['gap']:.2f} mm from the pad")
    return f"{p['des']}-{p['pad']:<3} {v['net']:<12} via {v['d']:.2f}/{v['h']:.2f}  {where}"


# ------------------------------------------------------------------ planning the moves
def net_width(constraints: dict, net: str) -> float:
    """Width for a new stub on this net: the class's width at pins (or its width), 0.25 mm when the class has none."""
    for cls in (constraints.get("net_classes") or {}).values():
        nets = cls.get("nets")
        if isinstance(nets, list) and net in nets + list(cls.get("diff_pair") or []):
            return float(cls.get("width_min_at_pins") or cls.get("width") or 0.25)
    return 0.25


def connections(board: dict, v: dict) -> dict:
    """What the via touches on each outer layer: {layer: {'tracks': [...], 'pads': [...]}} (same net only)."""
    out = {}
    for layer in OUTER:
        tr = [t for t in board["tracks"] if t["layer"] == layer and t["net"] == v["net"] and not t["des"]
              and pt_seg(v["x"], v["y"], t["x1"], t["y1"], t["x2"], t["y2"]) <= max(t["w"] / 2, 0.01)]
        pd = [p for p in board["pads"] if p["net"] == v["net"] and p["layer"] in (layer, pcbdoc.MULTI)
              and pt_pad(p, v["x"], v["y"]) < v["d"] / 2 - 0.01]
        if tr or pd:
            out[layer] = {"tracks": tr, "pads": pd}
    return out


def stubs_for(v: dict, conn: dict, nx: float, ny: float, constraints: dict) -> list[dict]:
    """The new tracks that keep everything joined when the via goes to (nx, ny)."""
    out = []
    for layer, c in conn.items():
        widths = [t["w"] for t in c["tracks"]]
        w = max(widths) if widths else net_width(constraints, v["net"])
        smd = [p for p in c["pads"] if is_smd(p)]
        if smd:
            w = min(w, min(min(p["sx"], p["sy"]) for p in smd))
        w = min(w, v["d"])
        if c["tracks"]:
            out.append({"layer": layer, "net": v["net"], "x1": v["x"], "y1": v["y"], "x2": nx, "y2": ny, "w": w})
        for p in smd:                                   # a pad met the old via: join it from its own centre
            if not c["tracks"] or pt_pad(p, v["x"], v["y"]) > 0:
                out.append({"layer": layer, "net": v["net"], "x1": p["x"], "y1": p["y"], "x2": nx, "y2": ny, "w": w})
            elif c["tracks"] and not any(pt_pad(p, *e) <= 0 for t in c["tracks"]
                                         for e in ((t["x1"], t["y1"]), (t["x2"], t["y2"]))):
                out.append({"layer": layer, "net": v["net"], "x1": p["x"], "y1": p["y"], "x2": nx, "y2": ny, "w": w})
    return out


def spot_why(board: dict, v: dict, nx: float, ny: float, stubs: list[dict], r: dict, placed: list[dict],
            moving: set, size_mm) -> str:
    """'' when the via and its stubs may go to (nx, ny); else what is in the way."""
    d, h, net = v["d"], v["h"], v["net"]
    ox, oy = ORIGIN_MM
    e = r["edge"] + d / 2
    if not (ox + e <= nx <= ox + size_mm[0] - e and oy + e <= ny <= oy + size_mm[1] - e):
        return "board edge"
    for p in board["pads"]:
        if abs(p["x"] - nx) > 8 or abs(p["y"] - ny) > 8:
            continue
        g = pt_pad(p, nx, ny)
        if is_smd(p) and g - h / 2 < r["hole_to_pad"]:          # the rule itself, for every pad, exempt or not
            return f"hole at pad {p['des']}-{p['pad']}"
        if p["net"] != net and g - d / 2 < r["clearance"]:
            return f"via at pad {p['des']}-{p['pad']} ({p['net']})"
        if p["hole"] > 0 and math.hypot(p["x"] - nx, p["y"] - ny) - h / 2 - p["hole"] / 2 < (
                SAME_NET_HOLE_GAP if p["net"] == net else r["hole_to_hole"]):
            return f"hole at hole of {p['des']}-{p['pad']}"
        for s in stubs:
            if p["net"] != net and p["layer"] in (s["layer"], pcbdoc.MULTI) and \
                    seg_pad(p, (s["x1"], s["y1"], s["x2"], s["y2"])) - s["w"] / 2 < r["clearance"]:
                return f"stub at pad {p['des']}-{p['pad']} ({p['net']})"
    for t in board["tracks"]:
        if t["layer"] not in OUTER or t["net"] == net:
            continue
        seg = (t["x1"], t["y1"], t["x2"], t["y2"])
        if pt_seg(nx, ny, *seg) - d / 2 - t["w"] / 2 < r["clearance"]:
            return f"via at track {t['net']}"
        for s in stubs:
            if s["layer"] == t["layer"] and seg_seg((s["x1"], s["y1"], s["x2"], s["y2"]), seg) - s["w"] / 2 - t["w"] / 2 < r["clearance"]:
                return f"stub at track {t['net']}"
    others = [o for o in board["vias"] if (o["xi"], o["yi"]) not in moving] + placed
    for o in others:
        c = math.hypot(o["x"] - nx, o["y"] - ny)
        if o["net"] != net:
            if c - d / 2 - o["d"] / 2 < r["clearance"] or c - h / 2 - o["h"] / 2 < r["hole_to_hole"]:
                return f"via at via {o['net']}"
            for s in stubs:
                if pt_seg(o["x"], o["y"], s["x1"], s["y1"], s["x2"], s["y2"]) - s["w"] / 2 - o["d"] / 2 < r["clearance"]:
                    return f"stub at via {o['net']}"
        elif c - h / 2 - o["h"] / 2 < SAME_NET_HOLE_GAP:
            return "hole at a via of the same net"
    for o in placed:                                       # stubs planned earlier in this run
        for q in o.get("stubs") or []:
            if q["net"] == net:
                continue
            qs = (q["x1"], q["y1"], q["x2"], q["y2"])
            if pt_seg(nx, ny, *qs) - d / 2 - q["w"] / 2 < r["clearance"]:
                return f"via at new stub {q['net']}"
            for s in stubs:
                if s["layer"] == q["layer"] and seg_seg((s["x1"], s["y1"], s["x2"], s["y2"]), qs) - s["w"] / 2 - q["w"] / 2 < r["clearance"]:
                    return f"stub at new stub {q['net']}"
    return ""


def plan(board: dict, constraints: dict, only=None) -> dict:
    """only: (xi, yi) of one offending via, to plan just that one."""
    r = rule(constraints)
    size = (constraints.get("board") or {}).get("size_mm") or [61, 110]
    bad, allowed = offenders(board, r)
    if only is not None:
        bad = [v for v in bad if (v["xi"], v["yi"]) == only]
    moving = {(v["xi"], v["yi"]) for v in bad}
    placed, done, failed = [], [], []
    for v in sorted(bad, key=lambda q: (q["pad"]["des"], q["pad"]["pad"], q["xi"], q["yi"])):
        conn = connections(board, v)
        p = v["pad"]
        away = math.atan2(v["y"] - p["y"], v["x"] - p["x"]) if (abs(v["x"] - p["x"]) + abs(v["y"] - p["y"])) > 0.01 else 0.0
        found = None
        why: dict[str, int] = {}
        k = 1
        while found is None and k * STEP_MM <= MAX_MOVE_MM:
            dist = k * STEP_MM
            for j in range(DIRECTIONS):                    # away from the pad first, then fanning out to both sides
                a = away + ((j + 1) // 2) * (2 * math.pi / DIRECTIONS) * (1 if j % 2 else -1)
                nx, ny = v["x"] + dist * math.cos(a), v["y"] + dist * math.sin(a)
                nx = round(nx / pcbdoc.UNIT_MM / 100) * 100 * pcbdoc.UNIT_MM      # on a 0.01 mil grid
                ny = round(ny / pcbdoc.UNIT_MM / 100) * 100 * pcbdoc.UNIT_MM
                stubs = stubs_for(v, conn, nx, ny, constraints)
                reason = spot_why(board, v, nx, ny, stubs, r, placed, moving, size)
                if not reason:
                    found = (nx, ny, stubs, dist)
                    break
                why[reason] = why.get(reason, 0) + 1
            k += 1
        if found is None:
            failed.append(dict(v, why=sorted(why.items(), key=lambda kv: -kv[1])[:4], conn=conn))
            continue
        nx, ny, stubs, dist = found
        placed.append({"net": v["net"], "x": nx, "y": ny, "d": v["d"], "h": v["h"], "stubs": stubs})
        done.append({"via": v, "x": nx, "y": ny, "stubs": stubs, "moved": dist, "conn": conn, "how": "moved beside the pad"})
    result = {"done": done, "failed": failed, "allowed": allowed, "rule": r}
    if failed:
        route_crowded(board, constraints, result, moving)
    result["drop"] = leftovers(board, result)
    return result


def after(board: dict, result: dict) -> dict:
    """The board as it will be once the plan is applied (for checking the plan against the rule again)."""
    new = {(d["via"]["xi"], d["via"]["yi"]): d for d in result["done"]}
    vias = []
    for v in board["vias"]:
        d = new.get((v["xi"], v["yi"]))
        if d and d.get("removed"):
            continue
        vias.append(dict(v, x=d["x"], y=d["y"], d=d["via"].get("new_d", v["d"]), h=d["via"].get("new_h", v["h"])) if d else v)
        for e in (d or {}).get("extra") or []:
            vias.append(dict(v, x=e["x"], y=e["y"], d=e["d"], h=e["h"], xi=-1, yi=-1))
    return dict(board, vias=vias)


# ------------------------------------------------------------------ crowded spots: let the grid router find the way
MIL_MM = 0.0254
SMALL_VIA = (0.52, 0.25)        # the smallest via already on this board that passes its via and 5 mil ring rules


def class_floor(constraints: dict, net: str) -> float:
    """Narrowest track allowed for an escape on this net: the class's width at pins for the power classes, else the
    fab's preferred minimum (0.15 mm), which is also the board's Altium width rule."""
    fab_min = float((constraints.get("fab") or {}).get("trace_preferred_min", 0.15))
    for cls in (constraints.get("net_classes") or {}).values():
        nets = cls.get("nets")
        if isinstance(nets, list) and net in nets and cls.get("width_min_at_pins"):
            return float(cls["width_min_at_pins"])
    return fab_min
ROUTER_LAYER = {pcbdoc.TOP: "Top Layer", pcbdoc.BOTTOM: "Bottom Layer", pcbdoc.MULTI: "Multi Layer"}


def _mils(x_mm: float, axis: int) -> float:
    return (x_mm - ORIGIN_MM[axis]) / MIL_MM


def _mm(mils: float, axis: int) -> float:
    return mils * MIL_MM + ORIGIN_MM[axis]


def router_dump(board: dict, without: set) -> dict:
    """The board as tools/route/pathfind.Router wants it (the HUD's dump form: mils, board frame), minus the vias
    that are being moved. A turned pad is given by its bounding box."""
    pads = []
    for p in board["pads"]:
        if p["layer"] not in ROUTER_LAYER:
            continue
        a = math.radians(p["rot"])
        w = abs(p["sx"] * math.cos(a)) + abs(p["sy"] * math.sin(a))
        h = abs(p["sx"] * math.sin(a)) + abs(p["sy"] * math.cos(a))
        pads.append({"d": p["des"], "p": p["pad"], "l": ROUTER_LAYER[p["layer"]], "n": p["net"], "sh": p["shape"],
                     "x1": _mils(p["x"] - w / 2, 0), "y1": _mils(p["y"] - h / 2, 1),
                     "x2": _mils(p["x"] + w / 2, 0), "y2": _mils(p["y"] + h / 2, 1)})
    tracks = [{"n": t["net"], "l": ROUTER_LAYER[t["layer"]], "x1": _mils(t["x1"], 0), "y1": _mils(t["y1"], 1),
               "x2": _mils(t["x2"], 0), "y2": _mils(t["y2"], 1), "w": t["w"] / MIL_MM}
              for t in board["tracks"] if t["layer"] in OUTER]
    vias = [{"n": v["net"], "x": _mils(v["x"], 0), "y": _mils(v["y"], 1), "d": v["d"] / MIL_MM, "h": v["h"] / MIL_MM}
            for v in board["vias"] if (v["xi"], v["yi"]) not in without]
    return {"pads": pads, "tracks": tracks, "vias": vias}


def _stub_mils(s: dict) -> dict:
    return {"n": s["net"], "l": ROUTER_LAYER[s["layer"]], "x1": _mils(s["x1"], 0), "y1": _mils(s["y1"], 1),
            "x2": _mils(s["x2"], 0), "y2": _mils(s["y2"], 1), "w": s["w"] / MIL_MM}


PLANE_NETS = ("GND",)            # nets that live on the inner planes: any via of the net joins the rest
HOLE_GAP_MM = 0.254             # Altium hole-to-hole rule of this board (10 mil), also between vias of one net
LOOSE_MARGIN = 0.4              # mils; second pass: the router's 2 mil grid margin is given up (Altium's DRC decides)


def route_crowded(board: dict, constraints: dict, result: dict, moving: set) -> None:
    """For the vias with no free spot nearby: take the via away and let the grid router join what it joined.
    One outer layer touched (a pad that only went down to the plane): shortest track from the pad to the nearest
    spot where a via fits (Router.to_plane). Both outer layers touched: a route from the Top side to the Bottom side
    with exactly one via somewhere legal (Router.find); for a plane net, if that fails, one via per side.
    Each side starts from its pad when it has one (the old via may only have overlapped the pad's edge), else from
    the old spot, joined to the 5 mil grid. A new hole keeps HOLE_GAP_MM from every other hole.
    Moves entries from 'failed' to 'done'; a 'done' entry may carry 'extra' vias."""
    import copilot as cp          # noqa: E402  (net classes)
    import pathfind               # noqa: E402
    classes = cp.net_classes(constraints, [n for n in board["nets"] if n])
    router = pathfind.Router(router_dump(board, moving), constraints, classes)
    router.add(tracks=[_stub_mils(s) for d in result["done"] for s in d["stubs"]],
               vias=[{"n": d["via"]["net"], "x": _mils(d["x"], 0), "y": _mils(d["y"], 1),
                      "d": d["via"]["d"] / MIL_MM, "h": d["via"]["h"] / MIL_MM} for d in result["done"]])
    name = {"Top Layer": pcbdoc.TOP, "Bottom Layer": pcbdoc.BOTTOM}
    letter = {pcbdoc.TOP: "T", pcbdoc.BOTTOM: "B"}

    def holes_ok(vias):
        for nv in vias:
            for o in router.all_vias():
                if math.hypot(nv["x"] - o["x"], nv["y"] - o["y"]) - nv["h"] / 2 - o["h"] / 2 < HOLE_GAP_MM / MIL_MM - 1e-6:
                    return False
        return all(math.hypot(a["x"] - b["x"], a["y"] - b["y"]) - a["h"] / 2 - b["h"] / 2 >= HOLE_GAP_MM / MIL_MM - 1e-6
                   for k, a in enumerate(vias) for b in vias[k + 1:])

    def attempt(v, w_try, vd, vh):
        """-> (tracks, vias, how) or raises NoPath."""
        conn, net = v["conn"], v["net"]
        ox, oy = _mils(v["x"], 0), _mils(v["y"], 1)
        spec = f"{vd:.4f}/{vh:.4f}"
        gx, gy = round(ox / pathfind.GRID) * pathfind.GRID, round(oy / pathfind.GRID) * pathfind.GRID
        anchors, joiners = {}, []
        layers = list(conn) or [v["pad"]["layer"]]
        for layer in layers:
            pad = next((p for p in (conn.get(layer) or {"pads": []})["pads"] if is_smd(p)), None)
            if pad is None and not conn:
                pad = v["pad"]
            if pad is not None:
                anchors[layer] = f"{pad['des']}-{pad['pad']}"
            else:
                anchors[layer] = (ox, oy, letter[layer])
                if abs(gx - ox) + abs(gy - oy) > 0.01:                 # the old spot is off the grid: join it
                    joiners.append({"n": net, "l": ROUTER_LAYER[layer], "x1": ox, "y1": oy, "x2": gx, "y2": gy,
                                    "w": round(w_try / MIL_MM, 2)})
        if len(layers) >= 2:
            try:
                leg = router.find(net, anchors[pcbdoc.TOP], anchors[pcbdoc.BOTTOM], width=w_try, layers="TB", via=spec,
                                  via_cost=20.0, max_expand=200000)
                if len(leg["vias"]) != 1:
                    raise pathfind.NoPath(f"{len(leg['vias'])} vias in the route, expected one")
                if not holes_ok(leg["vias"]):
                    raise pathfind.NoPath("the only via spot is too close to another hole")
                return leg["tracks"] + joiners, leg["vias"], "routed Top to Bottom"
            except pathfind.NoPath:
                if net not in PLANE_NETS:
                    raise
        tracks, vias = list(joiners), []
        for layer in layers:                                          # plane net: each side gets its own via
            leg = router.to_plane(net, anchors[layer], width=w_try, via=spec, layer=letter[layer])
            if not holes_ok(leg["vias"] + vias):
                raise pathfind.NoPath("the nearest via spot is too close to another hole")
            tracks += leg["tracks"]
            vias += leg["vias"]
        return tracks, vias, ("routed from the pad to the nearest via spot" if len(vias) == 1
                              else f"one via per side ({len(vias)})")

    def to_neighbour(v, w_try):
        """Plane net, no room for any via: join each side to a via of the net that is already there, and drop this
        one. -> tracks, or raises NoPath."""
        conn, net = v["conn"], v["net"]
        ox, oy = _mils(v["x"], 0), _mils(v["y"], 1)
        near = sorted((o for o in router.all_vias() if o.get("n") == net),
                      key=lambda o: math.hypot(o["x"] - ox, o["y"] - oy))[:8]
        tracks = []
        for layer in (list(conn) or [v["pad"]["layer"]]):
            pad = next((p for p in (conn.get(layer) or {"pads": []})["pads"] if is_smd(p)), None) or (None if conn else v["pad"])
            if pad is None:
                raise pathfind.NoPath("a side without a pad")
            leg = None
            for o in near:
                if math.hypot(o["x"] - ox, o["y"] - oy) > 4.0 / MIL_MM:
                    break
                try:
                    leg = router.find(net, f"{pad['des']}-{pad['pad']}", (o["x"], o["y"], letter[layer]), width=w_try,
                                      layers=letter[layer], max_expand=60000)
                    gx, gy = round(o["x"] / pathfind.GRID) * pathfind.GRID, round(o["y"] / pathfind.GRID) * pathfind.GRID
                    if abs(gx - o["x"]) + abs(gy - o["y"]) > 0.01:
                        leg["tracks"].append({"n": net, "l": ROUTER_LAYER[layer], "x1": gx, "y1": gy, "x2": o["x"],
                                              "y2": o["y"], "w": round(w_try / MIL_MM, 2)})
                    break
                except pathfind.NoPath:
                    leg = None
            if leg is None:
                raise pathfind.NoPath("no via spot, and no way to a via of the net within 4 mm")
            tracks += leg["tracks"]
        return tracks

    still = []
    for v in result["failed"]:
        conn, net = v["conn"], v["net"]
        widths = [t["w"] for c in conn.values() for t in c["tracks"]]
        smd = [p for c in conn.values() for p in c["pads"] if is_smd(p)]
        w = max(widths) if widths else net_width(constraints, net)
        if smd:
            w = min(w, min(min(p["sx"], p["sy"]) for p in smd))
        w = min(w, v["d"])
        floor = min(w, class_floor(constraints, net))
        own = (v["d"], v["h"])
        small = SMALL_VIA if SMALL_VIA[0] < v["d"] - 1e-6 else own
        tries = [(w, own, pathfind.MARGIN)] + [(x, own, pathfind.MARGIN) for x in (0.20, floor) if floor - 1e-6 <= x < w - 1e-6]
        if small != own:
            tries.append((floor, small, pathfind.MARGIN))
        tries.append((floor, small, LOOSE_MARGIN))
        got, errors, keep = None, [], pathfind.MARGIN
        for w_try, (vd, vh), margin in tries:
            pathfind.MARGIN = margin
            try:
                tracks, vias, how = attempt(v, w_try, vd, vh)
                got = (tracks, vias, how + f", track {w_try:.2f} mm" + (f", via {vd:.2f}/{vh:.2f}" if vd < v["d"] - 1e-6 else "")
                       + (", tight" if margin < keep else ""))
                break
            except (pathfind.NoPath, KeyError) as e:
                errors.append(f"{w_try:.2f} mm / via {vd:.2f}: {e}")
            finally:
                pathfind.MARGIN = keep
        if got is None and net in PLANE_NETS:
            for margin in (keep, LOOSE_MARGIN):
                pathfind.MARGIN = margin
                try:
                    tracks = to_neighbour(v, floor)
                    router.add(tracks=tracks, vias=[])
                    stubs = [{"layer": name[t["l"]], "net": net, "x1": _mm(t["x1"], 0), "y1": _mm(t["y1"], 1),
                              "x2": _mm(t["x2"], 0), "y2": _mm(t["y2"], 1), "w": t["w"] * MIL_MM} for t in tracks]
                    result["done"].append({"via": v, "x": v["x"], "y": v["y"], "stubs": stubs, "conn": conn, "removed": True,
                                           "how": f"via removed, pad joined to a via already there, track {floor:.2f} mm"
                                                  + (", tight" if margin < keep else ""), "moved": 0.0})
                    got = "removed"
                    break
                except (pathfind.NoPath, KeyError) as e:
                    errors.append(str(e))
                finally:
                    pathfind.MARGIN = keep
        if got == "removed":
            continue
        if got is None:
            still.append(dict(v, why=[(errors[-1], 1)]))
            continue
        tracks, vias, how = got
        router.add(tracks=tracks, vias=vias)
        nv = vias[0]
        v = dict(v, new_d=nv["d"] * MIL_MM, new_h=nv["h"] * MIL_MM)
        stubs = [{"layer": name[t["l"]], "net": net, "x1": _mm(t["x1"], 0), "y1": _mm(t["y1"], 1),
                  "x2": _mm(t["x2"], 0), "y2": _mm(t["y2"], 1), "w": t["w"] * MIL_MM} for t in tracks]
        nx, ny = _mm(nv["x"], 0), _mm(nv["y"], 1)
        extra = [{"x": _mm(e["x"], 0), "y": _mm(e["y"], 1), "d": e["d"] * MIL_MM, "h": e["h"] * MIL_MM} for e in vias[1:]]
        result["done"].append({"via": v, "x": nx, "y": ny, "stubs": stubs, "conn": conn, "how": how, "extra": extra,
                               "moved": math.hypot(nx - v["x"], ny - v["y"])})
    result["failed"] = still


def open_ends(board: dict) -> list:
    """Free tracks on the outer layers with an end that touches no other copper of their net (Altium: net antenna)."""
    trk = [t for t in board["tracks"] if t["layer"] in OUTER]
    out = []
    for t in trk:
        for x, y in ((t["x1"], t["y1"]), (t["x2"], t["y2"])):
            rad = t["w"] / 2
            if any(v["net"] == t["net"] and math.hypot(x - v["x"], y - v["y"]) <= v["d"] / 2 + rad for v in board["vias"]):
                continue
            if any(p["layer"] in (t["layer"], pcbdoc.MULTI) and p["net"] == t["net"] and pt_pad(p, x, y) <= rad
                   for p in board["pads"]):
                continue
            if any(o is not t and o["layer"] == t["layer"] and o["net"] == t["net"]
                   and pt_seg(x, y, o["x1"], o["y1"], o["x2"], o["y2"]) <= o["w"] / 2 + rad for o in trk):
                continue
            out.append(t)
            break
    return out


def leftovers(board: dict, result: dict) -> list:
    """Old tracks that the plan leaves with an open end (they ended on a via that goes away): to be removed."""
    before = {id(t) for t in open_ends(board)}
    planned = after(board, result)
    new = [dict(s, x1i=0, y1i=0, x2i=0, y2i=0) for d in result["done"] for s in d["stubs"]]
    both = dict(planned, tracks=board["tracks"] + new)
    return [t for t in open_ends(both) if id(t) not in before and "xi" not in t and t.get("x1i")]


def moves_text(result: dict) -> str:
    """Lines for RunMoveVias, all numbers in Altium internal units (10000 per mil), absolute:
       V|old x|old y|new x|new y|diameter|hole|   move the via found at (old x, old y), set its size
       R|old x|old y|                           remove the via found there (its pad is joined to another via)
       X|TOP or BOTTOM|x1|y1|x2|y2|             remove this old track (the plan leaves it with an open end)
       N|x|y|diameter|hole|                     one more via on the net of the V line before it
       T|TOP or BOTTOM|net|x1|y1|x2|y2|width|   add this track"""
    u = lambda mm: str(int(round(mm / pcbdoc.UNIT_MM)))
    lines = []
    for d in result["done"]:
        v = d["via"]
        if d.get("removed"):
            lines.append(f"R|{v['xi']}|{v['yi']}|")
        else:
            lines.append(f"V|{v['xi']}|{v['yi']}|{u(d['x'])}|{u(d['y'])}|{u(v.get('new_d', v['d']))}|{u(v.get('new_h', v['h']))}|")
        for e in d.get("extra") or []:
            lines.append(f"N|{u(e['x'])}|{u(e['y'])}|{u(e['d'])}|{u(e['h'])}|")
        for s in d["stubs"]:
            if abs(s["x1"] - s["x2"]) + abs(s["y1"] - s["y2"]) < 1e-6:
                continue
            lines.append(f"T|{LAYER_NAME[s['layer']]}|{s['net']}|{u(s['x1'])}|{u(s['y1'])}|{u(s['x2'])}|{u(s['y2'])}|{u(s['w'])}|")
    for t in result.get("drop") or []:
        lines.append(f"X|{LAYER_NAME[t['layer']]}|{t['x1i']}|{t['y1i']}|{t['x2i']}|{t['y2i']}|")
    return "".join(x + "\r\n" for x in lines)


# ------------------------------------------------------------------ walled-in pads: move the neighbours' copper
RIP_WINDOW_MM = 2.0             # tracks of a neighbour net that come this close to the pad's box are taken up
RIP_NEAR_MM = 1.6               # nets with copper this close to the pad are candidates


def _iu(mm: float) -> int:
    return int(round(mm / pcbdoc.UNIT_MM))


def _as_track(s: dict) -> dict:
    return dict(s, x1i=_iu(s["x1"]), y1i=_iu(s["y1"]), x2i=_iu(s["x2"]), y2i=_iu(s["y2"]), wi=_iu(s["w"]), des="")


def applied(board: dict, result: dict) -> dict:
    """The board with the plan carried out: vias moved / removed / added, new tracks in, dropped tracks out."""
    gone = {id(t) for t in result.get("drop") or []}
    tracks = [t for t in board["tracks"] if id(t) not in gone]
    tracks += [_as_track(s) for d in result["done"] for s in d["stubs"]]
    out = after(board, result)
    return dict(out, tracks=tracks, vias=[dict(q, xi=_iu(q["x"]), yi=_iu(q["y"])) for q in out["vias"]])


def chains(board: dict, net: str, pad: dict) -> list:
    """Tracks of `net` on the outer layers near the pad, in connected groups: [{'layer','net','tracks','w','terms'}].
    terms = the points where a group meets the rest of its net (vias, pads, tracks that stay): what has to be joined
    again. None if a group meets its net in fewer than two points."""
    out = []
    for layer in OUTER:
        near = [t for t in board["tracks"] if t["net"] == net and t["layer"] == layer
                and seg_pad(pad, (t["x1"], t["y1"], t["x2"], t["y2"])) - t["w"] / 2 < RIP_WINDOW_MM]
        left = list(near)
        while left:
            group, grow = [left.pop()], True
            while grow:
                grow = False
                for t in list(left):
                    if any(abs(a[0] - b[0]) + abs(a[1] - b[1]) < 1e-4 for g in group
                           for a in ((g["x1"], g["y1"]), (g["x2"], g["y2"])) for b in ((t["x1"], t["y1"]), (t["x2"], t["y2"]))):
                        group.append(t)
                        left.remove(t)
                        grow = True
            others = [o for o in board["tracks"] if o["net"] == net and o["layer"] == layer and not any(o is g for g in group)]
            terms = []

            def term(x, y):
                if not any(math.hypot(x - a, y - b) < 0.05 for a, b in terms):
                    terms.append((x, y))

            for g in group:                                           # where the run meets the rest of its net
                for x, y in ((g["x1"], g["y1"]), (g["x2"], g["y2"])):
                    if any(q["net"] == net and math.hypot(x - q["x"], y - q["y"]) <= q["d"] / 2 for q in board["vias"]) or \
                            any(q["net"] == net and q["layer"] in (layer, pcbdoc.MULTI) and pt_pad(q, x, y) <= 0
                                for q in board["pads"]) or \
                            any(pt_seg(x, y, o["x1"], o["y1"], o["x2"], o["y2"]) <= o["w"] / 2 for o in others):
                        term(x, y)
                for o in others:                                      # a track of the net that lands on the run mid-way
                    for x, y in ((o["x1"], o["y1"]), (o["x2"], o["y2"])):
                        if pt_seg(x, y, g["x1"], g["y1"], g["x2"], g["y2"]) <= g["w"] / 2:
                            term(x, y)
            if len(terms) < 2:
                return None
            out.append({"layer": layer, "net": net, "tracks": group, "w": max(g["w"] for g in group), "terms": terms})
    return out


def rip_one(board: dict, constraints: dict, v: dict, log=print):
    """One walled-in via: take up the nearby run of one neighbour net (then of two), give the pad its via, lay the
    neighbour's run again around it at its own width (a power run may come down to 0.5 mm, the class minimum at pins).
    -> a result like plan()'s (done / drop) or None."""
    import copilot as cp          # noqa: E402
    import pathfind               # noqa: E402
    r = rule(constraints)
    p = v["pad"]
    near: dict = {}
    for t in board["tracks"]:
        if t["layer"] in OUTER and t["net"] and t["net"] != v["net"]:
            d = seg_pad(p, (t["x1"], t["y1"], t["x2"], t["y2"])) - t["w"] / 2
            if d < RIP_NEAR_MM:
                near[t["net"]] = min(near.get(t["net"], 9.0), d)
    nets = sorted(near, key=near.get)
    sets = [(n,) for n in nets] + [(a, b) for k, a in enumerate(nets[:5]) for b in nets[k + 1:5]]
    classes = cp.net_classes(constraints, [n for n in board["nets"] if n])
    for combo in sets:
        runs = []
        for n in combo:
            c = chains(board, n, p)
            if not c:
                runs = None
                break
            runs += c
        if not runs:
            continue
        gone = {id(t) for run in runs for t in run["tracks"]}
        bare = dict(board, tracks=[t for t in board["tracks"] if id(t) not in gone])
        res = plan(bare, constraints, only=(v["xi"], v["yi"]))
        if res["failed"] or not res["done"]:
            log(f"    without {'+'.join(combo)}: still no via spot")
            continue
        res["drop"] = list(res.get("drop") or [])
        now = applied(bare, res)
        router = pathfind.Router(router_dump(now, set()), constraints, classes)
        new, ok = [], True
        for run in sorted(runs, key=lambda q: -q["w"]):
            letter = "T" if run["layer"] == pcbdoc.TOP else "B"
            pts = [(_mils(x, 0), _mils(y, 1), letter) for x, y in run["terms"]]
            for b in pts[1:]:
                a = pts[0]
                leg = None
                for w in [run["w"]] + ([0.5] if run["w"] > 0.5 + 1e-6 else []):
                    try:
                        leg = router.find(run["net"], b, a, width=w, neck=w, layers=letter, max_expand=400000)
                        break
                    except pathfind.NoPath:
                        leg = None
                if leg is None:
                    ok = False
                    break
                for (mx, my, _l) in (a, b):                           # ends off the 5 mil grid
                    gx, gy = round(mx / pathfind.GRID) * pathfind.GRID, round(my / pathfind.GRID) * pathfind.GRID
                    if abs(gx - mx) + abs(gy - my) > 0.01:
                        leg["tracks"].append({"n": run["net"], "l": ROUTER_LAYER[run["layer"]], "x1": mx, "y1": my, "x2": gx,
                                              "y2": gy, "w": leg["tracks"][0]["w"] if leg["tracks"] else w / MIL_MM})
                router.add(tracks=leg["tracks"], vias=[])
                new += [{"layer": run["layer"], "net": run["net"], "x1": _mm(q["x1"], 0), "y1": _mm(q["y1"], 1),
                         "x2": _mm(q["x2"], 0), "y2": _mm(q["y2"], 1), "w": q["w"] * MIL_MM} for q in leg["tracks"]]
            if not ok:
                break
        if not ok:
            log(f"    without {'+'.join(combo)}: via fits, but the run cannot be laid again")
            continue
        d = res["done"][0]
        d["stubs"] = d["stubs"] + new
        d["how"] += f"; {'+'.join(combo)} re-laid ({sum(len(q['tracks']) for q in runs)} old tracks out, {len(new)} in)"
        res["drop"] += [t for run in runs for t in run["tracks"]]
        final = applied(bare, dict(res, drop=[]))
        was = len(open_ends(board))
        if len(open_ends(final)) > was or any((q["xi"], q["yi"]) == (v["xi"], v["yi"]) for q in offenders(final, r)[0]):
            log(f"    without {'+'.join(combo)}: result leaves an open end, dropped")
            continue
        return res
    return None


def rip_plan(board: dict, constraints: dict, log=print) -> dict:
    """plan(), then rip_one() for every via plan() could not place, each on the board as the earlier ones leave it."""
    result = plan(board, constraints)
    now = applied(board, result)
    todo, result["failed"] = result["failed"], []
    for v in todo:
        log(f"  {label(v)}: moving neighbours")
        cur = next((q for q in offenders(now, result["rule"])[0] if (q["xi"], q["yi"]) == (v["xi"], v["yi"])), None)
        res = rip_one(now, constraints, cur, log) if cur else None
        if res is None:
            result["failed"].append(v)
            continue
        result["done"] += res["done"]
        result["drop"] = list(result.get("drop") or []) + res["drop"]
        now = applied(now, res)
    return result


def main(argv) -> int:
    args = [a for a in argv if not a.startswith("--")]
    cmd = args[0] if args else "check"
    path = Path(args[1]) if len(args) > 1 else PCBDOC
    constraints = yaml.safe_load(CONSTRAINTS.read_text(encoding="utf-8")) or {}
    board = pcbdoc.load(path)
    r = rule(constraints)
    if cmd == "check":
        bad, allowed = offenders(board, r)
        print(f"{path.name}: {len(board['vias'])} vias. Rule: hole edge >= {r['hole_to_pad']:.2f} mm from every surface-mount pad.")
        print(f"  {len(allowed)} in exempt pads (thermal >= {r['thermal']:.1f} mm, or parts {', '.join(sorted(r['allow']))})")
        print(f"  {len(bad)} break the rule")
        for v in sorted(bad, key=lambda q: (q["pad"]["des"], q["pad"]["pad"])):
            print("    " + label(v))
        return 1 if bad else 0
    if cmd == "plan":
        result = rip_plan(board, constraints) if "--rip" in argv else plan(board, constraints)
        for d in result["done"]:
            layers = "+".join(LAYER_NAME[s["layer"]][0] for s in d["stubs"]) or "plane only"
            print(f"  {label(d['via'])}  -> {d['how']}, {d['moved']:.2f} mm, {len(d['stubs'])} track(s) {layers}")
        for v in result["failed"]:
            print(f"  NO SPOT within {MAX_MOVE_MM} mm: {label(v)}")
            print("      in the way: " + ", ".join(f"{k} x{n}" for k, n in v["why"]))
        print(f"{len(result['done'])} planned, {len(result['failed'])} without a spot, {len(result['allowed'])} left in exempt pads")
        left, _ = offenders(after(board, result), r)
        print(f"rule check on the planned board: {len(left)} via(s) still break it")
        for v in left:
            print("    " + label(v))
        if "--dry" not in argv:
            SESSION.mkdir(exist_ok=True)
            (SESSION / "via_moves.txt").write_text(moves_text(result), encoding="ascii", newline="")
            print(f"written: {SESSION / 'via_moves.txt'}")
        return 1 if result["failed"] else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

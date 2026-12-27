"""Proposals and their ghost preview (design/ROUTING_HITL.md, build step 3).

A proposal is candidate copper that is NOT on the board yet: route_session/proposals/P-001.json

    {"id": "P-001", "source": "demo", "note": "...", "nets": ["CAN_INT"],
     "tracks": [{"n": "CAN_INT", "l": "Top Layer", "x1": .., "y1": .., "x2": .., "y2": .., "w": 7.87}],
     "vias":   [{"n": "CAN_INT", "x": .., "y": .., "d": 23.62, "h": 11.81}]}

Same keys and units as board_dump.json (mils, pcb_dump.txt frame), so accepted copper can later be matched
against a dump. The HUD draws the current proposal as "ghost" tracks on the mechanical layer
named ROUTE_PROPOSAL: no net, no copper.
DelphiScript cannot parse JSON or decimals safely, so the orchestrator writes route_session/preview.hud with
ready-to-draw segments in Altium's internal units (integers, 10000 per mil, absolute coordinates):

    id=P-001
    seg=x1|y1|x2|y2|width

    python tools/route/proposal.py demo [NET]   write a test proposal (straight dogleg, ignores obstacles)
    python tools/route/proposal.py clear        delete all proposals
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402

ORIGIN_MILS = (11558.4886, 3895.504)     # board origin: BrX0 / BrY0 in copilot_hud.pas, X0 / Y0 in DumpV1
UNITS_PER_MIL = 10000                    # Altium internal coordinate units
ROUTABLE = ("Top Layer", "Bottom Layer")
DASH_MILS = 40.0                         # Bottom-layer ghosts are dashed: 40 on, 40 off
VIA_LINE_MILS = 4.0
HUD_HEADER = "# router copilot ghost preview v1 - derived from the current proposal, do not edit"


# ---------------------------------------------------------------- reading + checking
def load_proposals(session: Path) -> list[dict]:
    """Every readable proposals/*.json, sorted by id. A broken file becomes {'id', 'error'}.
    A file that cannot be opened right now (Windows: another program is writing or deleting it) is skipped for this
    call; the next tick reads it. (Found Nov 30: a PermissionError here ended copilot.py --watch, and the HUD then
    showed "state not updating" with an old card.)"""
    out = []
    for path in sorted((session / "proposals").glob("*.json")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        try:
            p = json.loads(text)
            if not isinstance(p, dict):
                raise ValueError("not an object")
            p.setdefault("id", path.stem)
            p.setdefault("tracks", [])
            p.setdefault("vias", [])
            p["nets"] = sorted({o.get("n", "") for o in p["tracks"] + p["vias"]})
            for o in p["tracks"]:
                for k in ("x1", "y1", "x2", "y2", "w"):
                    o[k] = float(o[k])
            for o in p["vias"]:
                for k in ("x", "y", "d", "h"):
                    o[k] = float(o[k])
        except (ValueError, KeyError, TypeError) as exc:
            p = {"id": path.stem, "error": f"unreadable proposal: {exc}", "tracks": [], "vias": [], "nets": []}
        out.append(p)
    return out


def length_mm(p: dict) -> float:
    return sum(math.hypot(o["x2"] - o["x1"], o["y2"] - o["y1"]) for o in p["tracks"]) * bridge.MIL


def class_width_mm(constraints: dict, cls: str) -> tuple[float, float]:
    """(full width, smallest width allowed) of a net class in mm. The smaller one is width_min_at_pins when the class
    has it (neck-down at fine-pitch pads), else the full width. (0, 0) for a class without a width (GND: planes)."""
    c = (constraints.get("net_classes") or {}).get(cls) or {}
    full = float(c.get("width") or 0)
    return full, float(c.get("width_min_at_pins") or full)


def apply_class_widths(p: dict, constraints: dict, net_class: dict[str, str]) -> dict:
    """Give every track of the proposal the width its net class asks for in routing_constraints.yaml, so what is
    shown, checked and accepted is the researched width, whatever the source of the proposal drew.
    A track narrower than the class allows is widened to the full class width. A track between width_min_at_pins and
    the full width is a neck-down and is kept; a wider track is kept. Records what it did in p['widths']:
    {net: {'class', 'width_mm', 'changed', 'from_mm'}}. The clearance check then runs on the widened copper."""
    info: dict[str, dict] = {}
    for o in p.get("tracks") or []:
        net = o.get("n", "")
        cls = net_class.get(net, "")
        full, floor = class_width_mm(constraints, cls)
        rec = info.setdefault(net, {"class": cls, "width_mm": full, "changed": 0, "from_mm": None,
                                    "hand": str(((constraints.get("net_classes") or {}).get(cls) or {}).get("route_mode", "")).startswith("hand")})
        if full and o["w"] * bridge.MIL < floor - 0.005:
            rec["changed"] += 1
            rec["from_mm"] = round(o["w"] * bridge.MIL, 2)
            o["w"] = round(full / bridge.MIL, 2)
    for o in p.get("vias") or []:
        net = o.get("n", "")
        info.setdefault(net, {"class": net_class.get(net, ""), "width_mm": class_width_mm(constraints, net_class.get(net, ""))[0],
                              "changed": 0, "from_mm": None})
    p["widths"] = info
    return info


def review(p: dict, board_nets, owners: dict[str, str], constraints: dict, net_class: dict[str, str],
           obstacles: list[dict] | None = None, dump: dict | None = None) -> dict:
    """Summary the HUD and state.json show. status: pending | blocked (Accept is refused for a blocked one).
    Blocked when it touches a LOCKED net (authority rule 1), names an unknown net, leaves Top/Bottom,
    is empty, or fails a hard check (rule 4): power width, zones, clearance to other nets, the finer rules
    of its net class (vias, length, differential pair kept together), or a via hole in or clipping a pad."""
    problems = []
    if p.get("error"):
        problems.append(p["error"])
    elif not p["tracks"] and not p["vias"]:
        problems.append("empty proposal")
    unknown = [n for n in p["nets"] if n not in board_nets]
    if unknown:
        problems.append("unknown net: " + ", ".join(n or "(none)" for n in unknown))
    locked = [n for n in p["nets"] if owners.get(n) == "LOCKED"]
    if locked:
        problems.append("touches LOCKED net: " + ", ".join(locked))
    layers = sorted({o["l"] for o in p["tracks"]})
    off = [layer for layer in layers if layer not in ROUTABLE]
    if off:
        problems.append("not a routable layer: " + ", ".join(off))
    as_dump = {"tracks": p["tracks"], "arcs": [], "vias": p["vias"], "areas": []}
    checks = []
    for cid, (status, text) in (("HF-WIDTH", bridge.width_check(as_dump, constraints)),
                                ("HF-ZONE", bridge.zone_check(as_dump, constraints, net_class)),
                                ("HF-CLEAR", bridge.clearance_check(p, obstacles or [], dump, constraints)),
                                ("HF-CLASS", bridge.class_rule_check(p, constraints, net_class))):
        checks.append({"id": cid, "status": status, "text": text})
        if status == "fail":
            problems.append(text)
    warnings = []
    vip = bridge.via_in_pad_check(p, obstacles or [], constraints)      # hard since Dec 27 (it was a warning)
    if vip:
        checks.append({"id": "HF-VIAPAD", "status": vip[0], "text": vip[1]})
        problems.append(vip[1])
    return {"id": p["id"], "source": p.get("source", ""), "note": p.get("note", ""), "nets": p["nets"],
            "status": "blocked" if problems else "pending", "problems": problems,
            "length_mm": round(length_mm(p), 2), "tracks": len(p["tracks"]), "vias": len(p["vias"]),
            "layers": layers, "checks": checks, "widths": p.get("widths") or {}, "warnings": warnings}


def card_text(r: dict) -> str:
    """One line for the HUD's proposal card."""
    where = "+".join(layer.split()[0] for layer in r["layers"]) or "-"
    text = f"{r['id']}  {', '.join(r['nets'][:3]) or '-'}  {where}  {r['length_mm']:.1f} mm  {r['vias']} vias"
    if r["source"]:
        text += f"  ({r['source']})"
    seen_tags = set()
    for net, w in list((r.get("widths") or {}).items())[:2]:      # net class and the width that will be accepted
        if w.get("class") and (w["class"], w.get("changed")) not in seen_tags:    # a pair shares one tag
            seen_tags.add((w["class"], w.get("changed")))
            text += f"  [{w['class']} {w['width_mm']:.2f} mm" if w.get("width_mm") else f"  [{w['class']}"
            if w.get("changed"):
                text += f", widened from {w['from_mm']:.2f}"
            if w.get("hand"):
                text += ", HAND-ROUTE class: suggestion only"
            text += "]"
    if r["status"] == "blocked":
        text += "  BLOCKED: " + "; ".join(r["problems"])[:120]
    elif r.get("warnings"):
        text += "  WARNING: " + "; ".join(r["warnings"])[:100]
    return text


# ---------------------------------------------------------------- ghost geometry
def _dashes(x1, y1, x2, y2, dash=DASH_MILS):
    length = math.hypot(x2 - x1, y2 - y1)
    if length <= dash:
        return [(x1, y1, x2, y2)]
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    out, pos = [], 0.0
    while pos < length:
        end = min(pos + dash, length)
        out.append((x1 + ux * pos, y1 + uy * pos, x1 + ux * end, y1 + uy * end))
        pos += 2 * dash
    return out


def ghost_segments(p: dict) -> list[tuple]:
    """(x1, y1, x2, y2, width) in mils. Top tracks: one solid line at the real width. Bottom tracks: dashed.
    Via: an octagon at the pad diameter."""
    segs = []
    for o in p["tracks"]:
        if o["l"] == "Bottom Layer":
            segs += [(*d, o["w"]) for d in _dashes(o["x1"], o["y1"], o["x2"], o["y2"])]
        else:
            segs.append((o["x1"], o["y1"], o["x2"], o["y2"], o["w"]))
    for v in p["vias"]:
        r = v["d"] / 2
        pts = [(v["x"] + r * math.cos(math.radians(22.5 + 45 * k)), v["y"] + r * math.sin(math.radians(22.5 + 45 * k)))
               for k in range(9)]
        segs += [(*pts[k], *pts[k + 1], VIA_LINE_MILS) for k in range(8)]
    return segs


def apply_text(p: dict | None, status: str = "") -> str:
    """apply.hud: the real copper the HUD's Accept button creates, in Altium internal units.
        trk=NET|T or B|x1|y1|x2|y2|width          via=NET|x|y|diameter|hole
    Written with tracks only for a PENDING proposal; for a blocked one (or none) it carries no copper lines,
    so the HUD has nothing it could apply."""
    lines = [HUD_HEADER.replace("ghost preview", "accept list"), f"id={p['id'] if p else ''}", f"status={status}"]
    if p and status == "pending":
        ox, oy = ORIGIN_MILS
        for o in p["tracks"]:
            lines.append(f"trk={o['n']}|{'B' if o['l'] == 'Bottom Layer' else 'T'}|{_units(o['x1'], ox)}|{_units(o['y1'], oy)}|"
                         f"{_units(o['x2'], ox)}|{_units(o['y2'], oy)}|{_units(o['w'])}")
        for v in p["vias"]:
            lines.append(f"via={v['n']}|{_units(v['x'], ox)}|{_units(v['y'], oy)}|{_units(v['d'])}|{_units(v['h'])}")
    return "\r\n".join(lines) + "\r\n"


# ---------------------------------------------------------------- batch accept (ROUTING_HITL section 21)
VIA_TO_VIA_MM = 0.20            # copper to copper between two vias of the same net (drill spacing, annular rings)


def batch_eligible(p: dict, review_: dict, constraints: dict, net_class: dict[str, str]) -> str:
    """'' when the proposal may go into a batch, else the reason it may not. Only PENDING proposals whose nets
    are all auto-routed classes, or GND (the ground-via proposals), are eligible. Never: blocked, unreadable,
    LOCKED nets (those are blocked already), or a hand-routed class ("suggestion only")."""
    if p.get("error"):
        return "unreadable"
    if review_.get("status") != "pending":
        return "blocked"
    classes = constraints.get("net_classes") or {}
    for net in p.get("nets") or []:
        mode = str((classes.get(net_class.get(net, "")) or {}).get("route_mode", ""))
        if mode.startswith("hand"):
            return f"{net} is a hand-routed class"
        if mode not in ("auto", "planes"):
            return f"{net} has no auto class"
    return ""


def _copper_shapes(p: dict) -> list[tuple]:
    """(net, layer, segment, half width, is_via) for every track and via of a proposal."""
    out = [(o["n"], o["l"], (o["x1"], o["y1"], o["x2"], o["y2"]), o["w"] / 2, False) for o in p.get("tracks") or []]
    out += [(v["n"], "Multi Layer", (v["x"], v["y"], v["x"], v["y"]), v["d"] / 2, True) for v in p.get("vias") or []]
    return out


def conflict_mm(a: dict, b: dict, constraints: dict) -> float | None:
    """Smallest gap in mm between the copper of two proposals where it is below what is allowed, else None.
    Different nets on a shared layer: fab.clearance_preferred. Two vias of the SAME net: VIA_TO_VIA_MM
    (same-net tracks may touch: that is a connection)."""
    need = float((constraints.get("fab") or {}).get("clearance_preferred", 0.15)) / bridge.MIL
    via_need = VIA_TO_VIA_MM / bridge.MIL
    worst = None
    sb = _copper_shapes(b)
    for net, layer, seg, half, is_via in _copper_shapes(a):
        for onet, olayer, oseg, ohalf, o_via in sb:
            if not bridge._same_layer(layer, olayer):
                continue
            if net != onet:
                limit = need
            elif is_via and o_via:
                limit = via_need
            else:
                continue
            gap = bridge.seg_seg_dist(seg, oseg) - half - ohalf
            if gap < limit - 0.01 and (worst is None or gap < worst):
                worst = gap
    return None if worst is None else round(max(worst, 0.0) * bridge.MIL, 2)


def select_batch(proposals: list[dict], reviews: list[dict], constraints: dict, net_class: dict[str, str]) -> dict:
    """The proposals that can be accepted together with one click, checked AS A WHOLE.
    Each proposal has so far only been checked against the board. Here every eligible proposal is also checked
    against the copper of the ones already taken into the batch (in id order); one that conflicts is left out and
    named with what it conflicts with. Returns {'ids', 'proposals', 'tracks', 'vias', 'left_out': [text]}."""
    by_id = {r["id"]: r for r in reviews}
    taken: list[dict] = []
    left_out = []
    for p in sorted(proposals, key=lambda q: q["id"]):
        if batch_eligible(p, by_id.get(p["id"], {}), constraints, net_class):
            continue                                      # not a batch candidate at all: shown on its own card
        clash = None
        for q in taken:
            gap = conflict_mm(p, q, constraints)
            if gap is not None:
                clash = (q["id"], gap)
                break
        if clash:
            left_out.append(f"{p['id']} conflicts with {clash[0]} ({clash[1]:.2f} mm)")
        else:
            taken.append(p)
    return {"ids": [p["id"] for p in taken], "proposals": taken,
            "tracks": sum(len(p["tracks"]) for p in taken), "vias": sum(len(p["vias"]) for p in taken),
            "left_out": left_out}


def batch_text(batch: dict) -> str:
    """One line for the HUD, e.g. 'batch: 5 proposals, 141 vias, 141 tracks, 2 left out: P-007 conflicts ...'."""
    if not batch["ids"] and not batch["left_out"]:
        return "batch: none"
    text = f"batch: {len(batch['ids'])} proposals, {batch['vias']} vias, {batch['tracks']} tracks"
    if batch["left_out"]:
        text += f", {len(batch['left_out'])} left out: " + "; ".join(batch["left_out"][:2])
        if len(batch["left_out"]) > 2:
            text += f" (+{len(batch['left_out']) - 2} more)"
    return text


def apply_batch_text(batch: dict) -> str:
    """apply_batch.hud: what the HUD's "Accept batch" creates. Header, ids=, count=, then per proposal a prop= line
    followed by its trk= / via= lines (same format as apply.hud). An empty batch has no ids and no copper lines."""
    lines = [HUD_HEADER.replace("ghost preview", "batch accept list"),
             "ids=" + ",".join(batch["ids"]), f"count={len(batch['ids'])}"]
    ox, oy = ORIGIN_MILS
    for p in batch["proposals"]:
        lines.append(f"prop={p['id']}")
        for o in p["tracks"]:
            lines.append(f"trk={o['n']}|{'B' if o['l'] == 'Bottom Layer' else 'T'}|{_units(o['x1'], ox)}|{_units(o['y1'], oy)}|"
                         f"{_units(o['x2'], ox)}|{_units(o['y2'], oy)}|{_units(o['w'])}")
        for v in p["vias"]:
            lines.append(f"via={v['n']}|{_units(v['x'], ox)}|{_units(v['y'], oy)}|{_units(v['d'])}|{_units(v['h'])}")
    return "\r\n".join(lines) + "\r\n"


def copper_keys(p: dict) -> dict[str, list]:
    """net -> copper keys of this proposal, in the form bridge.free_copper gives for a dump (to recognise it later).
    Also the keys of the same copper with collinear pieces joined, which is how Altium may hold it after the Accept."""
    raw = bridge.free_copper({"tracks": p["tracks"], "vias": p["vias"]})
    out = {}
    for net, keys in raw.items():
        merged = [k for k in bridge.merge_collinear(keys) if k not in set(keys)]
        out[net] = keys + merged
    return out


def _units(mils: float, origin: float = 0.0) -> int:
    return round((mils + origin) * UNITS_PER_MIL)


def preview_text(p: dict | None) -> str:
    """preview.hud for one proposal; with None, a file that says there is nothing to draw."""
    lines = [HUD_HEADER, f"id={p['id'] if p else ''}"]
    for x1, y1, x2, y2, w in (ghost_segments(p) if p else []):
        lines.append(f"seg={_units(x1, ORIGIN_MILS[0])}|{_units(y1, ORIGIN_MILS[1])}|"
                     f"{_units(x2, ORIGIN_MILS[0])}|{_units(y2, ORIGIN_MILS[1])}|{_units(w)}")
    return "\r\n".join(lines) + "\r\n"


# ---------------------------------------------------------------- demo proposal (for testing the preview only)
def _centre(pad: dict) -> tuple[float, float]:
    b = pad["box"]
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def dogleg(a, b) -> list[tuple]:
    """a -> b with 45-degree corners only: one straight run, then one diagonal. Ignores everything in between."""
    (x1, y1), (x2, y2) = a, b
    dx, dy = x2 - x1, y2 - y1
    diag = min(abs(dx), abs(dy))
    if diag < 0.5 or abs(abs(dx) - abs(dy)) < 0.5:        # (nearly) straight or exactly diagonal: one segment
        return [(x1, y1, x2, y2)]
    if abs(dx) > abs(dy):
        mx, my = x2 - math.copysign(diag, dx), y1
    else:
        mx, my = x1, y2 - math.copysign(diag, dy)
    return [(x1, y1, mx, my), (mx, my, x2, y2)]


def _shared_layer(a: str, b: str) -> str | None:
    """Copper layer two pads can be joined on without a via; a through-hole pad ('Multi Layer') is on both."""
    if a == b:
        return "Top Layer" if a == "Multi Layer" else a
    if "Multi Layer" in (a, b):
        return b if a == "Multi Layer" else a
    return None


def demo_proposal(board: dict, constraints: dict, net_class: dict[str, str], net: str | None = None,
                  pid: str = "P-001") -> dict:
    """Join the two closest same-layer pads of `net` (default: the shortest Top-layer two-pad net) with a dogleg.
    This is NOT a route: it ignores obstacles. Its only job is to give the preview something to draw."""
    best = None
    for name, pads in sorted(board["pads"].items()):
        if net and name != net:
            continue
        real = [p for p in pads if p["pad"] != "via" and p["layer"] in ROUTABLE + ("Multi Layer",)]
        if not net and (len(real) != 2 or name == "GND"):
            continue
        for i in range(len(real)):
            for j in range(i):
                layer = _shared_layer(real[i]["layer"], real[j]["layer"])
                if layer and (net or layer == "Top Layer"):
                    a, b = _centre(real[j]), _centre(real[i])
                    d = math.hypot(a[0] - b[0], a[1] - b[1])
                    if d > 20 and (best is None or d < best[0]):
                        best = (d, name, real[j], real[i], layer)
    if best is None:
        raise SystemExit(f"no pad pair found for {net or 'any two-pad Top-layer net'}")
    _, name, pa, pb, layer = best
    width = float((constraints.get("net_classes") or {}).get(net_class.get(name, ""), {}).get("width") or 0.2) / bridge.MIL
    tracks = [{"n": name, "l": layer, "x1": round(s[0], 2), "y1": round(s[1], 2), "x2": round(s[2], 2),
               "y2": round(s[3], 2), "w": round(width, 2)} for s in dogleg(_centre(pa), _centre(pb))]
    return {"id": pid, "source": "demo", "nets": [name], "tracks": tracks, "vias": [],
            "note": f"{pa['des']}-{pa['pad']} to {pb['des']}-{pb['pad']}: straight dogleg that ignores obstacles. "
                    "For testing the preview only; never accept it as a route."}


def main(argv: list[str]) -> None:
    import copilot as cp
    session = cp.SESSION
    if argv[:1] == ["clear"]:
        n = 0
        for path in (session / "proposals").glob("*.json"):
            path.unlink()
            n += 1
        print(f"deleted {n} proposal(s)")
    elif argv[:1] == ["demo"]:
        board, constraints, _ = cp.load_inputs()
        dump = bridge.load_dump(session)
        board = (bridge.board_from_dump(dump) if dump else None) or bridge.load_pads_cache(session) or board
        classes = cp.net_classes(constraints, sorted(board["pads"]))
        p = demo_proposal(board, constraints, classes, argv[1] if len(argv) > 1 else None)
        cp.write_atomic(session / "proposals" / f"{p['id']}.json", json.dumps(p, indent=1) + "\n")
        print(f"wrote proposals/{p['id']}.json: {p['nets'][0]}, {len(p['tracks'])} tracks, {length_mm(p):.1f} mm")
        print(p["note"])
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

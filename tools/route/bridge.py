"""Bridge dump reader (design/ROUTING_HITL.md, build step 2): board_dump.json -> copper, hand edits, checks.

board_dump.json is written by BridgeDump in tools/altium/copilot_hud.pas (read-only on the board).
Coordinates are mils in the pcb_dump.txt frame; widths in mils. Shape of the file:

    {"schema": 1, "seq": 12, "time": "...", "board": "C:\\...\\DebugBoard.PcbDoc",
     "components": [{"d": "U3", "l": "Top Layer", "fp": "...", "cm": "TPS2121RUXR"}],
     "pads":   [{"d": "U3", "p": "1", "l": "Top Layer", "x1": .., "y1": .., "x2": .., "y2": .., "n": "GND"}],
     "tracks": [{"n": "CAN_H", "l": "Top Layer", "x1": .., "y1": .., "x2": .., "y2": .., "w": 9.84, "c": 0}],
     "arcs":   [{"n": .., "l": .., "xc": .., "yc": .., "r": .., "a1": .., "a2": .., "w": .., "c": 0}],
     "vias":   [{"n": .., "x": .., "y": .., "d": 23.62, "h": 11.81, "c": 0}],
     "areas":  [{"k": "fill|region|poly", "n": .., "l": .., "x1": .., "y1": .., "x2": .., "y2": .., "c": 0}],
     "errors": "", "kind": "full", "ms_pads": 900, "ms": 1400,
     "connections": [{"n": "GND"}, ...]}          # Altium's ratsnest lines = unrouted connections; null if not read

"kind": "copper" = a timer dump with "components": [] and "pads": []; the pads of the last full dump are used.
"c": 1 marks copper that belongs to a footprint (for example the TPS2121 via-in-pad stubs). Only free copper
("c": 0) counts for ownership: it is what a person or the router drew.
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

MIL = 0.0254                       # mm per mil
ROUND = 1                          # decimals (mils) used when comparing two dumps
POWER_PREFIXES = ("POWER", "SWITCHER")


def load_dump(session: Path) -> dict | None:
    """board_dump.json, or None when it is missing or half-written (the bridge does not write atomically)."""
    path = session / "board_dump.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    except ValueError:
        return None
    return data if isinstance(data, dict) and "tracks" in data else None


def board_from_dump(dump: dict) -> dict | None:
    """The same {'components', 'pads'} structure copilot.parse_dump returns, from the bridge dump's own pads.
    None for a copper-only dump (the timer leaves components and pads out to stay fast)."""
    if not dump.get("pads") or not dump.get("components"):
        return None
    components = {c["d"]: {"footprint": c.get("fp", ""), "layer": c.get("l", ""), "lib_ref": "", "comment": c.get("cm", "")}
                  for c in dump["components"]}
    pads = defaultdict(list)
    obstacles = []                                    # every pad, also without a net: what new copper must stay clear of
    for p in dump["pads"]:
        pad = {"des": p["d"], "pad": p["p"], "layer": p["l"], "box": (p["x1"], p["y1"], p["x2"], p["y2"])}
        if p.get("sh") == ROUND_PAD:                  # Altium's "Round" shape: a circle, or an oval when X and Y differ
            pad["round"] = True
        obstacles.append(dict(pad, net=p.get("n", "")))
        if p.get("n"):
            pads[p["n"]].append(pad)
    for v in dump.get("vias") or []:                  # via-in-pad stubs inside footprints join their pads (DumpV1 lists them too)
        if v.get("c"):
            r = v["d"] / 2
            pad = {"des": "", "pad": "via", "layer": "Multi Layer", "box": (v["x"] - r, v["y"] - r, v["x"] + r, v["y"] + r)}
            obstacles.append(dict(pad, net=v.get("n", "")))
            if v.get("n"):
                pads[v["n"]].append(pad)
    return {"components": components, "pads": dict(pads), "obstacles": obstacles}


def load_pads_cache(session: Path) -> dict | None:
    """Board structure of the last full dump, for the copper-only dumps in between."""
    path = session / "pads_cache.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if data.get("components") and data.get("pads") else None
    except (ValueError, AttributeError):
        return None


# ---------------------------------------------------------------- copper per net
def _r(v) -> float:
    return round(float(v), ROUND)


def _segment_key(o: dict) -> tuple:
    a, b = (_r(o["x1"]), _r(o["y1"])), (_r(o["x2"]), _r(o["y2"]))
    return ("T", o["l"], *min(a, b), *max(a, b), _r(o["w"]))      # direction does not matter


def free_copper(dump: dict) -> dict[str, list[tuple]]:
    """net -> sorted list of primitive keys, free copper only. Copper without a net is under ''."""
    out = defaultdict(list)
    for o in dump.get("tracks") or []:
        if not o.get("c"):
            key = _segment_key(o)
            if key[2:4] == key[4:6]:                   # a track of no length at 0.1 mil: Altium adds such a stub when it
                continue                               # snaps a new track end onto a pad centre (seen Nov 29, 0.01 mil)
            out[o.get("n", "")].append(key)
    for o in dump.get("arcs") or []:
        if not o.get("c"):
            out[o.get("n", "")].append(("A", o["l"], _r(o["xc"]), _r(o["yc"]), _r(o["r"]), _r(o["a1"]), _r(o["a2"]), _r(o["w"])))
    for o in dump.get("vias") or []:
        if not o.get("c"):
            out[o.get("n", "")].append(("V", _r(o["x"]), _r(o["y"]), _r(o["d"]), _r(o["h"])))
    areas = [o for o in dump.get("areas") or [] if not o.get("c")]
    poured = {(o.get("n", ""), o["l"]) for o in areas if o.get("k") == "poly"}
    for o in areas:
        if o.get("k") == "region" and (o.get("n", ""), o["l"]) in poured:
            continue                                   # pieces of a polygon pour: the polygon itself is the object
        out[o.get("n", "")].append((o.get("k", "area"), o["l"], _r(o["x1"]), _r(o["y1"]), _r(o["x2"]), _r(o["y2"])))
    return {n: sorted(v, key=repr) for n, v in out.items()}


def merge_collinear(keys: list) -> list[tuple]:
    """The same copper with collinear tracks joined where exactly two track ends meet (same layer and width, no via
    there). Altium does this itself when an Accept places such a pair (found Nov 29, HITL 22b: DIS_3V3 1024.2,
    2360.8 -> 2380.6 -> 2388.7 became one track), so the board then holds a key the proposal never had."""
    tracks = [tuple(k) for k in keys if k and k[0] == "T"]
    others = [tuple(k) for k in keys if not (k and k[0] == "T")]
    vias = {(k[1], k[2]) for k in others if k[0] == "V"}
    changed = True
    while changed:
        changed = False
        ends = defaultdict(list)
        for i, k in enumerate(tracks):
            ends[(k[1], k[2], k[3])].append(i)
            ends[(k[1], k[4], k[5])].append(i)
        for (layer, x, y), idx in ends.items():
            if len(idx) != 2 or idx[0] == idx[1] or (x, y) in vias:
                continue
            a, b = tracks[idx[0]], tracks[idx[1]]
            if a[6] != b[6]:
                continue
            pa = (a[4], a[5]) if (a[2], a[3]) == (x, y) else (a[2], a[3])        # the far end of each track
            pb = (b[4], b[5]) if (b[2], b[3]) == (x, y) else (b[2], b[3])
            ux, uy, vx, vy = pa[0] - x, pa[1] - y, pb[0] - x, pb[1] - y
            la, lb = math.hypot(ux, uy), math.hypot(vx, vy)
            if la == 0 or lb == 0 or abs(ux * vy - uy * vx) > 0.15 * max(la, lb) or ux * vx + uy * vy >= 0:
                continue                                   # not on one straight line through the joint
            lo, hi = min(pa, pb), max(pa, pb)
            tracks = [k for j, k in enumerate(tracks) if j not in idx] + [("T", layer, *lo, *hi, a[6])]
            changed = True
            break
    return sorted(tracks + others, key=repr)


def diff_copper(before: dict[str, list], after: dict[str, list]) -> dict[str, dict]:
    """Nets whose free copper changed: {net: {'added': n, 'removed': n}}."""
    out = {}
    for net in sorted(set(before) | set(after)):
        a = {tuple(k) for k in before.get(net, [])}
        b = {tuple(k) for k in after.get(net, [])}
        if a != b:
            out[net] = {"added": len(b - a), "removed": len(a - b)}
    return out


def load_snapshot(session: Path) -> dict[str, list] | None:
    path = session / "copper_snapshot.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))["copper"]
    except (ValueError, KeyError, TypeError):
        return None


def snapshot_text(copper: dict[str, list], seq) -> str:
    return json.dumps({"seq": seq, "copper": copper}) + "\n"


# ---------------------------------------------------------------- ownership (authority model, HITL section 1)
def load_owners(session: Path) -> dict[str, dict]:
    path = session / "owners.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def lock_hand_edits(owners: dict[str, dict], before: dict[str, list] | None, after: dict[str, list],
                    stamp: str, seq, accepted: dict[str, dict] | None = None) -> list[dict]:
    """HITL rule 3: copper the router did not place = a hand edit, and its net becomes LOCKED.
    `accepted` = {net: {'keys': [copper keys of accepted proposals], 'lock': bool}}. A net whose NEW copper is all
    in that list, with nothing removed, was changed by an Accept, not by hand: it is logged as accepted_copper and
    only becomes LOCKED when the engineer chose "Accept and lock". Taking exactly that copper off again (an undo of
    the Accept) is logged as accepted_copper_removed and does not lock the net either.
    First dump of a session (before is None): every net that already has free copper is locked, unless all of
    it is accepted copper.
    A net stays LOCKED when its copper is removed again; only the engineer releases it (build step 5).
    Changes owners in place and returns one log event per net."""
    events = []
    accepted = accepted or {}
    nets = sorted(set(after) | set(before or {}))
    for net in nets:
        old = {tuple(k) for k in (before or {}).get(net, [])}
        new = {tuple(k) for k in after.get(net, [])}
        added, removed = new - old, old - new
        if not net or (not added and not removed):
            continue                                   # copper without a net is reported by a check, not owned
        was = owners.get(net, {}).get("state", "UNASSIGNED")
        ours = {tuple(k) for k in accepted.get(net, {}).get("keys", [])}
        base = {"received": stamp, "net": net, "was": was, "added": len(added), "removed": len(removed), "dump_seq": seq}
        if added and not removed and added <= ours:
            lock = bool(accepted[net].get("lock"))
            if lock:
                owners[net] = {"state": "LOCKED", "reason": "accepted and locked",
                               "since": owners.get(net, {}).get("since", stamp), "last_edit": stamp}
            events.append(dict(base, who="router", action="accepted_copper", locked=lock,
                               reason="accepted and locked" if lock else "accepted"))
            continue
        if removed and not added and removed <= ours:
            # the accepted copper was taken off again (Ctrl+Z after Accept): a retraction, not an edit to own.
            # The owner state is left as it was: a net locked by "Accept and lock" stays LOCKED with that reason.
            events.append(dict(base, who="engineer", action="accepted_copper_removed", locked=was == "LOCKED",
                               reason="accepted copper removed again"))
            continue
        reason = "copper present at session start" if before is None else "hand edit"
        owners[net] = {"state": "LOCKED", "reason": reason, "since": owners.get(net, {}).get("since", stamp),
                       "last_edit": stamp}
        events.append(dict(base, who="engineer", action="hand_edit_lock", reason=reason))
    return events


# ---------------------------------------------------------------- clearance of proposed copper (hard check)
def _pt_seg(px, py, x1, y1, x2, y2) -> float:
    dx, dy = x2 - x1, y2 - y1
    d2 = dx * dx + dy * dy
    t = 0.0 if d2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / d2))
    return ((px - x1 - t * dx) ** 2 + (py - y1 - t * dy) ** 2) ** 0.5


def _cross(ax, ay, bx, by, cx, cy) -> float:
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def seg_seg_dist(a, b) -> float:
    """Shortest distance between two segments (x1, y1, x2, y2); 0 when they cross."""
    d1, d2 = _cross(*b, a[0], a[1]), _cross(*b, a[2], a[3])
    d3, d4 = _cross(*a, b[0], b[1]), _cross(*a, b[2], b[3])
    if ((d1 > 0 > d2) or (d1 < 0 < d2)) and ((d3 > 0 > d4) or (d3 < 0 < d4)):
        return 0.0
    return min(_pt_seg(a[0], a[1], *b), _pt_seg(a[2], a[3], *b), _pt_seg(b[0], b[1], *a), _pt_seg(b[2], b[3], *a))


def seg_rect_dist(seg, rect) -> float:
    """Shortest distance between a segment and an axis-aligned rect (xmin, ymin, xmax, ymax); 0 when they touch."""
    if _seg_hits_rect(*seg, rect):
        return 0.0
    x1, y1, x2, y2 = rect
    return min(seg_seg_dist(seg, e) for e in ((x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1)))


def _same_layer(a: str, b: str) -> bool:
    return a == b or "Multi Layer" in (a, b)


ROUND_PAD = 1          # value of Pd.TopShape for Altium's "Round" pad shape (eRounded), as the HUD dump writes it


def pad_dist(seg, pad: dict) -> float:
    """Distance from a track centre line (or via centre) to a pad's copper edge. A round pad is a circle, or a
    stadium (a line with round ends) when its two sizes differ; every other shape is taken by its box."""
    box = pad["box"]
    if not pad.get("round"):
        return seg_rect_dist(seg, box)
    w, h = box[2] - box[0], box[3] - box[1]
    cx, cy, r = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, min(w, h) / 2
    core = (cx - (w / 2 - r), cy, cx + (w / 2 - r), cy) if w >= h else (cx, cy - (h / 2 - r), cx, cy + (h / 2 - r))
    return seg_seg_dist(seg, core) - r


def via_pad_rule(constraints: dict | None) -> tuple[float, float, set[str]]:
    """(hole-to-pad distance in mils, thermal pad side in mm, parts whose pads may carry vias) from the constraints."""
    c = constraints or {}
    vip = c.get("via_in_pad") or {}
    return (float((c.get("fab") or {}).get("via_hole_to_pad", 0.10)) / MIL, float(vip.get("thermal_min_mm", 2.0)),
            set(vip.get("allow_parts") or []))


def via_pad_exempt(pad: dict, thermal_mm: float, allow_parts: set[str]) -> bool:
    """A pad that may carry vias: a thermal pad (both sides >= thermal_mm) or a pad of an allowed part."""
    x1, y1, x2, y2 = pad["box"]
    return min(x2 - x1, y2 - y1) * MIL >= thermal_mm or pad.get("des") in allow_parts


def via_in_pad_check(prop: dict, obstacles: list[dict], constraints: dict | None = None) -> tuple[str, str] | None:
    """HARD check since Dec 27 (it was a warning, and only looked at the via centre): the HOLE of a proposed via may
    not come closer than fab.via_hole_to_pad to any surface-mount pad, of its own net or another. The boards are
    reflowed with a stencil, and a hole in or clipping a pad wicks the solder away. Exempt (via_in_pad in the
    constraints): thermal pads, where the ground-via planner puts vias on purpose, and the parts listed there
    (the TPS2121 muxes). None when there is nothing to report."""
    limit, thermal_mm, allow = via_pad_rule(constraints)
    hits = {}
    for v in prop.get("vias") or []:
        seg = (v["x"], v["y"], v["x"], v["y"])
        for pad in obstacles:
            if pad["layer"] not in ("Top Layer", "Bottom Layer") or not pad.get("des"):
                continue
            if via_pad_exempt(pad, thermal_mm, allow):
                continue
            d = pad_dist(seg, pad) - float(v.get("h", 0)) / 2
            if d < limit - 0.01:
                key = f"{pad['des']}-{pad['pad']}"
                hits[key] = min(hits.get(key, 1e9), d)
    if not hits:
        return None
    listed = sorted(hits.items(), key=lambda kv: kv[1])
    text = ", ".join(f"{k} ({'in the pad' if d < 0 else f'{d * MIL:.2f} mm'})" for k, d in listed[:4])
    return "fail", f"via hole in or closer than {limit * MIL:.2f} mm to a pad: {text} (put the via beside the pad)"


def clearance_check(prop: dict, obstacles: list[dict], dump: dict | None, constraints: dict) -> tuple[str, str]:
    """Hard check for a proposal: its tracks and vias must keep fab.clearance_preferred from every pad and every
    piece of existing copper of ANOTHER net (pads without a net included) on the same layer.
    Round pads are measured as circles / ovals; other shapes by their bounding box (slightly strict when rotated).
    Not checked: component bodies, board edge, copper pours, other proposals."""
    gap = float((constraints.get("fab") or {}).get("clearance_preferred", 0.15)) / MIL
    worst = {}

    def note(net, what, dist):
        if dist < gap - 0.01:
            key = f"{net} to {what}"
            worst[key] = min(worst.get(key, 1e9), dist)

    shapes = [(o["n"], o["l"], (o["x1"], o["y1"], o["x2"], o["y2"]), o["w"] / 2) for o in prop.get("tracks") or []]
    shapes += [(v["n"], "Multi Layer", (v["x"], v["y"], v["x"], v["y"]), v["d"] / 2) for v in prop.get("vias") or []]
    others = [(o.get("n", ""), o["l"], (o["x1"], o["y1"], o["x2"], o["y2"]), o["w"] / 2, "track")
              for o in (dump or {}).get("tracks") or []]
    others += [(v.get("n", ""), "Multi Layer", (v["x"], v["y"], v["x"], v["y"]), v["d"] / 2, "via")
               for v in (dump or {}).get("vias") or []]
    for net, layer, seg, half in shapes:
        for pad in obstacles:
            if pad["net"] != net and _same_layer(layer, pad["layer"]):
                label = f"{pad['des']}-{pad['pad']}" if pad["des"] else "footprint via"
                note(net, f"{label} ({pad['net'] or 'no net'})", pad_dist(seg, pad) - half)
        for onet, olayer, oseg, ohalf, kind in others:
            if onet != net and _same_layer(layer, olayer):
                note(net, f"{onet or 'no-net'} {kind}", seg_seg_dist(seg, oseg) - half - ohalf)
    if worst:
        listed = sorted(worst.items(), key=lambda kv: kv[1])
        text = "; ".join(f"{k} {max(d, 0) * MIL:.2f} mm" for k, d in listed[:3])
        return "fail", f"clearance < {gap * MIL:.2f} mm in {len(worst)} places ({text})"
    return "ok", f"clearance >= {gap * MIL:.2f} mm to other nets' pads and copper"


def _uncoupled_mils(mine: list[dict], other: list[dict], reach: float, step: float = 5.0) -> float:
    """Length of `mine` (tracks of one net of a pair) that has no track of the partner within `reach` (centre to
    centre) on the same layer. Sampled every `step` mils along each track."""
    loose = 0.0
    for a in mine:
        length = math.hypot(a["x2"] - a["x1"], a["y2"] - a["y1"])
        n = max(1, int(length / step))
        partners = [(b["x1"], b["y1"], b["x2"], b["y2"]) for b in other if b["l"] == a["l"]]
        for k in range(n):
            f = (k + 0.5) / n
            x, y = a["x1"] + f * (a["x2"] - a["x1"]), a["y1"] + f * (a["y2"] - a["y1"])
            if not any(seg_seg_dist((x, y, x, y), s) <= reach for s in partners):
                loose += length / n
    return loose


def class_rule_check(prop: dict, constraints: dict, net_class: dict[str, str]) -> tuple[str, str]:
    """Hard check for a proposal against the finer rules of its net classes in routing_constraints.yaml:
      max_vias          the net may have at most this many vias (CLOCK: 0, the crystal stays on one layer)
      max_length_mm     total track length of the net in the proposal
      diff_pair         both nets must come in ONE proposal, and each may run alone (no partner track within
                        width + gap, with half a gap of slack) for at most max_uncoupled_mm
    A class without these keys is not judged here."""
    classes = constraints.get("net_classes") or {}
    tracks, vias = defaultdict(list), Counter()
    for o in prop.get("tracks") or []:
        tracks[o.get("n", "")].append(o)
    for v in prop.get("vias") or []:
        vias[v.get("n", "")] += 1
    bad, judged = [], 0
    nets = sorted(set(tracks) | set(vias))
    for net in nets:
        cls = classes.get(net_class.get(net, "")) or {}
        if cls.get("max_vias") is not None:
            judged += 1
            if vias[net] > int(cls["max_vias"]):
                bad.append(f"{net}: {vias[net]} vias, at most {int(cls['max_vias'])} allowed")
        if cls.get("max_length_mm"):
            judged += 1
            length = sum(math.hypot(o["x2"] - o["x1"], o["y2"] - o["y1"]) for o in tracks[net]) * MIL
            if length > float(cls["max_length_mm"]) + 0.05:
                bad.append(f"{net}: {length:.1f} mm long, at most {float(cls['max_length_mm']):.0f} mm")
        pair = cls.get("diff_pair")
        if pair and net in pair:
            judged += 1
            partner = pair[1] if net == pair[0] else pair[0]
            if partner not in nets:
                bad.append(f"{net}: differential pair, propose it together with {partner}")
                continue
            reach = (float(cls.get("width") or 0.2) + 1.5 * float(cls.get("gap") or 0.2)) / MIL
            loose = _uncoupled_mils(tracks[net], tracks[partner], reach) * MIL
            limit = float(cls.get("max_uncoupled_mm") or 0)
            if limit and loose > limit + 0.05:
                bad.append(f"{net}: {loose:.1f} mm not beside {partner}, at most {limit:.0f} mm uncoupled")
    if bad:
        return "fail", "class rules: " + "; ".join(bad[:3]) + (f" (+{len(bad) - 3} more)" if len(bad) > 3 else "")
    return "ok", f"class rules: {judged} checked (vias, length, pair coupling)" if judged else "class rules: none apply"


# ---------------------------------------------------------------- geometry for the zone check
def _seg_hits_rect(x1, y1, x2, y2, rect) -> bool:
    """Liang-Barsky clip: does the segment touch the axis-aligned rect (xmin, ymin, xmax, ymax)?"""
    xmin, ymin, xmax, ymax = rect
    t0, t1 = 0.0, 1.0
    dx, dy = x2 - x1, y2 - y1
    for p, q in ((-dx, x1 - xmin), (dx, xmax - x1), (-dy, y1 - ymin), (dy, ymax - y1)):
        if p == 0:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 > t1:
                return False
    return True


def _grow(rect, by):
    return (rect[0] - by, rect[1] - by, rect[2] + by, rect[3] + by)


def _boxes_overlap(a, b) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def nets_in_rect(dump: dict, rect) -> dict[str, int]:
    """net -> number of free copper primitives that touch the rect (mils). Arcs and areas by bounding box."""
    rect = tuple(float(v) for v in rect)
    hits = defaultdict(int)
    for o in dump.get("tracks") or []:
        if not o.get("c") and _seg_hits_rect(o["x1"], o["y1"], o["x2"], o["y2"], _grow(rect, o["w"] / 2)):
            hits[o.get("n", "")] += 1
    for o in dump.get("arcs") or []:
        r = o["r"] + o["w"] / 2
        if not o.get("c") and _boxes_overlap((o["xc"] - r, o["yc"] - r, o["xc"] + r, o["yc"] + r), rect):
            hits[o.get("n", "")] += 1
    for o in dump.get("vias") or []:
        if not o.get("c") and _boxes_overlap((o["x"] - o["d"] / 2, o["y"] - o["d"] / 2, o["x"] + o["d"] / 2, o["y"] + o["d"] / 2), rect):
            hits[o.get("n", "")] += 1
    for o in dump.get("areas") or []:
        if not o.get("c") and _boxes_overlap((o["x1"], o["y1"], o["x2"], o["y2"]), rect):
            hits[o.get("n", "")] += 1
    return dict(hits)


# ---------------------------------------------------------------- checks that need copper
def width_check(dump: dict, constraints: dict) -> tuple[str, str]:
    """scoring.hard_fail power_class_width_violations: free tracks of POWER_* / SWITCHER nets narrower than allowed.
    Allowed minimum = width_min_at_pins when the class has one (neck-down at fine-pitch pads), else width."""
    limits = {}
    for name, cls in (constraints.get("net_classes") or {}).items():
        if name.startswith(POWER_PREFIXES) and cls.get("width") and isinstance(cls.get("nets"), list):
            for net in cls["nets"]:
                limits[net] = (float(cls["width"]), float(cls.get("width_min_at_pins") or cls["width"]), name)
    seen = bad = necked = 0
    worst = []
    for o in dump.get("tracks") or []:
        if o.get("c") or o.get("n") not in limits:
            continue
        seen += 1
        full, floor, _ = limits[o["n"]]
        w = o["w"] * MIL
        if w < floor - 0.005:
            bad += 1
            worst.append(f"{o['n']} {w:.2f} < {floor:.2f} mm")
        elif w < full - 0.005:
            necked += 1
    if bad:
        return "fail", f"power_class_width_violations: {bad} of {seen} power tracks too narrow ({'; '.join(sorted(set(worst))[:3])})"
    extra = f", {necked} necked down (allowed only at pins)" if necked else ""
    return "ok", f"power_class_width_violations: 0 in {seen} power tracks{extra}"


def zone_check(dump: dict, constraints: dict, net_class: dict[str, str]) -> tuple[str, str]:
    """scoring.hard_fail copper_in_zone_violations.
    - a class with avoid_zones: none of its free copper may touch that zone;
    - crystal_zone: only CLOCK nets and GND.
    Not evaluated: 'other signals cross the switcher zone only on Bottom, at right angles'."""
    zones = constraints.get("zones") or {}
    classes = constraints.get("net_classes") or {}
    bad = []
    for zname, zone in zones.items():
        rect = zone.get("rect_mils")
        if not rect:
            continue
        hits = nets_in_rect(dump, rect)
        for net, n in hits.items():
            cls = net_class.get(net, "")
            if zname in (classes.get(cls, {}).get("avoid_zones") or []):
                bad.append(f"{net or '(no net)'} in {zname}")
            elif zname == "crystal_zone" and cls not in ("CLOCK", "GND"):
                bad.append(f"{net or '(no net)'} in {zname}")
    if bad:
        return "fail", f"copper_in_zone_violations: {len(bad)} ({'; '.join(sorted(bad)[:4])})"
    return "ok", f"copper_in_zone_violations: 0 in {len(zones)} zones"


def plane_check(dump: dict) -> tuple[str, str] | None:
    """Global rule: L2 and L3 stay solid GND, no traces. Any free track or arc off Top/Bottom is reported."""
    inner = [o for k in ("tracks", "arcs") for o in dump.get(k) or []
             if not o.get("c") and o.get("l") not in ("Top Layer", "Bottom Layer")]
    if not inner:
        return None
    layers = sorted({o["l"] for o in inner})
    return "fail", f"{len(inner)} tracks on plane layers ({', '.join(layers)}): L2/L3 must stay solid GND"


def summary(dump: dict) -> dict:
    conns = dump.get("connections")
    return {
        "seq": dump.get("seq"),
        "time": dump.get("time", ""),
        "board": str(dump.get("board", "")).replace("\\", "/").rsplit("/", 1)[-1],
        "tracks": sum(1 for o in dump.get("tracks") or [] if not o.get("c")),
        "arcs": sum(1 for o in dump.get("arcs") or [] if not o.get("c")),
        "vias": sum(1 for o in dump.get("vias") or [] if not o.get("c")),
        "areas": sum(1 for o in dump.get("areas") or [] if not o.get("c")),
        "unrouted": len(conns) if isinstance(conns, list) else None,
        "errors": dump.get("errors", ""),
        "kind": dump.get("kind", "full"),
        "ms": dump.get("ms"),
        "ms_pads": dump.get("ms_pads"),
    }

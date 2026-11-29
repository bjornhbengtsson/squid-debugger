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
from collections import defaultdict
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
    for p in dump["pads"]:
        if p.get("n"):
            pads[p["n"]].append({"des": p["d"], "pad": p["p"], "layer": p["l"],
                                 "box": (p["x1"], p["y1"], p["x2"], p["y2"])})
    for v in dump.get("vias") or []:                  # via-in-pad stubs inside footprints join their pads (DumpV1 lists them too)
        if v.get("c") and v.get("n"):
            r = v["d"] / 2
            pads[v["n"]].append({"des": "", "pad": "via", "layer": "Multi Layer",
                                 "box": (v["x"] - r, v["y"] - r, v["x"] + r, v["y"] + r)})
    return {"components": components, "pads": dict(pads)}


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
            out[o.get("n", "")].append(_segment_key(o))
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
                    stamp: str, seq) -> list[dict]:
    """HITL rule 3: copper the router did not place = a hand edit, and its net becomes LOCKED.
    No proposal can be accepted yet, so every change in free copper is a hand edit.
    First dump of a session (before is None): every net that already has free copper is locked.
    A net stays LOCKED when its copper is removed again; only the engineer releases it (build step 5).
    Changes owners in place and returns one log event per newly locked or re-edited net."""
    events = []
    if before is None:
        changed = {net: {"added": len(prims), "removed": 0} for net, prims in after.items() if prims}
        reason = "copper present at session start"
    else:
        changed = diff_copper(before, after)
        reason = "hand edit"
    for net, delta in changed.items():
        if not net:
            continue                                   # copper without a net is reported by a check, not owned
        was = owners.get(net, {}).get("state", "UNASSIGNED")
        owners[net] = {"state": "LOCKED", "reason": reason, "since": owners.get(net, {}).get("since", stamp),
                       "last_edit": stamp}
        events.append({"received": stamp, "who": "engineer", "action": "hand_edit_lock", "net": net, "was": was,
                       "reason": reason, "added": delta["added"], "removed": delta["removed"], "dump_seq": seq})
    return events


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

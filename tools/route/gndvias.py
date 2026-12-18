"""Ground vias for surface-mount GND pads (design/ROUTING_HITL.md section 20).

L2 and L3 are GND planes, so a through-hole GND pin is connected by itself, but every surface-mount GND pad still
needs a via down to the planes. The rule (routing_constraints.yaml, class GND; ROUTING_RESEARCH 5.2 / 5.3):
one via per GND pad within 0.5 mm of the pad, the "power" via, and a via array in a thermal pad.

This plans those vias and writes them as ordinary proposals (route_session/proposals/P-nnn.json), in batches, so
they go through the same review, ghost preview and Accept as any route. Nothing here touches the board.

For each pad:
  - a pad that already has a GND via of its own footprint on it is left alone,
  - a large pad (both sides >= 2 mm: thermal pad) gets vias INSIDE it on a 1.3 mm grid (TI's pattern for the eFuse),
  - any other pad gets one via beside it, joined by a short track. Positions are tried outward from the part
    first, close to the pad first; a position is taken only if the via and its track keep the clearance to every
    other net's pad, footprint via and copper, to other parts' pads, to vias already planned, to the keep-out
    zones' forbidden nets (none for GND) and to the board edge. The power via is tried first, then the default via.
  - a pad with no free position is reported, not forced.

    python tools/route/gndvias.py                 plan all, write proposals in batches of 25
    python tools/route/gndvias.py --only U6,C9    only these parts
    python tools/route/gndvias.py --dry           plan and report, write nothing
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import copilot as cp  # noqa: E402

MIL = bridge.MIL
NET = "GND"
THERMAL_MIN_MM = 2.0            # both sides at least this: a thermal pad, vias go inside it
THERMAL_PITCH_MM = 1.3
THERMAL_VIA = {"hole": 0.33, "diameter": 0.60}
GAPS_MM = (0.05, 0.25, 0.50)    # via edge to pad edge; the rule allows up to 0.5 mm
SAME_NET_GAP_MM = 0.10          # to other GND pads (do not sit on a neighbour's pad)
VIA_TO_VIA_MM = 0.20            # copper to copper between planned vias
TRACK_MM = 0.30
BATCH = 25


def _mm(v: float) -> float:
    return v / MIL              # mm -> mils


def smd_gnd_pads(board: dict) -> list[dict]:
    """Surface-mount pads on GND that belong to a part, with the centre of their part (mean of its pads)."""
    centres: dict[str, list[float]] = {}
    for pad in board.get("obstacles") or []:
        if pad.get("des"):
            b = pad["box"]
            c = centres.setdefault(pad["des"], [0.0, 0.0, 0])
            c[0] += (b[0] + b[2]) / 2
            c[1] += (b[1] + b[3]) / 2
            c[2] += 1
    out = []
    for pad in board.get("obstacles") or []:
        if pad.get("net") == NET and pad.get("des") and pad["layer"] in ("Top Layer", "Bottom Layer"):
            c = centres[pad["des"]]
            out.append(dict(pad, part_centre=(c[0] / c[2], c[1] / c[2])))
    return sorted(out, key=lambda p: (p["des"], str(p["pad"]), p["box"]))


def has_own_via(pad: dict, board: dict) -> bool:
    """A GND via of a footprint already sits on this pad (the TPS2121 footprints bring their own)."""
    b = pad["box"]
    for o in board.get("obstacles") or []:
        if o.get("pad") == "via" and o.get("net") == NET:
            x, y = (o["box"][0] + o["box"][2]) / 2, (o["box"][1] + o["box"][3]) / 2
            if b[0] <= x <= b[2] and b[1] <= y <= b[3]:
                return True
    return False


def _free(seg, half: float, pad: dict, board: dict, placed: list[tuple], gap: float, size_mils: tuple[float, float],
          edge: float, check_layer: str | None) -> bool:
    """True when a shape (segment `seg` with half-width `half`) is clear of everything it must be clear of.
    check_layer None = a via (all layers); else a track on that layer."""
    xs, ys = (seg[0], seg[2]), (seg[1], seg[3])
    if min(xs) - half < edge or min(ys) - half < edge or max(xs) + half > size_mils[0] - edge or max(ys) + half > size_mils[1] - edge:
        return False
    for o in board.get("obstacles") or []:
        if o is pad or (o.get("des") == pad["des"] and o.get("pad") == pad["pad"] and o["box"] == pad["box"]):
            continue
        if check_layer and not bridge._same_layer(check_layer, o["layer"]):
            continue
        need = gap if o.get("net") != NET else _mm(SAME_NET_GAP_MM)
        if bridge.pad_dist(seg, o) - half < need - 0.01:
            return False
    for c in board.get("copper") or []:                 # tracks and vias already on the board (routing run, Dec 18)
        if c["net"] == NET or (check_layer and c["layer"] and not bridge._same_layer(check_layer, c["layer"])):
            continue
        if bridge.seg_seg_dist(seg, c["seg"]) - half - c["half"] < gap - 0.01:
            return False
    if check_layer is None:
        for x, y, r in placed:
            if math.hypot(seg[0] - x, seg[1] - y) - half - r < _mm(VIA_TO_VIA_MM) - 0.01:
                return False
    return True


def plan_pad(pad: dict, board: dict, placed: list[tuple], constraints: dict, size_mils: tuple[float, float]) -> dict:
    """{'vias': [...], 'tracks': [...], 'how': text} for one pad, or {'skip': reason}."""
    fab = constraints.get("fab") or {}
    gap = _mm(float(fab.get("clearance_preferred", 0.15)))
    edge = _mm(float(fab.get("copper_to_edge", 0.40)))
    b = pad["box"]
    w, h = b[2] - b[0], b[3] - b[1]
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    if has_own_via(pad, board):
        return {"skip": "footprint via already on the pad"}
    if min(w, h) * MIL >= THERMAL_MIN_MM:                          # thermal pad: array inside the pad
        d, hole = _mm(THERMAL_VIA["diameter"]), _mm(THERMAL_VIA["hole"])
        pitch = _mm(THERMAL_PITCH_MM)
        nx, ny = max(1, int((w - d) / pitch) + 1), max(1, int((h - d) / pitch) + 1)
        vias = []
        for i in range(nx):
            for j in range(ny):
                x, y = cx + (i - (nx - 1) / 2) * pitch, cy + (j - (ny - 1) / 2) * pitch
                if _free((x, y, x, y), d / 2, pad, board, placed, gap, size_mils, edge, None):
                    vias.append({"n": NET, "x": round(x, 2), "y": round(y, 2), "d": round(d, 2), "h": round(hole, 2)})
                    placed.append((x, y, d / 2))
        return {"vias": vias, "tracks": [], "how": f"thermal pad: {len(vias)} of {nx * ny} in the pad"} if vias \
            else {"skip": "thermal pad: no via position is free"}
    px, py = pad["part_centre"]
    out_angle = math.atan2(cy - py, cx - px) if (abs(cx - px) + abs(cy - py)) > 1 else 0.0
    angles = [out_angle + k * math.pi / 8 * s for k in range(9) for s in ((1,) if k in (0, 8) else (1, -1))]
    track_w = min(_mm(TRACK_MM), min(w, h))
    for via in (fab.get("via_power") or {"hole": 0.40, "diameter": 0.80}, fab.get("via_default") or {"hole": 0.30, "diameter": 0.60}):
        r, hole = _mm(float(via["diameter"])) / 2, _mm(float(via["hole"]))
        for g in GAPS_MM:
            for a in angles:
                ux, uy = math.cos(a), math.sin(a)
                # distance from the pad centre to its edge along (ux, uy), for a box
                reach = min((w / 2) / abs(ux) if abs(ux) > 1e-6 else 1e9, (h / 2) / abs(uy) if abs(uy) > 1e-6 else 1e9)
                dist = reach + _mm(g) + r
                x, y = cx + ux * dist, cy + uy * dist
                if not _free((x, y, x, y), r, pad, board, placed, gap, size_mils, edge, None):
                    continue
                if not _free((cx, cy, x, y), track_w / 2, pad, board, [], gap, size_mils, edge, pad["layer"]):
                    continue
                placed.append((x, y, r))
                return {"vias": [{"n": NET, "x": round(x, 2), "y": round(y, 2), "d": round(2 * r, 2), "h": round(hole, 2)}],
                        "tracks": [{"n": NET, "l": pad["layer"], "x1": round(cx, 2), "y1": round(cy, 2),
                                    "x2": round(x, 2), "y2": round(y, 2), "w": round(track_w, 2)}],
                        "how": f"{float(via['diameter']):.1f} mm via, {g:.2f} mm from the pad"}
    return {"skip": "no free position within 0.5 mm"}


def with_copper(board: dict, dump: dict) -> dict:
    """The board plus its free copper, so new vias and their stubs stay clear of routed tracks of other nets.
    A via counts on every layer (layer None)."""
    copper = [{"net": t.get("n", ""), "layer": t.get("l") or t.get("layer") or "", "half": float(t["w"]) / 2,
               "seg": (t["x1"], t["y1"], t["x2"], t["y2"])} for t in dump.get("tracks") or []]
    copper += [{"net": v.get("n", ""), "layer": None, "half": float(v["d"]) / 2, "seg": (v["x"], v["y"], v["x"], v["y"])}
               for v in dump.get("vias") or []]
    return dict(board, copper=copper)


def plan(board: dict, constraints: dict, only: set[str] | None = None) -> dict:
    size = (constraints.get("board") or {}).get("size_mm") or [61, 110]
    size_mils = (_mm(size[0]), _mm(size[1]))
    placed: list[tuple] = []
    done, skipped = [], []
    for pad in smd_gnd_pads(board):
        if only and pad["des"] not in only:
            continue
        r = plan_pad(pad, board, placed, constraints, size_mils)
        label = f"{pad['des']}-{pad['pad']}"
        if "skip" in r:
            skipped.append((label, r["skip"]))
        else:
            done.append(dict(r, pad=label))
    return {"done": done, "skipped": skipped}


def write_proposals(result: dict, session: Path, batch: int = BATCH) -> list[str]:
    folder = session / "proposals"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.json"):
        old.unlink()
    ids = []
    items = result["done"]
    for k in range(0, len(items), batch):
        chunk = items[k:k + batch]
        pid = f"P-{k // batch + 1:03d}"
        p = {"id": pid, "source": "gnd vias",
             "note": "GND vias for " + ", ".join(i["pad"] for i in chunk),
             "tracks": [t for i in chunk for t in i["tracks"]], "vias": [v for i in chunk for v in i["vias"]]}
        (folder / f"{pid}.json").write_text(json.dumps(p, indent=1) + "\n", encoding="utf-8")
        ids.append(pid)
    return ids


def main(argv: list[str]) -> None:
    only = None
    if "--only" in argv:
        only = set(argv[argv.index("--only") + 1].split(","))
    constraints = yaml.safe_load(cp.CONSTRAINTS.read_text(encoding="utf-8")) or {}
    dump_path = cp.SESSION / "board_dump.json"
    dump = json.loads(dump_path.read_text(encoding="utf-8-sig")) if dump_path.exists() else {}
    board = bridge.board_from_dump(dump) or bridge.load_pads_cache(cp.SESSION)
    if not board:
        raise SystemExit("no board data: press Dump board in the HUD first")
    result = plan(with_copper(board, dump), constraints, only)
    vias = sum(len(i["vias"]) for i in result["done"])
    print(f"{len(result['done'])} pads get {vias} vias; {len(result['skipped'])} pads skipped")
    kinds: dict[str, int] = {}
    for i in result["done"]:
        key = i["how"].split(",")[0].split(":")[0]
        kinds[key] = kinds.get(key, 0) + 1
    print("  " + "; ".join(f"{k}: {n}" for k, n in sorted(kinds.items())))
    for label, why in result["skipped"]:
        print(f"  skipped {label}: {why}")
    if "--dry" not in argv:
        ids = write_proposals(result, cp.SESSION)
        print("wrote " + ", ".join(ids) + f" ({BATCH} pads per proposal)")


if __name__ == "__main__":
    main(sys.argv)

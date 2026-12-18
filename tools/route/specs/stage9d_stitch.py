"""Stage 9d (Dec 18): GND stitching vias beside the layer-change vias (rule in routing_constraints.yaml: a GND via
within 1.3 mm / 50 mil of every via that changes Top <-> Bottom, so the return current can change plane too).

For every non-GND via with no GND via within 50 mil: the nearest free spot for a 0.6 / 0.3 mm GND via, 0.16 mm clear
of other nets' copper and pads on both layers, not in any pad, holes 12 mil apart. One stitch can serve several vias.
Run: python tools/route/specs/stage9d_stitch.py [--dry]"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan import Plan

p = Plan("P-904", "Stage 9d: GND stitching vias beside layer-change vias")
R = p.router
REACH, RV, RH, CLEAR, HOLE_GAP, EDGE = 50.0, 11.81, 5.905, 6.3, 12.0, 30.0
W, H = 2401.57, 4330.71
tracks = [t for t in p.dump["tracks"] if t["n"] != "GND"]
pads = R.pads
vias = list(p.dump["vias"])
new = []


def seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L))
    return math.hypot(px - x1 - t * dx, py - y1 - t * dy)


def free(x, y):
    if not (EDGE < x < W - EDGE and EDGE < y < H - EDGE):
        return False
    for v in vias + new:
        d = math.hypot(v["x"] - x, v["y"] - y)
        if d < RH + v["h"] / 2 + HOLE_GAP or (v["n"] != "GND" and d < RV + v["d"] / 2 + CLEAR):
            return False
    for o in pads:                      # no via in or against any pad (GND pads too: no solder wicking)
        m = RV + CLEAR
        if o["box"][0] - m < x < o["box"][2] + m and o["box"][1] - m < y < o["box"][3] + m:
            return False
    for t in tracks:
        if abs(t["x1"] - x) > 400 and abs(t["x2"] - x) > 400:
            continue
        if seg_dist(x, y, t["x1"], t["y1"], t["x2"], t["y2"]) < RV + t["w"] / 2 + CLEAR:
            return False
    return True


def has_gnd(v):
    return any(g["n"] == "GND" and math.hypot(g["x"] - v["x"], g["y"] - v["y"]) <= REACH for g in vias + new)


SPOTS = sorted(((dx, dy) for dx in range(-48, 49, 4) for dy in range(-48, 49, 4) if 24 <= math.hypot(dx, dy) <= REACH),
               key=lambda s: math.hypot(*s))
todo = [v for v in vias if v["n"] != "GND"]
none = []
for v in todo:
    if has_gnd(v):
        continue
    for dx, dy in SPOTS:
        if free(v["x"] + dx, v["y"] + dy):
            new.append({"n": "GND", "x": round(v["x"] + dx, 2), "y": round(v["y"] + dy, 2), "d": 23.62, "h": 11.81})
            break
    else:
        none.append(v)
left = [v for v in todo if not has_gnd(v)]
print(f"{len(todo)} non-GND vias; {len(new)} stitching vias placed; {len(left)} vias still without a GND via in 1.3 mm")
import collections
print("without:", dict(collections.Counter(v["n"] for v in left)))
R.add(vias=new)
p.finish(write="--dry" not in sys.argv)
print("review:", p.review.get("status"), p.review.get("problems"))

"""Stage 7b (Dec 18, third run): GND pads for which gndvias.py finds no via within 0.5 mm.

The path finder is asked for a way from the pad to a free spot on the OTHER layer nearby; it has to place a via
for that. Kept: the stub on the pad's own layer and that via (the via reaches the GND planes on L2 / L3).
Dropped: what the finder drew after the via. Stub up to 3 mm, 0.25 mm wide (0.3 mm at fine-pitch pads is too wide).
Run: python tools/route/specs/stage7b_gnd_far.py [--dry] [--id P-701] [--only U7-4,C3-2] [--max 3.0]"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common
import waypoints
from plan import Plan


def arg(name, default=""):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


p = Plan(arg("--id", "P-701"), "Stage 7b: GND pads with no via position within 0.5 mm: short stub to the nearest free via")
common.keepouts(p, jack_ring=0)
R = p.router
LIMIT = float(arg("--max", "3.0")) / 0.0254
SMALL = "--small" in sys.argv                 # second pass: 0.52 / 0.25 mm via, as under the TPS2121 pins
VIA = "0.52/0.25" if SMALL else "default"
only = set(filter(None, arg("--only").split(",")))
state = waypoints.connectivity({"id": "x", "tracks": [], "vias": [], "nets": ["GND"]}, p.board, p.dump)
# a GND pad is done when copper of the dump touches it: tracks ending in it or a via in / at it
done = set()
for t in p.dump["tracks"]:
    if t["n"] == "GND":
        for q in R.pads:
            if q["net"] == "GND":
                x1, y1, x2, y2 = q["box"]
                for x, y in ((t["x1"], t["y1"]), (t["x2"], t["y2"])):
                    if x1 - 1 <= x <= x2 + 1 and y1 - 1 <= y <= y2 + 1:
                        done.add(id(q))
for v in p.dump["vias"]:
    if v["n"] == "GND":
        for q in R.pads:
            if q["net"] == "GND":
                x1, y1, x2, y2 = q["box"]
                if x1 - 1 <= v["x"] <= x2 + 1 and y1 - 1 <= v["y"] <= y2 + 1:
                    done.add(id(q))
todo = [q for q in R.pads if q["net"] == "GND" and id(q) not in done and q.get("layer", "").split()[0] in ("Top", "Bottom")]
if only:
    todo = [q for q in todo if f"{q['des']}-{q['pad']}" in only]
print(len(todo), "GND pads without copper:", ", ".join(sorted({f"{q['des']}-{q['pad']}" for q in todo})))
OFFS = [(0, 0)] + [(dx, dy) for r in ((30, 60, 90, 120, 160) if SMALL else (40, 80, 120)) for dx in (-r, 0, r) for dy in (-r, 0, r) if (dx, dy) != (0, 0)]
made, failed, seen, inpad = [], [], set(), []


def seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L))
    return math.hypot(px - x1 - t * dx, py - y1 - t * dy)


def in_pad_via(q, r=11.81, clear=6.3):
    """A spot inside the pad where a 0.6 / 0.3 mm via is 0.16 mm clear of all other-net copper on both layers and
    0.5 mm hole to hole from every via."""
    x1, y1, x2, y2 = q["box"]
    if min(x2 - x1, y2 - y1) < 2 * r + 2:
        return None
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    spots = sorted(((x, y) for x in range(int(x1 + r + 1), int(x2 - r), 4) for y in range(int(y1 + r + 1), int(y2 - r), 4)),
                   key=lambda s: math.hypot(s[0] - cx, s[1] - cy))
    tracks = [t for t in p.dump["tracks"] + R.new_tracks if t["n"] != "GND"]
    vias = p.dump["vias"] + R.new_vias
    pads = [o for o in R.pads if o["net"] != "GND"]
    for x, y in spots:
        if any(seg_dist(x, y, t["x1"], t["y1"], t["x2"], t["y2"]) < r + t["w"] / 2 + clear for t in tracks):
            continue
        if any(math.hypot(v["x"] - x, v["y"] - y) < (r + v["d"] / 2 + clear if v["n"] != "GND" else 5.9 + v["h"] / 2 + 19.7)
               for v in vias):
            continue
        if any(o["box"][0] - r - clear < x < o["box"][2] + r + clear and o["box"][1] - r - clear < y < o["box"][3] + r + clear
               for o in pads):
            continue
        return (float(x), float(y))
    return None
for q in todo:
    ref = f"{q['des']}-{q['pad']}"
    if ref in seen:           # thermal pads of the eFuses come several times (same designator and pad name)
        continue
    seen.add(ref)
    cx, cy = (q["box"][0] + q["box"][2]) / 2, (q["box"][1] + q["box"][3]) / 2
    own = "T" if q["layer"].startswith("Top") else "B"
    other = "B" if own == "T" else "T"
    best = None
    for dx, dy in OFFS:
        nt, nv = len(R.new_tracks), len(R.new_vias)
        leg = p.leg("GND", ref, (cx + dx, cy + dy, other), w=0.25, neck=0.2, via=VIA, max_expand=150000)
        if leg is None:
            p.failed.pop()
            continue
        tracks, vias = R.new_tracks[nt:], R.new_vias[nv:]
        del R.new_tracks[nt:]
        del R.new_vias[nv:]
        R._fields.clear()
        if len(vias) != 1:
            continue
        name = "Top Layer" if own == "T" else "Bottom Layer"
        keep = [t for t in tracks if t["l"] == name]
        length = sum(math.hypot(t["x2"] - t["x1"], t["y2"] - t["y1"]) for t in keep)
        if length <= LIMIT and (best is None or length < best[0]):
            best = (length, keep, vias)
        if best and best[0] < 40:
            break
    if best is None:      # second way: a track on the pad's own layer to a GND via that is already there
        near = sorted((v for v in p.dump["vias"] + R.new_vias if v["n"] == "GND"),
                      key=lambda v: math.hypot(v["x"] - cx, v["y"] - cy))[:8]
        for v in near:
            if math.hypot(v["x"] - cx, v["y"] - cy) > 2 * LIMIT:
                break
            nt, nv = len(R.new_tracks), len(R.new_vias)
            leg = p.leg("GND", ref, (v["x"], v["y"], own), w=0.25, neck=0.2, layers=own, max_expand=200000)
            if leg is None:
                p.failed.pop()
                continue
            tracks = R.new_tracks[nt:]
            del R.new_tracks[nt:]
            del R.new_vias[nv:]
            R._fields.clear()
            length = sum(math.hypot(t["x2"] - t["x1"], t["y2"] - t["y1"]) for t in tracks)
            if length <= 2 * LIMIT and (best is None or length < best[0]):
                best = (length, tracks, [])
    if best is None:      # third way: a 0.6 mm via inside the pad itself (pads shut in by wide power tracks)
        spot = in_pad_via(q, 10.24) if SMALL else in_pad_via(q)
        if spot:
            best = (0.0, [], [{"n": "GND", "x": spot[0], "y": spot[1], "d": 20.47 if SMALL else 23.62, "h": 9.84 if SMALL else 11.81}])
            inpad.append(ref)
    if best is None:
        failed.append(ref)
        continue
    R.add(tracks=best[1], vias=best[2])
    made.append((ref, round(best[0] * 0.0254, 2)))
print("MADE (pad, stub mm):", made)
print("VIA IN PAD:", inpad)
print("NO VIA:", failed)
p.finish(write="--dry" not in sys.argv)
print("review:", p.review.get("status"), p.review.get("problems"))

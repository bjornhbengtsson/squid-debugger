"""Stage 8 of design/ROUTING_RUN_PLAN.md: the remaining signal nets (classes with route_mode auto: POWER_LOGIC,
MONITOR, DEBUG, SIGNAL), round the copper already on the board.
Run: python tools/route/specs/stage8_signals.py [--dry] [--out DIR] [--id P-801] [--only NET,NET]

Uses the run's own path finder instead of a new Specctra export + Freerouting (plan stage 8): the export needs
dialogs that computer use cannot see reliably, and Freerouting knows neither the keep-outs of this run nor the
paired power vias. Every net: the first pad, then always the nearest pad not yet joined, at the class width.
A net with a leg that finds no path is taken out whole and listed."""
import math
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge
import common
import waypoints
from plan import Plan

AUTO = ("POWER_LOGIC", "MONITOR", "DEBUG", "SIGNAL")
pid = sys.argv[sys.argv.index("--id") + 1] if "--id" in sys.argv else "P-801"
only = set(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
p = Plan(pid, "Stage 8 remaining signal nets at class width")
common.keepouts(p, jack_ring=40)
R = p.router


def centre(q):
    return ((q["box"][0] + q["box"][2]) / 2, (q["box"][1] + q["box"][3]) / 2)


def span(net):
    ps = [centre(q) for q in R.pads if q["net"] == net]
    return max(math.dist(a, b) for a in ps for b in ps)


todo_nets = [n for n, c in p.classes.items() if c in AUTO and len(p.board["pads"].get(n, [])) > 1]
state = waypoints.connectivity({"id": "x", "tracks": [], "vias": [], "nets": todo_nets}, p.board, p.dump)
todo_nets = [n for n in todo_nets if state[n]["groups"] > 1 and (not only or n in only)]
order = {c: i for i, c in enumerate(AUTO)}
first = sys.argv[sys.argv.index("--first") + 1].split(",") if "--first" in sys.argv else []   # nets that found no path before
todo_nets.sort(key=lambda n: (n not in first, order[p.classes[n]], span(n)))
kept, failed = [], []
for net in todo_nets:
    width = float(p.constraints["net_classes"][p.classes[net]]["width"])
    pads = [q for q in R.pads if q["net"] == net]
    pads.sort(key=lambda q: -len([1 for o in pads if math.dist(centre(o), centre(q)) < 400]))   # start in the crowd
    done, todo = [pads[0]], pads[1:]
    mark_t, mark_v, ok = len(R.new_tracks), len(R.new_vias), True
    had = any(t["n"] == net for t in p.dump["tracks"])
    while todo and ok:
        nxt = min(todo, key=lambda q: min(math.dist(centre(q), centre(d)) for d in done))
        todo.remove(nxt)
        target = f"{done[0]['des']}-{done[0]['pad']}" if len(done) == 1 and not had else "net"
        ok = p.leg(net, f"{nxt['des']}-{nxt['pad']}", target, w=width, via="default", max_expand=int(os.environ.get("ROUTE_MAX_EXPAND", 2500000))) is not None
        done.append(nxt)
    length = sum(math.hypot(o["x2"] - o["x1"], o["y2"] - o["y1"]) for o in R.new_tracks[mark_t:]) * bridge.MIL
    row = (net, p.classes[net], round(length, 1), len(R.new_vias) - mark_v)
    if ok:
        kept.append(row)
    else:
        del R.new_tracks[mark_t:]
        del R.new_vias[mark_v:]
        R._fields.clear()
        failed.append(row)
print("\nROUTED (net, class, mm, vias):")
for r in kept:
    print("  ", r)
print("NO PATH:", [r[0] for r in failed])
p.failed = []
scratch = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
p.finish(render=[(0, 0, 2402, 2200, "s8_low", "both", 0.6), (0, 2100, 2402, 4331, "s8_high", "both", 0.6)],
         write="--dry" not in sys.argv, scratch=scratch)
print("review:", p.review.get("status"), p.review.get("problems"), p.review.get("warnings"))

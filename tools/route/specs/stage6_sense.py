"""Stage 6 of design/ROUTING_RUN_PLAN.md: sense and limit-setting nets (class ANALOG_SENSE), 0.25 mm, each <= 8 mm.
Run: python tools/route/specs/stage6_sense.py [--dry] [--out DIR]

Routed BEFORE the power stages (first run, Dec 18: power first closed in pins 9..12 and 3..6 of the TPS2121s).
Every net is routed pin first, then the nearest pad not yet joined. Nets within the class limit go into proposal
P-601. Nets that come out longer (the parts are further apart than 8 mm of track allows) are NOT proposed: their
routes are written to specs/stage6_over_limit.json, which the power stages load as obstacles, so the way stays
open and Bjorn can accept them after deciding on the limit."""
import json
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge
import common
import pathfind
from plan import Plan

LIMIT = 8.0
SENSE = ("ANALOG_SENSE", "ANALOG_DIVIDER")     # divider taps and the reference have their own class since Dec 18
LATER = ("XREF_2V5",)                          # 46 mm between its pads: routed after power, it shut the 5 V trunk in
REST = "--rest" in sys.argv
XREF = "--xref" in sys.argv                     # third pass: the reference net alone, after all power
if XREF:
    REST, LATER = True, ()
ICS = ("U3", "U5", "U7", "U8", "U14", "U15", "U16", "U17", "U4", "U10")


def centre(q):
    return ((q["box"][0] + q["box"][2]) / 2, (q["box"][1] + q["box"][3]) / 2)


def run(first):
    """One pass over all sense nets; `first` = nets that found no path in the pass before, now routed early."""
    p = Plan("P-603" if XREF else "P-602" if REST else "P-601", "Stage 6 sense and limit-setting nets, 0.25 mm, each at most 8 mm")
    common.keepouts(p)
    if REST:      # second run, after the power stages: only the nets with no copper yet, round the power copper
        have = {t["n"] for t in p.dump["tracks"]}
        for n in [n for n, c in p.classes.items() if c in SENSE and (n in have or n in LATER)]:
            del p.classes[n]
    if not REST or "--exits" in sys.argv:
        exits(p)
    return route(p, first)


def exits(p):
    # 5V mux: way from IN1 (pin 7) down to its cap C2, and the west side of R29-1 (+5V_PSU tap comes in there)
    p.router.keepout((2060, 2325, 2098, 2420), "T")
    p.router.keepout((2045, 2455, 2075, 2520), "B")
    # way out for the power pins; U16 pin 5 only 40 mils: R67 / R68 sit on that side and ILM must stay short
    common.power_exits(p, [(u, ("1", "2", "7", "8")) for u in ("U3", "U5", "U7", "U8")]
                       + [(u, ("4", "5")) for u in ("U14", "U15", "U17")] + [("U16", ("4",))])
    common.power_exits(p, [("U16", ("5",))], depth=12)


def route(p, first):
    R = p.router
    hand = common.mux5_breakout(p) if REST and not XREF else {}

    def span(net):
        ps = [centre(q) for q in R.pads if q["net"] == net]
        return max(math.dist(a, b) for a in ps for b in ps)

    nets = sorted((n for n, c in p.classes.items() if c in SENSE),
                  key=lambda n: (not n.startswith("ILM_LIM"), first.index(n) if n in first else 99, span(n)))
    kept, over, failed = [], [], []
    for net in nets:
        pads = [q for q in R.pads if q["net"] == net]
        pads.sort(key=lambda q: (q["des"] not in ICS, q["des"]))
        done, todo = [pads[0]], pads[1:]
        mark_t, mark_v, ok = len(R.new_tracks), len(R.new_vias), True
        if net in hand:
            done = [q for q in pads if f"{q['des']}-{q['pad']}" in hand[net]]
            todo = [q for q in pads if q not in done]
        if net == "OV2_5V" and PRESET:        # pins 4 and 5 of U5 each need a via: left to itself the first one shuts the other in
            p.vias([(net, 2000.0, 2295.0, "0.6/0.3")])
            ok = (p.leg(net, "U5-4", (2000.0, 2295.0, "T"), w=0.25, layers="T") is not None
                  and p.leg(net, (2000.0, 2295.0, "B"), "R28-1", w=0.25, layers="B") is not None)
            done += [q for q in todo if q["des"] == "R28"]
            todo = [q for q in todo if q["des"] != "R28"]
        while todo and ok:
            nxt = min(todo, key=lambda q: min(math.dist(centre(q), centre(d)) for d in done))
            todo.remove(nxt)
            target = f"{done[0]['des']}-{done[0]['pad']}" if len(done) == 1 and net not in hand else "net"
            if net == "OV2_5V" and PRESET:
                target = "R28-1"
            ok = p.leg(net, f"{nxt['des']}-{nxt['pad']}", target, w=0.25, via="default", max_expand=3000000) is not None
            done.append(nxt)
        length = sum(math.hypot(o["x2"] - o["x1"], o["y2"] - o["y1"]) for o in R.new_tracks[mark_t:]) * bridge.MIL
        row = (net, round(length, 1), len(R.new_vias) - mark_v, round(span(net) * bridge.MIL, 1))
        if not ok:
            del R.new_tracks[mark_t:]
            del R.new_vias[mark_v:]
            R._fields.clear()
            failed.append(row)
        else:
            (kept if length <= float(p.constraints["net_classes"][p.classes[net]]["max_length_mm"]) else over).append(row)
    return p, kept, over, failed


first = []
if REST:
    PRESET = False
    p, kept, over, failed = run([])            # the 5 V mux knot is broken out by hand: common.mux5_breakout
else:
    PRESET = True
    for attempt in range(3):
        p, kept, over, failed = run(first)
        if not failed:
            break
        first += [r[0] for r in failed]
        print("PASS", attempt + 1, "no path for", [r[0] for r in failed], "-> routed earlier in the next pass")
R = p.router
print("\nKEPT   (net, mm, vias, largest pad-to-pad distance mm):", kept)
print("OVER 8 mm:", over)
print("NO PATH:", failed)
p.failed = []
over_nets = {r[0] for r in over}
reserve = {"id": "P-602", "source": "pathfind",
           "note": "RESERVED, NOT ACCEPTED: sense nets whose shortest route is longer than the 8 mm class limit (parts too far apart). Loaded as obstacles by the power stages.",
           "lengths_mm": {r[0]: r[1] for r in over},
           "tracks": pathfind.merge_tracks([o for o in R.new_tracks if o["n"] in over_nets]),
           "vias": [dict(v) for v in R.new_vias if v["n"] in over_nets]}
reserve["nets"] = sorted(over_nets)
if "--dry" not in sys.argv:
    (Path(__file__).parent / "stage6_over_limit.json").write_text(json.dumps(reserve, indent=1) + "\n", encoding="utf-8")
all_t, all_v = list(R.new_tracks), list(R.new_vias)
R.new_tracks = [o for o in R.new_tracks if o["n"] not in over_nets]
R.new_vias = [v for v in R.new_vias if v["n"] not in over_nets]
scratch = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
p.finish(render=[], write="--dry" not in sys.argv, scratch=scratch)
import render as render_mod
both = {"id": "x", "tracks": all_t, "vias": all_v}
for x1, y1, x2, y2, name in ((0, 0, 2402, 2200, "s6_low"), (0, 2100, 2402, 4331, "s6_high")):
    render_mod.render(p.dump, (x1, y1, x2, y2), (scratch or p.session / "pictures") / f"{name}.png", "both", 0.6, [both], False, 100)

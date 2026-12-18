"""Stage 3 of design/ROUTING_RUN_PLAN.md: bench power (12 nets). Run: python tools/route/specs/stage3_bench.py [--dry]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common
from plan import Plan

# Second run (Dec 18): the short sense nets of stage 6 are on the board first; the buck fallback is an obstacle and
# the way out of the TPS2121 signal pins is kept free (common.signal_pockets).
p = Plan("P-303", "Stage 3 bench power: jack - TVS - eFuse - TPS2121 - P3/J1 for 3V3, 5V, 5V RF, 12V; in-pad vias back at the TPS2121s",
         )
common.keepouts(p, jack_ring=0)
common.signal_pockets(p)

# TPS2121 in-pad vias at the positions of the vendor footprint (removed Dec 1, changelog 60): 0.52 / 0.25 mm
V = "0.52/0.25"
# third run: no via under U3 pins 1 and 2 (OV2_3V3 passes there on the bottom); pin 2 is fed on top from C26
p.vias([("+3V3_TGT", 429.13, 1797.24, V), ("+3V3_LIM", 429.13, 1769.69, V),
        ("+5V_TGT", 2027.56, 2435.04, V), ("+5V_TGT", 1996.06, 2435.04, V), ("+VBUS_PROT", 1996.06, 2407.48, V), ("+5V_LIM", 2027.56, 2407.48, V),
        ("+5V_RF_TGT", 2074.8, 757.87, V), ("+5V_RF_TGT", 2043.31, 757.87, V), ("GND", 2043.31, 730.32, V), ("+5V_RF_LIM", 2074.8, 730.32, V),
        ("+12V_TGT", 370.08, 757.87, V), ("+12V_TGT", 338.58, 757.87, V), ("GND", 338.58, 730.32, V), ("+12V_LIM", 370.08, 730.32, V)])

W, N = 1.0, 0.5
R = p.router
R.keepout((840, 40, 1570, 212), "T")                 # under the body of J1: no track sneaks in below the pads
for jx, jy in ((283.5, 3444.9), (283.5, 1349.5)):    # strip between a banana jack and the board edge (nut / washer)
    R.keepout((0, jy - 200, 95, jy + 200))
for jx, jy in ((2118.1, 3444.9), (2118.1, 1348.5)):
    R.keepout((2306, jy - 200, 2402, jy + 200))
RAILS = [  # name, jack, tvs, efuse, mux, out caps, in cap, P3 pin, J1 pin
    ("+3V3", "TP3-1", "D4-C", "U14", "U3", ("C32-1", "C31-1"), "C6-1", "P3-1", "J1-1"),
    ("+5V", "TP1-1", "D5-C", "U15", "U5", ("C35-1", "C34-1"), "C2-1", "P3-2", "J1-2"),
    ("+5V_RF", "TP4-1", "D6-C", "U16", "U7", ("C38-1", "C37-1"), "C24-1", "P3-4", "J1-4"),
    ("+12V", "TP2-1", "D7-C", "U17", "U8", ("C41-1", "C40-1"), "C25-1", "P3-3", "J1-3"),
]
# 1. header to connector: four parallel tracks on Top, same order on both
# hand-written: up from the pad, 45 degrees, a level per rail (3V3 lowest, RF highest), 45 degrees into the pin.
# All 0.5 mm: the J1 pitch is 1.25 mm. Levels 29 mil apart; RF stays 0.23 mm under the pads of P3-5 / P3-6.
for net, j1, p3, level in (("+3V3_TGT", "J1-1", "P3-1", 312.0), ("+5V_TGT", "J1-2", "P3-2", 341.0),
                           ("+12V_TGT", "J1-3", "P3-3", 370.0), ("+5V_RF_TGT", "J1-4", "P3-4", 399.0)):
    xj = R.pad(j1)["box"]; xj = (xj[0] + xj[2]) / 2
    xp = R.pad(p3)["box"]; xp = (xp[0] + xp[2]) / 2
    p.tracks([{"net": net, "layer": "Top", "w": N, "path": [j1, [xj, 300.0], [xj + level - 300.0, level],
                                                           [xp - (449.61 - level), level], p3]}])
# 2. the high-current chain of each rail
# Third run (Dec 18): all divider nets are on the board first (P-602). The USB inputs of the 3V3 and 5V muxes leave
# pin 2 to the west on top, straight to their caps, BEFORE the output trunks take that side. In the second run they
# were fed from the bottom under pins 3 to 5, which shut the divider nets in.
p.leg("+VBUS_PROT", "U5-2", "C3-1", w=0.6, neck=0.3, layers="T")
p.leg("+3V3_USB", "U3-2", "C26-1", w=0.6, neck=0.3, layers="T")
for name, jack, tvs, ef, mux, caps, cin, p3, j1 in RAILS:
    p.leg(f"{name}_PSU", jack, f"{ef}-4", w=W, neck=N, layers="B")
    p.leg(f"{name}_PSU", tvs, jack, w=W, neck=N, layers="T")
    p.tracks([{"net": f"{name}_TGT", "layer": "Top", "w": 0.5, "path": [f"{mux}-1", f"{mux}-8"]}])
    p.leg(f"{name}_TGT", f"{mux}-8", caps[0], w=W, neck=N, layers="T")
    p.leg(f"{name}_LIM", cin, f"{mux}-7", w=W, neck=N, layers="T")
    p.leg(f"{name}_LIM", f"{ef}-5", "net", w=W, neck=N, twin=True)
for name, jack, tvs, ef, mux, caps, cin, p3, j1 in RAILS:
    # trunk to the header: from the output cap; where the signal pins shut that way, from OUT pin 1 on the other side
    if p.leg(f"{name}_TGT", caps[0], p3, w=W, neck=N, twin=True) is None:
        p.failed.pop()
        p.leg(f"{name}_TGT", f"{mux}-1", p3, w=W, neck=N, twin=True)
    p.leg(f"{name}_TGT", caps[1], "net", w=W, neck=N)

# 3. taps: bypass caps, dividers, diode-OR, ADC dividers (signal-level current; 0.5 mm = the class minimum)
T = 0.5
for net, pads in (("+3V3_PSU", ["C45-1", "R58-1"]), ("+5V_PSU", ["C46-1", "R61-1"]),
                  ("+5V_RF_PSU", ["C47-1", "R65-1"]), ("+12V_PSU", ["C48-1", "R69-1"]),
                  ("+3V3_PSU", ["R20-1", "R14-1"]), ("+5V_PSU", ["R29-1", "R23-1"]),
                  ("+5V_RF_PSU", ["R32-1"]), ("+12V_PSU", ["R35-1"]),
                  ("+3V3_TGT", ["R50-1"]), ("+5V_TGT", ["R52-1"]), ("+12V_TGT", ["R54-1"]),
                  ("+3V3_PSU", ["D8-1"]), ("+5V_PSU", ["D8-2"]), ("+5V_RF_PSU", ["D9-1"]), ("+12V_PSU", ["D9-2"])):
    for pad in pads:
        p.leg(net, pad, "net", w=T, max_expand=4000000)

# 4. repair: a leg to "net" may have joined a piece that is itself not joined to the rest yet. Join every island
#    of a bench net to the largest one, pad to pad.
import waypoints
# C34-1 leg and the 5 V trunk overlap by their width but end 0.4 mm apart: join the two ends
common.poly(p, "+5V_TGT", "T", [(1820, 2410), (1810, 2400), (1810, 2395)], 0.5)
state = waypoints.connectivity(p.router.proposal("x"), p.board, p.dump)
for net, c in sorted(state.items()):
    if p.classes.get(net) == "POWER_BENCH" and c["groups"] > 1:
        islands = sorted(c["islands"], key=len, reverse=True)
        for isl in islands[1:]:
            p.leg(net, isl[0], islands[0][0], w=T, max_expand=4000000)

scratch = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
p.finish(render=[(0, 0, 2402, 2200, "s3_low", "both", 0.6), (0, 2100, 2402, 4331, "s3_high", "both", 0.6)],
         write="--dry" not in sys.argv, scratch=scratch)

if "--debug-zone" in sys.argv:
    import bridge
    rect = tuple(p.constraints["zones"]["crystal_zone"]["rect_mils"])
    for o in p.result["tracks"]:
        if bridge._seg_hits_rect(o["x1"], o["y1"], o["x2"], o["y2"], bridge._grow(rect, o["w"] / 2)):
            print("ZONE", o)
    print("twins: vias per net", {n: sum(1 for v in p.result["vias"] if v["n"] == n) for n in p.result["nets"]})
print("review:", p.review.get("status"), p.review.get("problems"))

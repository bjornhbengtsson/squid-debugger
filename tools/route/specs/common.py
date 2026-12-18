"""Shared set-up of the stage scripts: keep-outs that are not in the constraints file."""
import json
from pathlib import Path

import waypoints


def keepouts(p, jack_ring=40, buck_fallback=False):   # the buck is routed since the placement fix of Dec 18
    """J1 body, a ring round every banana jack pad (nut and washer), and the corridor of the buck fallback route
    (stage 1 is open: copper of later stages must not close it)."""
    R = p.router
    if buck_fallback:
        spec = json.loads((Path(__file__).parent / "stage1_buck_fallback.json").read_text(encoding="utf-8"))
        keep = waypoints.build(spec, p.board, p.constraints, p.classes)
        R.tracks += keep["tracks"]
        R.vias += keep["vias"]
    R.keepout((840, 40, 1570, 212), "T")
    for q in list(R.pads):
        if jack_ring and q["des"] in ("TP1", "TP2", "TP3", "TP4", "TP5"):
            x1, y1, x2, y2 = q["box"]
            g = min(jack_ring, 25) if q["des"] == "TP3" else jack_ring
            R.keepout((x1 - g, y1 - g, x2 + g, y2 + g))
    R._fields.clear()


def power_exits(p, parts_pins, depth=100, side=8):
    """Keep sense tracks out of the way the power pins leave their IC: a box of `depth` mils outward from each
    listed pad (along the pad's long axis, away from the part centre), on the pad's own layer. Returns the list of
    keep-outs so the caller can take them off again before the power stage."""
    R = p.router
    made = []
    for des, pins in parts_pins:
        pads = [q for q in R.pads if q["des"] == des]
        cx = sum((q["box"][0] + q["box"][2]) / 2 for q in pads) / len(pads)
        cy = sum((q["box"][1] + q["box"][3]) / 2 for q in pads) / len(pads)
        for q in pads:
            if q["pad"] not in pins:
                continue
            x1, y1, x2, y2 = q["box"]
            if (x2 - x1) >= (y2 - y1):                       # pad lies along x
                rect = (x2, y1 - side, x2 + depth, y2 + side) if (x1 + x2) / 2 > cx else (x1 - depth, y1 - side, x1, y2 + side)
            else:
                rect = (x1 - side, y2, x2 + side, y2 + depth) if (y1 + y2) / 2 > cy else (x1 - side, y1 - depth, x2 + side, y1)
            lay = "B" if q["layer"].startswith("Bottom") else "T"
            R.keepout(rect, lay)
            made.append(R.keepouts[-1])
    return made


MUXES = ("U3", "U5", "U7", "U8")


def signal_pockets(p, depth=90):
    """For the POWER stages: keep the way out of the TPS2121 signal pins (3..6 south, 9..12 north) free, and of
    U16 pin 8 (OVC_5VRF). First run of stage 3 closed these pins in with the output trunks."""
    made = []
    for u in MUXES:
        for q in [q for q in p.router.pads if q["des"] == u]:
            if q["net"] == "GND" or q["pad"] not in ("3", "4", "5", "6", "9", "10", "11", "12"):
                continue
            # U7 / U8: the input cap (C24 / C25) sits 1.1 mm south of the lower row, so only a short pocket there
            d = 35 if u in ("U7", "U8") and q["pad"] in ("3", "4", "5", "6") else depth
            made += power_exits(p, [(u, (q["pad"],))], depth=d, side=6)
    made += power_exits(p, [("U16", ("8",))], depth=60, side=6)
    return made


def poly(p, net, layer, pts, w_mm=0.25):
    """Hand-written track along points (mils; 45 / 90 degree steps), added as proposal copper."""
    w = round(w_mm / 0.0254, 2)
    name = "Top Layer" if layer == "T" else "Bottom Layer"
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        dx, dy = abs(x2 - x1), abs(y2 - y1)
        assert dx < 0.01 or dy < 0.01 or abs(dx - dy) < 0.01, (net, (x1, y1), (x2, y2))
        p.router.add(tracks=[{"n": net, "l": name, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "w": w}])


def mux5_breakout(p):
    """Hand breakout of the 5 V mux U5 lower pin row (Dec 18). Pins 4 / 5 / 6 (OV2 / OV1 / PR1) are 0.5 mm apart and
    each needs a via to the dividers on the bottom; the finder alone never got all three through. Stubs fan out to
    the south on top, three vias staggered in the 2.7 mm corridor between C3 and the IN1 track, then on the bottom
    PR1 goes west (R23 / R24 / R25), OV2 east between the R27 and R28 rows, OV1 round the south and east of them.
    Returns {net: pads already joined}."""
    p.vias([("PR1_5V", 2050.0, 2270.0, "0.6/0.3"), ("OV1_5V", 2015.0, 2230.0, "0.6/0.3"), ("OV2_5V", 2002.0, 2300.0, "0.6/0.3")])
    poly(p, "PR1_5V", "T", [(2041, 2376), (2041, 2359), (2050, 2350), (2050, 2270)])
    poly(p, "OV1_5V", "T", [(2022, 2376), (2022, 2353), (2030, 2345), (2030, 2283), (2015, 2268), (2015, 2230)])
    poly(p, "OV2_5V", "T", [(2002, 2376), (2002, 2300)])
    poly(p, "PR1_5V", "B", [(2050, 2270), (1871, 2270), (1856, 2255)])
    poly(p, "PR1_5V", "B", [(1856, 2255), (1856, 2298), (1841, 2313), (1796, 2313), (1781, 2328), (1781, 2370)])
    poly(p, "PR1_5V", "B", [(1781, 2370), (1781, 2485)])
    poly(p, "OV2_5V", "B", [(2002, 2300), (2015, 2313), (2168, 2313), (2168, 2256)])
    poly(p, "OV2_5V", "B", [(2092, 2313), (2092, 2370)])
    poly(p, "OV2_5V", "B", [(2130, 2313), (2130, 2526), (2115, 2541), (2070, 2541), (2055, 2556), (2055, 2691), (2070, 2706), (2086, 2706)])
    poly(p, "OV1_5V", "B", [(2015, 2230), (2040, 2205), (2203, 2205), (2203, 2635), (2188, 2650), (2107, 2650), (2092, 2635), (2092, 2598)])
    poly(p, "OV1_5V", "B", [(2203, 2469), (2188, 2484), (2168, 2484)])
    poly(p, "OV1_5V", "B", [(2130, 2650), (2130, 2766), (2115, 2781), (2086, 2781)])
    return {"PR1_5V": ("U5-6", "R23-2", "R24-1", "R25-1"), "OV2_5V": ("U5-4", "R27-2", "R28-1", "D14-1"),
            "OV1_5V": ("U5-5", "R29-2", "R30-1", "D14-2")}

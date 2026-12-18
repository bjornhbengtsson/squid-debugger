"""Shared set-up of the stage scripts: keep-outs that are not in the constraints file."""
import json
from pathlib import Path

import waypoints


def keepouts(p, jack_ring=40, buck_fallback=True):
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

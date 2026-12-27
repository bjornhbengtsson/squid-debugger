"""Vias in or clipping pads, checked on board data as tools/pcbdoc.py reads it (changelog #71)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import viapad as vp  # noqa: E402

OX, OY = vp.ORIGIN_MM
CONSTRAINTS = {"fab": {"via_hole_to_pad": 0.10, "clearance_preferred": 0.15},
               "via_in_pad": {"thermal_min_mm": 2.0, "allow_parts": ["U3"]}, "board": {"size_mm": [61, 110]}}


def pad(des, x, y, sx=1.0, sy=1.4, net="GND", layer=1, rot=0.0, hole=0.0):
    return {"des": des, "pad": "2", "footprint": "", "layer": layer, "net": net, "x": OX + x, "y": OY + y, "sx": sx,
            "sy": sy, "rot": rot, "hole": hole, "shape": 2, "xi": 0, "yi": 0}


def via(x, y, d=0.6, h=0.3, net="GND"):
    u = lambda mm: int(round(mm / vp.pcbdoc.UNIT_MM))
    return {"net": net, "des": "", "x": OX + x, "y": OY + y, "d": d, "h": h, "xi": u(OX + x), "yi": u(OY + y)}


def board(pads, vias, tracks=()):
    return {"nets": ["GND", "A"], "components": {}, "pads": pads, "vias": vias, "tracks": list(tracks)}


def test_hole_in_the_pad_cutting_its_edge_or_too_close_all_break_the_rule():
    r = vp.rule(CONSTRAINTS)
    p = pad("C1", 20, 20)                                     # 1.0 x 1.4 mm, edge at x = 20.5
    inside, cuts, close, clear = via(20, 20), via(20.6, 20), via(20.72, 20), via(20.76, 20)
    bad, allowed = vp.offenders(board([p], [inside, cuts, close, clear]), r)
    assert [round(v["x"] - OX, 2) for v in bad] == [20.0, 20.6, 20.72] and not allowed


def test_thermal_pads_and_allowed_parts_are_exempt_and_a_turned_pad_is_measured_turned():
    r = vp.rule(CONSTRAINTS)
    thermal, mux = pad("U14", 10, 10, 2.4, 3.1), pad("U3", 30, 10, 1.05, 0.4)
    bad, allowed = vp.offenders(board([thermal, mux], [via(10, 10), via(30, 10)]), r)
    assert not bad and len(allowed) == 2
    turned = pad("R1", 40, 40, 1.0, 1.7, rot=90)              # long side now along x: reaches x = 40.85
    bad, _ = vp.offenders(board([turned], [via(40.8, 40)]), r)
    assert len(bad) == 1


def test_plan_moves_a_via_off_its_pad_and_keeps_the_pad_joined():
    p = pad("C1", 20, 20)
    b = board([p], [via(20, 20)])
    result = vp.plan(b, CONSTRAINTS)
    assert len(result["done"]) == 1 and not result["failed"]
    d = result["done"][0]
    assert not vp.offenders(vp.after(b, result), vp.rule(CONSTRAINTS))[0]          # the rule holds afterwards
    assert len(d["stubs"]) == 1 and d["stubs"][0]["layer"] == 1                    # one stub, on the pad's layer
    s = d["stubs"][0]
    assert (round(s["x1"] - OX, 3), round(s["y1"] - OY, 3)) == (20.0, 20.0)        # from the pad centre
    assert abs(s["x2"] - d["x"]) < 1e-6 and abs(s["y2"] - d["y"]) < 1e-6           # to the new via
    lines = vp.moves_text(result).split("\r\n")
    assert lines[0].startswith("V|") and lines[1].startswith("T|TOP|GND|")


def test_plan_stays_clear_of_another_net():
    p = pad("C1", 20, 20)
    other = {"layer": 1, "net": "A", "des": "", "x1": OX + 20.9, "y1": OY + 15, "x2": OX + 20.9, "y2": OY + 25, "w": 0.2}
    b = board([p], [via(20, 20)], [other])                     # a track of net A runs 0.4 mm right of the pad
    result = vp.plan(b, CONSTRAINTS)
    d = result["done"][0]
    assert vp.pt_seg(d["x"], d["y"], other["x1"], other["y1"], other["x2"], other["y2"]) - 0.3 - 0.1 >= 0.15 - 1e-6

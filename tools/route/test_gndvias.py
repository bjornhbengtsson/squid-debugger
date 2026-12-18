"""Tests for tools/route/gndvias.py: ground vias planned beside surface-mount GND pads."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import gndvias  # noqa: E402
import proposal  # noqa: E402

C = {"board": {"size_mm": [61, 110]},
     "fab": {"clearance_preferred": 0.15, "copper_to_edge": 0.40,
             "via_default": {"hole": 0.30, "diameter": 0.60}, "via_power": {"hole": 0.40, "diameter": 0.80}},
     "net_classes": {"GND": {"route_mode": "planes", "nets": ["GND"]}, "SIGNAL": {"nets": "default", "width": 0.2}}}


def pad(des, name, net, x, y, w=40.0, h=50.0, layer="Top Layer"):
    return {"des": des, "pad": name, "layer": layer, "box": (x - w / 2, y - h / 2, x + w / 2, y + h / 2), "net": net}


def board_of(pads):
    return {"obstacles": pads, "pads": {}, "components": {}}


def test_one_via_beside_the_pad_pointing_away_from_the_part():
    b = board_of([pad("C1", "1", "+5V", 1000, 1000), pad("C1", "2", "GND", 1080, 1000)])
    r = gndvias.plan(b, C)
    assert r["skipped"] == [] and len(r["done"]) == 1
    item = r["done"][0]
    via, trk = item["vias"][0], item["tracks"][0]
    assert item["pad"] == "C1-2" and via["d"] == round(0.8 / bridge.MIL, 2) and via["h"] == round(0.4 / bridge.MIL, 2)
    assert via["x"] > 1100 and abs(via["y"] - 1000) < 0.01                 # outward: away from pad 1
    edge_gap = (via["x"] - via["d"] / 2) - 1100                            # via edge to pad edge
    assert 0 <= edge_gap * bridge.MIL <= 0.5 + 1e-6                        # the 0.5 mm rule
    assert (trk["x1"], trk["y1"]) == (1080, 1000) and (trk["x2"], trk["y2"]) == (via["x"], via["y"]) and trk["l"] == "Top Layer"
    # the result passes the copilot's own clearance check
    p = {"id": "P", "tracks": [trk], "vias": [via], "nets": ["GND"]}
    assert bridge.clearance_check(p, b["obstacles"], None, C)[0] == "ok"


def test_blocked_side_is_avoided_and_bottom_side_pads_count():
    # another net's pad sits right where the outward via would go, on the OTHER side of the board
    b = board_of([pad("C1", "1", "+5V", 1000, 1000), pad("C1", "2", "GND", 1080, 1000),
                  pad("R9", "1", "SIG", 1130, 1000, 60, 60, "Bottom Layer")])
    via = gndvias.plan(b, C)["done"][0]["vias"][0]
    blocker = b["obstacles"][2]
    assert bridge.pad_dist((via["x"], via["y"], via["x"], via["y"]), blocker) - via["d"] / 2 >= 0.15 / bridge.MIL - 0.01


def test_thermal_pad_gets_vias_inside_and_own_via_is_respected():
    thermal = pad("U14", "1", "GND", 2000, 2000, 122.0, 94.5, "Bottom Layer")          # 3.1 x 2.4 mm
    b = board_of([thermal, pad("U14", "5", "+3V3", 2000, 2200)])
    item = gndvias.plan(b, C)["done"][0]
    assert len(item["vias"]) == 4 and item["tracks"] == [] and "thermal pad" in item["how"]
    assert all(thermal["box"][0] < v["x"] < thermal["box"][2] and thermal["box"][1] < v["y"] < thermal["box"][3] for v in item["vias"])
    xs = sorted({v["x"] for v in item["vias"]})
    assert abs((xs[1] - xs[0]) * bridge.MIL - 1.3) < 0.01
    own = {"des": "", "pad": "via", "layer": "Multi Layer", "box": (1070, 990, 1090, 1010), "net": "GND"}
    b2 = board_of([pad("U7", "2", "GND", 1080, 1000), pad("U7", "1", "+5V", 1000, 1000), own])
    assert gndvias.plan(b2, C) == {"done": [], "skipped": [("U7-2", "footprint via already on the pad")]}


def test_no_room_is_reported_and_through_hole_pads_are_ignored():
    wall = [pad("X", str(k), "SIG", 1080 + 110 * math.cos(a), 1000 + 110 * math.sin(a), 150, 150)
            for k, a in enumerate(i * math.pi / 4 for i in range(8))]
    b = board_of([pad("C1", "2", "GND", 1080, 1000)] + wall + [pad("P3", "5", "GND", 500, 500, 60, 60, "Multi Layer")])
    r = gndvias.plan(b, C)
    assert r["done"] == [] and r["skipped"] == [("C1-2", "no free position within 0.5 mm")]


def test_batches_become_proposals(tmp_path):
    pads = []
    for k in range(5):
        pads += [pad(f"C{k}", "1", "+5V", 1000, 1000 + 300 * k), pad(f"C{k}", "2", "GND", 1080, 1000 + 300 * k)]
    r = gndvias.plan(board_of(pads), C)
    assert gndvias.write_proposals(r, tmp_path, batch=2) == ["P-001", "P-002", "P-003"]
    loaded = proposal.load_proposals(tmp_path)
    assert [len(p["vias"]) for p in loaded] == [2, 2, 1] and all(p["nets"] == ["GND"] and p["source"] == "gnd vias" for p in loaded)


def test_via_stays_clear_of_a_routed_track():
    """Dec 18: with copper on the board the via goes where no track of another net is."""
    b = board_of([pad("C1", "1", "+5V", 1000, 1000), pad("C1", "2", "GND", 1080, 1000)])
    dump = {"tracks": [{"n": "+5V", "l": "Bottom Layer", "x1": 1120, "y1": 900, "x2": 1120, "y2": 1040, "w": 20}], "vias": []}
    r = gndvias.plan(gndvias.with_copper(b, dump), C)
    via = r["done"][0]["vias"][0]
    gap = bridge.seg_seg_dist((via["x"], via["y"], via["x"], via["y"]), (1120, 900, 1120, 1040)) - via["d"] / 2 - 10
    assert gap * bridge.MIL >= 0.15 - 1e-3                 # a via is on every layer: clear of the bottom track too
    free = gndvias.plan(b, C)["done"][0]["vias"][0]
    assert (free["x"], free["y"]) != (via["x"], via["y"])  # without the track it would have sat on it

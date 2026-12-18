"""Unit tests for tools/route/pathfind.py (no Altium needed): a small made-up board."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import pathfind  # noqa: E402
import waypoints as wp  # noqa: E402
from test_bridge import CONSTRAINTS  # noqa: E402


def pad(des, num, net, box, layer="Top Layer"):
    return {"d": des, "p": num, "l": layer, "x1": box[0], "y1": box[1], "x2": box[2], "y2": box[3], "n": net, "sh": 2}


def router(*extra):
    pads = [pad("R1", "1", "SIG", (100, 290, 130, 310)), pad("R2", "1", "SIG", (700, 290, 730, 310)),
            pad("C1", "1", "SIG", (700, 590, 730, 610), "Bottom Layer")] + list(extra)
    return pathfind.Router({"pads": pads, "tracks": [], "vias": []}, CONSTRAINTS,
                           {"SIG": "SIGNAL", "OTHER": "SIGNAL"}, board_mils=(1000, 1000))


def bends_ok(tracks):
    return wp.angle_errors({"tracks": tracks, "vias": []}) == []


def test_straight_leg_between_two_pads():
    leg = router().find("SIG", "R1-1", "R2-1", width=0.2, layers="T")
    assert leg["vias"] == [] and bends_ok(leg["tracks"])
    assert leg["length_mm"] == pytest.approx(600 * bridge.MIL, rel=0.08)
    assert all(o["l"] == "Top Layer" for o in leg["tracks"])


def test_goes_round_a_pad_of_another_net_and_keeps_the_clearance():
    wall = pad("X1", "1", "OTHER", (400, 100, 430, 500))
    r = router(wall)
    leg = r.find("SIG", "R1-1", "R2-1", width=0.2, layers="T")
    assert leg["length_mm"] > 600 * bridge.MIL and bends_ok(leg["tracks"])
    need = (0.15 + 0.1) / bridge.MIL - 0.01                 # clearance + half the track, in mils
    for o in leg["tracks"]:
        for t in range(11):
            x = o["x1"] + (o["x2"] - o["x1"]) * t / 10
            y = o["y1"] + (o["y2"] - o["y1"]) * t / 10
            dx = max(400 - x, 0, x - 430)
            dy = max(100 - y, 0, y - 500)
            assert math.hypot(dx, dy) >= need


def test_layer_change_needs_one_via_and_not_in_the_own_smd_pad():
    r = router()
    leg = r.find("SIG", "R1-1", "C1-1", width=0.2, layers="TB")
    assert len(leg["vias"]) == 1
    v = leg["vias"][0]
    for box in ((100, 290, 130, 310), (700, 590, 730, 610)):
        assert not (box[0] <= v["x"] <= box[2] and box[1] <= v["y"] <= box[3])
    assert {o["l"] for o in leg["tracks"]} == {"Top Layer", "Bottom Layer"}


def test_no_path_when_a_keepout_closes_the_layer():
    r = router()
    r.keepout((400, 0, 430, 1000), "T")
    with pytest.raises(pathfind.NoPath):
        r.find("SIG", "R1-1", "R2-1", width=0.2, layers="T")


def test_committed_leg_becomes_an_obstacle_for_the_next_net():
    other_a, other_b = pad("R3", "1", "OTHER", (400, 90, 430, 110)), pad("R4", "1", "OTHER", (400, 490, 430, 510))
    r = router(other_a, other_b)
    first = r.find("OTHER", "R3-1", "R4-1", width=0.2, layers="T")
    r.commit(first)
    leg = r.find("SIG", "R1-1", "R2-1", width=0.2, layers="TB")
    assert len(leg["vias"]) == 2 or leg["length_mm"] > 620 * bridge.MIL     # under it or round it, never through it
    p = r.proposal("P-901")
    assert p["nets"] == ["OTHER"] and p["tracks"]

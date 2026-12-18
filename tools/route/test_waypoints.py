"""Unit tests for tools/route/waypoints.py (no Altium needed)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waypoints as wp  # noqa: E402
from test_bridge import CONSTRAINTS  # noqa: E402


def pad(des, num, net, box, layer="Top Layer"):
    return {"des": des, "pad": num, "layer": layer, "box": box, "net": net}


def board(*pads):
    by_net = {}
    for p in pads:
        if p["net"]:
            by_net.setdefault(p["net"], []).append({k: v for k, v in p.items() if k != "net"})
    return {"components": {}, "pads": by_net, "obstacles": list(pads)}


BOARD = board(pad("R1", "1", "SIG", (0, 0, 20, 20)), pad("R2", "1", "SIG", (200, 100, 220, 120)),
              pad("R3", "1", "OTHER", (100, 0, 120, 20)), pad("J1", "1", "SIG", (300, 300, 340, 340), "Multi Layer"),
              pad("C1", "1", "SIG", (400, 0, 420, 20), "Bottom Layer"))
CLASSES = {"SIG": "SIGNAL", "OTHER": "SIGNAL"}


def build(routes, vias=()):
    return wp.build({"id": "P-900", "routes": routes, "vias": list(vias)}, BOARD, CONSTRAINTS, CLASSES)


def test_pad_to_pad_is_bent_into_45_degree_pieces():
    p = build([{"net": "SIG", "path": ["R1-1", "R2-1"]}])
    assert len(p["tracks"]) == 2 and wp.angle_errors(p) == []
    assert (p["tracks"][0]["x1"], p["tracks"][0]["y1"]) == (10, 10)
    assert (p["tracks"][1]["x2"], p["tracks"][1]["y2"]) == (210, 110)
    assert p["tracks"][0]["y2"] == 10                    # straight run first
    assert p["tracks"][0]["w"] == pytest.approx(0.2 / 0.0254, abs=0.01)


def test_diagonal_first_relative_and_axis_moves():
    p = build([{"net": "SIG", "path": ["R1-1", "dfirst", "R2-1"]}])
    assert (p["tracks"][0]["x2"], p["tracks"][0]["y2"]) == (110, 110)
    p = build([{"net": "SIG", "w": 0.5, "path": ["R1-1@5,0", "r:0,50", "x=100", "y=0"]}])
    ends = [(t["x2"], t["y2"]) for t in p["tracks"]]
    assert ends == [(15, 60), (100, 60), (100, 0)]
    assert p["tracks"][0]["w"] == pytest.approx(19.69, abs=0.01)


def test_via_switches_layer_and_width_change():
    p = build([{"net": "SIG", "path": ["R1-1", "r:50,0", "via", "w:0.3", "x=410", "C1-1"]}])
    assert [t["l"] for t in p["tracks"]] == ["Top Layer", "Bottom Layer"]
    assert p["vias"] == [{"n": "SIG", "x": 60, "y": 10, "d": 23.62, "h": 11.81}]
    assert p["tracks"][1]["w"] == pytest.approx(11.81, abs=0.01)


def test_via_sizes():
    assert wp.via_size("power", CONSTRAINTS) == (31.5, 15.75)
    assert wp.via_size("0.52/0.25", CONSTRAINTS) == (20.47, 9.84)
    p = build([], [{"net": "SIG", "at": "R1-1@30,0", "kind": "power"}, {"net": "SIG", "at": [5, 5]}])
    assert [(v["x"], v["d"]) for v in p["vias"]] == [(40, 31.5), (5, 23.62)]


def test_errors_are_named():
    for path, text in ((["R9-1"], "no pad R9-1"), (["R3-1"], "is on net OTHER"), (["C1-1"], "is on Bottom Layer"),
                       (["via"], "via before"), (["R1-1#2"], "only 1 pad")):
        with pytest.raises(wp.SpecError, match=text):
            build([{"net": "SIG", "path": path}])
    with pytest.raises(wp.SpecError, match="unknown net"):
        build([{"net": "NOPE", "path": ["R1-1"]}])


def test_through_hole_pad_accepts_either_layer():
    p = build([{"net": "SIG", "layer": "Bottom", "path": ["C1-1", "J1-1", "L:Top", "R2-1"]}])
    assert {t["l"] for t in p["tracks"]} == {"Bottom Layer", "Top Layer"}


def test_connectivity_counts_islands():
    p = build([{"net": "SIG", "path": ["R1-1", "R2-1"]}])
    c = wp.connectivity(p, BOARD)["SIG"]
    assert c["pads"] == 4 and c["groups"] == 3 and c["islands"][0] == ["R1-1", "R2-1"]
    p = build([{"net": "SIG", "path": ["R1-1", "R2-1", "J1-1", "L:Bottom", "C1-1"]}])
    assert wp.connectivity(p, BOARD)["SIG"]["groups"] == 1
    p = build([{"net": "SIG", "path": ["R1-1", "r:50,0", "via", "x=410", "C1-1"]}])   # through a via
    assert wp.connectivity(p, BOARD)["SIG"]["islands"][0] == ["R1-1", "C1-1"]


def test_t_junction_joins():
    p = build([{"net": "SIG", "path": ["R1-1", "x=210", "R2-1"]}, {"net": "SIG", "path": ["J1-1", "x=150", "y=10"]}])
    assert wp.connectivity(p, BOARD)["SIG"]["islands"][0] == ["R1-1", "R2-1", "J1-1"]


def test_self_clearance_and_lengths():
    p = build([{"net": "SIG", "path": [[0, 50], [200, 50]]}, {"net": "OTHER", "path": [[0, 60], [200, 60]]}])
    assert wp.self_clearance(p, CONSTRAINTS) == ["OTHER to SIG: 0.05 mm inside the proposal"]
    p = build([{"net": "SIG", "path": [[0, 50], [200, 50]]}, {"net": "OTHER", "path": [[0, 70], [200, 70]]}])
    assert wp.self_clearance(p, CONSTRAINTS) == []
    assert wp.net_lengths_mm(p) == {"SIG": 5.08, "OTHER": 5.08}

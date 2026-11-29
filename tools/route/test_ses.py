"""Tests for tools/route/ses.py (Freerouting session -> proposals). No Freerouting run is needed."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import proposal  # noqa: E402
import ses  # noqa: E402

OX, OY = proposal.ORIGIN_MILS

SESSION_TEXT = """(session in
  (base_design in)
  (placement (resolution mil 10000) (component "RES 0805_R1" (place R1 120000000 40000000 front 0)))
  (was_is)
  (routes
    (resolution mil 10000)
    (parser (host_cad "Altium") (host_version "26"))
    (library_out
      (padstack "Via1_TB" (shape (circle TopLayer 204800 0 0)) (shape (circle BottomLayer 204800 0 0)))
    )
    (network_out
      (net CAN_INT
        (wire (path TopLayer 78800
            120000000 40000000
            120000000 41000000
            121000000 42000000
        ))
        (via "Via1_TB" 121000000 42000000)
        (wire (path BottomLayer 78800 121000000 42000000 123000000 42000000))
      )
      (net "NET WITH SPACE"
        (wire (path InternalPlane1 100000 120000000 40000000 120000000 40000000 120500000 40000000))
      )
      (net EMPTY)
    )
  )
)
"""


def test_parse_sexpr_quotes_and_balance():
    assert ses.parse_sexpr('(a "b c" (d 1))') == [["a", "b c", ["d", "1"]]]
    with pytest.raises(ValueError):
        ses.parse_sexpr("(a (b)")
    with pytest.raises(ValueError):
        ses.parse_sexpr("(a))")


def test_read_session_units_layers_and_vias():
    nets = ses.read_session(SESSION_TEXT)
    assert set(nets) == {"CAN_INT", "NET WITH SPACE"}                    # the empty net is left out
    can = nets["CAN_INT"]
    assert len(can["tracks"]) == 3 and len(can["vias"]) == 1
    t0 = can["tracks"][0]
    assert t0["l"] == "Top Layer" and t0["w"] == 7.88
    assert t0["x1"] == round(12000.0 - OX, 2) and t0["y1"] == round(4000.0 - OY, 2)
    assert t0["y2"] == round(4100.0 - OY, 2)
    assert can["tracks"][2]["l"] == "Bottom Layer"
    via = can["vias"][0]
    assert via["d"] == 20.48 and via["h"] == ses.VIA_HOLE_MILS and via["x"] == round(12100.0 - OX, 2)
    # a layer the copilot does not route on keeps its Specctra name, so the review can refuse it
    other = nets["NET WITH SPACE"]["tracks"]
    assert len(other) == 1 and other[0]["l"] == "InternalPlane1"        # the zero-length piece is dropped


def test_summary_and_proposal_files(tmp_path):
    nets = ses.read_session(SESSION_TEXT)
    s = ses.net_summary(nets["CAN_INT"])
    assert s["vias"] == 1 and s["layers"] == ["Bottom Layer", "Top Layer"]
    assert abs(s["length_mm"] - (100 + 141.42 + 200) * 0.0254) < 0.06
    (tmp_path / "proposals" / "accepted").mkdir(parents=True)
    (tmp_path / "proposals" / "accepted" / "P-009.json").write_text("{}", encoding="utf-8")
    (tmp_path / "proposals" / "P-007.json").write_text("{}", encoding="utf-8")
    assert ses.write_proposals(nets, ["CAN_INT"], tmp_path) == ["P-001"]
    assert sorted(p.name for p in (tmp_path / "proposals").glob("*.json")) == ["P-001.json"]      # pending ones replaced
    assert (tmp_path / "proposals" / "accepted" / "P-009.json").exists()                         # history untouched
    loaded = proposal.load_proposals(tmp_path)
    assert loaded[0]["id"] == "P-001" and loaded[0]["nets"] == ["CAN_INT"] and len(loaded[0]["tracks"]) == 3
    with pytest.raises(KeyError):
        ses.write_proposals(nets, ["NOPE"], tmp_path)


def test_not_a_session_file():
    with pytest.raises(ValueError):
        ses.read_session("(pcb x (structure))")


# ---------------------------------------------------------------- class rules into the .dsn, class widths on proposals
CONSTRAINTS = {
    "fab": {"clearance_preferred": 0.15},
    "net_classes": {
        "GND": {"route_mode": "planes", "nets": ["GND"]},
        "POWER_BENCH": {"nets": ["+5V_TGT"], "width": 1.0, "width_min_at_pins": 0.5},
        "POWER_LOGIC": {"nets": ["+3V3_AUX"], "width": 0.3},
        "SIGNAL": {"nets": "default", "width": 0.2},
    },
    "freerouting": {"ignore_net_classes": ["GND", "POWER_BENCH"]},
}

DSN_TEXT = """(pcb x.PcbDoc
    (structure
        (rule
            (width 7.8740)
            (clearance 5.0000)
        )
    )
    (network
        (net GND
            (pins R1-1 )
        )
        (net +5V_TGT
            (pins R1-2 )
        )
        (net +3V3_AUX
            (pins R2-1 )
        )
        (net CAN_INT
            (pins R2-2 )
        )
    )
    (wiring
    )
)
"""


def test_patch_dsn_adds_classes_and_clearance():
    assert ses.dsn_nets(DSN_TEXT) == ["GND", "+5V_TGT", "+3V3_AUX", "CAN_INT"]
    out, summary = ses.patch_dsn(DSN_TEXT, CONSTRAINTS)
    assert "(clearance 5.9055)" in out and "(clearance 5.0000)" not in out
    assert summary["POWER_BENCH"] == {"nets": 1, "width_mm": 1.0} and summary["SIGNAL"]["nets"] == 1
    tree = ses.parse_sexpr(out)                                        # still balanced
    network = ses._find(tree, "network")
    classes = {c[1]: c for c in ses._children(network, "class")}
    assert set(classes) == {"GND", "POWER_BENCH", "POWER_LOGIC", "SIGNAL"}
    assert classes["POWER_BENCH"][2] == "+5V_TGT" and ses._find(classes["POWER_BENCH"], "width")[1] == "39.3701"
    assert ses._find(classes["POWER_LOGIC"], "width")[1] == "11.8110"
    assert ses._find(classes["GND"], "rule") is None                   # planes: no width
    assert ses._find(tree, "wiring") is not None                       # the classes went inside (network ...)
    with pytest.raises(ValueError):
        ses.patch_dsn(out, CONSTRAINTS)                                # never patch twice


def test_class_widths_are_applied_to_a_proposal():
    net_class = {"+5V_TGT": "POWER_BENCH", "+3V3_AUX": "POWER_LOGIC", "CAN_INT": "SIGNAL"}
    def trk(n, w): return {"n": n, "l": "Top Layer", "x1": 0.0, "y1": 0.0, "x2": 100.0, "y2": 0.0, "w": w}
    p = {"id": "P-001", "tracks": [trk("+5V_TGT", 7.87), trk("+5V_TGT", 19.69), trk("+5V_TGT", 39.37),
                                   trk("+3V3_AUX", 7.87), trk("CAN_INT", 7.87), trk("CAN_INT", 15.0)],
         "vias": [], "nets": ["+3V3_AUX", "+5V_TGT", "CAN_INT"]}
    info = proposal.apply_class_widths(p, CONSTRAINTS, net_class)
    w = [t["w"] for t in p["tracks"]]
    assert w[0] == 39.37                                               # 0.20 mm power track -> full 1.00 mm
    assert w[1] == 19.69 and w[2] == 39.37                             # a 0.50 mm neck-down and the full width are kept
    assert w[3] == 11.81                                               # 0.20 -> 0.30 mm
    assert w[4] == 7.87 and w[5] == 15.0                               # right or wider: untouched
    assert info["+5V_TGT"] == {"class": "POWER_BENCH", "width_mm": 1.0, "changed": 1, "from_mm": 0.2, "hand": False}
    assert info["CAN_INT"]["changed"] == 0 and info["CAN_INT"]["class"] == "SIGNAL"
    r = {"id": "P-001", "nets": ["+5V_TGT"], "layers": ["Top Layer"], "length_mm": 2.5, "vias": 0, "source": "freerouting",
         "status": "pending", "problems": [], "widths": {"+5V_TGT": info["+5V_TGT"]}}
    assert "[POWER_BENCH 1.00 mm, widened from 0.20]" in proposal.card_text(r)


def test_keepouts_and_round_pads():
    import bridge
    c = dict(CONSTRAINTS, zones={"crystal_zone": {"rect_mils": [100, 200, 300, 400]}},
             freerouting={"ignore_net_classes": ["GND"], "keepout_zones": ["crystal_zone"]})
    text = DSN_TEXT.replace("        (rule\n", "        (via\n            Via1\n        )\n        (rule\n")
    out, summary = ses.patch_dsn(text, c)
    assert summary["_keepouts"] == 2 and "(keepout crystal_zone_TopLayer (rect TopLayer" in out
    assert ses.parse_sexpr(out)                                          # still balanced
    # a 400 mil round pad centred on (0, 0): a track passing its corner at 45 degrees is clear, a box would say touching
    pad = {"des": "TP5", "pad": "1", "layer": "Multi Layer", "box": (-200.0, -200.0, 200.0, 200.0), "net": "GND"}
    seg = (190.0, 190.0, 190.0, 300.0)
    assert bridge.pad_dist(seg, pad) == 0.0                              # judged as a box: inside
    assert abs(bridge.pad_dist(seg, dict(pad, round=True)) - (190 * 2 ** 0.5 - 200)) < 0.01
    oval = dict(pad, box=(-100.0, -30.0, 100.0, 30.0), round=True)       # stadium: flat sides, round ends
    assert abs(bridge.pad_dist((0.0, 50.0, 10.0, 50.0), oval) - 20.0) < 0.01
    assert abs(bridge.pad_dist((120.0, 0.0, 130.0, 0.0), oval) - 20.0) < 0.01


def test_guidance_names_special_roles():
    import guide
    c = {"net_classes": {"GND": {"priority": 1, "route_mode": "planes", "nets": ["GND"]},
                         "POWER_BENCH": {"priority": 3, "route_mode": "hand_locked", "nets": ["+5V_TGT"], "width": 1.0},
                         "CAN_DIFF": {"priority": 3, "route_mode": "hand_locked", "diff_pair": ["CAN_H", "CAN_L"], "width": 0.25, "gap": 0.2},
                         "SIGNAL": {"priority": 6, "route_mode": "auto", "nets": "default", "width": 0.2}}}
    cls = {"GND": "GND", "+5V_TGT": "POWER_BENCH", "CAN_H": "CAN_DIFF", "CAN_L": "CAN_DIFF", "CAN_TX": "SIGNAL"}
    cap = guide.guidance("C34", [("1", "+5V_TGT"), ("2", "GND")], cls, c, (5, "DebugBoard5VMux"))
    assert cap[0] == "Schematic: sheet 5 DebugBoard5VMux" and cap[1].startswith("DECOUPLING CAPACITOR on +5V_TGT")
    u2 = guide.guidance("U2", [("7", "CAN_H"), ("6", "CAN_L"), ("1", "CAN_TX"), ("2", "GND")], cls, c)
    pair = next(ln for ln in u2 if ln.startswith("DIFFERENTIAL PAIR"))
    assert "CAN_H, CAN_L: 0.25 mm, gap 0.20 mm, hand-routed" in pair and "(RES 4.5)" in pair
    assert any(ln.startswith("SIGNAL CAN_TX: 0.20 mm, auto-routed") for ln in u2)
    assert not any("DECOUPLING" in ln for ln in guide.guidance("R1", [("1", "+5V_TGT"), ("2", "GND")], cls, c))


def test_class_rules_vias_length_and_pair():
    import bridge
    c = {"net_classes": {
        "CLOCK": {"nets": ["CAN_OSC_1"], "width": 0.2, "max_length_mm": 12, "max_vias": 0},
        "CAN_DIFF": {"diff_pair": ["CAN_H", "CAN_L"], "width": 0.25, "gap": 0.2, "max_uncoupled_mm": 3},
        "SIGNAL": {"nets": "default", "width": 0.2}}}
    cls = {"CAN_OSC_1": "CLOCK", "CAN_H": "CAN_DIFF", "CAN_L": "CAN_DIFF", "X": "SIGNAL"}
    def trk(n, x1, y1, x2, y2, layer="Top Layer"): return {"n": n, "l": layer, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "w": 9.84}
    def check(tracks, vias=()): return bridge.class_rule_check({"tracks": tracks, "vias": list(vias)}, c, cls)
    assert check([trk("X", 0, 0, 5000, 0)]) == ("ok", "class rules: none apply")
    # crystal: 10 mm and no via passes; a via or 13 mm fails
    assert check([trk("CAN_OSC_1", 0, 0, 394, 0)])[0] == "ok"
    st, text = check([trk("CAN_OSC_1", 0, 0, 394, 0)], [{"n": "CAN_OSC_1", "x": 0, "y": 0, "d": 20, "h": 10}])
    assert st == "fail" and "1 vias, at most 0" in text
    st, text = check([trk("CAN_OSC_1", 0, 0, 512, 0)])
    assert st == "fail" and "13.0 mm long, at most 12 mm" in text
    # pair: alone -> must come together
    st, text = check([trk("CAN_H", 0, 0, 1000, 0)])
    assert st == "fail" and "propose it together with CAN_L" in text
    # pair side by side at width + gap (0.45 mm = 17.7 mil): coupled
    assert check([trk("CAN_H", 0, 0, 1000, 0), trk("CAN_L", 0, 17.7, 1000, 17.7)])[0] == "ok"
    # the partner leaves for 200 mil (5.1 mm): too long alone
    st, text = check([trk("CAN_H", 0, 0, 1000, 0), trk("CAN_L", 0, 17.7, 800, 17.7), trk("CAN_L", 800, 17.7, 800, 400)])
    assert st == "fail" and "not beside" in text and "at most 3 mm uncoupled" in text
    # a partner on the other layer does not couple
    assert check([trk("CAN_H", 0, 0, 1000, 0), trk("CAN_L", 0, 17.7, 1000, 17.7, "Bottom Layer")])[0] == "fail"


def test_pair_is_taken_as_one_proposal(tmp_path):
    nets = {"CAN_H": {"tracks": [{"n": "CAN_H", "l": "Top Layer", "x1": 0, "y1": 0, "x2": 10, "y2": 0, "w": 9.84}], "vias": []},
            "CAN_L": {"tracks": [{"n": "CAN_L", "l": "Top Layer", "x1": 0, "y1": 18, "x2": 10, "y2": 18, "w": 9.84}], "vias": []},
            "X": {"tracks": [{"n": "X", "l": "Top Layer", "x1": 0, "y1": 50, "x2": 10, "y2": 50, "w": 7.87}], "vias": []}}
    pairs = ses.pairs_of({"net_classes": {"CAN_DIFF": {"diff_pair": ["CAN_H", "CAN_L"]}}})
    assert pairs == {"CAN_H": "CAN_L", "CAN_L": "CAN_H"}
    assert ses.write_proposals(nets, ["CAN_L", "X", "CAN_H"], tmp_path, pairs) == ["P-001", "P-002"]
    loaded = proposal.load_proposals(tmp_path)
    assert loaded[0]["nets"] == ["CAN_H", "CAN_L"] and loaded[1]["nets"] == ["X"]

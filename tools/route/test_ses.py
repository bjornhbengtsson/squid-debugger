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

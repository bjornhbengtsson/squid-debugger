"""Unit tests for tools/route/proposal.py and the proposal path in copilot.py (no Altium needed)."""
import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import copilot as cp  # noqa: E402
import proposal as pr  # noqa: E402
from test_bridge import CONSTRAINTS, dump_from_pcb_dump, track  # noqa: E402

BOARD = cp.parse_dump(cp.DUMP)
CLASSES = cp.net_classes(CONSTRAINTS, sorted(BOARD["pads"]))


def prop(tracks=(), vias=(), pid="P-001", **kw):
    p = {"id": pid, "source": "test", "tracks": list(tracks), "vias": list(vias)}
    p.update(kw)
    return p


def save(session: Path, p: dict, name: str | None = None):
    d = session / "proposals"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name or p['id']}.json").write_text(json.dumps(p), encoding="utf-8")


def owners(**locked):
    out = {n: "UNASSIGNED" for n in BOARD["pads"]}
    out.update(locked)
    return out


# ------------------------------------------------------------ loading
def test_load_sorted_with_nets_and_a_broken_file(tmp_path):
    assert pr.load_proposals(tmp_path) == []
    save(tmp_path, prop([track("SWCLK", 0, 0, 10, 0)], pid="P-002"))
    save(tmp_path, prop([track("CAN_H", 0, 0, 10, 0)], [{"n": "CAN_L", "x": 1, "y": 1, "d": 24, "h": 12}]))
    (tmp_path / "proposals" / "P-003.json").write_text("{not json", encoding="utf-8")
    got = pr.load_proposals(tmp_path)
    assert [p["id"] for p in got] == ["P-001", "P-002", "P-003"]
    assert got[0]["nets"] == ["CAN_H", "CAN_L"] and "error" in got[2]


# ------------------------------------------------------------ review
def test_review_pending_with_length_and_layers():
    p = prop([track("SWCLK", 0, 0, 300, 0), track("SWCLK", 300, 0, 300, 400, layer="Bottom Layer")], nets=["SWCLK"])
    r = pr.review(p, set(BOARD["pads"]), owners(), CONSTRAINTS, CLASSES)
    assert r["status"] == "pending" and r["problems"] == []
    assert r["length_mm"] == pytest.approx(700 * 0.0254, abs=0.01) and r["layers"] == ["Bottom Layer", "Top Layer"]
    assert "P-001  SWCLK  Bottom+Top  17.8 mm  0 vias  (test)" == pr.card_text(r)


def test_review_blocks_a_locked_net_unknown_net_bad_layer_and_empty():
    def status(p, **locked):
        return pr.review(p, set(BOARD["pads"]), owners(**locked), CONSTRAINTS, CLASSES)
    r = status(prop([track("CAN_H", 0, 0, 9, 0)], nets=["CAN_H"]), CAN_H="LOCKED")
    assert r["status"] == "blocked" and "touches LOCKED net: CAN_H" in r["problems"]
    assert "BLOCKED" in pr.card_text(r)
    assert status(prop([track("NOPE", 0, 0, 9, 0)], nets=["NOPE"]))["status"] == "blocked"
    assert status(prop([track("SWCLK", 0, 0, 9, 0, layer="Mid-Layer 1")], nets=["SWCLK"]))["status"] == "blocked"
    assert status(prop(nets=[]))["problems"] == ["empty proposal"]
    assert status({"id": "P-9", "error": "unreadable proposal: x", "tracks": [], "vias": [], "nets": []})["status"] == "blocked"


def test_review_blocks_on_a_hard_check():
    narrow = prop([track("+12V_TGT", 0, 0, 500, 0, 0.2)], nets=["+12V_TGT"])
    r = pr.review(narrow, set(BOARD["pads"]), owners(), CONSTRAINTS, CLASSES)
    assert r["status"] == "blocked" and any("power_class_width_violations" in t for t in r["problems"])
    sw = CONSTRAINTS["zones"]["switcher_zone"]["rect_mils"]
    in_zone = prop([track("ADC_3V3", sw[0] + 10, sw[1] + 10, sw[0] + 90, sw[1] + 10)], nets=["ADC_3V3"])
    assert pr.review(in_zone, set(BOARD["pads"]), owners(), CONSTRAINTS, CLASSES)["status"] == "blocked"


# ------------------------------------------------------------ ghost geometry
def test_ghost_top_is_one_solid_line_bottom_is_dashed():
    top = pr.ghost_segments(prop([track("A", 0, 0, 200, 0, 0.25)]))
    assert top == [(0, 0, 200, 0, pytest.approx(0.25 / bridge.MIL))]
    dashed = pr.ghost_segments(prop([track("A", 0, 0, 200, 0, layer="Bottom Layer")]))
    assert [(round(s[0]), round(s[2])) for s in dashed] == [(0, 40), (80, 120), (160, 200)]
    assert len(pr.ghost_segments(prop([track("A", 0, 0, 30, 0, layer="Bottom Layer")]))) == 1


def test_ghost_via_is_a_closed_octagon():
    segs = pr.ghost_segments(prop(vias=[{"n": "A", "x": 100, "y": 50, "d": 24, "h": 12}]))
    assert len(segs) == 8 and all(s[4] == pr.VIA_LINE_MILS for s in segs)
    assert all(math.hypot(s[0] - 100, s[1] - 50) == pytest.approx(12) for s in segs)
    assert all(segs[k][2:4] == pytest.approx(segs[(k + 1) % 8][0:2]) for k in range(8))


def test_preview_text_is_whole_numbers_in_altium_units():
    text = pr.preview_text(prop([track("A", 0, 0, 100, 0, 0.254)]))
    lines = text.split("\r\n")
    assert lines[0].startswith("#") and lines[1] == "id=P-001"
    x1, y1, x2, y2, w = (int(v) for v in lines[2][4:].split("|"))          # int() fails on anything but digits
    assert (x1, y1) == (115584886, 38955040) and x2 - x1 == 1_000_000 and y2 == y1 and w == 100_000
    assert pr.preview_text(None).split("\r\n")[1] == "id=" and "seg=" not in pr.preview_text(None)


# ------------------------------------------------------------ demo proposal
def test_dogleg_uses_only_straight_and_45_degree_runs():
    for a, b in (((0, 0), (300, 100)), ((0, 0), (-100, 300)), ((0, 0), (50, 50)), ((0, 0), (200, 0)), ((10, 10), (-90, -250))):
        segs = pr.dogleg(a, b)
        assert segs[0][:2] == a and segs[-1][2:] == pytest.approx(b)
        for x1, y1, x2, y2 in segs:
            dx, dy = abs(x2 - x1), abs(y2 - y1)
            assert dx < 1e-6 or dy < 1e-6 or dx == pytest.approx(dy)


def test_demo_proposal_joins_two_pads_of_one_net_at_class_width():
    p = pr.demo_proposal(BOARD, CONSTRAINTS, CLASSES)
    net = p["nets"][0]
    centres = [pr._centre(pad) for pad in BOARD["pads"][net]]
    start, end = (p["tracks"][0]["x1"], p["tracks"][0]["y1"]), (p["tracks"][-1]["x2"], p["tracks"][-1]["y2"])
    assert any(start == pytest.approx(c, abs=0.01) for c in centres) and any(end == pytest.approx(c, abs=0.01) for c in centres)
    assert p["source"] == "demo" and "never accept" in p["note"]
    wide = pr.demo_proposal(BOARD, CONSTRAINTS, CLASSES, "+5V_TGT")
    assert wide["tracks"][0]["w"] == pytest.approx(1.0 / bridge.MIL, abs=0.01)


# ------------------------------------------------------------ orchestrator end to end
@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "SESSION", tmp_path)
    return tmp_path


def test_no_proposal_gives_an_empty_preview(session):
    state = cp.run_once(session)[0]
    assert state["proposals"] == [] and "seg=" not in (session / "preview.hud").read_text(encoding="utf-8")
    assert "proposal_text=none" in (session / "state.hud").read_text(encoding="utf-8-sig")


def test_pending_proposal_shows_as_proposed_and_is_previewed_but_not_persisted(session):
    save(session, pr.demo_proposal(BOARD, CONSTRAINTS, CLASSES, "CAN_INT"))
    state = cp.run_once(session)[0]
    assert state["proposals"][0]["status"] == "pending" and state["owners"]["CAN_INT"] == "PROPOSED"
    assert state["owner_counts"]["PROPOSED"] == 1
    assert (session / "preview.hud").read_text(encoding="utf-8").count("seg=") == len(state["proposals"][0]["nets"]) * state["proposals"][0]["tracks"]
    assert "proposal_text=P-001 CAN_INT Top" in (session / "state.hud").read_text(encoding="utf-8-sig")
    assert not (session / "owners.json").exists()                 # PROPOSED is display only


def test_proposal_on_a_hand_edited_net_is_blocked_and_the_net_stays_locked(session):
    (session / "board_dump.json").write_text(json.dumps(dump_from_pcb_dump()), encoding="utf-8")
    cp.run_once(session)
    edited = dump_from_pcb_dump(seq=2, tracks=[track("CAN_INT", 0, 0, 50, 0)])
    (session / "board_dump.json").write_text(json.dumps(edited), encoding="utf-8")
    save(session, pr.demo_proposal(BOARD, CONSTRAINTS, CLASSES, "CAN_INT"))
    state = cp.run_once(session)[0]
    assert state["owners"]["CAN_INT"] == "LOCKED" and state["proposals"][0]["status"] == "blocked"
    assert "BLOCKED" in (session / "state.hud").read_text(encoding="utf-8-sig")


def test_ghost_tracks_never_count_as_copper():
    # The bridge dump only reads copper layers; a Mechanical 15 track that slipped in must not lock a net either way.
    ghost = {"n": "", "l": "Mechanical 15", "x1": 0, "y1": 0, "x2": 9, "y2": 0, "w": 8, "c": 0}
    assert bridge.free_copper({"tracks": [ghost]}) == {"": [bridge._segment_key(ghost)]}
    owners_ = {}
    assert bridge.lock_hand_edits(owners_, {}, bridge.free_copper({"tracks": [ghost]}), "s", 1) == [] and owners_ == {}


def test_shared_layer():
    assert pr._shared_layer("Top Layer", "Top Layer") == "Top Layer"
    assert pr._shared_layer("Multi Layer", "Bottom Layer") == "Bottom Layer"
    assert pr._shared_layer("Multi Layer", "Multi Layer") == "Top Layer"
    assert pr._shared_layer("Top Layer", "Bottom Layer") is None

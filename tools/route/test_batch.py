"""Batch accept (design/ROUTING_HITL.md section 21): which proposals may be accepted together, the cross-check of
the batch as a whole, apply_batch.hud, and the accept_batch command end to end with the real pad data."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import copilot as cp  # noqa: E402
import gndvias  # noqa: E402
import proposal as pr  # noqa: E402
from test_accept import command, put  # noqa: E402
from test_bridge import CONSTRAINTS, dump_from_pcb_dump, track  # noqa: E402
from test_proposal import BOARD, CLASSES, prop, save  # noqa: E402


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "SESSION", tmp_path)
    return tmp_path


def via(net, x, y, d=31.5, h=15.75):
    return {"n": net, "x": x, "y": y, "d": d, "h": h}


def rev(pid, status="pending"):
    return {"id": pid, "status": status}


# ------------------------------------------------------------ who may be in a batch
def test_only_pending_auto_or_ground_proposals_are_eligible():
    def why(p, status="pending"):
        return pr.batch_eligible(p, rev(p["id"], status), CONSTRAINTS, CLASSES)
    assert why(prop([track("CAN_INT", 0, 0, 10, 0)], nets=["CAN_INT"])) == ""                  # SIGNAL: auto
    assert why(prop([], [via("GND", 0, 0)], nets=["GND"])) == ""                               # ground vias
    assert why(prop([track("+3V3_AUX", 0, 0, 10, 0)], nets=["+3V3_AUX"])) == ""                # POWER_LOGIC: auto
    assert why(prop([track("CAN_INT", 0, 0, 10, 0)], nets=["CAN_INT"]), "blocked") == "blocked"
    assert "hand-routed" in why(prop([track("CAN_OSC_1", 0, 0, 10, 0)], nets=["CAN_OSC_1"]))   # suggestion only
    assert "hand-routed" in why(prop([track("CAN_INT", 0, 0, 10, 0), track("+5V_TGT", 0, 9, 10, 9)],
                                     nets=["+5V_TGT", "CAN_INT"]))                              # one hand net spoils it
    assert why({"id": "P-9", "error": "unreadable proposal", "tracks": [], "vias": [], "nets": []}) == "unreadable"


# ------------------------------------------------------------ the batch as a whole
def test_conflict_between_two_proposals_drops_the_later_one():
    a = prop([track("CAN_INT", 0, 0, 100, 0)], nets=["CAN_INT"], pid="P-001")
    b = prop([track("CAN_RX", 50, -50, 50, 50)], nets=["CAN_RX"], pid="P-002")                 # crosses P-001
    c = prop([track("CAN_TX", 0, 200, 100, 200)], nets=["CAN_TX"], pid="P-003")                # clear of both
    batch = pr.select_batch([c, b, a], [rev("P-001"), rev("P-002"), rev("P-003")], CONSTRAINTS, CLASSES)
    assert batch["ids"] == ["P-001", "P-003"] and batch["tracks"] == 2
    assert batch["left_out"] == ["P-002 conflicts with P-001 (0.00 mm)"]
    assert pr.batch_text(batch) == "batch: 2 proposals, 0 vias, 2 tracks, 1 left out: P-002 conflicts with P-001 (0.00 mm)"


def test_other_layer_does_not_conflict_but_a_via_does():
    top = prop([track("CAN_INT", 0, 0, 100, 0)], nets=["CAN_INT"], pid="P-001")
    bottom = prop([dict(track("CAN_RX", 50, -50, 50, 50), l="Bottom Layer")], nets=["CAN_RX"], pid="P-002")
    assert pr.conflict_mm(bottom, top, CONSTRAINTS) is None
    with_via = prop([], [via("CAN_RX", 50, 12)], nets=["CAN_RX"], pid="P-003")                 # via edge 0 mils from the track edge
    gap = pr.conflict_mm(with_via, top, CONSTRAINTS)
    assert gap is not None and gap < 0.15


def test_two_ground_vias_closer_than_a_fifth_of_a_millimetre_conflict():
    need = 0.20 / bridge.MIL
    a = prop([], [via("GND", 0, 0)], nets=["GND"], pid="P-001")
    close = prop([], [via("GND", 31.5 + need - 2, 0)], nets=["GND"], pid="P-002")
    far = prop([], [via("GND", 31.5 + need + 2, 0)], nets=["GND"], pid="P-003")
    touching_track = prop([track("GND", -50, 0, 50, 0)], nets=["GND"], pid="P-004")            # same net track: a connection
    assert pr.conflict_mm(close, a, CONSTRAINTS) is not None and pr.conflict_mm(far, a, CONSTRAINTS) is None
    assert pr.conflict_mm(touching_track, a, CONSTRAINTS) is None
    batch = pr.select_batch([a, close, far, touching_track], [rev(f"P-00{k}") for k in range(1, 5)], CONSTRAINTS, CLASSES)
    assert batch["ids"] == ["P-001", "P-003", "P-004"] and len(batch["left_out"]) == 1 and "P-002 conflicts with P-001" in batch["left_out"][0]


def test_blocked_and_hand_class_proposals_are_neither_taken_nor_listed_as_left_out():
    a = prop([track("CAN_INT", 0, 0, 100, 0)], nets=["CAN_INT"], pid="P-001")
    blocked = prop([track("CAN_RX", 0, 300, 100, 300)], nets=["CAN_RX"], pid="P-002")
    hand = prop([track("CAN_OSC_1", 0, 600, 100, 600)], nets=["CAN_OSC_1"], pid="P-003")
    batch = pr.select_batch([a, blocked, hand], [rev("P-001"), rev("P-002", "blocked"), rev("P-003")], CONSTRAINTS, CLASSES)
    assert batch["ids"] == ["P-001"] and batch["left_out"] == []
    assert pr.batch_text(pr.select_batch([], [], CONSTRAINTS, CLASSES)) == "batch: none"


# ------------------------------------------------------------ the file the HUD applies
def test_apply_batch_text_format():
    a = prop([track("CAN_INT", 0, 0, 100, 0)], [via("CAN_INT", 100, 0)], nets=["CAN_INT"], pid="P-001")
    g = prop([dict(track("GND", 0, 200, 10, 200), l="Bottom Layer")], [via("GND", 10, 200)], nets=["GND"], pid="P-002")
    text = pr.apply_batch_text({"ids": ["P-001", "P-002"], "proposals": [a, g]})
    lines = text.split("\r\n")
    assert lines[0].startswith("#") and lines[1] == "ids=P-001,P-002" and lines[2] == "count=2"
    assert [ln.split("=")[0] for ln in lines[3:] if ln] == ["prop", "trk", "via", "prop", "trk", "via"]
    assert lines[3] == "prop=P-001" and lines[6] == "prop=P-002"
    ox, oy = pr.ORIGIN_MILS
    assert lines[4] == f"trk=CAN_INT|T|{pr._units(0, ox)}|{pr._units(0, oy)}|{pr._units(100, ox)}|{pr._units(0, oy)}|{pr._units(a["tracks"][0]["w"])}"
    assert lines[7].startswith("trk=GND|B|") and lines[8].startswith("via=GND|")
    empty = pr.apply_batch_text({"ids": [], "proposals": []})
    assert "ids=\r\ncount=0\r\n" in empty and "trk=" not in empty and "via=" not in empty and "prop=" not in empty


# ------------------------------------------------------------ end to end with the real pad data
def copper_of(*props):
    return ([dict(t, c=0) for p in props for t in p["tracks"]],
            [dict(v, c=0) for p in props for v in p["vias"]])


def test_accept_batch_end_to_end_and_undo(session):
    put(session)
    live = bridge.board_from_dump(dump_from_pcb_dump())
    plan = gndvias.plan(live, CONSTRAINTS, only={"C1", "C9", "C4", "R1"})
    assert len(plan["done"]) == 4 and plan["skipped"] == []
    assert gndvias.write_proposals(plan, session, batch=2) == ["P-001", "P-002"]
    route = pr.demo_proposal(BOARD, CONSTRAINTS, CLASSES, "NetD1_A")
    save(session, dict(route, id="P-003"), "P-003")
    hand = prop([track("CAN_OSC_1", 3000, 3000, 3040, 3000)], nets=["CAN_OSC_1"], pid="P-004")   # a suggestion: stays out
    save(session, hand)
    state = cp.run_once(session)[0]
    assert [r["status"] for r in state["proposals"]] == ["pending"] * 4
    assert state["batch"]["ids"] == ["P-001", "P-002", "P-003"] and state["batch"]["left_out"] == []
    assert state["batch"]["vias"] == 4 and state["batch"]["tracks"] == 4 + len(route["tracks"])
    hud = (session / "state.hud").read_text(encoding="utf-8-sig")
    assert f"batch_text=batch: 3 proposals, 4 vias, {4 + len(route['tracks'])} tracks" in hud and "batch_count=3" in hud
    batch_file = (session / "apply_batch.hud").read_text(encoding="utf-8")
    assert "ids=P-001,P-002,P-003" in batch_file and batch_file.count("prop=") == 3
    assert batch_file.count("via=GND|") == 4 and batch_file.count("trk=NetD1_A|") == len(route["tracks"])
    assert "CAN_OSC_1" not in batch_file

    # what the HUD does on "Accept batch": all copper on the board, ONE command, a dump
    props = [p for p in pr.load_proposals(session) if p["id"] in ("P-001", "P-002", "P-003")]
    tracks, vias = copper_of(*props)
    put(session, seq=2, tracks=tracks, vias=dump_from_pcb_dump()["vias"] + vias, connections=[{"n": "GND"}] * 364)
    command(session, id="H-1", ts="t", cmd="accept_batch", proposals=["P-001", "P-002", "P-003"], lock=False)
    state, _, msgs = cp.run_once(session)
    assert [r["id"] for r in state["proposals"]] == ["P-004"] and state["batch"]["ids"] == []
    assert state["owner_counts"]["LOCKED"] == 0 and state["owners"]["GND"] == "UNASSIGNED"      # batch copper locks nothing
    assert any("accepted batch of 3: P-001, P-002, P-003" in m for m in msgs)
    for pid in ("P-001", "P-002", "P-003"):
        assert (session / "proposals" / "accepted" / f"{pid}.json").exists() and not (session / "proposals" / f"{pid}.json").exists()
    assert "prop=" not in (session / "apply_batch.hud").read_text(encoding="utf-8")
    log = [json.loads(ln) for ln in (session / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [e["action"] for e in log[:4]] == ["accept", "accept", "accept", "accept_batch"]
    assert [e.get("proposal") for e in log[:3]] == ["P-001", "P-002", "P-003"] and all(e["batch"] == "H-1" for e in log[:3])
    assert sorted(e["net"] for e in log[4:] if e["action"] == "accepted_copper") == ["GND", "NetD1_A"]
    accepted = json.loads((session / "accepted.json").read_text(encoding="utf-8"))
    assert accepted["GND"]["ids"] == ["P-001", "P-002"] and len(accepted["GND"]["keys"]) == 8 and accepted["GND"]["lock"] is False

    # one Ctrl+Z in Altium: the whole batch is gone again
    put(session, seq=3)
    state, _, msgs = cp.run_once(session)
    assert state["owner_counts"]["LOCKED"] == 0
    log = [json.loads(ln) for ln in (session / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    removed = [e for e in log if e["action"] == "accepted_copper_removed"]
    assert sorted(e["net"] for e in removed) == ["GND", "NetD1_A"] and not any(e["action"] == "hand_edit_lock" for e in log)


def test_accept_batch_with_a_missing_proposal_is_reported(session):
    put(session)
    save(session, prop([], [via("GND", 2000, 2000)], nets=["GND"], pid="P-001"))
    cp.run_once(session)
    command(session, id="H-1", ts="t", cmd="accept_batch", proposals=["P-001", "P-077"], lock=False)
    msgs = cp.run_once(session)[2]
    assert any("accepted batch of 1: P-001; NOT recorded: P-077" in m for m in msgs)


def test_zero_length_stub_is_not_copper():
    """Found in Altium on Nov 29: after a batch accept the board had one extra GND track 0.01 mil long (Altium joining a
    new track end to the pad centre). It made the whole net look hand-edited."""
    real = track("GND", 519.68, 1960.63, 543.34, 2017.73)
    stub = track("GND", 519.68, 1960.62, 519.68, 1960.63)
    assert bridge.free_copper({"tracks": [real, stub]}) == bridge.free_copper({"tracks": [real]})
    proposed = track("GND", 519.68, 1960.62, 543.34, 2017.73)
    assert bridge.free_copper({"tracks": [real, stub]}) == bridge.free_copper({"tracks": [proposed]})
